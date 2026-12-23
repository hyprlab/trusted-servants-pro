# SPDX-License-Identifier: AGPL-3.0-or-later
"""Backup targets: the list and the wizard that creates one, including
Dropbox sign-in, SFTP host keys and TS Pro Backup key pinning."""

from datetime import UTC

from flask import abort, current_app, flash, redirect, render_template, request, url_for

from ..crypto import decrypt, encrypt
from ..metrics import low_memory
from ..models import BACKUP_KINDS, BackupRun, BackupTarget, db
from .core import _get_site_setting, admin_required, bp

# ---------------------------------------------------------------------------
# Off-site backups — 5-step setup wizard + list / restore / history.
# Archive payload comes from app.backup.build_export_archive (DB + uploads
# + zoom.key). Backends in app.backup_backends. Scheduler in
# app.backup_scheduler runs due jobs once a minute.
# ---------------------------------------------------------------------------

SCHEDULE_PRESETS = {
    "hourly": ("0 * * * *", "Top of every hour"),
    "daily-3am": ("0 3 * * *", "Every day at 03:00 UTC"),
    "daily-noon": ("0 12 * * *", "Every day at 12:00 UTC"),
    "weekly-sun": ("0 3 * * 0", "Every Sunday at 03:00 UTC"),
    "monthly": ("0 3 1 * *", "First of the month at 03:00 UTC"),
}


def _backup_embed():
    """True when the wizard request came in via the modal iframe."""
    return request.args.get("embed") == "1" or request.form.get("embed") == "1"


def _backup_embed_kwargs():
    """Spread into url_for(...) inside wizard redirects so embed mode survives."""
    return {"embed": 1} if _backup_embed() else {}


def _validate_cron(expr):
    """Returns None if ok, else an error string. Used at form-validate time."""
    try:
        from croniter import croniter

        croniter(expr)
        return None
    except Exception as e:  # noqa: BLE001
        return f"Not a valid cron expression: {e}"


def _exchange_dropbox_auth_code(app_key, app_secret, auth_code):
    """Exchange a Dropbox one-time authorization code for a long-lived
    refresh token. Returns ``(refresh_token, None)`` on success or
    ``(None, error_message)`` on failure — caller flashes the error and
    rejects the form. The Dropbox SDK provides a higher-level
    ``DropboxOAuth2FlowNoRedirect`` helper, but a raw POST is enough
    here and keeps the dependency surface tight."""
    if not (app_key and app_secret and auth_code):
        return None, "App key, app secret, and authorization code are all required."
    import requests

    try:
        resp = requests.post(
            "https://api.dropboxapi.com/oauth2/token",
            data={
                "code": auth_code,
                "grant_type": "authorization_code",
                "client_id": app_key,
                "client_secret": app_secret,
            },
            timeout=15,
        )
    except requests.RequestException as e:
        return None, f"Couldn't reach Dropbox to exchange the code: {e}"
    try:
        body = resp.json()
    except ValueError:
        return None, f"Dropbox returned a non-JSON response ({resp.status_code})."
    if resp.status_code != 200:
        err = body.get("error_description") or body.get("error") or f"HTTP {resp.status_code}"
        # Map the common cases to actionable copy.
        if "invalid_grant" in str(err).lower() or "expired" in str(err).lower() or "code" in str(err).lower():
            err = (
                f"Dropbox rejected the authorization code ({err}). "
                f"Codes are single-use and expire quickly — open the "
                f"authorization page again, allow access, and paste the "
                f"fresh code."
            )
        elif "invalid_client" in str(err).lower():
            err = (
                f"Dropbox rejected the app credentials ({err}). "
                f"Double-check the App key and App secret from your "
                f"app's Settings tab."
            )
        return None, f"Dropbox auth-code exchange failed: {err}"
    refresh_token = body.get("refresh_token")
    if not refresh_token:
        return None, (
            "Dropbox didn't return a refresh token. Make sure "
            "the authorization URL included "
            "`token_access_type=offline` — use the "
            "auto-generated button above the code field "
            "rather than a hand-crafted URL."
        )
    return refresh_token, None


@bp.route("/settings/backups")
@admin_required
def backups_list():
    targets = BackupTarget.query.order_by(BackupTarget.created_at.desc()).all()
    recent = BackupRun.query.order_by(BackupRun.started_at.desc()).limit(20).all()
    return render_template(
        "backups_list.html",
        targets=targets,
        recent_runs=recent,
        low_memory=low_memory(),
        embed=_backup_embed(),
    )


@bp.route("/settings/backups/new")
@admin_required
def backups_new():
    """Step 1 — pick a backend kind. Creates a stub BackupTarget so the
    wizard has somewhere to write each step's data; the stub is left
    disabled until the wizard completes."""
    return render_template(
        "backups_wizard_step1.html", kinds=BACKUP_KINDS, low_memory=low_memory(), embed=_backup_embed()
    )


@bp.route("/settings/backups/new", methods=["POST"])
@admin_required
def backups_new_post():
    kind = (request.form.get("kind") or "").strip()
    name = (request.form.get("name") or "").strip() or f"New {kind.upper()} backup"
    if kind not in BACKUP_KINDS:
        flash("Pick a destination type to continue.", "danger")
        return redirect(url_for("main.backups_new", **_backup_embed_kwargs()))
    t = BackupTarget(
        name=name,
        kind=kind,
        enabled=False,
        remote_path="/" if kind in ("dropbox", "tspro_backup") else "/backups/tsp",
        schedule_cron="0 3 * * *",
        retain_count=14,
        use_tls=True,
    )
    db.session.add(t)
    db.session.commit()
    return redirect(url_for("main.backups_wizard", target_id=t.id, step=2, **_backup_embed_kwargs()))


@bp.route("/settings/backups/<int:target_id>/wizard/<int:step>")
@admin_required
def backups_wizard(target_id, step):
    t = db.session.get(BackupTarget, target_id) or abort(404)
    embed = _backup_embed()
    if step == 2:
        return render_template("backups_wizard_step2.html", t=t, embed=embed)
    if step == 3:
        return render_template("backups_wizard_step3.html", t=t, presets=SCHEDULE_PRESETS, embed=embed)
    if step == 4:
        return render_template("backups_wizard_step4.html", t=t, embed=embed)
    if step == 5:
        return render_template("backups_wizard_step5.html", t=t, presets=SCHEDULE_PRESETS, embed=embed)
    abort(404)


def _sftp_review_host_key(t, prev_host, prev_port):
    """Drop the saved SFTP server key when the target now points somewhere
    else, or the admin asked to forget it. The next connection saves a new one."""
    moved = (t.host, t.port or 22) != (prev_host, prev_port or 22)
    if moved or request.form.get("forget_host_key") == "1":
        t.sftp_host_key = None


def _tspro_backup_pin_pubkey(t):
    """Ping a TS Pro Backup target and pin the site's current public key on
    the row. Returns (ok, message): on success ``message`` is the key's
    fingerprint; on failure a user-readable error. Pinning here (rather than
    silently adopting whatever the server advertises at upload time) means a
    later server-side key rotation is surfaced to the admin instead of
    quietly re-pointing backups at a new key."""
    import requests

    from .. import pubkey

    base = (t.api_base_url or "").rstrip("/")
    api_key = decrypt(t.api_key_enc) if t.api_key_enc else ""
    if not base or not api_key:
        return False, "Enter the API endpoint and API key first."
    from ..backup_backends import TSPRO_BACKUP_E2EE_HEADERS

    headers = {"Authorization": f"Bearer {api_key}", **TSPRO_BACKUP_E2EE_HEADERS}
    try:
        r = requests.get(f"{base}/ping", headers=headers, timeout=30)
    except requests.RequestException as e:
        return False, f"Could not reach the backup server: {e}"
    if r.status_code in (401, 403):
        return False, "The backup server rejected this API key."
    if r.status_code != 200:
        return False, f"Unexpected response from the backup server (HTTP {r.status_code})."
    try:
        caps = r.json()
    except ValueError:
        return False, "The backup server returned an unreadable response."
    server_pub = caps.get("e2ee_public_key")
    if not server_pub:
        return False, (
            "This site has no encryption key yet — rotate its keypair in the "
            "backup server's console, then test again."
        )
    try:
        pubkey.key_version(server_pub)
        if not server_pub.startswith((pubkey.PUB_PREFIX, pubkey.PUB_PREFIX_V1)):
            raise pubkey.E2EEKeyError("not a public key")
    except pubkey.E2EEKeyError:
        return False, "The backup server sent an encryption key this version of TS Pro cannot read."
    if pubkey.is_post_quantum(t.e2ee_public_key or "") and not pubkey.is_post_quantum(server_pub):
        # Never step down: a server restored from an old copy, or an
        # impostor, must not move this target back to an X25519-only key.
        return False, (
            "The backup server offered an older key that is not post-quantum, but "
            "this target already has a post-quantum one. The key was not changed. "
            "Rotate the site's keypair in the backup server's console, then test again."
        )
    t.e2ee_public_key = server_pub

    # Publish (or clear) our remote-restore pairing while we have a live,
    # authenticated session. Best-effort: a registration hiccup must never
    # fail the connection test — remote restore is a recovery convenience.
    if caps.get("remote_restore"):
        try:
            if t.allow_remote_restore and t.public_url:
                payload = {
                    "restore_enabled": True,
                    "callback_url": t.public_url.rstrip("/"),
                    "restore_token": t.ensure_restore_token(),
                }
            else:
                payload = {"restore_enabled": False}
            requests.post(f"{base}/register", headers=headers, json=payload, timeout=30)
        except requests.RequestException:
            pass

    db.session.commit()
    return True, pubkey.fingerprint(server_pub)


@bp.route("/settings/backups/<int:target_id>/wizard/2", methods=["POST"])
@admin_required
def backups_wizard_step2_post(target_id):
    """Connection details. Kind-specific fields, all credential columns
    are encrypted via app.crypto.encrypt before save."""
    t = db.session.get(BackupTarget, target_id) or abort(404)
    t.name = (request.form.get("name") or t.name).strip()
    prev_host, prev_port = t.host, t.port
    t.host = (request.form.get("host") or "").strip() or None
    port_raw = (request.form.get("port") or "").strip()
    t.port = int(port_raw) if port_raw.isdigit() else None
    t.username = (request.form.get("username") or "").strip() or None
    t.remote_path = (request.form.get("remote_path") or "/").strip() or "/"

    if t.kind == "ftp":
        t.use_tls = request.form.get("use_tls") == "1"
        password = request.form.get("password") or ""
        if password:
            t.password_enc = encrypt(password)
    elif t.kind == "sftp":
        password = request.form.get("password") or ""
        if password:
            t.password_enc = encrypt(password)
        key_file = request.files.get("private_key")
        key_text = (request.form.get("private_key_text") or "").strip()
        if key_file and key_file.filename:
            try:
                key_text = key_file.read().decode("utf-8", errors="replace")
            except Exception:
                key_text = ""
        if key_text:
            t.private_key_enc = encrypt(key_text)
        t.sftp_require_pq = request.form.get("sftp_require_pq") == "1"
        _sftp_review_host_key(t, prev_host, prev_port)
    elif t.kind == "dropbox":
        # Dropbox refresh-token flow. The wizard collects three things:
        # app_key (public client id), app_secret (encrypted at rest),
        # and an optional one-time authorization code which we exchange
        # for a refresh token here. Legacy oauth_token field still
        # accepted so a paste-the-access-token workflow keeps working
        # for back-compat, but is no longer surfaced in the UI.
        new_app_key = (request.form.get("app_key") or "").strip()
        if new_app_key:
            t.app_key = new_app_key
        new_app_secret = (request.form.get("app_secret") or "").strip()
        if new_app_secret:
            t.app_secret_enc = encrypt(new_app_secret)
        auth_code = (request.form.get("auth_code") or "").strip()
        if auth_code:
            secret_plain = new_app_secret or (decrypt(t.app_secret_enc) if t.app_secret_enc else None)
            refresh, err = _exchange_dropbox_auth_code(t.app_key, secret_plain, auth_code)
            if refresh:
                t.refresh_token_enc = encrypt(refresh)
                # Refresh token supersedes any legacy short-lived access
                # token — clear it so DropboxBackend doesn't fall back.
                t.oauth_token_enc = None
            elif not t.refresh_token_enc:
                # No usable token and the code didn't exchange — genuinely
                # can't connect yet. Surface the error and stay on step 2.
                flash(err, "danger")
                return redirect(
                    url_for("main.backups_wizard", target_id=t.id, step=2, **_backup_embed_kwargs())
                )
            # else: exchange failed but a refresh token is already stored.
            # A Dropbox auth code is single-use, and the wizard's "Test
            # connection" button already submits this form (consuming the
            # code and storing the refresh token) before the user clicks
            # "Continue". So on Continue the field still holds the spent
            # code; re-exchanging it fails, but the connection already
            # works — treat the stale code as a no-op and proceed rather
            # than blocking with a misleading error.
        legacy_token = (request.form.get("oauth_token") or "").strip()
        if legacy_token:
            t.oauth_token_enc = encrypt(legacy_token)
    elif t.kind == "tspro_backup":
        t.api_base_url = (request.form.get("api_base_url") or "").strip() or None
        api_key = (request.form.get("api_key") or "").strip()
        if api_key:
            t.api_key_enc = encrypt(api_key)
        db.session.commit()
        # Best-effort: pin the server's public key now so the fingerprint
        # shows and the first run has a key. Failures are non-fatal — the
        # "Test connection" button surfaces them, and the backend re-pings
        # at runtime if the key is still unset.
        _tspro_backup_pin_pubkey(t)

    db.session.commit()
    return redirect(url_for("main.backups_wizard", target_id=t.id, step=3, **_backup_embed_kwargs()))


@bp.route("/settings/backups/<int:target_id>/wizard/3", methods=["POST"])
@admin_required
def backups_wizard_step3_post(target_id):
    """Schedule + retention."""
    t = db.session.get(BackupTarget, target_id) or abort(404)
    preset = request.form.get("schedule_preset") or ""
    custom = (request.form.get("schedule_cron") or "").strip()
    if preset in SCHEDULE_PRESETS:
        t.schedule_cron = SCHEDULE_PRESETS[preset][0]
    elif custom:
        err = _validate_cron(custom)
        if err:
            flash(err, "danger")
            return redirect(url_for("main.backups_wizard", target_id=t.id, step=3, **_backup_embed_kwargs()))
        t.schedule_cron = custom
    retain_raw = (request.form.get("retain_count") or "14").strip()
    try:
        t.retain_count = max(1, min(365, int(retain_raw)))
    except ValueError:
        t.retain_count = 14
    db.session.commit()
    return redirect(url_for("main.backups_wizard", target_id=t.id, step=4, **_backup_embed_kwargs()))


@bp.route("/settings/backups/<int:target_id>/wizard/4", methods=["POST"])
@admin_required
def backups_wizard_step4_post(target_id):
    """Encryption-at-rest opt-in."""
    t = db.session.get(BackupTarget, target_id) or abort(404)
    # TS Pro Backup is always end-to-end encrypted to the site's public key
    # by the backend itself, so the passphrase layer is neither offered nor
    # applicable — never double-wrap.
    if t.kind == "tspro_backup":
        t.encrypt_archive = False
        t.archive_passphrase_enc = None
        db.session.commit()
        return redirect(url_for("main.backups_wizard", target_id=t.id, step=5, **_backup_embed_kwargs()))
    want = request.form.get("encrypt_archive") == "1"
    if want:
        passphrase = request.form.get("passphrase") or ""
        confirm = request.form.get("passphrase_confirm") or ""
        if not passphrase or len(passphrase) < 8:
            flash("Passphrase must be at least 8 characters.", "danger")
            return redirect(url_for("main.backups_wizard", target_id=t.id, step=4, **_backup_embed_kwargs()))
        if passphrase != confirm:
            flash("Passphrases don't match.", "danger")
            return redirect(url_for("main.backups_wizard", target_id=t.id, step=4, **_backup_embed_kwargs()))
        if not request.form.get("ack_saved"):
            flash("Please confirm you've saved the passphrase — there's no recovery.", "danger")
            return redirect(url_for("main.backups_wizard", target_id=t.id, step=4, **_backup_embed_kwargs()))
        t.encrypt_archive = True
        t.archive_passphrase_enc = encrypt(passphrase)
    else:
        t.encrypt_archive = False
        t.archive_passphrase_enc = None
    db.session.commit()
    return redirect(url_for("main.backups_wizard", target_id=t.id, step=5, **_backup_embed_kwargs()))


@bp.route("/settings/backups/<int:target_id>/wizard/5", methods=["POST"])
@admin_required
def backups_wizard_step5_post(target_id):
    """Finalize. Enables the target, seeds next_run_at, optionally fires
    a first run synchronously so the admin sees ok/fail before leaving
    the wizard.

    In embed mode we render a tiny "done" template that postMessages the
    parent to close the modal + refresh, so the user doesn't see a
    redirect cascade inside the iframe.
    """
    from ..backup_scheduler import compute_next_run, run_target

    t = db.session.get(BackupTarget, target_id) or abort(404)
    t.enabled = True
    t.next_run_at = compute_next_run(t.schedule_cron)
    db.session.commit()
    success = True
    detail = None
    if request.form.get("run_now") == "1":
        run = run_target(current_app._get_current_object(), t.id, triggered_by="manual")
        if run and run.status == "ok":
            detail = f"Backup saved to {t.name}."
        else:
            success = False
            detail = (run.error_message if run else None) or "unknown error"
    else:
        # Render next_run_at in the site's configured tz so the
        # confirmation matches the wall clock the rest of the admin
        # uses. ``next_run_at`` is naive-UTC per scheduler convention;
        # attach tz, convert, format with %Z so the abbreviation
        # ("PDT" / "EST" / etc.) sits on the end instead of "UTC".

        from ..timezone import site_timezone as _stz

        _site = _get_site_setting()
        _aware = (
            t.next_run_at.replace(tzinfo=UTC)
            if t.next_run_at and t.next_run_at.tzinfo is None
            else t.next_run_at
        )
        _stamp = _aware.astimezone(_stz(_site)).strftime("%Y-%m-%d %H:%M %Z") if _aware else "(unscheduled)"
        detail = f"Backup target '{t.name}' is set up — next run {_stamp}."

    if _backup_embed():
        return render_template("backups_wizard_done.html", t=t, success=success, detail=detail, embed=True)
    flash(detail, "success" if success else "danger")
    return redirect(url_for("main.backups_list"))

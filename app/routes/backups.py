# SPDX-License-Identifier: AGPL-3.0-or-later
"""Editing, testing, running and restoring an existing backup target."""

import os

from flask import abort, current_app, flash, jsonify, redirect, render_template, request, url_for

from ..crypto import decrypt, encrypt
from ..models import BackupRun, BackupTarget, db
from .backups_wizard import (
    SCHEDULE_PRESETS,
    _backup_embed,
    _backup_embed_kwargs,
    _exchange_dropbox_auth_code,
    _sftp_review_host_key,
    _tspro_backup_pin_pubkey,
    _validate_cron,
)
from .core import _safe_referrer, admin_required, bp


@bp.route("/settings/backups/<int:target_id>/edit", methods=["GET"])
@admin_required
def backups_edit(target_id):
    """Single-page edit for an already-configured target. Combines the
    three editable wizard panels (connection, schedule, encryption) on
    one form so the admin doesn't have to walk through the whole
    add-target chain to flip one field. ``kind`` is read-only — switching
    backends mid-life would orphan the existing remote archives."""
    t = db.session.get(BackupTarget, target_id) or abort(404)
    return render_template("backups_edit.html", t=t, presets=SCHEDULE_PRESETS, embed=_backup_embed())


@bp.route("/settings/backups/<int:target_id>/edit", methods=["POST"])
@admin_required
def backups_edit_post(target_id):
    """Consolidated save for the edit page. Mirrors the step 2/3/4 POST
    handlers but stays on the same row + redirects back to the list
    (no run-now, no enable-flip, no wizard chain). Schedule changes
    re-seed ``next_run_at`` if the target is currently enabled so the
    new cron takes effect on the next scheduler tick rather than the
    next save / restart."""
    from ..backup_scheduler import compute_next_run

    t = db.session.get(BackupTarget, target_id) or abort(404)

    # ── Connection (same field-write pattern as step 2) ──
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
        # Mirror of the wizard step 2 Dropbox flow — see comments there.
        # Pulls app_key / app_secret / auth_code from the form; when an
        # auth_code is present we exchange it for a refresh token.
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
            if err:
                flash(err, "danger")
                return redirect(url_for("main.backups_edit", target_id=t.id, **_backup_embed_kwargs()))
            t.refresh_token_enc = encrypt(refresh)
            t.oauth_token_enc = None
        legacy_token = (request.form.get("oauth_token") or "").strip()
        if legacy_token:
            t.oauth_token_enc = encrypt(legacy_token)
    elif t.kind == "tspro_backup":
        t.api_base_url = (request.form.get("api_base_url") or t.api_base_url or "").strip() or None
        api_key = (request.form.get("api_key") or "").strip()
        if api_key:
            t.api_key_enc = encrypt(api_key)
        # Remote restore opt-in. Requires this portal's public URL so the
        # backup server knows where to push a restore back to.
        allow_restore = request.form.get("allow_remote_restore") == "1"
        t.public_url = (request.form.get("public_url") or "").strip().rstrip("/") or None
        if allow_restore and not t.public_url:
            flash("Set this TS Pro install's public URL to enable remote restore.", "danger")
            return redirect(url_for("main.backups_edit", target_id=t.id, **_backup_embed_kwargs()))
        t.allow_remote_restore = allow_restore
        if allow_restore:
            t.ensure_restore_token()
        else:
            t.clear_restore_token()
        _tspro_backup_pin_pubkey(t)  # best-effort re-pin + (de)register restore pairing

    # ── Schedule (same as step 3) ──
    preset = request.form.get("schedule_preset") or ""
    custom = (request.form.get("schedule_cron") or "").strip()
    if preset in SCHEDULE_PRESETS:
        t.schedule_cron = SCHEDULE_PRESETS[preset][0]
    elif custom:
        err = _validate_cron(custom)
        if err:
            flash(err, "danger")
            return redirect(url_for("main.backups_edit", target_id=t.id, **_backup_embed_kwargs()))
        t.schedule_cron = custom
    retain_raw = (request.form.get("retain_count") or "14").strip()
    try:
        t.retain_count = max(1, min(365, int(retain_raw)))
    except ValueError:
        t.retain_count = 14

    # ── Encryption (same as step 4) ──
    # Three meaningful submit shapes: leave-as-is (encrypt_archive
    # unchanged, no passphrase typed), rotate-passphrase (encrypt_archive
    # already on + new passphrase typed), enable-or-disable. The
    # wizard's step-4 ack_saved gate only kicks in when a new passphrase
    # is being set — toggling an already-stored passphrase off doesn't
    # need re-acknowledgement.
    # TS Pro Backup encrypts to the site's public key in the backend, so
    # the passphrase layer never applies — keep it off, skip the block.
    if t.kind == "tspro_backup":
        t.encrypt_archive = False
        t.archive_passphrase_enc = None
        if t.enabled:
            t.next_run_at = compute_next_run(t.schedule_cron)
        db.session.commit()
        flash(f"Updated '{t.name}'.", "success")
        return redirect(url_for("main.backups_list", **_backup_embed_kwargs()))

    want_encrypt = request.form.get("encrypt_archive") == "1"
    new_passphrase = request.form.get("passphrase") or ""
    confirm = request.form.get("passphrase_confirm") or ""
    if want_encrypt:
        # Setting encryption ON (or rotating an existing passphrase).
        # Allow leaving the passphrase blank to keep the current one
        # when encryption is already on; require it on first turn-on.
        if new_passphrase or not t.archive_passphrase_enc:
            if not new_passphrase or len(new_passphrase) < 8:
                flash("Passphrase must be at least 8 characters.", "danger")
                return redirect(url_for("main.backups_edit", target_id=t.id, **_backup_embed_kwargs()))
            if new_passphrase != confirm:
                flash("Passphrases don't match.", "danger")
                return redirect(url_for("main.backups_edit", target_id=t.id, **_backup_embed_kwargs()))
            if not request.form.get("ack_saved"):
                flash("Please confirm you've saved the passphrase — there's no recovery.", "danger")
                return redirect(url_for("main.backups_edit", target_id=t.id, **_backup_embed_kwargs()))
            t.archive_passphrase_enc = encrypt(new_passphrase)
        t.encrypt_archive = True
    else:
        # Turning encryption OFF — drop the stored passphrase too so we
        # don't keep an unused secret on disk.
        t.encrypt_archive = False
        t.archive_passphrase_enc = None

    # Re-seed next_run_at when the schedule has changed AND the target is
    # currently enabled — otherwise the new cron only takes effect on the
    # next scheduler restart / first natural tick that crosses the saved
    # next_run_at. Cheap to always recompute.
    if t.enabled:
        t.next_run_at = compute_next_run(t.schedule_cron)

    db.session.commit()
    flash(f"Updated '{t.name}'.", "success")
    return redirect(url_for("main.backups_list", **_backup_embed_kwargs()))


@bp.route("/settings/backups/<int:target_id>/test", methods=["POST"])
@admin_required
def backups_test(target_id):
    """Round-trip a 1-byte sentinel file to the backend so we surface
    auth/path failures before the user advances the wizard."""
    from ..backup_backends import BackendError, make_backend, ssh_host_key_fingerprint

    t = db.session.get(BackupTarget, target_id) or abort(404)
    # TS Pro Backup: a ping authenticates and yields the encryption key —
    # no need to round-trip a probe file (and create a throwaway backup
    # row). Pin the server's current key and report its fingerprint so the
    # admin can confirm it against the backup server's console.
    if t.kind == "tspro_backup":
        ok, msg = _tspro_backup_pin_pubkey(t)
        if ok:
            from .. import pubkey as _pubkey

            kind_note = (
                ""
                if _pubkey.is_post_quantum(t.e2ee_public_key)
                else " This key is not post-quantum: rotate the site's keypair in the "
                "backup server's console (TS Pro Backup 2.0 or newer), then test again."
            )
            return jsonify(
                {
                    "ok": True,
                    "message": f"Connection ok — encryption key fingerprint {msg}. "
                    "Confirm this matches the backup server's console." + kind_note,
                }
            )
        return jsonify({"ok": False, "message": msg})
    backend = None
    try:
        backend = make_backend(t)
        backend.open()
        sentinel_name = f"{__import__('app.backup', fromlist=['EXPORT_PREFIX']).EXPORT_PREFIX}probe.zip"
        import tempfile as _tempfile

        with _tempfile.NamedTemporaryFile(prefix="tsp-probe-", suffix=".zip", delete=False) as tmp:
            tmp.write(b"x")
            tmp_path = tmp.name
        try:
            backend.put(tmp_path, sentinel_name)
            backend.delete(sentinel_name)
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        message = "Connection ok — wrote and removed a probe file."
        if t.kind == "sftp":
            message += (
                f" Server key fingerprint {ssh_host_key_fingerprint(backend.host_key)}."
                " Confirm this matches the server."
            )
            offers_pq = True if backend.require_pq else backend.offers_post_quantum()
            if offers_pq:
                message += " Post-quantum key exchange is in use."
            elif offers_pq is False:
                message += (
                    " This server does not offer post-quantum key exchange (OpenSSH 9.9"
                    " and newer do), so the connection uses classical key exchange."
                )
        return jsonify({"ok": True, "message": message})
    except BackendError as e:
        return jsonify({"ok": False, "message": str(e)}), 200
    except Exception as e:  # noqa: BLE001
        return jsonify({"ok": False, "message": f"{type(e).__name__}: {e}"}), 200
    finally:
        if backend is not None:
            try:
                backend.close()
            except Exception:
                pass


@bp.route("/settings/backups/<int:target_id>/run-now", methods=["POST"])
@admin_required
def backups_run_now(target_id):
    """Manual one-off run. Synchronous so the result lands in the
    flash before the redirect — backups are small enough (~MB to low
    hundreds of MB) that doing this inside a request is fine."""
    from ..backup_scheduler import run_target

    t = db.session.get(BackupTarget, target_id) or abort(404)
    run = run_target(current_app._get_current_object(), t.id, triggered_by="manual")
    if run and run.status == "ok":
        flash(f"Backup uploaded to {t.name} ({(run.bytes_uploaded or 0) // 1024} KB).", "success")
    else:
        err = (run.error_message if run else None) or "unknown error"
        flash(f"Backup to {t.name} failed: {err}", "danger")
    return redirect(_safe_referrer() or url_for("main.backups_list"))


@bp.route("/settings/backups/<int:target_id>/enable", methods=["POST"])
@admin_required
def backups_toggle(target_id):
    from ..backup_scheduler import compute_next_run

    t = db.session.get(BackupTarget, target_id) or abort(404)
    t.enabled = not t.enabled
    if t.enabled and not t.next_run_at:
        t.next_run_at = compute_next_run(t.schedule_cron)
    db.session.commit()
    flash(f"'{t.name}' is now {'enabled' if t.enabled else 'paused'}.", "success")
    return redirect(_safe_referrer() or url_for("main.backups_list"))


@bp.route("/settings/backups/<int:target_id>/delete", methods=["POST"])
@admin_required
def backups_delete(target_id):
    t = db.session.get(BackupTarget, target_id) or abort(404)
    name = t.name
    db.session.delete(t)
    db.session.commit()
    flash(f"Removed backup target '{name}'. Existing remote files were left intact.", "info")
    return redirect(url_for("main.backups_list", **_backup_embed_kwargs()))


@bp.route("/settings/backups/<int:target_id>/runs")
@admin_required
def backups_runs(target_id):
    t = db.session.get(BackupTarget, target_id) or abort(404)
    runs = BackupRun.query.filter_by(target_id=t.id).order_by(BackupRun.started_at.desc()).limit(200).all()
    return render_template("backups_runs.html", t=t, runs=runs, embed=_backup_embed())


@bp.route("/settings/backups/<int:target_id>/restore")
@admin_required
def backups_restore(target_id):
    """List remote archives so the admin can pull one back and restore."""
    from ..backup_backends import BackendError, make_backend

    t = db.session.get(BackupTarget, target_id) or abort(404)
    files, error = [], None
    backend = None
    try:
        backend = make_backend(t)
        backend.open()
        files = backend.list()
    except BackendError as e:
        error = str(e)
    except Exception as e:  # noqa: BLE001
        error = f"{type(e).__name__}: {e}"
    finally:
        if backend is not None:
            try:
                backend.close()
            except Exception:
                pass
    return render_template("backups_restore.html", t=t, files=files, error=error, embed=_backup_embed())


@bp.route("/settings/backups/<int:target_id>/restore", methods=["POST"])
@admin_required
def backups_restore_post(target_id):
    """Pull a chosen remote archive, decrypt if needed, then hand the
    resulting zip back to the existing import flow.

    The existing data_import() route consumes ``request.files['archive']``
    — rather than rebuild it here, we redirect with a flash explaining
    that the user should upload the freshly-downloaded archive via the
    existing 'Import data' form. That's a smaller surface than two
    parallel import implementations.
    """
    import tempfile as _tempfile

    from flask import send_file

    from ..backup import decrypt_archive_file
    from ..backup_backends import BackendError, make_backend

    t = db.session.get(BackupTarget, target_id) or abort(404)
    remote_name = (request.form.get("archive") or "").strip()
    if not remote_name:
        flash("Pick an archive to download.", "danger")
        return redirect(url_for("main.backups_restore", target_id=t.id, **_backup_embed_kwargs()))

    passphrase = request.form.get("passphrase") or ""
    tmp = _tempfile.NamedTemporaryFile(prefix="tsp-restore-", suffix=".bin", delete=False)
    tmp.close()
    backend = None
    try:
        backend = make_backend(t)
        backend.open()
        backend.put  # noqa — sanity ref so static analysis doesn't gripe about unused
        backend.fetch(remote_name, tmp.name)
    except BackendError as e:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass
        flash(f"Could not download {remote_name}: {e}", "danger")
        return redirect(url_for("main.backups_restore", target_id=t.id, **_backup_embed_kwargs()))
    finally:
        if backend is not None:
            try:
                backend.close()
            except Exception:
                pass

    out_path = tmp.name
    out_name = remote_name

    # Detect the envelope by content, not extension. A TS Pro Backup archive
    # is a public-key (TSPEPK02 or TSPEPK01) blob and is decrypted with the site's
    # private key; legacy ``.enc`` archives use the passphrase path.
    with open(tmp.name, "rb") as _fh:
        _head = _fh.read(8)
    from .. import pubkey

    if pubkey.head_is_e2ee(_head):
        private_key = (request.form.get("private_key") or "").strip()
        if not private_key:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass
            flash(
                "This archive is end-to-end encrypted — enter the site's private key to decrypt it.", "danger"
            )
            return redirect(url_for("main.backups_restore", target_id=t.id, **_backup_embed_kwargs()))
        dec = _tempfile.NamedTemporaryFile(prefix="tsp-restore-dec-", suffix=".zip", delete=False)
        dec.close()
        try:
            pubkey.decrypt_with_privkey(tmp.name, dec.name, private_key)
            out_path = dec.name
            out_name = remote_name[:-4] if remote_name.endswith(".enc") else remote_name
        except (pubkey.E2EEDecryptError, pubkey.E2EEKeyError) as e:
            for p in (tmp.name, dec.name):
                try:
                    os.unlink(p)
                except OSError:
                    pass
            flash(f"Decryption failed: {e}", "danger")
            return redirect(url_for("main.backups_restore", target_id=t.id, **_backup_embed_kwargs()))
        finally:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass
    elif remote_name.endswith(".enc"):
        if not passphrase:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass
            flash("This archive is encrypted — enter the passphrase to download it decrypted.", "danger")
            return redirect(url_for("main.backups_restore", target_id=t.id, **_backup_embed_kwargs()))
        try:
            out_path = decrypt_archive_file(tmp.name, passphrase)
            out_name = remote_name[:-4]  # drop .enc
        except ValueError as e:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass
            flash(f"Decryption failed: {e}", "danger")
            return redirect(url_for("main.backups_restore", target_id=t.id, **_backup_embed_kwargs()))
        finally:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass

    response = send_file(out_path, mimetype="application/zip", as_attachment=True, download_name=out_name)

    @response.call_on_close
    def _cleanup():
        try:
            os.unlink(out_path)
        except OSError:
            pass

    return response

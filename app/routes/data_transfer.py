# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exporting and importing the whole TS Pro data bundle, chunked uploads
for large bundles, and database snapshots."""

import os
import re as _re

from flask import abort, current_app, flash, jsonify, redirect, request, send_from_directory, url_for
from werkzeug.utils import secure_filename

from ..models import db
from .core import _safe_referrer, admin_required, bp


@bp.route("/settings/export", methods=["POST"])
@admin_required
def data_export():
    """Full-portal export. POST-only: a GET-triggerable full-DB download
    is too easy to fire cross-site or from a prefetching browser, and
    CSRF protection only guards mutating verbs.

    Accepts an optional ``passphrase`` field; when non-empty the bundle
    is stream-encrypted with AES-256-GCM (key derived via PBKDF2-HMAC-
    SHA256 from the passphrase) and the download is ``.zip.enc``. The
    passphrase rides in the POST body, never the URL, so it can't leak
    via referrer / server logs / browser history. The encrypted format
    is documented in ``app/bundle_crypto.py``.
    """
    from flask import send_file

    from ..backup import build_export_archive
    from ..bundle_crypto import EXT as _ENC_EXT
    from ..bundle_crypto import encrypt_file

    passphrase = (request.form.get("passphrase") or "").strip()

    zip_path, archive_name, _size = build_export_archive(current_app._get_current_object())

    if not passphrase:
        response = send_file(
            zip_path, mimetype="application/zip", as_attachment=True, download_name=archive_name
        )

        @response.call_on_close
        def _cleanup():
            try:
                os.unlink(zip_path)
            except OSError:
                pass

        return response

    enc_path = zip_path + _ENC_EXT
    try:
        encrypt_file(zip_path, enc_path, passphrase)
    finally:
        try:
            os.unlink(zip_path)
        except OSError:
            pass
    response = send_file(
        enc_path,
        mimetype="application/octet-stream",
        as_attachment=True,
        download_name=archive_name + _ENC_EXT,
    )

    @response.call_on_close
    def _cleanup_enc():
        try:
            os.unlink(enc_path)
        except OSError:
            pass

    return response


# Chunked-upload support for restore bundles larger than the proxy in
# front of us is willing to forward in a single request (Cloudflare's
# free plan caps request bodies at 100 MiB). The browser slices the file
# into ~90 MiB chunks, POSTs each to ``/settings/import/chunk``, then
# POSTs ``/settings/import/finalize`` to trigger the actual import. The
# direct-upload ``/settings/import`` route is kept as a no-JS fallback.

_UPLOAD_ID_RE = _re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def _safe_upload_id(s):
    return bool(s and _UPLOAD_ID_RE.match(s))


def _chunk_staging_root():
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    root = os.path.join(data_dir, "import-chunks")
    os.makedirs(root, exist_ok=True)
    return root


def _cleanup_stale_chunk_dirs(max_age_seconds=24 * 60 * 60):
    """Remove abandoned chunk-staging dirs (browser closed mid-upload,
    user navigated away, etc.) so they don't accumulate on disk."""
    import shutil as _shutil
    import time as _time

    cutoff = _time.time() - max_age_seconds
    root = _chunk_staging_root()
    try:
        for name in os.listdir(root):
            d = os.path.join(root, name)
            try:
                if os.path.getmtime(d) < cutoff:
                    _shutil.rmtree(d, ignore_errors=True)
            except OSError:
                pass
    except OSError:
        pass


def _decrypt_if_encrypted(zip_path, passphrase, private_key=""):
    """If ``zip_path`` looks like an encrypted bundle, decrypt it to a new
    tempfile and return that path. Otherwise return ``zip_path`` unchanged.
    Caller is responsible for unlinking the returned path (which may equal
    ``zip_path``).

    Handles two envelopes:
      * ``TSPEPK02`` / ``TSPEPK01`` — an end-to-end-encrypted TS Pro Backup
        archive, decrypted with the site's ``tspsk2_…`` (or, for an archive
        made before the keypair was rotated, ``tspsk_…``) private key. This is the
        manual-recovery path: download the ``.enc`` from the backup server
        and paste the private key, when the target's Restore page isn't
        available.
      * ``TSPENC01`` — a legacy passphrase bundle (``bundle_crypto``),
        decrypted with ``passphrase``.

    Returns ``(path, decrypted: bool, error_msg: str | None)``. On failure
    ``path`` is None and ``error_msg`` is a user-friendly explanation.
    """
    import tempfile

    from .. import pubkey
    from ..bundle_crypto import BundleDecryptError, decrypt_file, is_encrypted

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))

    # ── End-to-end-encrypted TS Pro Backup archive (public-key) ──
    try:
        with open(zip_path, "rb") as _fh:
            _is_e2ee = pubkey.head_is_e2ee(_fh.read(8))
    except OSError:
        _is_e2ee = False
    if _is_e2ee:
        private_key = (private_key or "").strip()
        if not private_key:
            return (
                None,
                False,
                (
                    "This is an end-to-end-encrypted TS Pro Backup archive. Paste the site's "
                    "private key (tspsk2_… or tspsk_…) in the Import form to decrypt it here — or decrypt it "
                    "first on Settings → Off-site backups → your target → Restore, then import "
                    "the resulting .zip."
                ),
            )
        decrypted = tempfile.NamedTemporaryFile(
            prefix="tsp-import-e2ee-", suffix=".zip", delete=False, dir=data_dir
        )
        decrypted.close()
        try:
            pubkey.decrypt_with_privkey(zip_path, decrypted.name, private_key)
        except (pubkey.E2EEDecryptError, pubkey.E2EEKeyError) as exc:
            try:
                os.unlink(decrypted.name)
            except OSError:
                pass
            return None, False, f"Could not decrypt with that private key: {exc}"
        return decrypted.name, True, None

    # ── Legacy passphrase bundle ──
    if not is_encrypted(zip_path):
        if passphrase:
            # Operator typed a passphrase but the bundle isn't encrypted
            # — proceeding anyway is safe, but warn so they catch
            # mismatched bundles before they overwrite the destination.
            flash("Passphrase ignored — uploaded bundle is not encrypted.", "warning")
        return zip_path, False, None
    if not passphrase:
        return (
            None,
            False,
            ("This bundle is encrypted — supply the decryption passphrase in the Import form and retry."),
        )
    decrypted = tempfile.NamedTemporaryFile(
        prefix="tsp-import-decrypted-", suffix=".zip", delete=False, dir=data_dir
    )
    decrypted.close()
    try:
        decrypt_file(zip_path, decrypted.name, passphrase)
    except BundleDecryptError as exc:
        try:
            os.unlink(decrypted.name)
        except OSError:
            pass
        return None, False, str(exc)
    return decrypted.name, True, None


def _perform_data_import(zip_path):
    """Apply a full-portal import from a zip already saved on disk.
    Returns ``(ok: bool, redirect_url: str)``. Used by both the
    direct-upload ``data_import`` route and the chunked-upload
    ``data_import_finalize`` route so the import logic stays single-
    sourced. Flashes status messages; caller just follows the redirect.
    """
    import json
    import shutil
    import tempfile
    import zipfile
    from datetime import datetime

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    db_path = os.path.join(data_dir, "tsp.db")

    staging = tempfile.mkdtemp(prefix="tsp-import-", dir=data_dir)
    try:
        try:
            with zipfile.ZipFile(zip_path) as z:
                names = z.namelist()
                if "tsp.db" not in names or "manifest.json" not in names:
                    flash("Archive is missing tsp.db or manifest.json — not a valid export", "danger")
                    return False, _safe_referrer() or url_for("main.index")
                for n in names:
                    if n.startswith("/") or ".." in n.split("/"):
                        flash(f"Archive contains unsafe path: {n}", "danger")
                        return False, _safe_referrer() or url_for("main.index")
                try:
                    manifest = json.loads(z.read("manifest.json").decode("utf-8"))
                    if manifest.get("app") not in ("trusted-servants-pro", "trusted-servants-portal"):
                        flash("Archive manifest does not identify a Trusted Servants Pro export", "danger")
                        return False, _safe_referrer() or url_for("main.index")
                except (ValueError, UnicodeDecodeError):
                    flash("Archive manifest.json is invalid", "danger")
                    return False, _safe_referrer() or url_for("main.index")
                extract_dir = os.path.join(staging, "extracted")
                os.makedirs(extract_dir, exist_ok=True)
                z.extractall(extract_dir)
        except zipfile.BadZipFile:
            flash("File is not a valid zip archive", "danger")
            return False, _safe_referrer() or url_for("main.index")

        new_db = os.path.join(extract_dir, "tsp.db")
        new_uploads = os.path.join(extract_dir, "uploads")
        new_zoom_key = os.path.join(extract_dir, "zoom.key")

        stamp = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
        backup_dir = os.path.join(data_dir, f"backup-{stamp}")
        os.makedirs(backup_dir, exist_ok=True)

        db.session.remove()
        db.engine.dispose()

        if os.path.isfile(db_path):
            shutil.move(db_path, os.path.join(backup_dir, "tsp.db"))
        for sfx in ("-wal", "-shm"):
            extra = db_path + sfx
            if os.path.isfile(extra):
                shutil.move(extra, os.path.join(backup_dir, "tsp.db" + sfx))
        zoom_key_path = os.path.join(data_dir, "zoom.key")
        if os.path.isfile(zoom_key_path):
            shutil.move(zoom_key_path, os.path.join(backup_dir, "zoom.key"))
        if os.path.isdir(upload_dir):
            shutil.move(upload_dir, os.path.join(backup_dir, "uploads"))

        shutil.copy2(new_db, db_path)
        if os.path.isfile(new_zoom_key):
            shutil.copy2(new_zoom_key, zoom_key_path)
            try:
                os.chmod(zoom_key_path, 0o600)
            except OSError:
                pass
        os.makedirs(upload_dir, exist_ok=True)
        if os.path.isdir(new_uploads):
            for entry in os.listdir(new_uploads):
                src = os.path.join(new_uploads, entry)
                dst = os.path.join(upload_dir, entry)
                if os.path.isdir(src):
                    shutil.copytree(src, dst)
                else:
                    shutil.copy2(src, dst)

        from .. import _backfill_media, _migrate_sqlite, edition
        from ..crypto import init_fernet

        init_fernet(current_app)
        _migrate_sqlite(current_app)
        _backfill_media(current_app)

        # Domain-bound state safety sweep. Turnstile sitekey/secret are
        # registered against the source's hostname at Cloudflare; carrying
        # them into a different host locks the admin out — the widget fails
        # to issue a token and ``_verify_turnstile`` rejects every login
        # attempt BEFORE password check. Disable when the destination's host
        # differs from the manifest's source_host (or when either side is
        # unknown). Pre-format_version-2 bundles have no source_host hint,
        # so default to scrubbing — same-host re-imports cost the admin one
        # toggle flip; cross-host imports are unlocked. Sitekey + secret are
        # preserved so a same-host operator can flip the toggle back without
        # re-entering credentials.
        from ..models import LoginFailure, SiteSetting

        src_host = manifest.get("source_host") if isinstance(manifest, dict) else None
        dst_host = request.host if request else None
        host_changed = (not src_host) or (not dst_host) or (src_host != dst_host)
        ss = SiteSetting.query.first()
        if ss:
            edition.settle(ss)
            db.session.commit()
        if ss and ss.turnstile_enabled and host_changed:
            ss.turnstile_enabled = False
            db.session.commit()
            flash(
                f"Turnstile was enabled at the source"
                f"{f' ({src_host})' if src_host else ''} but disabled here "
                f"to prevent a login lockout — the sitekey is bound to the "
                f"source's domain. Re-enable from Settings → Security after "
                f"verifying the sitekey matches this host"
                f"{f' ({dst_host})' if dst_host else ''}.",
                "warning",
            )

        # Wipe any rate-limit lockouts the admin may have accumulated
        # bouncing off Turnstile (or other pre-restore login churn) so
        # they can sign back in immediately on the new install.
        LoginFailure.query.delete()
        db.session.commit()

        # Gunicorn worker recycle. We just swapped the SQLite file under
        # the running process — `db.engine.dispose()` cleared THIS worker's
        # pool, but sibling sync workers still hold connection handles to
        # the pre-restore file (Linux keeps the moved file readable through
        # the open fd), so requests routed to them after this point serve
        # stale rows / 404 on uploaded media intermittently depending on
        # which worker gunicorn picks. SIGHUP to the master triggers a
        # graceful recycle — new workers spawn against the restored file
        # before the old ones exit, and the current worker finishes
        # serving the redirect below before honouring the shutdown signal.
        # Guarded by a parent-cmdline check so this is a no-op under
        # `python run.py` (debug, single process) — sending SIGHUP to bash
        # would close the terminal.
        try:
            import signal as _signal

            ppid = os.getppid()
            if ppid > 1:
                with open(f"/proc/{ppid}/cmdline", "rb") as _f:
                    _ppid_cmd = _f.read().decode("utf-8", errors="ignore")
            else:
                # PID-1 is the gunicorn master itself (the Docker case).
                with open("/proc/1/cmdline", "rb") as _f:
                    _ppid_cmd = _f.read().decode("utf-8", errors="ignore")
                ppid = 1
            if "gunicorn" in _ppid_cmd:
                os.kill(ppid, _signal.SIGHUP)
        except (OSError, FileNotFoundError):
            pass

        flash(
            f"Import complete. Previous data backed up to {os.path.basename(backup_dir)}/ in the data directory. You will be signed out.",
            "success",
        )
        return True, url_for("auth.logout")
    finally:
        shutil.rmtree(staging, ignore_errors=True)


@bp.route("/settings/import", methods=["POST"])
@admin_required
def data_import():
    """Direct single-POST upload — no-JS fallback. Subject to the proxy's
    request-body cap (Cloudflare free = 100 MiB) and our own
    ``MAX_CONTENT_LENGTH``. The browser-side JS in base.html intercepts
    the form and uses the chunked-upload pair below instead so this
    route only handles the no-JS case or scripted clients."""
    import tempfile

    f = request.files.get("archive")
    if not f or not f.filename:
        flash("Choose an export archive (.zip) to import", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    if request.form.get("confirm") != "REPLACE":
        flash("Type REPLACE in the confirmation box to proceed — import overwrites all data", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))

    passphrase = (request.form.get("passphrase") or "").strip()
    private_key = (request.form.get("private_key") or "").strip()

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    tmp_zip = tempfile.NamedTemporaryFile(
        prefix="tsp-import-direct-", suffix=".zip", delete=False, dir=data_dir
    )
    tmp_zip.close()
    decrypted_path = None
    try:
        f.save(tmp_zip.name)
        import_path, was_decrypted, err = _decrypt_if_encrypted(tmp_zip.name, passphrase, private_key)
        if err:
            flash(err, "danger")
            return redirect(_safe_referrer() or url_for("main.index"))
        if was_decrypted:
            decrypted_path = import_path
        _ok, target = _perform_data_import(import_path)
        return redirect(target)
    finally:
        try:
            os.unlink(tmp_zip.name)
        except OSError:
            pass
        if decrypted_path:
            try:
                os.unlink(decrypted_path)
            except OSError:
                pass


@bp.route("/settings/import/chunk", methods=["POST"])
@admin_required
def data_import_chunk():
    """Receive one chunk of a multi-part bundle upload. The browser
    slices the .zip into ~90 MiB chunks (under Cloudflare's 100 MiB cap)
    and POSTs each here keyed by a per-upload UUID. Chunks land at
    ``<data_dir>/import-chunks/<upload_id>/<chunk_index:08d>.bin`` so
    finalize can concat them in order."""
    upload_id = (request.form.get("upload_id") or "").strip().lower()
    if not _safe_upload_id(upload_id):
        return jsonify(error="invalid upload_id"), 400
    try:
        chunk_index = int(request.form.get("chunk_index", ""))
        total_chunks = int(request.form.get("total_chunks", ""))
    except ValueError:
        return jsonify(error="bad chunk metadata"), 400
    if chunk_index < 0 or total_chunks < 1 or chunk_index >= total_chunks:
        return jsonify(error="chunk index out of range"), 400
    chunk = request.files.get("chunk")
    if not chunk:
        return jsonify(error="no chunk file"), 400

    _cleanup_stale_chunk_dirs()
    staging = os.path.join(_chunk_staging_root(), upload_id)
    os.makedirs(staging, exist_ok=True)
    chunk_path = os.path.join(staging, f"{chunk_index:08d}.bin")
    chunk.save(chunk_path)
    return jsonify(ok=True, chunk_index=chunk_index, total_chunks=total_chunks)


@bp.route("/settings/import/finalize", methods=["POST"])
@admin_required
def data_import_finalize():
    """Assemble the chunks deposited under the given ``upload_id`` into
    a single .zip on disk and hand it to ``_perform_data_import``. Same
    REPLACE confirmation gate as the direct route; same redirect to
    ``auth.logout`` on success (post-import flash + worker recycle live
    in the shared helper)."""
    import shutil
    import tempfile

    upload_id = (request.form.get("upload_id") or "").strip().lower()
    if not _safe_upload_id(upload_id):
        flash("Invalid upload session — please retry the upload", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    if request.form.get("confirm") != "REPLACE":
        flash("Type REPLACE in the confirmation box to proceed — import overwrites all data", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))

    staging = os.path.join(_chunk_staging_root(), upload_id)
    if not os.path.isdir(staging):
        flash("Upload session not found — please retry the upload", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))

    chunks = sorted(n for n in os.listdir(staging) if n.endswith(".bin"))
    try:
        expected = int(request.form.get("expected_chunks", "0"))
    except ValueError:
        expected = 0
    if expected and len(chunks) != expected:
        shutil.rmtree(staging, ignore_errors=True)
        flash(
            f"Upload incomplete — expected {expected} chunks but only {len(chunks)} arrived. Please retry.",
            "danger",
        )
        return redirect(_safe_referrer() or url_for("main.index"))

    passphrase = (request.form.get("passphrase") or "").strip()
    private_key = (request.form.get("private_key") or "").strip()

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    tmp_zip = tempfile.NamedTemporaryFile(
        prefix="tsp-import-chunked-", suffix=".zip", delete=False, dir=data_dir
    )
    try:
        for name in chunks:
            with open(os.path.join(staging, name), "rb") as src:
                while True:
                    block = src.read(8 * 1024 * 1024)
                    if not block:
                        break
                    tmp_zip.write(block)
    finally:
        tmp_zip.close()

    decrypted_path = None
    try:
        import_path, was_decrypted, err = _decrypt_if_encrypted(tmp_zip.name, passphrase, private_key)
        if err:
            flash(err, "danger")
            return redirect(_safe_referrer() or url_for("main.index"))
        if was_decrypted:
            decrypted_path = import_path
        _ok, target = _perform_data_import(import_path)
        return redirect(target)
    finally:
        try:
            os.unlink(tmp_zip.name)
        except OSError:
            pass
        if decrypted_path:
            try:
                os.unlink(decrypted_path)
            except OSError:
                pass
        shutil.rmtree(staging, ignore_errors=True)


@bp.route("/settings/db-snapshot/<name>")
@admin_required
def data_snapshot_download(name):
    """Download a single SQLite snapshot. Filename is validated against
    the snapshot naming pattern so this can't be used to read arbitrary
    files out of the data directory."""
    from pathlib import Path

    from ..backup import SNAPSHOT_PREFIX, SNAPSHOT_SUFFIX

    safe = secure_filename(name)
    if not safe.startswith(SNAPSHOT_PREFIX) or not safe.endswith(SNAPSHOT_SUFFIX):
        abort(404)
    stem = safe[len(SNAPSHOT_PREFIX) : -len(SNAPSHOT_SUFFIX)]
    if not (stem.isdigit() and len(stem) == 8):
        abort(404)
    backups_dir = Path(current_app.config["DATA_DIR"]) / "backups"
    target = backups_dir / safe
    if not target.is_file():
        abort(404)
    return send_from_directory(
        str(backups_dir), safe, as_attachment=True, download_name=safe, mimetype="application/x-sqlite3"
    )


@bp.route("/settings/db-snapshot-now", methods=["POST"])
@admin_required
def data_snapshot_now():
    """Take an on-demand snapshot. Idempotent for the same calendar day —
    if today's snapshot already exists, this is a no-op (matches the
    automatic daily behavior)."""
    from ..backup import daily_snapshot

    target = daily_snapshot(current_app)
    if target is not None:
        flash(f"Snapshot saved: {target.name}", "success")
    else:
        flash("Today's snapshot already exists — nothing to do.", "info")
    return redirect(_safe_referrer() or url_for("main.index"))

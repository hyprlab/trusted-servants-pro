# SPDX-License-Identifier: AGPL-3.0-or-later
"""The frontend sync API a peer TS Pro calls: ping, pull and push, with
its token checks, rate limit and rollback snapshots."""

import os
from datetime import datetime, timedelta

from flask import current_app, jsonify, request

from ..models import db
from .core import _get_site_setting, frontend_sync_bp
from .frontend_export import _write_frontend_bundle_zip
from .frontend_import import _import_frontend_bundle_zip

# ─── Frontend staging sync — inbound API + shared helpers ────────────
# Mirrors the remote-restore security shape (shared token, per-IP rate
# limit) but applies only the scoped frontend bundle. See FrontendSyncPeer
# in app/models/backups.py for the pairing model.


def _frontend_sync_peer_for_token(token):
    """The FrontendSyncPeer that authorized this request, or None.
    Constant-time match across every peer with inbound sync enabled."""
    from ..models import FrontendSyncPeer

    if not token:
        return None
    for p in FrontendSyncPeer.query.filter_by(allow_inbound=True).all():
        if p.verify_token(token):
            return p
    return None


def _frontend_sync_rate_limited(ip):
    """Cap failed sync-auth attempts per IP — defence-in-depth on top of
    the shared token. Distinct LoginFailure ``kind`` so it never touches
    the console login or restore limiters."""
    from ..models import LoginFailure

    window = datetime.utcnow() - timedelta(minutes=15)
    return (
        LoginFailure.query.filter(
            LoginFailure.kind == "frontend_sync",
            LoginFailure.key == (ip or "?"),
            LoginFailure.failed_at >= window,
        ).count()
        >= 10
    )


def _record_frontend_sync_failure(ip):
    from ..models import LoginFailure

    try:
        db.session.add(LoginFailure(kind="frontend_sync", key=(ip or "?")))
        db.session.commit()
    except Exception:  # noqa: BLE001
        db.session.rollback()


def _frontend_sync_snapshot_dir():
    """Directory holding the pre-sync rollback bundles. Lives next to
    ``uploads/`` under the data dir so it rides the same volume + backups."""
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    return os.path.join(data_dir, "frontend-sync-snapshots")


def _frontend_sync_snapshot():
    """Write a FULL frontend bundle (incl. stories) of the current state to
    the snapshots dir and return its filename. The rollback point taken
    before a sync overwrites this install's frontend — an admin can restore
    it via the Frontend bundle import form. Pruned to the most recent 10."""
    root = _frontend_sync_snapshot_dir()
    os.makedirs(root, exist_ok=True)
    stamp = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    name = f"frontend-pre-sync-{stamp}.zip"
    _write_frontend_bundle_zip(os.path.join(root, name), include_stories=True)
    # Prune oldest beyond the 10 most recent.
    try:
        snaps = sorted(
            n for n in os.listdir(root) if n.startswith("frontend-pre-sync-") and n.endswith(".zip")
        )
        for old in snaps[:-10]:
            try:
                os.unlink(os.path.join(root, old))
            except OSError:
                pass
    except OSError:
        pass
    return name


@frontend_sync_bp.route("/api/v1/frontend-sync/ping")
def frontend_sync_ping():
    """Reachability + compatibility probe for the peer's "Test connection"
    button. Token-authenticated so a stranger can't fingerprint the install."""
    from ..version import __version__

    ip = request.remote_addr
    if _frontend_sync_rate_limited(ip):
        return jsonify(ok=False, error="too many attempts; try again later"), 429
    peer = _frontend_sync_peer_for_token((request.headers.get("X-Frontend-Sync-Token") or "").strip())
    if peer is None:
        _record_frontend_sync_failure(ip)
        return jsonify(ok=False, error="invalid sync token"), 401
    s = _get_site_setting()
    return jsonify(
        ok=True,
        app="trusted-servants-pro",
        version=__version__,
        format_version=5,
        name=(getattr(s, "frontend_title", None) or "Trusted Servants Pro"),
    )


@frontend_sync_bp.route("/api/v1/frontend-sync/pull")
def frontend_sync_pull():
    """Stream our scoped frontend bundle (presentation + Pages, no Stories)
    to a paired peer that's pulling our live frontend down to work on."""
    import tempfile

    from flask import send_file

    ip = request.remote_addr
    if _frontend_sync_rate_limited(ip):
        return jsonify(ok=False, error="too many attempts; try again later"), 429
    peer = _frontend_sync_peer_for_token((request.headers.get("X-Frontend-Sync-Token") or "").strip())
    if peer is None:
        _record_frontend_sync_failure(ip)
        return jsonify(ok=False, error="invalid sync token"), 401

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    tmp = tempfile.NamedTemporaryFile(prefix="tsp-fe-sync-pull-", suffix=".zip", delete=False, dir=data_dir)
    tmp.close()
    _write_frontend_bundle_zip(tmp.name, include_stories=False)
    peer.last_inbound_at = datetime.utcnow()
    db.session.commit()

    stamp = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    response = send_file(
        tmp.name,
        mimetype="application/zip",
        as_attachment=True,
        download_name=f"tsp-frontend-sync-{stamp}.zip",
    )

    @response.call_on_close
    def _cleanup():
        try:
            os.unlink(tmp.name)
        except OSError:
            pass

    return response


@frontend_sync_bp.route("/api/v1/frontend-sync/push", methods=["POST"])
def frontend_sync_push():
    """Accept a frontend bundle pushed by a paired peer, snapshot our
    current frontend first (rollback point), then apply it. Returns a JSON
    summary of what changed."""
    import tempfile

    ip = request.remote_addr
    if _frontend_sync_rate_limited(ip):
        return jsonify(ok=False, error="too many attempts; try again later"), 429
    peer = _frontend_sync_peer_for_token((request.headers.get("X-Frontend-Sync-Token") or "").strip())
    if peer is None:
        _record_frontend_sync_failure(ip)
        return jsonify(ok=False, error="invalid sync token"), 401

    f = request.files.get("archive")
    if not f or not f.filename:
        return jsonify(ok=False, error="missing 'archive' part"), 400

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    fd, zip_path = tempfile.mkstemp(prefix="tsp-fe-sync-push-", suffix=".zip", dir=data_dir)
    os.close(fd)
    try:
        f.save(zip_path)
        snapshot = _frontend_sync_snapshot()
        ok, result = _import_frontend_bundle_zip(zip_path)
    finally:
        try:
            os.unlink(zip_path)
        except OSError:
            pass

    if not ok:
        return jsonify(ok=False, error=result), 400
    peer.last_inbound_at = datetime.utcnow()
    db.session.commit()
    return jsonify(ok=True, applied=result, snapshot=snapshot)

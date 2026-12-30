# SPDX-License-Identifier: AGPL-3.0-or-later
"""The staging sync API another TS Pro calls: ping, pull and push, with its
token check and rate limit. The calling side is app/frontend_sync.py.

It is guarded like the remote restore (a shared token, failures counted by
address) but moves only a website bundle (app/bundle/). See FrontendSyncPeer
in app/models/backups.py for how two installs are paired."""

from datetime import datetime, timedelta
from functools import wraps

from flask import jsonify, request

from .. import site_kind, websites
from ..bundle import FORMAT, archive, snapshots
from ..models import FrontendSyncPeer, LoginFailure, db
from ..version import __version__
from .core import _get_site_setting, frontend_sync_bp


def _peer_for(token):
    """The install that may ask with this token, or None. Compared in constant
    time with every one that may sync into this one."""
    peers = FrontendSyncPeer.query.filter_by(allow_inbound=True).all() if token else []
    return next((p for p in peers if p.verify_token(token)), None)


def _too_many(ip):
    """Whether the address failed too often lately. Counted apart from failed
    sign-ins and restores."""
    since = datetime.utcnow() - timedelta(minutes=15)
    failures = LoginFailure.query.filter_by(kind="frontend_sync", key=ip)
    return failures.filter(LoginFailure.failed_at >= since).count() >= 10


def _refuse(message, status):
    return jsonify(ok=False, error=message), status


def paired(view):
    """Let only a paired install in, and hand it to the view."""

    @wraps(view)
    def checked():
        ip = request.remote_addr or "?"
        if _too_many(ip):
            return _refuse("too many attempts; try again later", 429)
        peer = _peer_for((request.headers.get("X-Frontend-Sync-Token") or "").strip())
        if peer is None:
            db.session.add(LoginFailure(kind="frontend_sync", key=ip))
            db.session.commit()
            return _refuse("invalid sync token", 401)
        return view(peer)

    return checked


def _seen(peer):
    peer.last_inbound_at = datetime.utcnow()
    db.session.commit()


@frontend_sync_bp.route("/api/v1/frontend-sync/ping")
@paired
def frontend_sync_ping(_peer):
    """Who this is, which version, and which website is on."""
    site = _get_site_setting()
    return jsonify(
        ok=True,
        app="trusted-servants-pro",
        version=__version__,
        format_version=FORMAT,
        name=site_kind.face(site)["name"] or "Trusted Servants Pro",
        site=site.website.kind,
    )


@frontend_sync_bp.route("/api/v1/frontend-sync/pull")
@paired
def frontend_sync_pull(peer):
    """Send one website, without stories: the Fellowship website, which is all
    an older version knows to ask for, or the one named. A newer one asks for
    what others post on it as well."""
    kind = request.args.get("site", "fellowship")
    website = websites.by_kind(kind)
    if website is None:
        return _refuse("unknown website", 400)
    if not website.is_made(_get_site_setting()):
        return _refuse(f"The {website.label} was never turned on there, so there is nothing to pull.", 409)
    _seen(peer)
    listings = request.args.get("listings") == "1"
    return archive.send((kind,), stories=False, listings=listings, name="tsp-frontend-sync")


@frontend_sync_bp.route("/api/v1/frontend-sync/push", methods=["POST"])
@paired
def frontend_sync_push(peer):
    """Take a bundle: keep a snapshot of what is here, then apply it."""
    f = request.files.get("archive")
    if not f or not f.filename:
        return _refuse("missing 'archive' part", 400)
    with archive.spare_file() as path:
        f.save(path)
        snapshot = snapshots.take()
        ok, result = archive.apply(path)
    if not ok:
        return _refuse(result, 400)
    _seen(peer)
    return jsonify(ok=True, applied=result, snapshot=snapshot)

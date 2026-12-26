# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Staging Sync settings card: the peer, test, pull, push and the
rollback snapshots list."""

import os

from flask import abort, flash, jsonify, redirect, request, send_from_directory, url_for

from .. import frontend_sync as fs
from ..bundle import snapshots
from ..models import db
from .core import _safe_referrer, admin_required, bp


# ─── Frontend staging sync — admin (outbound) routes ────────────────
def _get_frontend_sync_peer(create=False):
    """The single configured sync peer (or None). One pairing per install
    keeps the UI simple; the model could hold more if that ever changes."""
    from ..models import FrontendSyncPeer

    peer = FrontendSyncPeer.query.order_by(FrontendSyncPeer.id).first()
    if peer is None and create:
        peer = FrontendSyncPeer()
        db.session.add(peer)
    return peer


def _fe_sync_wants_json():
    """The wizard submits via fetch with an X-Requested-With header so it can
    stay in the settings modal (no full-page reload). Anything else — a
    no-JS form post — falls back to the flash + redirect path."""
    return request.headers.get("X-Requested-With") == "fetch"


def _fe_sync_state(peer):
    """Snapshot of the peer used to drive the wizard client-side."""
    return dict(
        self_role=peer.self_role if peer else "",
        has_token=bool(peer and peer.token_enc),
        has_url=bool(peer and peer.base_url),
        token=(peer.token if (peer and peer.token_enc) else ""),
        base_url=(peer.base_url if peer else ""),
        allow_inbound=bool(peer and peer.allow_inbound),
    )


@bp.route("/settings/frontend-sync/save", methods=["POST"])
@admin_required
def frontend_sync_save():
    peer = _get_frontend_sync_peer(create=True)
    # Role drives the asymmetric pairing: a Live install mints the token and
    # serves/accepts syncs (inbound on); a Staging install pastes the token,
    # stores the Live URL, and initiates pull/push (inbound off). Deriving
    # allow_inbound from the role keeps the two consistent without a checkbox.
    role = (request.form.get("self_role") or "").strip().lower()
    if role in ("live", "staging"):
        peer.self_role = role
        peer.allow_inbound = role == "live"
        # The Live install never initiates, so it carries no peer URL; clear
        # any stale value left from a prior Staging setup on this install.
        if role == "live":
            peer.base_url = ""
            peer.label = peer.label or "Staging copy"
        else:
            peer.label = peer.label or "Live site"
    # Only overwrite fields actually present in this (role-scoped) POST so a
    # form that omits a field doesn't wipe it.
    if "base_url" in request.form:
        peer.base_url = (request.form.get("base_url") or "").strip()[:500]
    if "label" in request.form:
        peer.label = (request.form.get("label") or "").strip()[:128]
    # Token: "generate" mints a fresh one to paste into the peer; otherwise a
    # non-blank token field is stored verbatim (paired from the peer). A blank
    # token field with no generate leaves the existing token alone.
    generated = False
    if request.form.get("generate"):
        peer.token_enc = None  # force a brand-new value even if one existed
        peer.ensure_token()
        generated = True
    else:
        token_field = (request.form.get("token") or "").strip()
        if token_field:
            peer.set_token(token_field)
    db.session.commit()
    if _fe_sync_wants_json():
        state = _fe_sync_state(peer)
        state["ok"] = True
        state["generated"] = generated
        state["message"] = "New shared token generated." if generated else "Saved."
        return jsonify(state)
    if generated:
        flash(f"New sync token generated — copy it into the peer install: {peer.token}", "success")
    else:
        flash("Frontend sync peer saved.", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


def _answer(ok, message, **more):
    """Say how it went, on the open dialog or, without JavaScript, on the page
    the form was on."""
    if _fe_sync_wants_json():
        return jsonify(ok=ok, message=message, **more)
    flash(message, "success" if ok else "danger")
    return redirect(_safe_referrer() or url_for("main.index"))


def _with_peer(failed, act):
    """``act`` on the paired install; ``failed`` begins the message when that
    doesn't work."""
    peer = _get_frontend_sync_peer()
    if peer is None or not peer.base_url:
        return _answer(False, "Enter your Live site's address and token first.")
    try:
        message, more = act(peer)
    except fs.FrontendSyncError as exc:
        return _answer(False, f"{failed}: {exc}")
    return _answer(True, message, **more)


@bp.route("/settings/frontend-sync/test", methods=["POST"])
@admin_required
def frontend_sync_test():
    def test(peer):
        there = fs.ping(peer)
        return f"Connected to “{there.get('name')}” (v{there.get('version')}).", {}

    return _with_peer("Connection test failed", test)


@bp.route("/settings/frontend-sync/pull", methods=["POST"])
@admin_required
def frontend_sync_pull():
    def pull(peer):
        said = fs.report("Pulled", fs.pull_from_peer(peer), peer)
        return said, {"last_pulled_at": f"{peer.last_pulled_at:%Y-%m-%d %H:%M}"}

    if request.form.get("confirm") != "REPLACE":
        return _answer(False, "Type REPLACE to confirm overwriting this install's website.")
    return _with_peer("Pull failed", pull)


@bp.route("/settings/frontend-sync/push", methods=["POST"])
@admin_required
def frontend_sync_push():
    def push(peer):
        said = fs.report("Pushed", fs.push_to_peer(peer), peer)
        return said, {"last_pushed_at": f"{peer.last_pushed_at:%Y-%m-%d %H:%M}"}

    if request.form.get("confirm") != "REPLACE":
        return _answer(False, "Type REPLACE to confirm overwriting the other install's website.")
    return _with_peer("Push failed", push)


def _fe_snapshot_human_size(n):
    """Compact size label for a snapshot zip (KB / MB / GB)."""
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


@bp.route("/settings/frontend-sync/snapshots")
@admin_required
def frontend_sync_snapshots():
    """The rollback snapshots for their dialog, newest first."""

    def shown(name):
        when = snapshots.taken(name)
        return {
            "name": name,
            "size": _fe_snapshot_human_size(os.path.getsize(os.path.join(snapshots.folder(), name))),
            "date": f"{when:%Y-%m-%d %H:%M} UTC" if when else "",
            "url": url_for("main.frontend_sync_snapshot_download", name=name),
        }

    return jsonify(ok=True, snapshots=[shown(name) for name in snapshots.names()])


@bp.route("/settings/frontend-sync/snapshots/<name>")
@admin_required
def frontend_sync_snapshot_download(name):
    """One snapshot, to keep or to import again."""
    if name not in snapshots.names():
        abort(404)
    return send_from_directory(snapshots.folder(), name, as_attachment=True, mimetype="application/zip")

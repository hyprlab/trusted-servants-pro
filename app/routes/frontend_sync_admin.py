# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Staging Sync settings card: the peer, test, pull, push and the
rollback snapshots list."""

import os
from datetime import datetime

from flask import abort, flash, jsonify, redirect, request, send_from_directory, url_for
from werkzeug.utils import secure_filename

from ..models import db
from .core import _safe_referrer, admin_required, bp
from .frontend_sync_api import _frontend_sync_snapshot_dir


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


def _fe_sync_summary_msg(applied):
    """Human one-liner from an apply-summary dict for the flash."""
    parts = []
    for key, label in (
        ("pages", "pages"),
        ("nav_items", "nav items"),
        ("custom_layouts", "layouts"),
        ("custom_fonts", "fonts"),
        ("custom_icons", "icons"),
        ("assets", "assets"),
    ):
        n = applied.get(key)
        if n:
            parts.append(f"{n} {label}")
    return ", ".join(parts) if parts else "settings only"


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


@bp.route("/settings/frontend-sync/test", methods=["POST"])
@admin_required
def frontend_sync_test():
    from .. import frontend_sync as fs

    peer = _get_frontend_sync_peer()
    if peer is None or not peer.base_url:
        msg = "Enter your Live site's address and token first."
        if _fe_sync_wants_json():
            return jsonify(ok=False, message=msg)
        flash(msg, "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    try:
        info = fs.ping(peer)
    except fs.FrontendSyncError as exc:
        if _fe_sync_wants_json():
            return jsonify(ok=False, message=f"Connection test failed: {exc}")
        flash(f"Connection test failed: {exc}", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    msg = f"Connected to “{info.get('name')}” (v{info.get('version')})."
    if _fe_sync_wants_json():
        return jsonify(ok=True, message=msg)
    flash(msg, "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/frontend-sync/pull", methods=["POST"])
@admin_required
def frontend_sync_pull():
    from .. import frontend_sync as fs

    if request.form.get("confirm") != "REPLACE":
        msg = "Type REPLACE to confirm overwriting this install's frontend."
        if _fe_sync_wants_json():
            return jsonify(ok=False, message=msg)
        flash(msg, "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    peer = _get_frontend_sync_peer()
    if peer is None or not peer.base_url:
        msg = "Enter your Live site's address and token first."
        if _fe_sync_wants_json():
            return jsonify(ok=False, message=msg)
        flash(msg, "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    try:
        applied, snapshot = fs.pull_from_peer(peer)
    except fs.FrontendSyncError as exc:
        if _fe_sync_wants_json():
            return jsonify(ok=False, message=f"Pull failed: {exc}")
        flash(f"Pull failed: {exc}", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    msg = (
        f"Pulled frontend from peer ({_fe_sync_summary_msg(applied)}). Rollback snapshot saved as {snapshot}."
    )
    if _fe_sync_wants_json():
        return jsonify(
            ok=True,
            message=msg,
            last_pulled_at=peer.last_pulled_at.strftime("%Y-%m-%d %H:%M") if peer.last_pulled_at else None,
        )
    flash(msg, "success")
    return redirect(_safe_referrer() or url_for("main.frontend_dashboard"))


@bp.route("/settings/frontend-sync/push", methods=["POST"])
@admin_required
def frontend_sync_push():
    from .. import frontend_sync as fs

    if request.form.get("confirm") != "REPLACE":
        msg = "Type REPLACE to confirm overwriting the peer's frontend."
        if _fe_sync_wants_json():
            return jsonify(ok=False, message=msg)
        flash(msg, "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    peer = _get_frontend_sync_peer()
    if peer is None or not peer.base_url:
        msg = "Enter your Live site's address and token first."
        if _fe_sync_wants_json():
            return jsonify(ok=False, message=msg)
        flash(msg, "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    try:
        applied = fs.push_to_peer(peer)
    except fs.FrontendSyncError as exc:
        if _fe_sync_wants_json():
            return jsonify(ok=False, message=f"Push failed: {exc}")
        flash(f"Push failed: {exc}", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    snap = applied.get("snapshot")
    msg = f"Pushed frontend to peer ({_fe_sync_summary_msg(applied)})." + (
        f" Peer saved rollback snapshot {snap}." if snap else ""
    )
    if _fe_sync_wants_json():
        return jsonify(
            ok=True,
            message=msg,
            last_pushed_at=peer.last_pushed_at.strftime("%Y-%m-%d %H:%M") if peer.last_pushed_at else None,
        )
    flash(msg, "success")
    return redirect(_safe_referrer() or url_for("main.index"))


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
    """JSON list of the pre-sync rollback bundles, newest first, for the
    dashboard snapshots modal. Each entry carries a download URL."""
    root = _frontend_sync_snapshot_dir()
    try:
        names = [n for n in os.listdir(root) if n.startswith("frontend-pre-sync-") and n.endswith(".zip")]
    except OSError:
        names = []
    items = []
    for n in sorted(names, reverse=True):
        try:
            size = os.path.getsize(os.path.join(root, n))
        except OSError:
            continue
        stamp = n[len("frontend-pre-sync-") : -len(".zip")]
        try:
            date = datetime.strptime(stamp, "%Y%m%d-%H%M%S").strftime("%Y-%m-%d %H:%M UTC")
        except ValueError:
            date = ""
        items.append(
            {
                "name": n,
                "size": _fe_snapshot_human_size(size),
                "date": date,
                "url": url_for("main.frontend_sync_snapshot_download", name=n),
            }
        )
    return jsonify(ok=True, snapshots=items)


@bp.route("/settings/frontend-sync/snapshots/<name>")
@admin_required
def frontend_sync_snapshot_download(name):
    """Download one rollback bundle. Filename is validated against the
    snapshot naming pattern so this can't read arbitrary files."""
    safe = secure_filename(name)
    if not (safe.startswith("frontend-pre-sync-") and safe.endswith(".zip")):
        abort(404)
    root = _frontend_sync_snapshot_dir()
    if not os.path.isfile(os.path.join(root, safe)):
        abort(404)
    return send_from_directory(root, safe, as_attachment=True, download_name=safe, mimetype="application/zip")

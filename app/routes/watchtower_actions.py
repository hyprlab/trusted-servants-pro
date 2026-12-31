# SPDX-License-Identifier: AGPL-3.0-or-later
"""Watchtower actions: IP blocks, sessions, failures, restores and
purges, and request handling."""

from datetime import datetime

from flask import abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user

from ..models import AccessRequest, User, db
from .core import _safe_return_url, admin_required, bp
from .watchtower import USER_LOG_PAGE_SIZE, _requester_ip, _user_log_event_dict


@bp.route("/watchtower/ban-ip", methods=["POST"])
@admin_required
def watchtower_ban_ip():
    """Add (or refresh) an IP block. ``ttl_hours=0`` is permanent.

    When the caller asks for JSON (``Accept: application/json`` — the 404s
    tab's inline Block buttons do), the result comes back as JSON so the
    admin can keep blocking down the IP list without a page reload.
    Otherwise it redirects back as before for the no-JS form path."""
    from .. import activity
    from .. import watchtower as wt

    wants_json = "application/json" in request.headers.get("Accept", "")
    ip = (request.form.get("ip") or "").strip()
    reason = request.form.get("reason") or ""
    try:
        ttl_hours = int(request.form.get("ttl_hours") or 0)
    except (TypeError, ValueError):
        ttl_hours = 0
    if not ip:
        if wants_json:
            return jsonify(ok=False, error="Provide an IP to block."), 400
        flash("Provide an IP to block.", "danger")
        return redirect(url_for("main.watchtower_access"))
    # Guard the admin's own IP. The block gate in app/setup/request_hooks.py is
    # unconditional — it 403s every inbound request from a blocked IP
    # ahead of routing, with no exemption for signed-in admins — so
    # banning the address you're currently browsing from locks you out
    # of the entire portal with no in-app way back. Every Block surface
    # posts here, so this is the one place that can guarantee the
    # confirmation happened. ``confirm_self`` is what the self-block
    # modal sends once the admin has acknowledged the lockout.
    if ip == _requester_ip() and not request.form.get("confirm_self"):
        msg = (
            f"Didn't block {ip} — that's the IP you're browsing from "
            "right now. Blocking it would lock you out of TS Pro "
            "entirely. Confirm from the warning dialog if you really "
            "mean to."
        )
        if wants_json:
            return jsonify(ok=False, error=msg, self_ip=True), 409
        flash(msg, "warning")
        return redirect(_safe_return_url(request.form.get("return_url"), "main.watchtower_access"))
    # Guard real users: the 404s-tab Block buttons send ``protect_known_users``
    # so we refuse to block an IP a signed-in user was active from in the last
    # 30 days (the button is also greyed there, this is belt-and-suspenders).
    # The Access / overview block forms don't send it, so an admin can still
    # deliberately block such an IP from those surfaces.
    #
    # Exception: the admin's own address, once they've confirmed the
    # self-block warning. That guard exists to stop an admin locking out a
    # real user by accident — but here the admin *is* the recent user on
    # that IP, and they've just acknowledged a dialog that spells out the
    # lockout in full. Leaving it armed would make the confirmation
    # unreachable: your own IP is almost always a recent-login IP.
    _self_confirmed = ip == _requester_ip() and request.form.get("confirm_self")
    if request.form.get("protect_known_users") and not _self_confirmed:
        known_user = wt.recent_login_user_for_ip(ip)
        if known_user:
            msg = (
                f"Didn't block {ip} — {known_user} signed in from this IP "
                "in the last 30 days, so blocking it could lock out a real "
                "user. Block it from Watchtower → Access if you're sure."
            )
            if wants_json:
                return jsonify(ok=False, error=msg, protected=True), 409
            flash(msg, "warning")
            return redirect(_safe_return_url(request.form.get("return_url"), "main.watchtower_not_found"))
    row = wt.ban_ip(ip, reason, current_user.id, ttl_hours=ttl_hours if ttl_hours > 0 else None)
    if row:
        activity.log(
            "watchtower.ban_ip",
            entity_type="ip_block",
            entity_id=row.id,
            summary=f"Banned {ip}" + (f" ({reason})" if reason else ""),
        )
        if wants_json:
            return jsonify(ok=True, ip=ip)
        flash(f"Blocked {ip}.", "success")
    else:
        if wants_json:
            return jsonify(ok=False, error="Couldn't block — invalid input."), 400
        flash("Couldn't block — invalid input.", "danger")
    return redirect(_safe_return_url(request.form.get("return_url"), "main.watchtower_access"))


@bp.route("/watchtower/rc-abuse/<int:aid>/resolve", methods=["POST"])
@admin_required
def watchtower_rc_abuse_resolve(aid):
    """Mark a flagged Recovery Contacts update/removal request handled so it
    drops off the overview panel and the attention chip."""
    from .. import activity
    from .. import watchtower as wt

    ok = wt.resolve_rc_abuse(aid, current_user.id)
    if ok:
        activity.log(
            "watchtower.rc_abuse_resolve",
            entity_type="recovery_contact_abuse",
            entity_id=aid,
            summary="Resolved a flagged Recovery Contacts request",
        )
        flash("Marked the flagged request as handled.", "success")
    else:
        flash("That flag was already cleared.", "info")
    return redirect(_safe_return_url(request.form.get("return_url"), "main.watchtower"))


@bp.route("/watchtower/unban-ip/<int:bid>", methods=["POST"])
@admin_required
def watchtower_unban_ip(bid):
    from .. import activity
    from .. import watchtower as wt
    from ..models import IPBlock

    row = db.session.get(IPBlock, bid)
    ip = row.ip if row else f"#{bid}"
    ok = wt.unban_ip(bid)
    if ok:
        activity.log("watchtower.unban_ip", entity_type="ip_block", entity_id=bid, summary=f"Unblocked {ip}")
        flash(f"Unblocked {ip}.", "success")
    else:
        flash("Block not found.", "danger")
    return redirect(_safe_return_url(request.form.get("return_url"), "main.watchtower_access"))


@bp.route("/watchtower/end-session/<int:sid>", methods=["POST"])
@admin_required
def watchtower_end_session(sid):
    from .. import activity
    from .. import watchtower as wt
    from ..models import LoginSession

    s = db.session.get(LoginSession, sid)
    label = s.user.display_name if s and s.user else f"session #{sid}"
    ok = wt.end_session(sid, reason="forced")
    if ok:
        activity.log(
            "watchtower.end_session",
            entity_type="login_session",
            entity_id=sid,
            summary=f"Force-ended session for {label}",
        )
        flash(f"Ended session for {label}.", "success")
    else:
        flash("Session not open or not found.", "danger")
    return redirect(_safe_return_url(request.form.get("return_url"), "main.watchtower_access"))


@bp.route("/watchtower/clear-failures", methods=["POST"])
@admin_required
def watchtower_clear_failures():
    from .. import activity
    from .. import watchtower as wt

    ip = (request.form.get("ip") or "").strip()
    n = wt.clear_login_failures(ip)
    if n > 0:
        activity.log(
            "watchtower.clear_failures",
            entity_type="ip",
            summary=f"Cleared {n} failed-login records for {ip}",
        )
        flash(f"Cleared {n} failed-login record(s) for {ip}.", "success")
    else:
        flash("No matching records.", "info")
    return redirect(_safe_return_url(request.form.get("return_url"), "main.watchtower_access"))


@bp.route("/api/user-log-events")
@admin_required
def api_user_log_events():
    """Paginated activity-feed slice for the User Log's infinite
    scroll. Returns rendered HTML <li> rows so the markup matches the
    initial server render exactly (shared partial: _ulog_event.html).
    Accepts the same scope params as the page: ``user_id`` (int or
    ``all``), ``days`` (1–365), and ``offset`` (number of rows
    already on screen)."""
    from .. import activity

    raw_uid = request.args.get("user_id")
    show_all = raw_uid is None or (raw_uid or "").lower() == "all"
    scope_uid = None
    if not show_all:
        try:
            scope_uid = int(raw_uid)
        except (TypeError, ValueError):
            show_all = True
            scope_uid = None
    try:
        days = max(1, min(365, int(request.args.get("days", 30))))
    except (TypeError, ValueError):
        days = 30
    try:
        offset = max(0, int(request.args.get("offset", 0)))
    except (TypeError, ValueError):
        offset = 0
    raw_events = activity.recent_activity(scope_uid, since_days=days, limit=USER_LOG_PAGE_SIZE, offset=offset)
    events = [_user_log_event_dict(ev, activity.label_for) for ev in raw_events]
    html_chunks = [render_template("_ulog_event.html", ev=ev, show_all=show_all) for ev in events]
    return jsonify(
        html="".join(html_chunks),
        count=len(events),
        next_offset=offset + len(events),
        has_more=len(events) == USER_LOG_PAGE_SIZE,
    )


# ---- Watchtower Deletes tab actions (restore / purge) -----------------------


@bp.route("/watchtower/deletes/<int:rid>/restore", methods=["POST"])
@admin_required
def watchtower_delete_restore(rid):
    from .. import activity, trash
    from ..models import DeletedFile

    row = db.session.get(DeletedFile, rid) or abort(404)
    label = row.original_filename or row.title or f"#{row.id}"
    ok, msg = trash.restore(rid)
    if ok:
        activity.log(
            "file.restore", entity_type="deleted_file", entity_id=rid, summary=f"Restored “{label}” — {msg}"
        )
        flash(f"Restored “{label}”. {msg}.", "success")
    else:
        flash(f"Couldn't restore “{label}”: {msg}", "danger")
    return redirect(url_for("main.watchtower_deletes"))


@bp.route("/watchtower/deletes/<int:rid>/purge", methods=["POST"])
@admin_required
def watchtower_delete_purge(rid):
    from .. import activity, trash
    from ..models import DeletedFile

    row = db.session.get(DeletedFile, rid) or abort(404)
    label = row.original_filename or row.title or f"#{row.id}"
    activity.log(
        "file.purge", entity_type="deleted_file", entity_id=rid, summary=f"Permanently purged “{label}”"
    )
    trash.purge(rid)
    flash(f"Permanently deleted “{label}”.", "success")
    return redirect(url_for("main.watchtower_deletes"))


@bp.route("/watchtower/requests/<int:rid>")
@admin_required
def watchtower_request(rid):
    """One access request on its own page, laid out like a Contact Form
    message, so a long note can be read in full."""
    from ..auth import ROLE_LABELS
    from ..models import IPBlock

    r = db.session.get(AccessRequest, rid) or abort(404)
    xu = db.session.get(User, r.existing_user_id) if r.existing_user_id else None
    blk = None
    if r.ip_address:
        blk = (
            IPBlock.query.filter(IPBlock.ip == r.ip_address)
            .filter(IPBlock.expires_at.is_(None) | (IPBlock.expires_at > datetime.utcnow()))
            .first()
        )
    return render_template(
        "watchtower/request.html",
        active_tab="requests",
        r=r,
        xu=xu,
        blk=blk,
        role_labels=ROLE_LABELS,
        view="archived" if r.is_archived else "active",
    )


@bp.route("/watchtower/requests/<int:rid>/handled", methods=["POST"])
@admin_required
def watchtower_request_handled(rid):
    from datetime import datetime

    r = db.session.get(AccessRequest, rid) or abort(404)
    r.status = "handled" if r.status == "pending" else "pending"
    r.handled_at = datetime.utcnow() if r.status == "handled" else None
    db.session.commit()
    from .. import activity

    activity.log(
        "access_request.handle",
        entity_type="access_request",
        entity_id=r.id,
        summary=f"Marked request from {r.name} <{r.email}> as {r.status}",
    )
    return redirect(
        _safe_return_url(
            request.form.get("return_url"),
            "main.watchtower_requests",
            view=request.form.get("view") or "active",
        )
    )


@bp.route("/watchtower/requests/<int:rid>/archive", methods=["POST"])
@admin_required
def watchtower_request_archive(rid):
    """Move a handled request into the archive view. Pending requests
    are auto-flipped to handled at the same time so the archived row
    has a coherent status. Reversible via ``watchtower_request_unarchive``.
    """
    from datetime import datetime

    r = db.session.get(AccessRequest, rid) or abort(404)
    if r.status == "pending":
        r.status = "handled"
        r.handled_at = datetime.utcnow()
    r.is_archived = True
    r.archived_at = datetime.utcnow()
    db.session.commit()
    from .. import activity

    activity.log(
        "access_request.archive",
        entity_type="access_request",
        entity_id=r.id,
        summary=f"Archived request from {r.name} <{r.email}>",
    )
    flash("Request archived", "success")
    return redirect(
        _safe_return_url(
            request.form.get("return_url"),
            "main.watchtower_requests",
            view=request.form.get("view") or "active",
        )
    )


@bp.route("/watchtower/requests/<int:rid>/unarchive", methods=["POST"])
@admin_required
def watchtower_request_unarchive(rid):
    r = db.session.get(AccessRequest, rid) or abort(404)
    r.is_archived = False
    r.archived_at = None
    db.session.commit()
    flash("Request restored from archive", "success")
    return redirect(
        _safe_return_url(
            request.form.get("return_url"),
            "main.watchtower_requests",
            view=request.form.get("view") or "archived",
        )
    )


@bp.route("/watchtower/requests/<int:rid>/delete", methods=["POST"])
@admin_required
def watchtower_request_delete(rid):
    r = db.session.get(AccessRequest, rid) or abort(404)
    from .. import activity

    activity.log(
        "access_request.delete",
        entity_type="access_request",
        entity_id=r.id,
        summary=f"Deleted request from {r.name} <{r.email}>",
    )
    db.session.delete(r)
    db.session.commit()
    flash("Request deleted", "success")
    return redirect(url_for("main.watchtower_requests", view=request.form.get("view") or "active"))

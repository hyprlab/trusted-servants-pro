# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recovery contacts: the review queue, the published list, manual adds,
approvals and the edit routes."""

import re
from datetime import datetime

from flask import abort, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..models import RecoveryContact, db, log_recovery_contact
from .core import _get_site_setting, _require_recovery_contacts_admin, _safe_referrer, bp
from .editor_save import _editor_save_payload, _post_save_wants_json

# The list's status sections: published entries, new submissions, and
# the two kinds of request about an existing entry.
_RC_SHOWS = ("published", "pending", "updates", "removals")


def _rc_show_filter(q, show):
    R = RecoveryContact
    if show == "pending":
        return q.filter(R.approved.is_(False), R.wants_update.is_(False), R.wants_removal.is_(False))
    if show == "updates":
        return q.filter(R.approved.is_(False), R.wants_update.is_(True), R.wants_removal.is_(False))
    if show == "removals":
        return q.filter(R.approved.is_(False), R.wants_removal.is_(True))
    return q.filter(R.approved.is_(True))


def _rc_only_filter(q, only):
    R = RecoveryContact
    if only == "sponsor":
        return q.filter(R.available_to_sponsor.is_(True))
    if only == "contact":
        return q.filter(R.contact_enabled.is_(True))
    return q


def _rc_abuse_by_entry():
    """Unresolved abuse flags per entry: {entry_id: {"kinds", "count"}},
    so the list can mark entries that drew malicious requests."""
    from ..models import RecoveryContactAbuse

    out = {}
    try:
        for a in RecoveryContactAbuse.query.filter(
            RecoveryContactAbuse.resolved.is_(False), RecoveryContactAbuse.entry_id.isnot(None)
        ).all():
            slot = out.setdefault(a.entry_id, {"kinds": set(), "count": 0})
            slot["kinds"].add(a.kind)
            slot["count"] += int(a.attempt_count or 1)
    except Exception:  # noqa: BLE001
        out = {}
    return out


@bp.route("/recovery-contacts")
@login_required
def recovery_contacts():
    """Recovery Contacts in the File Browser layout: search (live), the
    status sections with counts (Published, New submissions, Update and
    Removal requests), a Listing filter, sort, List or Grid, and bulk
    actions. ``tab=log`` shows the activity log."""
    _require_recovery_contacts_admin()
    from ..models import RecoveryContactLog

    R = RecoveryContact
    s = _get_site_setting()
    tab = "log" if request.args.get("tab") == "log" else "people"
    show = request.args.get("show") if request.args.get("show") in _RC_SHOWS else "published"
    only = request.args.get("only") if request.args.get("only") in ("sponsor", "contact") else ""
    sort = (request.args.get("sort") or request.cookies.get("view-rc-sort") or "name_asc").strip()
    view = request.args.get("view") or request.cookies.get("view-rc") or "list"
    view = "grid" if view == "grid" else "list"
    q_text = (request.args.get("q") or "").strip()

    base = R.query
    if q_text:
        like = f"%{q_text}%"
        conds = [R.name.ilike(like), R.email.ilike(like), R.phone.ilike(like), R.note.ilike(like)]
        digits = re.sub(r"\D+", "", q_text)
        if len(digits) >= 3:
            # Phone numbers match on their digits, whatever the punctuation.
            stripped = R.phone
            for ch in (" ", "-", "(", ")", ".", "+"):
                stripped = db.func.replace(stripped, ch, "")
            conds.append(stripped.ilike(f"%{digits}%"))
        base = base.filter(db.or_(*conds))
    show_counts = {k: _rc_only_filter(_rc_show_filter(base, k), only).count() for k in _RC_SHOWS}
    in_show = _rc_show_filter(base, show)
    only_counts = {k: _rc_only_filter(in_show, k).count() for k in ("", "sponsor", "contact")}
    q = _rc_only_filter(in_show, only)
    orders = {
        "name_asc": [db.func.lower(R.name).asc()],
        "name_desc": [db.func.lower(R.name).desc()],
        "added_desc": [R.created_at.desc(), R.id.desc()],
        "added_asc": [R.created_at.asc(), R.id.asc()],
        "contacted_desc": [R.contact_count.desc(), db.func.lower(R.name).asc()],
        "contacted_asc": [R.contact_count.asc(), db.func.lower(R.name).asc()],
    }
    if sort not in orders:
        sort = "name_asc"
    entries = q.order_by(*orders[sort]).all()
    logs = (
        (
            RecoveryContactLog.query.order_by(
                RecoveryContactLog.created_at.desc(), RecoveryContactLog.id.desc()
            )
            .limit(100)
            .all()
        )
        if tab == "log"
        else []
    )
    resp = current_app.make_response(
        render_template(
            "recovery_contacts.html",
            site=s,
            entries=entries,
            logs=logs,
            tab=tab,
            show=show,
            only=only,
            sort=sort,
            view=view,
            q=q_text,
            show_counts=show_counts,
            only_counts=only_counts,
            abuse_by_entry=_rc_abuse_by_entry(),
            now=datetime.utcnow(),
        )
    )
    resp.set_cookie("view-rc", view, max_age=60 * 60 * 24 * 365, samesite="Lax")
    resp.set_cookie("view-rc-sort", sort, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


@bp.route("/recovery-contacts/new")
@login_required
def recovery_contacts_new():
    _require_recovery_contacts_admin()
    return render_template("recovery_contact_edit.html", e=None, logs=[], abuse=None, now=datetime.utcnow())


@bp.route("/recovery-contacts/<int:eid>")
@login_required
def recovery_contacts_editor(eid):
    """One entry's page, laid out like the other editors. A submission
    still waiting opens with its review card (approve, apply the update
    or removal it asks for, or discard it) above the form."""
    _require_recovery_contacts_admin()
    from ..models import RecoveryContactLog

    e = db.session.get(RecoveryContact, eid) or abort(404)
    names = {e.name} | ({e.matched_entry.name} if e.matched_entry else set())
    logs = (
        RecoveryContactLog.query.filter(RecoveryContactLog.entry_name.in_(names))
        .order_by(RecoveryContactLog.created_at.desc(), RecoveryContactLog.id.desc())
        .limit(40)
        .all()
    )
    return render_template(
        "recovery_contact_edit.html",
        e=e,
        logs=logs,
        abuse=_rc_abuse_by_entry().get(e.id),
        now=datetime.utcnow(),
    )


@bp.route("/recovery-contacts/bulk", methods=["POST"])
@login_required
def recovery_contacts_bulk():
    """Approve (new submissions only: requests about an existing entry
    are applied one at a time), unpublish, or delete the ticked rows."""
    _require_recovery_contacts_admin()
    action = request.form.get("action")
    ids = [int(i) for i in request.form.getlist("ids") if str(i).isdigit()]
    rows = RecoveryContact.query.filter(RecoveryContact.id.in_(ids)).all() if ids else []
    actor = f"admin: {current_user.display_name}"
    done = 0
    for e in rows:
        if action == "approve" and not e.approved and not (e.wants_update or e.wants_removal):
            e.approved, e.approved_at = True, datetime.utcnow()
            log_recovery_contact(
                "approved", "Approved and published by admin", entry_name=e.name, actor=actor
            )
            done += 1
        elif action == "unpublish" and e.approved:
            e.approved, e.approved_at = False, None
            log_recovery_contact(
                "unapproved", "Moved back to pending by admin", entry_name=e.name, actor=actor
            )
            done += 1
        elif action == "delete":
            RecoveryContact.query.filter_by(matched_entry_id=e.id).update({"matched_entry_id": None})
            log_recovery_contact("deleted", "Deleted by admin", entry_name=e.name, actor=actor)
            db.session.delete(e)
            done += 1
    db.session.commit()
    noun = "entry" if done == 1 else "entries"
    verb = {"approve": "Approved", "unpublish": "Unpublished", "delete": "Deleted"}.get(action, "Changed")
    skipped = len(rows) - done
    flash(
        f"{verb} {done} {noun}."
        + (
            f" {skipped} skipped: requests are applied one at a time."
            if skipped and action == "approve"
            else ""
        ),
        "success" if done else "info",
    )
    return redirect(_safe_referrer() or url_for("main.recovery_contacts"))


def _rc_back(gone=None):
    """Where a Recovery Contacts action returns: the page it came from
    (the list with its filters, or the entry's own page), unless that
    page is an entry the action removed (``gone``), then the list."""
    ref = _safe_referrer()
    if ref and not (gone and re.search(r"/recovery-contacts/%d(?:[/?#]|$)" % gone, ref)):
        return redirect(ref)
    return redirect(url_for("main.recovery_contacts"))


@bp.route("/recovery-contacts/add", methods=["POST"])
@login_required
def recovery_contacts_manual_add():
    """Admin-entered Recovery Contacts entry. Unlike public submissions, a
    manually-added entry is published immediately (approved=True) — the
    admin is entering trusted info directly, so there's no review step.
    Requires a name plus at least one contact method."""
    _require_recovery_contacts_admin()
    name = (request.form.get("name") or "").strip()[:200]
    email = (request.form.get("email") or "").strip()[:255] or None
    phone = (request.form.get("phone") or "").strip()[:64] or None
    if not name:
        flash("A name is required.", "danger")
        return redirect(url_for("main.recovery_contacts_new"))
    if not email and not phone:
        flash("Add a phone number, an email, or both.", "danger")
        return redirect(url_for("main.recovery_contacts_new"))
    e = RecoveryContact(
        name=name,
        email=email,
        phone=phone,
        show_phone=request.form.get("show_phone") == "1",
        show_email=request.form.get("show_email") == "1",
        available_to_sponsor=request.form.get("available_to_sponsor") == "1",
        contact_enabled=request.form.get("contact_enabled") == "1",
        note=(request.form.get("note") or "").strip() or None,
        approved=True,
        approved_at=datetime.utcnow(),
    )
    db.session.add(e)
    db.session.commit()
    log_recovery_contact(
        "manual_add", "Added manually by admin", entry_name=name, actor=f"admin: {current_user.display_name}"
    )
    flash(f"Added {name} to Recovery Contacts.", "success")
    return redirect(url_for("main.recovery_contacts_editor", eid=e.id))


@bp.route("/recovery-contacts/<int:eid>/approve", methods=["POST"])
@login_required
def recovery_contacts_approve(eid):
    _require_recovery_contacts_admin()
    e = db.session.get(RecoveryContact, eid) or abort(404)
    e.approved = True
    e.approved_at = datetime.utcnow()
    db.session.commit()
    log_recovery_contact(
        "approved",
        "Approved and published by admin",
        entry_name=e.name,
        actor=f"admin: {current_user.display_name}",
    )
    flash(f"Approved {e.name} — now visible on the public Recovery Contacts page.", "success")
    return _rc_back()


@bp.route("/recovery-contacts/<int:eid>/apply-update", methods=["POST"])
@login_required
def recovery_contacts_apply_update(eid):
    """Apply a pending 'update my entry' submission onto the existing
    entry it matched: overwrite the existing (approved) row's fields with
    the submitted values, keep it published, and delete the submission.
    No-op with a warning when the submission isn't matched to anything."""
    _require_recovery_contacts_admin()
    sub = db.session.get(RecoveryContact, eid) or abort(404)
    target = sub.matched_entry
    if target is None:
        flash(
            "That submission isn't matched to an existing entry — approve it as a new entry instead.",
            "danger",
        )
        return _rc_back()
    target.name = sub.name
    target.phone = sub.phone
    target.email = sub.email
    target.show_phone = sub.show_phone
    target.show_email = sub.show_email
    target.available_to_sponsor = sub.available_to_sponsor
    target.contact_enabled = sub.contact_enabled
    target.approved = True
    target.approved_at = datetime.utcnow()
    db.session.delete(sub)
    db.session.commit()
    log_recovery_contact(
        "update_applied",
        "Update applied to the listing by admin",
        entry_name=target.name,
        actor=f"admin: {current_user.display_name}",
    )
    flash(f"Updated {target.name} from the submission.", "success")
    if re.search(r"/recovery-contacts/%d(?:[/?#]|$)" % eid, _safe_referrer() or ""):
        return redirect(url_for("main.recovery_contacts_editor", eid=target.id))
    return _rc_back()


@bp.route("/recovery-contacts/<int:eid>/apply-removal", methods=["POST"])
@login_required
def recovery_contacts_apply_removal(eid):
    """Action a pending 'Remove me from the list' request: delete the
    matched (published) entry and the request row. If the request never
    matched an entry, this just clears the request."""
    _require_recovery_contacts_admin()
    sub = db.session.get(RecoveryContact, eid) or abort(404)
    sub_name = sub.name
    target = sub.matched_entry
    db.session.delete(sub)
    if target is not None:
        name = target.name
        # Clear any other requests pointing at this entry so nothing dangles.
        RecoveryContact.query.filter_by(matched_entry_id=target.id).update({"matched_entry_id": None})
        db.session.delete(target)
        db.session.commit()
        log_recovery_contact(
            "removal_applied",
            "Removed from the list by admin (removal request)",
            entry_name=name,
            actor=f"admin: {current_user.display_name}",
        )
        flash(f"Removed {name} from the list per their request.", "success")
    else:
        db.session.commit()
        log_recovery_contact(
            "dismissed",
            "Removal request dismissed by admin (no matching entry)",
            entry_name=sub_name,
            actor=f"admin: {current_user.display_name}",
        )
        flash("Dismissed the removal request — no matching entry was found.", "info")
    return _rc_back(eid)


@bp.route("/recovery-contacts/<int:eid>/unapprove", methods=["POST"])
@login_required
def recovery_contacts_unapprove(eid):
    _require_recovery_contacts_admin()
    e = db.session.get(RecoveryContact, eid) or abort(404)
    e.approved = False
    e.approved_at = None
    db.session.commit()
    log_recovery_contact(
        "unapproved",
        "Moved back to pending by admin",
        entry_name=e.name,
        actor=f"admin: {current_user.display_name}",
    )
    flash(f"Moved {e.name} back to pending review.", "info")
    return _rc_back()


@bp.route("/recovery-contacts/<int:eid>/visibility", methods=["POST"])
@login_required
def recovery_contacts_visibility(eid):
    """One-click per-field display toggle from the admin list. ``field``
    (in the URL) is 'phone' or 'email'; the checkbox submits value=1 when
    on and nothing when off, so an absent value reads as hidden."""
    _require_recovery_contacts_admin()
    e = db.session.get(RecoveryContact, eid) or abort(404)
    field = (request.form.get("field") or "").strip()
    on = request.form.get("value") == "1"
    if field == "phone":
        e.show_phone = on
    elif field == "email":
        e.show_email = on
    db.session.commit()
    if field in ("phone", "email"):
        log_recovery_contact(
            "visibility",
            f"Set {field} {'shown' if on else 'hidden'} by admin",
            entry_name=e.name,
            actor=f"admin: {current_user.display_name}",
        )
    return _rc_back()


@bp.route("/recovery-contacts/<int:eid>/update", methods=["POST"])
@login_required
def recovery_contacts_update(eid):
    _require_recovery_contacts_admin()
    e = db.session.get(RecoveryContact, eid) or abort(404)
    name = (request.form.get("name") or "").strip()[:200]
    if name:
        e.name = name
    e.email = (request.form.get("email") or "").strip()[:255] or None
    e.phone = (request.form.get("phone") or "").strip()[:64] or None
    e.show_phone = request.form.get("show_phone") == "1"
    e.show_email = request.form.get("show_email") == "1"
    e.available_to_sponsor = request.form.get("available_to_sponsor") == "1"
    e.contact_enabled = request.form.get("contact_enabled") == "1"
    e.note = (request.form.get("note") or "").strip() or None
    db.session.commit()
    log_recovery_contact(
        "edited", "Edited by admin", entry_name=e.name, actor=f"admin: {current_user.display_name}"
    )
    # The review card's buttons save the edits first, then act.
    then = request.form.get("then")
    if then == "approve" and not e.approved:
        return recovery_contacts_approve(eid)
    if then == "apply" and e.wants_update and e.matched_entry:
        return recovery_contacts_apply_update(eid)
    flash(f"Updated {e.name}.", "success")
    if _post_save_wants_json():
        return jsonify(_editor_save_payload(None, None))
    return _rc_back()


@bp.route("/recovery-contacts/<int:eid>/delete", methods=["POST"])
@login_required
def recovery_contacts_delete(eid):
    _require_recovery_contacts_admin()
    e = db.session.get(RecoveryContact, eid) or abort(404)
    name = e.name
    # Clear any pending update-submissions that pointed at this entry so
    # they don't dangle (SQLite doesn't enforce the ON DELETE SET NULL).
    RecoveryContact.query.filter_by(matched_entry_id=e.id).update({"matched_entry_id": None})
    db.session.delete(e)
    db.session.commit()
    log_recovery_contact(
        "deleted", "Deleted by admin", entry_name=name, actor=f"admin: {current_user.display_name}"
    )
    flash(f"Removed {name} from Recovery Contacts.", "info")
    return _rc_back(eid)

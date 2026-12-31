# SPDX-License-Identifier: AGPL-3.0-or-later
"""The trusted servants email list: subscribers, the editor, bulk actions
and the email blast."""

import json

from flask import abort, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..models import TrustedServantBlast, TrustedServantSubscriber, User, db
from .core import _get_site_setting, _require_trusted_servants_admin, _safe_referrer, bp
from .editor_save import _editor_save_failed, _editor_save_payload, _post_save_wants_json


# ---------------------------------------------------------------------------
# Trusted Servants Email List — admin management surface.
# One row per signed-in user who self-subscribed via the dashboard
# widget (or who an admin added manually). Admins manage the roster
# here, send mass emails to the list, and review send history.
# ---------------------------------------------------------------------------
def _ts_account_filter(q, account):
    """Narrow the email list to people with a portal account, or to
    those an admin added by hand."""
    T = TrustedServantSubscriber
    if account == "portal":
        return q.filter(T.user_id.isnot(None))
    if account == "manual":
        return q.filter(T.user_id.is_(None))
    return q


@bp.route("/email-list")
@login_required
def trusted_servants_list():
    """The email list in the File Browser layout: search (name, email,
    phone or notes, live), an Account filter with counts, sort, List or
    Grid, and bulk removal. ``tab=history`` shows the updates sent."""
    _require_trusted_servants_admin()
    T = TrustedServantSubscriber
    tab = "history" if request.args.get("tab") == "history" else "people"
    account = request.args.get("account") if request.args.get("account") in ("portal", "manual") else ""
    sort = (request.args.get("sort") or request.cookies.get("view-ts-sort") or "name_asc").strip()
    view = request.args.get("view") or request.cookies.get("view-ts") or "list"
    view = "grid" if view == "grid" else "list"
    q_text = (request.args.get("q") or "").strip()

    base = T.query
    if q_text:
        like = f"%{q_text}%"
        base = base.filter(
            db.or_(T.name.ilike(like), T.email.ilike(like), T.phone.ilike(like), T.notes.ilike(like))
        )
    account_counts = {a: _ts_account_filter(base, a).count() for a in ("", "portal", "manual")}
    q = _ts_account_filter(base, account)
    orders = {
        "name_asc": [db.func.lower(T.name).asc()],
        "name_desc": [db.func.lower(T.name).desc()],
        "email_asc": [db.func.lower(T.email).asc()],
        "email_desc": [db.func.lower(T.email).desc()],
        "joined_desc": [T.created_at.desc(), T.id.desc()],
        "joined_asc": [T.created_at.asc(), T.id.asc()],
    }
    if sort not in orders:
        sort = "name_asc"
    subs = q.order_by(*orders[sort]).all()
    # Updates sent: every one kept in full, searchable by subject or
    # message; the one picked (``update``, else the latest) opens beside
    # the list.
    B = TrustedServantBlast
    blasts, selected = [], None
    if tab == "history":
        bq = B.query
        if q_text:
            like = f"%{q_text}%"
            bq = bq.filter(db.or_(B.subject.ilike(like), B.body_md.ilike(like)))
        blasts = bq.order_by(B.started_at.desc(), B.id.desc()).all()
        uid = request.args.get("update", type=int)
        selected = next((b for b in blasts if b.id == uid), None) or (blasts[0] if blasts else None)
    blast_count = B.query.count()
    resp = current_app.make_response(
        render_template(
            "trusted_servants_list.html",
            subscribers=subs,
            blasts=blasts,
            selected=selected,
            blast_count=blast_count,
            people_count=T.query.count(),
            tab=tab,
            account=account,
            sort=sort,
            view=view,
            q=q_text,
            account_counts=account_counts,
        )
    )
    resp.set_cookie("view-ts", view, max_age=60 * 60 * 24 * 365, samesite="Lax")
    resp.set_cookie("view-ts-sort", sort, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


@bp.route("/email-list/new")
@login_required
def trusted_servants_new():
    _require_trusted_servants_admin()
    return render_template("trusted_servant_edit.html", sub=None)


@bp.route("/email-list/<int:sid>")
@login_required
def trusted_servants_editor(sid):
    _require_trusted_servants_admin()
    sub = db.session.get(TrustedServantSubscriber, sid) or abort(404)
    return render_template("trusted_servant_edit.html", sub=sub)


@bp.route("/email-list/bulk", methods=["POST"])
@login_required
def trusted_servants_bulk():
    _require_trusted_servants_admin()
    ids = [int(i) for i in request.form.getlist("ids") if str(i).isdigit()]
    if request.form.get("action") == "delete" and ids:
        rows = TrustedServantSubscriber.query.filter(TrustedServantSubscriber.id.in_(ids)).all()
        for r in rows:
            db.session.delete(r)
        db.session.commit()
        flash(f"Removed {len(rows)} {'person' if len(rows) == 1 else 'people'} from the email list.", "info")
    return redirect(_safe_referrer() or url_for("main.trusted_servants_list"))


@bp.route("/email-list/<int:sid>/delete", methods=["POST"])
@login_required
def trusted_servants_delete(sid):
    _require_trusted_servants_admin()
    sub = db.session.get(TrustedServantSubscriber, sid) or abort(404)
    name = sub.name
    db.session.delete(sub)
    db.session.commit()
    flash(f"Removed {name} from the Trusted Servants list.", "info")
    # From the person's own page, back to the list; from the list, stay
    # where it was (search and filters).
    ref = _safe_referrer()
    if ref and "/email-list/" + str(sid) not in ref:
        return redirect(ref)
    return redirect(url_for("main.trusted_servants_list"))


def _blast_compose_page(prefill=None, status=200):
    """The compose page, optionally filled in with what was posted (a
    refused send keeps everything typed and picked)."""
    # The subscriber rows themselves are listed (not just counted) so
    # the audience can pick specific people.
    subscribers = TrustedServantSubscriber.query.order_by(TrustedServantSubscriber.name.asc()).all()
    ig_count = User.query.filter(User.role == "intergroup_member").count()
    app_count = User.query.filter(User.role.notin_(("admin", "intergroup_member"))).count()
    blasts = TrustedServantBlast.query.order_by(TrustedServantBlast.started_at.desc()).limit(8).all()
    return render_template(
        "trusted_servants_blast.html",
        subscribers=subscribers,
        subscriber_count=len(subscribers),
        intergroup_count=ig_count,
        app_user_count=app_count,
        blasts=blasts,
        prefill=prefill,
    ), status


@bp.route("/email-list/blast")
@login_required
def trusted_servants_blast_compose():
    """The composer; ``reuse=<id>`` starts from an earlier update's
    subject and message."""
    _require_trusted_servants_admin()
    reuse = request.args.get("reuse", type=int)
    b = db.session.get(TrustedServantBlast, reuse) if reuse else None
    if b is not None:
        from werkzeug.datastructures import MultiDict

        return _blast_compose_page(MultiDict({"subject": b.subject, "body": b.body_md}))
    return _blast_compose_page()


@bp.route("/email-list/blast", methods=["POST"])
@login_required
def trusted_servants_blast_send():
    """Send a one-message-per-recipient blast.

    Three potential audience groups, controlled by the compose page's
    mode + per-group toggles (same shape as MeetingLibrary's
    ``all`` / ``granular`` mode):

      • **Full list mode** (``audience_mode=all``) — fans out to every
        subscriber + every intergroup member + every non-admin app user.
      • **Granular mode** (``audience_mode=granular``) — only includes
        the groups whose toggle is checked. Subscribers default on; the
        other two default off so an admin who explicitly picks granular
        but forgets to tick anything still gets the historical "send
        to subscribers" behaviour.

    The combined recipient list is deduped by lowercased email so a
    single person who appears in two groups (e.g. on the list AND has
    an intergroup-member account) only gets one copy. Synchronous SMTP
    loop, one message per recipient — failures don't abort the loop;
    each is tried independently and counted into the BlastRun row.
    """
    from datetime import datetime as _dt

    import markdown as _md_lib

    from ..mail import send_mail

    _require_trusted_servants_admin()
    s = _get_site_setting()
    subject = (request.form.get("subject") or "").strip()
    body_md = (request.form.get("body") or "").strip()
    if not subject:
        flash("Subject is required.", "danger")
        return _blast_compose_page(request.form, 400)
    if not body_md:
        flash("Message body is required.", "danger")
        return _blast_compose_page(request.form, 400)

    mode = (request.form.get("audience_mode") or "granular").strip().lower()
    if mode not in ("all", "granular"):
        mode = "granular"
    if mode == "all":
        include_subs = include_ig = include_app = True
        subs_mode = "all"
    else:
        include_subs = request.form.get("include_subscribers") == "1"
        include_ig = request.form.get("include_intergroup") == "1"
        include_app = request.form.get("include_app_users") == "1"
        # Within the subscribers group, the admin can further pick a
        # specific subset via the "Pick which subscribers" radio — same
        # all/granular shape MeetingLibrary uses per-meeting. Granular
        # mode reads the checkbox list of ``subscriber_ids`` and only
        # sends to those rows.
        subs_mode = (request.form.get("subscribers_mode") or "all").strip().lower()
        if subs_mode not in ("all", "granular"):
            subs_mode = "all"

    # Granular subscriber-id whitelist. ``request.form.getlist`` returns
    # every checked value of the same name; we coerce to ints and drop
    # anything malformed so a tampered POST can only pick known rows.
    selected_sub_ids = set()
    if include_subs and subs_mode == "granular":
        for raw in request.form.getlist("subscriber_ids"):
            try:
                selected_sub_ids.add(int(raw))
            except (TypeError, ValueError):
                continue

    # Build the combined recipient list. Tuple shape (name_for_token,
    # email) so the {name} personalization works uniformly for every
    # group regardless of which row supplied it.
    recipients = []
    seen = set()

    def _add(name, email, group):
        if not email:
            return
        key = email.strip().lower()
        if not key or key in seen:
            return
        seen.add(key)
        recipients.append((name or email, email, group))

    if include_subs:
        q = TrustedServantSubscriber.query.order_by(TrustedServantSubscriber.name.asc())
        if subs_mode == "granular":
            if not selected_sub_ids:
                # The admin picked granular but didn't tick anyone —
                # surface the error rather than silently sending zero
                # from the subscribers group.
                flash(
                    "Pick at least one subscriber, or switch the subscribers mode to All before sending.",
                    "danger",
                )
                return _blast_compose_page(request.form, 400)
            q = q.filter(TrustedServantSubscriber.id.in_(selected_sub_ids))
        for sub in q.all():
            _add(sub.name, sub.email, "subscriber")
    if include_ig:
        for u in (
            User.query.filter(User.role == "intergroup_member")
            .order_by(db.func.lower(User.display_name))
            .all()
        ):
            _add(u.display_name, u.email, "intergroup")
    if include_app:
        for u in (
            User.query.filter(User.role.notin_(("admin", "intergroup_member")))
            .order_by(db.func.lower(User.display_name))
            .all()
        ):
            _add(u.display_name, u.email, "app_user")

    if not recipients:
        flash(
            "No one is in the audience you picked — turn on at least one group "
            "(or pick Full list) before sending.",
            "danger",
        )
        return _blast_compose_page(request.form, 400)

    body_html = _md_lib.markdown(body_md, extensions=["extra", "nl2br"])
    groups = [
        g
        for g, on in (("subscribers", include_subs), ("intergroup", include_ig), ("app_users", include_app))
        if on
    ]
    blast = TrustedServantBlast(
        sent_by_user_id=current_user.id,
        subject=subject[:500],
        body_md=body_md,
        body_html=body_html,
        audience_json=json.dumps(
            {
                "mode": mode,
                "groups": groups,
                "picked": len(selected_sub_ids) if subs_mode == "granular" else None,
            }
        ),
        recipient_count=len(recipients),
        started_at=_dt.utcnow(),
    )
    db.session.add(blast)
    db.session.commit()

    sent = 0
    failed = 0
    results = []  # kept with the update: who it went to and how it went
    for name, email, group in recipients:
        # Personalize the first-line greeting if the body opens with a
        # `{name}` token. Admins who don't use the token just get an
        # un-replaced body — opt-in personalization, no surprises.
        text_body = body_md.replace("{name}", name)
        html_body = body_html.replace("{name}", name)
        err = None
        try:
            ok, err = send_mail(s, email, subject.replace("{name}", name), text_body, body_html=html_body)
        except Exception as e:  # noqa: BLE001
            current_app.logger.exception("trusted_servants_blast: send to %s failed", email)
            ok, err = False, str(e)
        if ok:
            sent += 1
        else:
            failed += 1
        results.append(
            {
                "name": name,
                "email": email,
                "group": group,
                "ok": bool(ok),
                "error": (str(err)[:300] if (err and not ok) else None),
            }
        )

    blast.sent_count = sent
    blast.failed_count = failed
    blast.recipients_json = json.dumps(results)
    blast.finished_at = _dt.utcnow()
    db.session.commit()

    if sent and not failed:
        flash(f"Sent the update to {sent} {'person' if sent == 1 else 'people'}.", "success")
    elif sent and failed:
        flash(f"Sent to {sent} of {sent + failed}. {failed} failed: see Who it went to.", "warning")
    else:
        flash(
            f"All {failed} sends failed: see Who it went to, and check the email settings on the Domain / Email tab.",
            "danger",
        )
    return redirect(url_for("main.trusted_servants_list", tab="history", update=blast.id))


# ---------------------------------------------------------------------------
# Trusted Servants Email List: adding people. New portal users join it
# when they're created (auth.users_create); others are added here.
# ---------------------------------------------------------------------------
@bp.route("/email-list/manual-add", methods=["POST"])
@login_required
def trusted_servants_manual_add():
    """Admin-only path that adds an external contact to the list.

    The row created here has ``user_id = NULL`` — the entry isn't tied to any portal account
    and the only way to edit / remove it is via this admin surface.
    Used for trusted servants who don't have (or don't want) a portal
    login but still belong on the contact roster.
    """
    _require_trusted_servants_admin()
    name = (request.form.get("name") or "").strip()[:120]
    phone = (request.form.get("phone") or "").strip()[:64]
    email = (request.form.get("email") or "").strip()[:255]
    notes = (request.form.get("notes") or "").strip() or None
    if not name or not email:
        flash("A name and an email are required.", "danger")
        return redirect(url_for("main.trusted_servants_new"))
    sub = TrustedServantSubscriber(
        user_id=None,
        name=name,
        phone=phone or None,
        email=email,
        notes=notes,
    )
    db.session.add(sub)
    db.session.commit()
    flash(f"Added {name} to the email list.", "success")
    return redirect(url_for("main.trusted_servants_editor", sid=sub.id))


@bp.route("/email-list/<int:sid>/edit", methods=["POST"])
@login_required
def trusted_servants_edit(sid):
    """Admin edit path — works for both user-linked rows (the user can
    still self-edit via the dashboard widget) and manual entries. The
    user-id binding is never touched here; only contact fields move."""
    _require_trusted_servants_admin()
    sub = db.session.get(TrustedServantSubscriber, sid) or abort(404)
    name = (request.form.get("name") or "").strip()[:120]
    phone = (request.form.get("phone") or "").strip()[:64]
    email = (request.form.get("email") or "").strip()[:255]
    notes = (request.form.get("notes") or "").strip() or None
    if not name or not email:
        flash("A name and an email are required.", "danger")
        if _post_save_wants_json():
            return _editor_save_failed()
        return redirect(url_for("main.trusted_servants_editor", sid=sid))
    sub.name = name
    sub.phone = phone or None
    sub.email = email
    sub.notes = notes
    db.session.commit()
    flash(f"Updated {name}.", "success")
    if _post_save_wants_json():
        return jsonify(_editor_save_payload(None, None))
    return redirect(url_for("main.trusted_servants_editor", sid=sid))

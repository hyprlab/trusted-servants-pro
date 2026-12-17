# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contact form messages: the inbox, a message, replies and the
read, archive and delete actions."""

import re
from datetime import datetime

from flask import abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user

from ..models import ContactReply, ContactSubmission, db
from .core import _get_site_setting, _safe_referrer, admin_required, bp

# --- Contact form ---
#
# Admin surface for the public /contact page. Lists submissions with
# read / archive / delete actions, exposes an inline settings card for
# the page configuration (enable, recipient, copy, turnstile is shared
# with login). Mirrors the access_requests UX so the two admin
# sections feel like siblings.


def _contact_show_filter(q, show):
    """The inbox's sections: everything not archived, the unread part of
    it, and the archive."""
    C = ContactSubmission
    if show == "archived":
        return q.filter(C.is_archived.is_(True))
    if show == "unread":
        return q.filter(C.is_archived.is_(False), C.is_read.is_(False))
    return q.filter(C.is_archived.is_(False))


def _contact_delivery_filter(q, delivery):
    C = ContactSubmission
    if delivery == "sent":
        return q.filter(C.email_sent.is_(True))
    if delivery == "failed":
        return q.filter(db.or_(C.email_sent.is_(False), C.email_sent.is_(None)))
    return q


@bp.route("/contact-form")
@admin_required
def contact_form():
    """Contact Form messages in the File Browser layout: search (live),
    Inbox / Unread / Archived with counts, an Email filter (sent or not),
    sort, List or Grid, and bulk actions. Each message opens on its own
    page (``contact_message``)."""
    C = ContactSubmission
    s = _get_site_setting()
    show = (request.args.get("show") or request.args.get("view") or "inbox").strip().lower()
    if show == "active":
        show = "inbox"
    if show not in ("inbox", "unread", "archived"):
        show = "inbox"
    delivery = request.args.get("delivery") if request.args.get("delivery") in ("sent", "failed") else ""
    sort = (request.args.get("sort") or request.cookies.get("view-contact-sort") or "received_desc").strip()
    view = (
        request.args.get("view")
        if request.args.get("view") in ("list", "grid")
        else (request.cookies.get("view-contact") or "list")
    )
    view = "grid" if view == "grid" else "list"
    q_text = (request.args.get("q") or "").strip()

    base = C.query
    if q_text:
        like = f"%{q_text}%"
        base = base.filter(
            db.or_(
                C.name.ilike(like),
                C.email.ilike(like),
                C.phone.ilike(like),
                C.subject.ilike(like),
                C.message.ilike(like),
            )
        )
    show_counts = {
        k: _contact_delivery_filter(_contact_show_filter(base, k), delivery).count()
        for k in ("inbox", "unread", "archived")
    }
    in_show = _contact_show_filter(base, show)
    delivery_counts = {k: _contact_delivery_filter(in_show, k).count() for k in ("", "sent", "failed")}
    q = _contact_delivery_filter(in_show, delivery)
    orders = {
        "received_desc": [C.created_at.desc(), C.id.desc()],
        "received_asc": [C.created_at.asc(), C.id.asc()],
        "name_asc": [db.func.lower(C.name).asc(), C.created_at.desc()],
        "name_desc": [db.func.lower(C.name).desc(), C.created_at.desc()],
    }
    if sort not in orders:
        sort = "received_desc"
    items = q.options(db.selectinload(C.replies)).order_by(*orders[sort]).all()
    resp = current_app.make_response(
        render_template(
            "contact_form.html",
            site=s,
            items=items,
            show=show,
            delivery=delivery,
            sort=sort,
            view=view,
            q=q_text,
            show_counts=show_counts,
            delivery_counts=delivery_counts,
        )
    )
    resp.set_cookie("view-contact", view, max_age=60 * 60 * 24 * 365, samesite="Lax")
    resp.set_cookie("view-contact-sort", sort, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


@bp.route("/contact-form/<int:cid>")
@admin_required
def contact_message(cid):
    """One message on its own page, with its replies and a box to write
    one. Opening it marks it read."""
    sub = db.session.get(ContactSubmission, cid) or abort(404)
    if not sub.is_read:
        sub.is_read = True
        db.session.commit()
    s = _get_site_setting()
    return render_template(
        "contact_message.html",
        c=sub,
        mail_ready=bool(s and s.mail_ready()),
        reply_to=_contact_reply_to(s),
        reply_subject=_contact_reply_subject(s, sub),
        reply_greeting=_contact_reply_greeting(sub),
        reply_body=_contact_reply_start(sub),
    )


def _contact_reply_greeting(sub):
    """What a new reply starts with: "Hi <first name>," and a blank line."""
    first = (sub.name or "").split()
    return f"Hi {first[0] if first else 'there'},\n\n"


def _contact_reply_start(sub):
    """The reply box's text before anything is written: the greeting, a
    line to write on, and the admin's signature when they have one."""
    sig = (current_user.reply_signature or "").strip()
    return _contact_reply_greeting(sub) + (f"\n\n{sig}" if sig else "")


def _contact_reply_to(s):
    """Where the visitor's answer to a reply goes: the Contact form's
    recipient (the same fallbacks as the message email), else the
    signed-in admin."""
    from ..mail import _recipients

    for raw in (
        getattr(s, "contact_form_to", None),
        getattr(s, "pic_email", None),
        getattr(s, "access_request_to", None),
    ):
        rcpts = _recipients(raw)
        if rcpts:
            return rcpts[0]
    return current_user.email


def _contact_reply_subject(s, sub):
    if sub.subject:
        return sub.subject if sub.subject.lower().startswith("re:") else f"Re: {sub.subject}"
    site_label = getattr(s, "frontend_title", None) or "Trusted Servants"
    return f"Re: Your message to {site_label}"


def _send_contact_reply(s, reply):
    """Email ``reply`` to the visitor, quoting their message below it,
    and record the outcome on the row."""
    from ..mail import send_mail

    sub = reply.submission
    when = current_app.jinja_env.filters["fmt_site_local"](sub.created_at, "%b %-d, %Y at %-I:%M %p %Z")
    quoted = "\n".join("> " + line if line else ">" for line in sub.message.splitlines())
    body = f"{reply.body.rstrip()}\n\nOn {when}, {sub.name} wrote:\n{quoted}\n"
    ok, err = send_mail(
        s,
        sub.email,
        reply.subject,
        body,
        reply_to=_contact_reply_to(s),
        reply_to_name=(getattr(s, "frontend_title", None) or None),
    )
    reply.email_sent = bool(ok)
    reply.email_error = None if ok else (err or "Not sent")
    if ok:
        reply.sent_at = datetime.utcnow()
    return ok


@bp.route("/contact-form/<int:cid>/reply", methods=["POST"])
@admin_required
def contact_message_reply(cid):
    """Send a reply to the visitor by email and keep it under the
    message. A failed send is kept, with its error, to send again."""
    from .. import activity

    sub = db.session.get(ContactSubmission, cid) or abort(404)
    s = _get_site_setting()
    back = redirect(url_for("main.contact_message", cid=cid) + "#reply")
    if not (s and s.mail_ready()):
        flash("Email is not set up, so replies can't be sent.", "danger")
        return back
    subject = (request.form.get("subject") or "").strip()[:255] or _contact_reply_subject(s, sub)
    body = (request.form.get("body") or "").replace("\r\n", "\n").strip()[:20000]
    if not body or body in (_contact_reply_greeting(sub).strip(), _contact_reply_start(sub).strip()):
        flash("Write a reply before sending.", "danger")
        return back
    reply = ContactReply(
        submission_id=sub.id,
        user_id=current_user.id,
        sender_name=current_user.name or current_user.username,
        subject=subject,
        body=body,
    )
    db.session.add(reply)
    db.session.flush()
    ok = _send_contact_reply(s, reply)
    activity.log(
        "contact_submission.reply",
        entity_type="contact_submission",
        entity_id=sub.id,
        summary=f"Replied to the contact message from {sub.name} <{sub.email}>"
        + ("" if ok else " (not sent)"),
    )
    db.session.commit()
    if ok:
        flash(f"Reply sent to {sub.email}.", "success")
    else:
        flash(f"The reply was not sent: {reply.email_error}", "danger")
    return redirect(url_for("main.contact_message", cid=cid) + "#replies")


@bp.route("/contact-form/reply/<int:rid>/resend", methods=["POST"])
@admin_required
def contact_reply_resend(rid):
    """Try a reply that failed to send again."""
    reply = db.session.get(ContactReply, rid) or abort(404)
    back = redirect(url_for("main.contact_message", cid=reply.submission_id) + "#replies")
    if reply.email_sent:
        return back
    s = _get_site_setting()
    if not (s and s.mail_ready()):
        flash("Email is not set up, so replies can't be sent.", "danger")
        return back
    ok = _send_contact_reply(s, reply)
    db.session.commit()
    if ok:
        flash(f"Reply sent to {reply.submission.email}.", "success")
    else:
        flash(f"The reply was not sent: {reply.email_error}", "danger")
    return back


def _contact_back(cid=None, leave=False):
    """Where a Contact Form action returns: the page it came from,
    except the message's own page when the action means leaving it
    (``leave``: deleted, or marked unread, which opening would undo)."""
    ref = _safe_referrer()
    on_page = bool(ref and cid and re.search(r"/contact-form/%d(?:[/?#]|$)" % cid, ref))
    if ref and not (leave and on_page):
        return redirect(ref)
    return redirect(url_for("main.contact_form"))


@bp.route("/contact-form/<int:cid>/read", methods=["POST"])
@admin_required
def contact_submission_toggle_read(cid):
    sub = db.session.get(ContactSubmission, cid) or abort(404)
    sub.is_read = not sub.is_read
    db.session.commit()
    return _contact_back(cid, leave=not sub.is_read)


@bp.route("/contact-form/<int:cid>/archive", methods=["POST"])
@admin_required
def contact_submission_archive(cid):
    sub = db.session.get(ContactSubmission, cid) or abort(404)
    sub.is_archived = True
    sub.archived_at = datetime.utcnow()
    if not sub.is_read:
        sub.is_read = True
    db.session.commit()
    flash("Message archived", "success")
    return _contact_back(cid)


@bp.route("/contact-form/<int:cid>/unarchive", methods=["POST"])
@admin_required
def contact_submission_unarchive(cid):
    sub = db.session.get(ContactSubmission, cid) or abort(404)
    sub.is_archived = False
    sub.archived_at = None
    db.session.commit()
    flash("Message restored", "success")
    return _contact_back(cid)


@bp.route("/contact-form/<int:cid>/delete", methods=["POST"])
@admin_required
def contact_submission_delete(cid):
    sub = db.session.get(ContactSubmission, cid) or abort(404)
    from .. import activity

    activity.log(
        "contact_submission.delete",
        entity_type="contact_submission",
        entity_id=sub.id,
        summary=f"Deleted contact message from {sub.name} <{sub.email}>",
    )
    db.session.delete(sub)
    db.session.commit()
    flash("Message deleted", "success")
    return _contact_back(cid, leave=True)


@bp.route("/contact-form/bulk", methods=["POST"])
@admin_required
def contact_submissions_bulk():
    """Mark read or unread, archive, restore or delete the ticked
    messages."""
    from .. import activity

    action = request.form.get("action")
    ids = [int(i) for i in request.form.getlist("ids") if str(i).isdigit()]
    rows = ContactSubmission.query.filter(ContactSubmission.id.in_(ids)).all() if ids else []
    for c in rows:
        if action == "read":
            c.is_read = True
        elif action == "unread":
            c.is_read = False
        elif action == "archive":
            c.is_archived, c.archived_at, c.is_read = True, datetime.utcnow(), True
        elif action == "unarchive":
            c.is_archived, c.archived_at = False, None
        elif action == "delete":
            activity.log(
                "contact_submission.delete",
                entity_type="contact_submission",
                entity_id=c.id,
                summary=f"Deleted contact message from {c.name} <{c.email}>",
            )
            db.session.delete(c)
    db.session.commit()
    verb = {
        "read": "Marked read",
        "unread": "Marked unread",
        "archive": "Archived",
        "unarchive": "Restored",
        "delete": "Deleted",
    }.get(action)
    if verb and rows:
        flash(f"{verb}: {len(rows)} message{'' if len(rows) == 1 else 's'}.", "success")
    return redirect(_safe_referrer() or url_for("main.contact_form"))

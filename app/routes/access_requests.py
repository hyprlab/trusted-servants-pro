# SPDX-License-Identifier: AGPL-3.0-or-later
"""The public request-access form and its role options."""

from datetime import datetime, timedelta

from flask import current_app, flash, redirect, request, url_for

from .. import alerts
from ..models import AccessRequest, User, db
from .core import _get_site_setting, public_bp

# --- Access requests ---

ACCESS_ROLE_OPTIONS = [
    "Intergroup Member",
    "Zoom Tech",
    "Meeting GSR",
    "Meeting Secretary",
    "Meeting Chair",
    "Other",
]


@public_bp.app_context_processor
def _inject_access_roles():
    """The Request Access form's roles, for the sign-in page and the
    public site's popup (frontend/_request_access_modal.html)."""
    return {"ACCESS_ROLE_OPTIONS": ACCESS_ROLE_OPTIONS}


@public_bp.route("/request-access", methods=["POST"])
def request_access_submit():
    import json

    from flask import jsonify as _jsonify

    from ..mail import send_mail

    name = (request.form.get("name") or "").strip()[:200]
    phone = (request.form.get("phone") or "").strip()[:64]
    email = (request.form.get("email") or "").strip()[:255]
    roles = [r for r in request.form.getlist("roles") if r in ACCESS_ROLE_OPTIONS]
    meeting_name = (request.form.get("meeting_name") or "").strip()[:200] or None
    message = (request.form.get("message") or "").strip()[:2000] or None

    wants_json = (
        request.headers.get("X-Requested-With") == "fetch"
        or request.accept_mimetypes.best == "application/json"
    )
    # One reply for every requester, whether or not the email already has an
    # account, so the form can't reveal who has one (see below).
    thanks = "Thanks, your request has been submitted. Watch your email for next steps."

    # The form is on the public site too (frontend/_request_access_modal
    # .html), so it has the public forms' guards. A filled honeypot is a
    # bot: answer as if it worked, write nothing, send nothing.
    if (request.form.get("website") or "").strip():
        if wants_json:
            return _jsonify(ok=True, emailed=True, error=None)
        flash(thanks, "success")
        return redirect(url_for("auth.login"))

    def _refuse(msg):
        if wants_json:
            return _jsonify(ok=False, error=msg), 400
        flash(msg, "danger")
        return redirect(url_for("auth.login"))

    if not name or not phone or not email or not roles:
        return _refuse("Name, phone, email, and at least one role are required.")
    if "@" not in email or "." not in email.split("@", 1)[-1]:
        return _refuse("That email address doesn't look right. Check it and try again.")

    s = _get_site_setting()
    if s.turnstile_enabled:
        from ..auth import _verify_turnstile

        ok, err = _verify_turnstile(s, request.form.get("cf-turnstile-response", ""), request.remote_addr)
        if not ok:
            return _refuse(err or "The security check failed. Please try again.")

    from sqlalchemy import func as _func

    from ..frontend import _client_ip

    ip = (_client_ip() or "")[:64] or None
    # An email that already has an account: the request is still saved (they
    # may want more access) and tagged with the account, and the account's
    # inbox gets its username, a sign-in link and a reset link. The visitor
    # sees the same reply either way.
    # A second post of the same request (a double click, a resend after a
    # slow reply) saves and emails nothing more.
    if AccessRequest.query.filter(
        _func.lower(AccessRequest.email) == email.lower(),
        AccessRequest.roles_json == json.dumps(roles),
        AccessRequest.meeting_name.is_(meeting_name)
        if meeting_name is None
        else AccessRequest.meeting_name == meeting_name,
        AccessRequest.message.is_(message) if message is None else AccessRequest.message == message,
        AccessRequest.created_at >= datetime.utcnow() - timedelta(minutes=10),
    ).first():
        if wants_json:
            return _jsonify(ok=True, emailed=True, error=None)
        flash(thanks, "success")
        return redirect(url_for("auth.login"))

    existing = User.query.filter(_func.lower(User.email) == email.lower()).first()
    if existing:
        from ..auth import ROLE_LABELS

        existing_desc = f"{existing.username} ({ROLE_LABELS.get(existing.role, existing.role)})"
    req = AccessRequest(
        name=name,
        phone=phone,
        email=email,
        roles_json=json.dumps(roles),
        meeting_name=meeting_name,
        message=message,
        ip_address=ip,
        existing_user_id=existing.id if existing else None,
    )
    db.session.add(req)
    db.session.commit()

    if existing:
        from ..auth import send_existing_account_help

        try:
            ok, err = send_existing_account_help(existing, ip)
        except Exception as e:  # noqa: BLE001 — never surface to the visitor
            db.session.rollback()
            ok, err = False, str(e)
        if not ok:
            current_app.logger.warning(
                "Existing-account help email not sent for user_id=%s: %s", existing.id, err
            )

    mail_error = None
    recipients = alerts.recipients(s, "access")
    if s.mail_ready() and recipients:
        lines = [
            "A new access request has been submitted to Trusted Servants Pro.",
            "",
            f"Name:    {name}",
            f"Phone:   {phone}",
            f"Email:   {email}",
            f"Roles:   {', '.join(roles)}",
        ]
        if meeting_name:
            lines.append(f"Meeting: {meeting_name}")
        if message:
            lines += ["", "Message:", message]
        if existing:
            lines += [
                "",
                f"This email already belongs to the account {existing_desc}. "
                "They've been emailed their username and a sign-in link.",
            ]
        # Branded HTML twin — same style as every other form email.
        from ..frontend import _branded_field, _render_branded_email

        try:
            review_url = url_for("main.watchtower_request", rid=req.id, _external=True)
        except Exception:  # noqa: BLE001
            review_url = None
        lines += [
            "",
            f"Review: {review_url}"
            if review_url
            else "Review pending requests in TS Pro admin under Access Requests.",
        ]
        body_html = _render_branded_email(
            s,
            title=f"Access request from {name}",
            intro=(
                f"This email already belongs to the account {existing_desc}. They've "
                "been emailed their username and a sign-in link, so you only need to "
                "act if they're asking for different access."
                if existing
                else "It's awaiting your review and isn't active yet."
            ),
            fields=[
                _branded_field("Existing account", existing_desc if existing else None),
                _branded_field("Name", name),
                _branded_field("Phone", phone, "phone"),
                _branded_field("Email", email, "email"),
                _branded_field("Roles", ", ".join(roles)),
                _branded_field("Meeting", meeting_name),
                _branded_field("Message", message),
            ],
            cta_url=review_url,
            cta_label="Review this request",
        )
        ok, err = send_mail(s, recipients, f"Access request: {name}", "\n".join(lines), body_html=body_html)
        if not ok:
            mail_error = err

    if wants_json:
        return _jsonify(ok=True, emailed=mail_error is None, error=mail_error)
    flash(thanks, "success")
    return redirect(url_for("auth.login"))

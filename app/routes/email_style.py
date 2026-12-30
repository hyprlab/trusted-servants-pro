# SPDX-License-Identifier: AGPL-3.0-or-later
"""Website > Email style: which look (app/email_styles.py) the emails have
while a website is on, with a preview of each."""

from flask import flash, g, make_response, redirect, render_template, request, url_for

from .. import email_styles
from ..models import db
from .core import _get_site_setting, admin_required, bp

# What the preview shows: a message to a person, and a form's entry to an admin.
SAMPLES = {
    "message": {
        "title": "Reset your password",
        "intro": "Hello Alex, someone requested a password reset for your account. If that was you, use the "
        "button below to choose a new password.",
        "buttons": [{"url": "#", "label": "Choose a new password"}],
        "meta_text": "If you didn't request this, you can safely ignore this email.",
    },
    "entry": {
        "title": "New event submission",
        "submitted": "Jun 15, 2027 · 9:51 AM EDT",
        "fields": [
            {"label": "Name", "value": "Alex R."},
            {"label": "Email", "value": "alex@example.org", "type": "email"},
            {"label": "Event", "value": "Summer picnic and speaker meeting"},
            {"label": "Days", "options": [{"text": "Saturday"}, {"text": "Sunday"}]},
        ],
        "buttons": [
            {"url": "#", "label": "Approve"},
            {"url": "#", "label": "Edit", "style": "secondary"},
            {"url": "#", "label": "Reject", "style": "danger"},
        ],
    },
}


@bp.route("/frontend/email-style")
@admin_required
def frontend_email_style():
    s = _get_site_setting()
    return render_template(
        "frontend_email_style.html",
        site=s,
        styles=[(key, name, email_styles.look(s, key)) for key, name in email_styles.styles(s).items()],
        chosen=email_styles.chosen(s),
    )


@bp.route("/frontend/email-style/preview")
@admin_required
def frontend_email_style_preview():
    """An example email in one of the styles, as mail apps show it."""
    from ..frontend import _render_branded_email

    s, key = _get_site_setting(), request.args.get("style", "")
    samples = s.website.email_samples or SAMPLES
    g.email_preview = True
    html = _render_branded_email(
        s,
        **samples.get(request.args.get("sample"), samples["message"]),
        style=key if key in email_styles.styles(s) else "",
    )
    response = make_response(html or "")
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.route("/frontend/email-style/save", methods=["POST"])
@admin_required
def frontend_email_style_save():
    s, key = _get_site_setting(), request.form.get("email_style", "")
    if key not in email_styles.styles(s):
        flash("Choose a style first", "danger")
        return redirect(url_for("main.frontend_email_style"))
    email_styles.choose(s, key)
    db.session.commit()
    flash("Email style saved", "success")
    return redirect(url_for("main.frontend_email_style"))

# SPDX-License-Identifier: AGPL-3.0-or-later
"""The email about renewals that are due soon.

The backup scheduler's thread calls ``check`` once a minute, so one worker
does it. A renewal is in an email twice: when it comes within its number of
days, and on the day itself unless it was renewed. ``reminded_on`` is the
last time; a later date starts over by itself."""

import logging
import time
from datetime import timedelta

from flask import render_template, url_for

from .. import alerts
from ..models import SiteSetting, db
from . import due

logger = logging.getLogger(__name__)

CHECK_SECONDS = 30 * 60  # also the wait before an email that failed is tried again
MORNING = 8  # no email in the middle of the night


def is_news(renewal, now):
    last, first = renewal.reminded_on, renewal.due_on - timedelta(days=renewal.remind_days)
    return last is None or last < first or last < renewal.due_on <= now


def _send(site, renewals, now):
    from ..frontend import _render_branded_email
    from ..mail import send_mail

    recipients = alerts.recipients(site, "renewals")
    if not recipients:
        return False
    # Without a site URL there is no address to link to: nobody asked for a page.
    base = (site.site_url or "").strip().rstrip("/")
    link = base + url_for("main.runbook_renewals") if base else None
    one = renewals[0]
    subject = (
        f"{one.name}: due {due.in_days(one.due_on, now)}"
        if len(renewals) == 1
        else f"{len(renewals)} renewals are due soon"
    )
    rows = [
        {
            "label": r.name,
            "value": f"{r.due_on:%B} {r.due_on.day}, {r.due_on.year} ({due.in_days(r.due_on, now)})"
            + (f", {r.cost}" if r.cost else ""),
        }
        for r in renewals
    ]
    note = "Admins choose who gets this email in Settings > Email Alerts."
    html = _render_branded_email(
        site,
        title=subject,
        intro="From the run book. Mark each one as renewed once it is done.",
        fields=rows,
        cta_url=link,
        cta_label="Open the run book",
        meta_text=note,
    )
    text = render_template("email/renewals.txt", rows=rows, link=link, note=note)
    ok, error = send_mail(site, recipients, subject, text, body_html=html)
    if not ok:
        logger.warning("renewal reminder not sent: %s", error)
    return ok


def remind(site):
    """Email about the renewals that are news today, and note that it was done."""
    now = due.today(site)
    renewals = [r for r in due.due_renewals(now) if is_news(r, now)]
    if renewals and _send(site, renewals, now):
        for r in renewals:
            r.reminded_on = now
        db.session.commit()


def check(app):
    """Remind when it is time to; never raises."""
    now = time.monotonic()
    if now < app.config.get("_RENEWALS_CHECK_AT", 0):
        return
    app.config["_RENEWALS_CHECK_AT"] = now + CHECK_SECONDS
    try:
        # A request context, because the email's template globals expect one.
        with app.test_request_context():
            site = SiteSetting.query.first()
            if site and site.runbook_enabled and site.mail_ready() and due.now_in(site).hour >= MORNING:
                remind(site)
    except Exception:
        logger.exception("renewal reminders failed")

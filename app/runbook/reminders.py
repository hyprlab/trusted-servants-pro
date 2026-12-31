# SPDX-License-Identifier: AGPL-3.0-or-later
"""The email about services that renew and cards that expire soon.

The backup scheduler's thread calls ``check`` once a minute, so one worker
does it. Each is in an email twice: when it comes within its number of days,
and on the day itself unless it was renewed. ``reminded_on`` is the
last time; a later date starts over by itself."""

import logging
import time
from datetime import timedelta

from flask import render_template, url_for

from .. import alerts
from ..models import RunbookPayment, SiteSetting, db
from . import due

logger = logging.getLogger(__name__)

CHECK_SECONDS = 30 * 60  # also the wait before an email that failed is tried again
MORNING = 8  # no email in the middle of the night


def is_news(entry, now):
    last, first = entry.reminded_on, entry.due_on - timedelta(days=entry.remind_days)
    return last is None or last < first or last < entry.due_on <= now


def _row(entry, now):
    """A line of the email. A card says what it pays for, a service what it
    costs and what it is paid with."""
    day, card = entry.due_on, isinstance(entry, RunbookPayment)
    more = [s.name for s in entry.services] if card else [entry.cost, entry.payment and entry.payment.name]
    when = f"{day:%B} {day.day}, {day.year} ({due.expires(entry, now) if card else due.in_days(day, now)})"
    return {
        "label": entry.name,
        "value": ", ".join(filter(None, [when, *more])),
    }


def _send(site, entries, now):
    from ..frontend import _render_branded_email
    from ..mail import send_mail

    recipients = alerts.recipients(site, "renewals")
    if not recipients:
        return False
    # Without a site URL there is no address to link to: nobody asked for a page.
    base = (site.site_url or "").strip().rstrip("/")
    link = base + url_for("main.runbook_attention") if base else None
    one, cards = entries[0], [e for e in entries if isinstance(e, RunbookPayment)]
    subject = (
        f"{one.name}: {due.expires(one, now) if cards else 'due ' + due.in_days(one.due_on, now)}"
        if len(entries) == 1
        else f"{len(entries)} run book reminders"
    )
    rows = [_row(entry, now) for entry in entries]
    todo = " ".join(
        filter(
            None,
            [
                len(cards) < len(entries) and "Mark each service as renewed once it is done.",
                cards and "Enter the new expiration date once a card is replaced.",
            ],
        )
    )
    note = "Admins choose who gets this email in Settings > Email Alerts."
    html = _render_branded_email(
        site,
        title=subject,
        intro=f"From the run book. {todo}",
        fields=rows,
        cta_url=link,
        cta_label="Open the run book",
        meta_text=note,
    )
    text = render_template("email/renewals.txt", rows=rows, todo=todo, link=link, note=note)
    ok, error = send_mail(site, recipients, subject, text, body_html=html)
    if not ok:
        logger.warning("run book reminder not sent: %s", error)
    return ok


def remind(site):
    """Email about the services and cards that are news today, and note that it
    was done."""
    now = due.today(site)
    entries = [e for e in (*due.due_services(now), *due.expiring_cards(now)) if is_news(e, now)]
    if entries and _send(site, entries, now):
        for entry in entries:
            entry.reminded_on = now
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
        logger.exception("service reminders failed")

# SPDX-License-Identifier: AGPL-3.0-or-later
"""The email to admins when storage is nearly full.

The backup scheduler's thread calls ``check`` once a minute, so one worker
does it. A disk is reported once, when it reaches ALERT_AT, and again only
after it has been below CLEAR_BELOW: usage that hovers around the line (a
backup archive that comes and goes) sends one email, not one a night."""

import logging
import time

from flask import render_template, url_for

from . import diskcheck
from .models import SiteSetting, User, db

logger = logging.getLogger(__name__)

ALERT_AT = diskcheck.WARN_THRESHOLD  # when the banner shows too
CLEAR_BELOW = 0.80
CHECK_SECONDS = 15 * 60  # also the wait before an email that failed is tried again


def _sent_for(site):
    return {label for label in (site.storage_alert_sent or "").split(",") if label}


def _remember(site, labels):
    """Store which disks have been reported, if that changed."""
    if labels != _sent_for(site):
        site.storage_alert_sent = ",".join(sorted(labels)) or None
        db.session.commit()


def _send(site, disks):
    """Email every active admin about ``disks``; True once it is sent."""
    from .frontend import _render_branded_email
    from .mail import send_mail

    admins = [u.email for u in User.query.filter_by(role="admin", disabled=False) if u.email]
    if not admins:
        return False
    # Without a site URL there is no address to link to: nobody asked for a page.
    base = (site.site_url or "").strip().rstrip("/")
    link = base + url_for("main.backups_list") if base else None
    subject = f"Storage is {max(d['percent'] for d in disks)}% full"
    text = render_template("email/storage_alert.txt", disks=disks, link=link)
    html = _render_branded_email(
        site,
        title=subject,
        intro="Free up space before uploads, backups or updates fail.",
        fields=[
            {
                "label": d["label"].capitalize(),
                "value": f"{d['percent']}% full, {d['free_gb']} GB free of {d['total_gb']} GB",
            }
            for d in disks
        ],
        cta_url=link,
        cta_label="Open Backups",
        meta_text="Admins can turn this email off in Settings > Domain / Email.",
    )
    ok, error = send_mail(site, admins, subject, text, body_html=html)
    if not ok:
        logger.warning("storage alert not sent: %s", error)
    return ok


def _check(data_dir):
    site = SiteSetting.query.first()
    if site is None or not site.storage_alert_enabled or not site.mail_ready():
        return
    disks = diskcheck.filesystems(data_dir)
    still_full = _sent_for(site) & {d["label"] for d in disks if d["used"] >= CLEAR_BELOW}
    full = [d for d in disks if d["used"] >= ALERT_AT and d["label"] not in still_full]
    # Stored before sending: if a full disk refuses the write, the email
    # would otherwise go out again at every check.
    _remember(site, still_full | {d["label"] for d in full})
    if full and not _send(site, full):
        _remember(site, still_full)


def check(app):
    """Look at the disks when it is time to; never raises."""
    now = time.monotonic()
    if now < app.config.get("_STORAGE_CHECK_AT", 0):
        return
    app.config["_STORAGE_CHECK_AT"] = now + CHECK_SECONDS
    try:
        # A request context, because the email's template globals expect one.
        with app.test_request_context():
            _check(app.config.get("DATA_DIR"))
    except Exception:
        logger.exception("storage alert check failed")

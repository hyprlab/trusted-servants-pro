# SPDX-License-Identifier: AGPL-3.0-or-later
"""The main blueprint's request hooks: the template globals every admin
page gets, the site alert bars, the attention counts and the guard that
closes frontend admin routes while the frontend is off."""

from flask import current_app, flash, redirect, request, url_for
from flask_login import current_user

from .. import attention, websites
from ..models import (
    DAYS_OF_WEEK,
    FILE_CATEGORIES,
    FrontendSyncPeer,
    NavLink,
    SiteSetting,
)
from .core import bp
from .zoom import _get_otp_email

CATEGORY_LABELS = {
    "readings": "Readings",
    "scripts": "Scripts",
    "external_links": "External Links",
    "videos": "Videos",
    "images": "Images",
    "documents": "Documents",
}


# The alert bar (Settings > Alert bar): where it can show, and its tones.
ALERT_PLACES = (
    ("dashboard", "Dashboard", "Above the dashboard's widgets."),
    ("top", "Above the top bar", "Across the top of every page."),
    ("sidebar", "Sidebar footer", "At the foot of the sidebar, above the logo."),
)
ALERT_TONES = (
    ("info", "Information", "info"),
    ("success", "Good news", "check-circle"),
    ("warning", "Warning", "alert-triangle"),
    ("danger", "Urgent", "alert-circle"),
)


def _site_alert(site):
    """The alert bar to show the signed-in user now, or None: turned on,
    with a message, at least one place, and not past its end."""
    if not (site and site.alert_enabled and (site.alert_message or "").strip()):
        return None
    places = [
        p for p in (site.alert_places or "").split(",") if p in dict((k, 1) for k, _l, _h in ALERT_PLACES)
    ]
    if not places:
        return None
    if site.alert_until:
        from ..timezone import now_local_naive

        if now_local_naive(site) >= site.alert_until:
            return None
    tone = site.alert_tone if site.alert_tone in dict((k, 1) for k, _l, _i in ALERT_TONES) else "info"
    details = (site.alert_details or "").strip() if site.alert_details_enabled else ""
    return {
        "message": site.alert_message.strip(),
        "tone": tone,
        "places": places,
        "icon": dict((k, i) for k, _l, i in ALERT_TONES)[tone],
        "title": (site.alert_title or "").strip() or dict((k, name) for k, name, _i in ALERT_TONES)[tone],
        "details": details,
        "posted": site.alert_posted_at if site.alert_show_posted else None,
        "dismissible": bool(site.alert_dismissible),
        "version": site.alert_version or 0,
    }


def _or(fallback, value, *args):
    """A template global, or ``fallback`` when its query fails: an admin page
    still opens with an older or busy database."""
    try:
        return value(*args)
    except Exception:  # noqa: BLE001
        return fallback


def _disk_warning():
    """The low-disk banner, for admins only. Cheap (cached statvfs); see
    app/diskcheck.py for the threshold and the log throttle."""
    from ..diskcheck import disk_warning

    if not (current_user.is_authenticated and current_user.is_admin()):
        return None
    return disk_warning(current_app.config.get("DATA_DIR"))


@bp.app_context_processor
def inject_globals():
    site = _or(None, SiteSetting.query.first)
    nav_links = _or([], NavLink.query.order_by(NavLink.position, NavLink.id).all)
    counts = attention.counts()
    otp = _or(None, _get_otp_email)
    fe_sync_peer = _or(None, FrontendSyncPeer.query.first)
    site_alert = _or(None, _site_alert, site) if current_user.is_authenticated else None
    return {
        "CATEGORY_LABELS": CATEGORY_LABELS,
        "FILE_CATEGORIES": FILE_CATEGORIES,
        "DAYS_OF_WEEK": DAYS_OF_WEEK,
        "site": site,
        "website": websites.of(site),
        "nav_links": nav_links,
        "fe_sync_peer": fe_sync_peer,
        "pending_access_count": counts["pending_access"],
        "unread_contact_count": counts["unread_contact"],
        "locked_accounts_count": counts["locked_accounts"],
        "pending_posts_count": counts["pending_posts"],
        "pending_stories_count": counts["pending_stories"],
        "pending_recovery_contacts_count": counts["pending_recovery_contacts"],
        "runbook_due_count": counts["runbook_due"],
        "recovery_contacts_abuse_count": counts["recovery_contacts_abuse"],
        "website_counts": {key: counts[key] for w in websites.added() for key in w.counts},
        "notifications_count": counts["notifications"],
        "otp": otp,
        "disk_warning": _or(None, _disk_warning),
        "site_alert": site_alert,
        "ALERT_PLACES": ALERT_PLACES,
        "ALERT_TONES": ALERT_TONES,
    }


@bp.before_request
def _guard_frontend_module():
    """Keep the website admin to the website that is on. With the website
    off, its addresses (/tspro/frontend/* and a module's own) lead to the
    dashboard; with one on, the others' screens lead to its overview. The
    switch itself stays reachable, to turn a website back on."""
    from ..fe_admin_nav import FELLOWSHIP_ONLY
    from ..site_kind import overview_endpoint

    owner = next(
        (w for w in websites.added() if w.admin_path and request.path.startswith(w.admin_path)), None
    )
    if not (owner or request.path.startswith("/tspro/frontend")):
        return None
    if request.endpoint == "main.frontend_module_toggle":
        return None
    try:
        s = SiteSetting.query.first()
    except Exception:
        return None
    if s is None:
        return None
    if s.frontend_module_enabled:
        others = request.endpoint in FELLOWSHIP_ONLY and not s.website.is_built_in
        wrong = owner not in (None, s.website) or others
        return redirect(url_for(overview_endpoint(s))) if wrong else None
    if getattr(current_user, "is_authenticated", False):
        flash("The website is turned off. Turn it on in Settings → Modules.", "warning")
    return redirect(url_for("main.index"))

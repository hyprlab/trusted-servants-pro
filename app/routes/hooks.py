# SPDX-License-Identifier: AGPL-3.0-or-later
"""The main blueprint's request hooks: the template globals every admin
page gets, the site alert bars, the attention counts and the guard that
closes frontend admin routes while the frontend is off."""

from flask import current_app, flash, redirect, request, url_for
from flask_login import current_user

from ..models import (
    DAYS_OF_WEEK,
    FILE_CATEGORIES,
    AccessRequest,
    BackupTarget,
    ContactSubmission,
    NavLink,
    Post,
    RecoveryContact,
    SiteSetting,
    Story,
    db,
)
from .core import bp
from .dashboard import _forms_widget_data
from .zoom import _get_otp_email

CATEGORY_LABELS = {
    "readings": "Readings",
    "scripts": "Scripts",
    "external_links": "External Links",
    "videos": "Videos",
    "images": "Images",
    "documents": "Documents",
}


def _attention_counts(*, include_dashboard=False):
    """Every live "needs attention" count for the current user, keyed by
    the same ``data-live-chip`` keys the templates use.

    Single source of truth for the attention chips: ``inject_globals``
    calls this to seed the initial render and the ``/_live/counts``
    poller calls it to refresh them in place, so a chip's polled value
    can never drift from what the page first rendered. Every value
    defaults to 0 and is role-gated exactly like the rendered chip, so
    a user only ever gets counts for sections they can act on.

    ``include_dashboard`` adds the two dashboard-only widget chips
    (failed off-site backups, forms awaiting action). Off by default so
    the per-request context processor stays lean — the poller turns it
    on only when the dashboard grid is actually on screen."""
    counts = {
        "pending_access": 0,
        "unread_contact": 0,
        "locked_accounts": 0,
        "pending_posts": 0,
        "pending_stories": 0,
        "pending_recovery_contacts": 0,
        "recovery_contacts_abuse": 0,
        "notifications": 0,
    }
    if include_dashboard:
        counts["backups_failed"] = 0
        counts["forms_attention"] = 0
    if not getattr(current_user, "is_authenticated", False):
        return counts
    try:
        site = SiteSetting.query.first()
    except Exception:
        site = None
    is_admin = getattr(current_user, "is_admin", lambda: False)
    can_edit = getattr(current_user, "can_edit", lambda: False)
    try:
        if is_admin():
            counts["pending_access"] = AccessRequest.query.filter_by(
                status="pending", is_archived=False
            ).count()
            counts["unread_contact"] = ContactSubmission.query.filter_by(
                is_read=False, is_archived=False
            ).count()
            try:
                from ..auth import currently_locked_usernames

                counts["locked_accounts"] = len(currently_locked_usernames())
            except Exception:
                pass
            try:
                from .. import watchtower as _wt

                counts["recovery_contacts_abuse"] = _wt.recovery_contact_abuse_count()
            except Exception:
                pass
        # Editor-visible submission chips, each gated by its module toggle.
        if can_edit() and site and getattr(site, "posts_enabled", False):
            counts["pending_posts"] = Post.query.filter(
                Post.is_pending_review.is_(True), Post.is_archived.is_(False)
            ).count()
        if can_edit() and site and getattr(site, "stories_enabled", False):
            counts["pending_stories"] = Story.query.filter(
                Story.is_pending_review.is_(True), Story.is_archived.is_(False)
            ).count()
        if site and getattr(site, "recovery_contacts_enabled", False):
            from ..permissions import user_meets_role

            if user_meets_role(
                current_user, getattr(site, "recovery_contacts_required_role", "admin") or "admin"
            ):
                counts["pending_recovery_contacts"] = RecoveryContact.query.filter_by(approved=False).count()
    except Exception:
        # Any DB hiccup leaves the safe all-zero seed in place.
        for k in (
            "pending_access",
            "unread_contact",
            "locked_accounts",
            "pending_posts",
            "pending_stories",
            "pending_recovery_contacts",
            "recovery_contacts_abuse",
        ):
            counts[k] = 0
    try:
        from .. import notifications as _notif

        counts["notifications"] = _notif.unread_count(current_user)
    except Exception:
        counts["notifications"] = 0
    # Per-form inbox counts (un-archived submissions) for the Forms-section
    # number chips, keyed ``form_submissions_<id>``. Role-gated exactly like
    # the sidebar items: admins see every form; other roles only forms whose
    # ``submission_roles_csv`` grants them. Always computed (not dashboard-
    # gated) so the chips poll-update on every page.
    try:
        from sqlalchemy import func as _func

        from ..models import CustomForm, FormSubmission

        _forms = CustomForm.query.all()
        _allowed_ids = {
            cf.id for cf in _forms if is_admin() or (current_user.role in cf.submission_role_set())
        }
        if _allowed_ids:
            for fid, n in (
                db.session.query(FormSubmission.form_id, _func.count())
                .filter(
                    FormSubmission.is_archived.is_(False),
                    FormSubmission.is_seen.is_(False),
                    FormSubmission.form_id.in_(_allowed_ids),
                )
                .group_by(FormSubmission.form_id)
                .all()
            ):
                counts[f"form_submissions_{fid}"] = n
        # Seed the rest to 0 so the poller can re-hide an emptied inbox.
        for fid in _allowed_ids:
            counts.setdefault(f"form_submissions_{fid}", 0)
    except Exception:
        pass
    if include_dashboard and is_admin():
        try:
            counts["backups_failed"] = sum(1 for t in BackupTarget.query.all() if t.last_status == "failed")
        except Exception:
            pass
        try:
            _rows, _attn, _total = _forms_widget_data()
            counts["forms_attention"] = _attn
        except Exception:
            pass
    return counts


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
        "title": (site.alert_title or "").strip() or dict((k, l) for k, l, _i in ALERT_TONES)[tone],
        "details": details,
        "posted": site.alert_posted_at if site.alert_show_posted else None,
        "dismissible": bool(site.alert_dismissible),
        "version": site.alert_version or 0,
    }


@bp.app_context_processor
def inject_globals():
    try:
        site = SiteSetting.query.first()
    except Exception:
        site = None
    try:
        nav_links = NavLink.query.order_by(NavLink.position, NavLink.id).all()
    except Exception:
        nav_links = []
    # All "needs attention" counts come from one shared helper so the
    # chips' initial render here and their live ``/_live/counts`` refresh
    # can never disagree. See _attention_counts() for the role gating.
    _counts = _attention_counts()
    pending_access_count = _counts["pending_access"]
    unread_contact_count = _counts["unread_contact"]
    locked_accounts_count = _counts["locked_accounts"]
    pending_posts_count = _counts["pending_posts"]
    pending_stories_count = _counts["pending_stories"]
    pending_recovery_contacts_count = _counts["pending_recovery_contacts"]
    recovery_contacts_abuse_count = _counts["recovery_contacts_abuse"]
    notifications_count = _counts["notifications"]
    try:
        otp = _get_otp_email()
    except Exception:
        otp = None
    # Low-disk warning banner — admin-only. Cheap (cached statvfs); surfaces
    # before a full disk breaks backups, uploads, or image pulls. See
    # app/diskcheck.py for the threshold + caching/log-throttle behaviour.
    disk_warning = None
    try:
        if current_user.is_authenticated and current_user.is_admin():
            from ..diskcheck import disk_warning as _disk_warning

            disk_warning = _disk_warning(current_app.config.get("DATA_DIR"))
    except Exception:
        disk_warning = None
    try:
        from ..models import FrontendSyncPeer

        fe_sync_peer = FrontendSyncPeer.query.first()
    except Exception:
        fe_sync_peer = None
    try:
        site_alert = _site_alert(site) if current_user.is_authenticated else None
    except Exception:
        site_alert = None
    return {
        "CATEGORY_LABELS": CATEGORY_LABELS,
        "FILE_CATEGORIES": FILE_CATEGORIES,
        "DAYS_OF_WEEK": DAYS_OF_WEEK,
        "site": site,
        "nav_links": nav_links,
        "fe_sync_peer": fe_sync_peer,
        "pending_access_count": pending_access_count,
        "unread_contact_count": unread_contact_count,
        "locked_accounts_count": locked_accounts_count,
        "pending_posts_count": pending_posts_count,
        "pending_stories_count": pending_stories_count,
        "pending_recovery_contacts_count": pending_recovery_contacts_count,
        "recovery_contacts_abuse_count": recovery_contacts_abuse_count,
        "notifications_count": notifications_count,
        "otp": otp,
        "disk_warning": disk_warning,
        "site_alert": site_alert,
        "ALERT_PLACES": ALERT_PLACES,
        "ALERT_TONES": ALERT_TONES,
    }


@bp.before_request
def _guard_frontend_module():
    """When the Web Frontend module is disabled, block the /tspro/frontend/*
    editor routes so they can't be reached by URL. The settings-modal toggle
    (and its handler) stay reachable because they live under /tspro/site/*."""
    if not request.path.startswith("/tspro/frontend"):
        return None
    # The module-enable toggle handler itself must always be reachable so an
    # admin can turn the module back on. Everything else is gated.
    if request.endpoint == "main.frontend_module_toggle":
        return None
    try:
        s = SiteSetting.query.first()
    except Exception:
        return None
    if s is None or getattr(s, "frontend_module_enabled", True):
        return None
    if getattr(current_user, "is_authenticated", False):
        flash("Web Frontend module is disabled. Enable it in Settings → Web Frontend.", "warning")
    return redirect(url_for("main.index"))

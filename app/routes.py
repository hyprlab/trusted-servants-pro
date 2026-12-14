# SPDX-License-Identifier: AGPL-3.0-or-later
import hashlib
import json
import os
import re
import time
import uuid
from functools import wraps
from flask import (Blueprint, render_template, redirect, url_for, request,
                   flash, send_from_directory, abort, current_app, jsonify, session,
                   get_flashed_messages, g)
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
from .models import (db, User, Meeting, MeetingFile, MeetingSchedule, MeetingScheduleChange, MeetingLibrary, CustomIcon, CustomFont, CustomLayout, FrontendHeroButton,
                     Post, Story, BlogPost, BlogCategory, BlogTag,
                     ZoomAccount, ZoomOtpEmail, Location, Library, LibraryItem,
                     LibraryCategory, MediaItem, NavLink, SiteSetting,
                     IntergroupAccount, IntergroupOfficer, AccessRequest, ContactSubmission, ContactReply, RecoveryContact, log_recovery_contact, PasswordResetToken,
                     FrontendNavItem, UrlRedirect, EntitySlugHistory, Page,
                     FrontendNavColumn, FrontendNavLink, FILE_CATEGORIES,
                     DAYS_OF_WEEK, INTERGROUP_LIBRARY_NAMES,
                     BackupTarget, BackupRun, BACKUP_KINDS,
                     TrustedServantSubscriber, TrustedServantBlast,
                     CustomForm, FormSubmission)

INTERGROUP_DEFAULT_ACCOUNTS = [
    ('Chair', 'chair@dccma.com'),
    ('Secretary', 'secretary@dccma.com'),
    ('Treasurer', 'treasurer@dccma.com'),
    ('Activities Chair', 'activities@dccma.com'),
    ('H&I Chair', 'hni@dccma.com'),
    ('Literature Chair', 'literature@dccma.com'),
    ('Public Information Chair', 'public@dccma.com'),
    ('General Inbox', 'info@dccma.com'),
]


def _seed_intergroup_defaults(s):
    changed = False
    if IntergroupAccount.query.count() == 0:
        for i, (role, email) in enumerate(INTERGROUP_DEFAULT_ACCOUNTS):
            db.session.add(IntergroupAccount(role=role, email=email, position=i))
        changed = True
    if not s.ig_webmail_url:
        s.ig_webmail_url = "https://webmail.dccma.com"; changed = True
    if not s.ig_incoming_host:
        s.ig_incoming_host = "imap.dreamhost.com"; changed = True
    if not s.ig_incoming_port:
        s.ig_incoming_port = "IMAP Port 993"; changed = True
    if not s.ig_outgoing_host:
        s.ig_outgoing_host = "smtp.dreamhost.com"; changed = True
    if not s.ig_outgoing_port:
        s.ig_outgoing_port = "SMTP Port 465"; changed = True
    if not s.ig_setup_notes:
        s.ig_setup_notes = (
            "Use your entire email address for User Name, e.g. username@example.com\n"
            "Security settings: select SSL/TLS as 'Security Type' and use Normal Password for 'Authentication'."
        ); changed = True
    if changed:
        db.session.commit()


def _get_site_setting():
    s = SiteSetting.query.first()
    if not s:
        s = SiteSetting()
        db.session.add(s)
        db.session.commit()
    return s


def _dynbg_config_from_form(form, config_field):
    """Extract the full dynbg config (overlay + 3 colours + scope +
    noise size/intensity + randomize) from a form submission and
    return the JSON string to persist in the matching `<config_field>`
    column.

    The shared dynbg picker macro emits these hidden inputs alongside
    its base-key input:
      <config_field>__overlay
      <config_field>__c1 / __c2 / __c3
      <config_field>__scope
      <config_field>__noise_size
      <config_field>__noise_intensity
      <config_field>__randomize_colors
      <config_field>__randomize_positions
    Each value flows through ``dynbg.encode_config`` (catalog +
    regex + numeric range gates). Returns None when nothing was set
    so the column stores NULL rather than an empty `{}` blob.
    """
    from . import dynbg as _dynbg
    import json as _json
    # The base-key field is the config_field minus the `_config_json`
    # suffix (e.g. bg_dynbg_config_json → bg_dynamic_key). Used to scope
    # per-preset knob validation. Falls back to a couple of known names.
    _preset_key = (form.get("bg_dynamic_key")
                   or form.get(config_field.replace("_dynbg_config_json", "_dynamic_key"))
                   or None)
    # Per-preset knobs arrive as one JSON blob (dot size/gap, line
    # angle/thickness, …). Parse defensively — a tampered / malformed
    # value collapses to {} and encode_config drops it.
    _knobs_raw = form.get(f"{config_field}__knobs")
    try:
        _knobs = _json.loads(_knobs_raw) if _knobs_raw else None
        if not isinstance(_knobs, dict):
            _knobs = None
    except (ValueError, TypeError):
        _knobs = None
    cfg = _dynbg.encode_config(
        # Per-mode block (light/dark colours, randomise-colours,
        # saturation, intensity, texture) arrives as one JSON blob like
        # knobs; encode_config normalises + default-drops it.
        modes=form.get(f"{config_field}__modes"),
        randomize_positions=form.get(f"{config_field}__randomize_positions") == "1",
        # Animation is opt-out — only the explicit "1" disables motion.
        # encode_config drops the field entirely when animate=True so
        # the JSON stays minimal for the common case.
        animate=False if form.get(f"{config_field}__animate_off") == "1" else True,
        # Per-preset knobs, validated + default-dropped against the
        # active preset's spec inside encode_config.
        knobs=_knobs, preset_key=_preset_key,
        # Legacy single-mode inputs still accepted on the off-chance an
        # older form posts them — encode_config expands them into both
        # modes when no `__modes` blob is present.
        overlay_key=form.get(f"{config_field}__overlay"),
        colors=[form.get(f"{config_field}__c{i}") for i in (1, 2, 3)],
        scope=form.get(f"{config_field}__scope"),
        noise_size=form.get(f"{config_field}__noise_size"),
        noise_intensity=form.get(f"{config_field}__noise_intensity"),
        randomize_colors=form.get(f"{config_field}__randomize_colors") == "1",
        randomize=form.get(f"{config_field}__randomize") == "1" or None,
    )
    return _json.dumps(cfg) if cfg else None


def _get_otp_email():
    otp = ZoomOtpEmail.query.first()
    if not otp:
        otp = ZoomOtpEmail()
        db.session.add(otp)
        db.session.commit()
    return otp

MEETING_TYPES = ("in_person", "online", "hybrid")
from .crypto import encrypt, decrypt
from . import imgcache
from .safeurl import sanitize_url

# Admin app blueprint: everything mounted under /tspro.
bp = Blueprint("main", __name__, url_prefix="/tspro")

# Truly public routes (served at the root, no auth or lax auth):
# /pub/*, /site-branding/footer-logo, /site-branding/og-image, /request-access.
public_bp = Blueprint("public", __name__)

# Inbound machine-to-machine API served at the *root* (not under /tspro):
# the paired TS Pro Backup server pushes a remote restore to
# /api/v1/restore[...]. Mounted at root so the backup server can reach it at
# ``<portal public URL>/api/v1/restore`` without needing to know the console's
# /tspro prefix. CSRF-exempt as a whole in create_app (token-authenticated).
restore_bp = Blueprint("restore_api", __name__)

# Inbound machine-to-machine API for frontend *staging sync*, also at the
# root. A paired sibling install (dev⇄prod) pulls our scoped frontend
# bundle from ``/api/v1/frontend-sync/pull`` or pushes one to
# ``/api/v1/frontend-sync/push``. Shared-secret token auth; CSRF-exempt as a
# whole in create_app. Distinct from restore_bp because the scope is just
# the public frontend (settings/theme/nav/layouts + Pages + assets), never
# the whole database.
frontend_sync_bp = Blueprint("frontend_sync_api", __name__)

CATEGORY_LABELS = {
    "readings": "Readings",
    "scripts": "Scripts",
    "external_links": "External Links",
    "videos": "Videos",
    "images": "Images",
    "documents": "Documents",
}


def _safe_referrer():
    """Return ``request.referrer`` only when it points at our own host.

    Defense-in-depth against an open-redirect class issue: many handlers
    fall back to ``request.referrer`` to bounce the user back where they
    came from after a flash. The Referer header is set by the browser
    and can be steered by an attacker hosting a page that links into a
    protected route — without this validation, a permission-denied flash
    would redirect the victim off to ``https://attacker.example/`` and
    expose them to phishing in the redirected window.

    Same-origin check uses the request's ``host_url`` netloc so a
    visitor coming from ``https://our-site/`` or ``http://our-site:8090/``
    both pass, but ``https://attacker.example/`` fails the netloc
    comparison and we return ``None`` (callers fall through to whatever
    ``url_for(...)`` they intended).
    """
    ref = request.referrer
    if not ref:
        return None
    try:
        from urllib.parse import urlparse
        ref_parsed = urlparse(ref)
        host_parsed = urlparse(request.host_url)
    except Exception:
        return None
    if ref_parsed.scheme not in ("http", "https"):
        return None
    if ref_parsed.netloc != host_parsed.netloc:
        return None
    return ref


def _safe_return_url(raw, fallback_endpoint, **endpoint_kwargs):
    """Resolve a client-supplied return-URL (hidden form field, query
    param) into a safe same-site redirect target. Only plain relative
    paths pass: must start with ``/``, must not start with ``//``
    (protocol-relative), and must not contain a backslash or control
    character (browsers fold ``/\\`` into ``//``, smuggling a host).
    Anything else falls back to ``url_for(fallback_endpoint)``."""
    val = (raw or "").strip()
    if (val.startswith("/") and not val.startswith("//")
            and "\\" not in val
            and not any(ord(c) < 0x20 for c in val)):
        return val
    return url_for(fallback_endpoint, **endpoint_kwargs)


def editor_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if not current_user.can_edit():
            flash("You don't have permission to do that", "danger")
            return redirect(_safe_referrer() or url_for("main.index"))
        return f(*args, **kwargs)
    return wrapper


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if not current_user.is_admin():
            flash("Admins only", "danger")
            return redirect(_safe_referrer() or url_for("main.index"))
        return f(*args, **kwargs)
    return wrapper


def meeting_admin_required(f):
    """Gate for meeting create + delete: admins and Intergroup Members
    only. Editors keep edit/schedule/attach
    authority on existing meetings via ``editor_required`` elsewhere
    but can't provision new entries or remove them."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if not current_user.can_create_meetings():
            flash("You don't have permission to do that", "danger")
            return redirect(_safe_referrer() or url_for("main.index"))
        return f(*args, **kwargs)
    return wrapper


def library_admin_required(f):
    """Gate for library create + metadata edit: admins and Intergroup
    Members only. Editors keep their authority
    to add / edit / delete readings inside existing libraries via
    ``_require_can_edit_library`` elsewhere, but provisioning new
    library entries or renaming / re-describing existing ones is
    held back to the trusted-servant tier."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if not current_user.can_manage_libraries():
            flash("You don't have permission to do that", "danger")
            return redirect(_safe_referrer() or url_for("main.index"))
        return f(*args, **kwargs)
    return wrapper




def _require_can_edit_library(library):
    """Inline gate used by library/reading edit handlers. Routes that
    accept a library or reading-by-id call this after the lookup so the
    permission check can consult the library's name. Restricted
    Intergroup libraries are limited to admins + ``intergroup_member``;
    everything else uses the broad editor gate."""
    if not current_user.is_authenticated:
        return redirect(url_for("auth.login"))
    if not current_user.can_edit_library(library):
        flash("You don't have permission to edit this library", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    return None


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
        "pending_access": 0, "unread_contact": 0, "locked_accounts": 0,
        "pending_posts": 0, "pending_stories": 0,
        "pending_recovery_contacts": 0, "recovery_contacts_abuse": 0,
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
                status="pending", is_archived=False).count()
            counts["unread_contact"] = ContactSubmission.query.filter_by(
                is_read=False, is_archived=False).count()
            try:
                from .auth import currently_locked_usernames
                counts["locked_accounts"] = len(currently_locked_usernames())
            except Exception:
                pass
            try:
                from . import watchtower as _wt
                counts["recovery_contacts_abuse"] = _wt.recovery_contact_abuse_count()
            except Exception:
                pass
        # Editor-visible submission chips, each gated by its module toggle.
        if can_edit() and site and getattr(site, "posts_enabled", False):
            counts["pending_posts"] = Post.query.filter(
                Post.is_pending_review.is_(True),
                Post.is_archived.is_(False)).count()
        if can_edit() and site and getattr(site, "stories_enabled", False):
            counts["pending_stories"] = Story.query.filter(
                Story.is_pending_review.is_(True),
                Story.is_archived.is_(False)).count()
        if site and getattr(site, "recovery_contacts_enabled", False):
            from .permissions import user_meets_role
            if user_meets_role(current_user,
                               getattr(site, "recovery_contacts_required_role", "admin") or "admin"):
                counts["pending_recovery_contacts"] = RecoveryContact.query.filter_by(approved=False).count()
    except Exception:
        # Any DB hiccup leaves the safe all-zero seed in place.
        for k in ("pending_access", "unread_contact", "locked_accounts",
                  "pending_posts", "pending_stories",
                  "pending_recovery_contacts", "recovery_contacts_abuse"):
            counts[k] = 0
    try:
        from . import notifications as _notif
        counts["notifications"] = _notif.unread_count(current_user)
    except Exception:
        counts["notifications"] = 0
    # Per-form inbox counts (un-archived submissions) for the Forms-section
    # number chips, keyed ``form_submissions_<id>``. Role-gated exactly like
    # the sidebar items: admins see every form; other roles only forms whose
    # ``submission_roles_csv`` grants them. Always computed (not dashboard-
    # gated) so the chips poll-update on every page.
    try:
        from .models import CustomForm, FormSubmission
        from sqlalchemy import func as _func
        _forms = CustomForm.query.all()
        _allowed_ids = {cf.id for cf in _forms
                        if is_admin() or (current_user.role in cf.submission_role_set())}
        if _allowed_ids:
            for fid, n in (db.session.query(FormSubmission.form_id, _func.count())
                           .filter(FormSubmission.is_archived.is_(False),
                                   FormSubmission.is_seen.is_(False),
                                   FormSubmission.form_id.in_(_allowed_ids))
                           .group_by(FormSubmission.form_id).all()):
                counts[f"form_submissions_{fid}"] = n
        # Seed the rest to 0 so the poller can re-hide an emptied inbox.
        for fid in _allowed_ids:
            counts.setdefault(f"form_submissions_{fid}", 0)
    except Exception:
        pass
    if include_dashboard and is_admin():
        try:
            counts["backups_failed"] = sum(
                1 for t in BackupTarget.query.all() if t.last_status == "failed")
        except Exception:
            pass
        try:
            _rows, _attn, _total = _forms_widget_data()
            counts["forms_attention"] = _attn
        except Exception:
            pass
    return counts


# The alert bar (Settings > Alert bar): where it can show, and its tones.
ALERT_PLACES = (("dashboard", "Dashboard", "Above the dashboard's widgets."),
                ("top", "Above the top bar", "Across the top of every page."),
                ("sidebar", "Sidebar footer", "At the foot of the sidebar, above the logo."))
ALERT_TONES = (("info", "Information", "info"), ("success", "Good news", "check-circle"),
               ("warning", "Warning", "alert-triangle"), ("danger", "Urgent", "alert-circle"))


def _site_alert(site):
    """The alert bar to show the signed-in user now, or None: turned on,
    with a message, at least one place, and not past its end."""
    if not (site and site.alert_enabled and (site.alert_message or "").strip()):
        return None
    places = [p for p in (site.alert_places or "").split(",") if p in dict((k, 1) for k, _l, _h in ALERT_PLACES)]
    if not places:
        return None
    if site.alert_until:
        from .timezone import now_local_naive
        if now_local_naive(site) >= site.alert_until:
            return None
    tone = site.alert_tone if site.alert_tone in dict((k, 1) for k, _l, _i in ALERT_TONES) else "info"
    details = (site.alert_details or "").strip() if site.alert_details_enabled else ""
    return {"message": site.alert_message.strip(), "tone": tone, "places": places,
            "icon": dict((k, i) for k, _l, i in ALERT_TONES)[tone],
            "title": (site.alert_title or "").strip() or dict((k, l) for k, l, _i in ALERT_TONES)[tone],
            "details": details,
            "posted": site.alert_posted_at if site.alert_show_posted else None,
            "dismissible": bool(site.alert_dismissible), "version": site.alert_version or 0}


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
            from .diskcheck import disk_warning as _disk_warning
            disk_warning = _disk_warning(current_app.config.get("DATA_DIR"))
    except Exception:
        disk_warning = None
    try:
        from .models import FrontendSyncPeer
        fe_sync_peer = FrontendSyncPeer.query.first()
    except Exception:
        fe_sync_peer = None
    try:
        site_alert = _site_alert(site) if current_user.is_authenticated else None
    except Exception:
        site_alert = None
    return {"CATEGORY_LABELS": CATEGORY_LABELS, "FILE_CATEGORIES": FILE_CATEGORIES,
            "DAYS_OF_WEEK": DAYS_OF_WEEK, "site": site, "nav_links": nav_links,
            "fe_sync_peer": fe_sync_peer,
            "pending_access_count": pending_access_count,
            "unread_contact_count": unread_contact_count,
            "locked_accounts_count": locked_accounts_count,
            "pending_posts_count": pending_posts_count,
            "pending_stories_count": pending_stories_count,
            "pending_recovery_contacts_count": pending_recovery_contacts_count,
            "recovery_contacts_abuse_count": recovery_contacts_abuse_count,
            "notifications_count": notifications_count, "otp": otp,
            "disk_warning": disk_warning, "site_alert": site_alert,
            "ALERT_PLACES": ALERT_PLACES, "ALERT_TONES": ALERT_TONES}


DASHBOARD_WIDGET_KEYS = ("server-metrics", "visitor-metrics", "currently-online", "backups", "release-notes", "meetings", "libraries", "files", "access-requests", "forms", "deletions")

# Legacy widget keys that have been merged into newer widgets. The
# dashboard order loader maps these forward so a user who has the old
# key saved in ``dash_order_json`` doesn't lose their position on the
# grid when the widget gets folded in. (``contact-form`` → ``forms``
# happened when the contact-form widget was absorbed into the unified
# Forms widget that surfaces every form on the site.)
_DASHBOARD_WIDGET_ALIASES = {"contact-form": "forms"}

# Web Frontend overview tab widget keys. Same shape as the main
# dashboard — kebab-case slugs that map to ``fe_dash_show_<snake>``
# columns on User and feed the per-user draggable widget grid on
# /tspro/frontend/. Default order is the order an operator would
# scan the overview top-down: status pill, visitor numbers, then
# section shortcuts in roughly the order they appear in the FE
# subnav.
# The site status strip at the top of the overview is fixed; these are
# the widgets under it. The older fe-status / fe-branding /
# fe-header-footer widgets were folded into the strip and their
# fe_dash_show_* columns are no longer read.
FE_DASHBOARD_WIDGET_KEYS = ("fe-visitor-metrics", "fe-pages", "fe-forms",
                            "fe-redirects", "fe-navigation")

ONLINE_WINDOW = timedelta(minutes=5)
# Idle window — users seen between ONLINE_WINDOW and IDLE_WINDOW are
# kept in the live "Currently online" list but rendered greyed-out with
# a "no activity in Xm" label. Beyond IDLE_WINDOW they drop off
# entirely. Lets the admin keep visibility on who was recently in the
# portal without conflating them with people actively working in it
# right now.
IDLE_WINDOW = timedelta(hours=1)
LAST_SEEN_THROTTLE = timedelta(seconds=60)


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


@bp.after_app_request
def _track_last_seen(response):
    """Throttled last_seen_at update for the authenticated user.

    Also captures the user's current navigation location (endpoint +
    path) so the User Log live widget can show where each online
    person is right now — but *only* for navigations to a real,
    rendered backend page. The "is this a page?" test is the response
    itself: a ``200 text/html`` body is a page someone actually
    landed on; anything else (an icon or other image, a PDF, a file
    download, a JSON API/metrics poll, a 30x redirect, a 4xx/5xx) is a
    sub-resource the page loaded or a non-navigation, and must not
    flip the user's "where they are right now" pointer or keep them
    counted as Currently Online.

    Running as an ``after_request`` hook (rather than the old
    ``before_request`` blocklist of endpoint-name suffixes / file
    extensions) is what makes this robust: we no longer have to
    enumerate every asset route — the apple-touch-icon, favicons, font
    assets, logos, and any future asset endpoint are all excluded for
    free because none of them return ``text/html``. Skips:

      • Non-GET requests — POSTs redirect to the destination, whose
        GET re-fires this hook with the friendlier final URL.
      • Anything that isn't a ``200 text/html`` response — files,
        icons, images, PDFs, JSON API/metrics polling, redirects,
        and error pages.

    Within those rules the location is written either when it
    actually changed (snappy: navigation flips inside one tick of the
    5-second poll) OR when the standard last-seen throttle lapses
    (keeps a pure idle user's row warm enough that they don't drop
    off the online list)."""
    if request.method != "GET":
        return response
    if not getattr(current_user, "is_authenticated", False):
        return response
    # An agent reading screens through the MCP server isn't the admin
    # being online (app/mcp.py).
    if request.environ.get("tspro.mcp_token_id"):
        return response
    # The definitive "actual page" gate: only a successfully rendered
    # HTML page counts as presence. This is what restricts Currently
    # Online to real pages and excludes files/icons regardless of how
    # the serving endpoint or its URL is named.
    if response.status_code != 200 or response.mimetype != "text/html":
        return response
    now = datetime.utcnow()
    last_seen = getattr(current_user, "last_seen_at", None)
    last_path = getattr(current_user, "last_path", None)
    path = request.path[:500]
    path_changed = (path != last_path)
    seen_throttled = last_seen is not None and (now - last_seen) < LAST_SEEN_THROTTLE
    if not path_changed and seen_throttled:
        return response
    try:
        current_user.last_seen_at = now
        current_user.last_endpoint = (request.endpoint or "")[:128] or None
        current_user.last_path = path or None
        db.session.commit()
        # Touch the open login session too so the User Log's session
        # table reflects the user's freshness without an extra hook.
        from . import activity
        activity.touch_session(current_user)
    except Exception:
        db.session.rollback()
    return response


def _online_users():
    """Return ``(active_count, users)`` for the live widget.

    ``users`` is every account seen within IDLE_WINDOW (1 hour),
    newest-first. ``active_count`` is the subset within ONLINE_WINDOW
    (5 minutes) — what the widget header / dashboard tile reports as
    "currently online", since idle users are technically still on
    the list but visibly distinct in the UI.
    """
    now = datetime.utcnow()
    active_cutoff = now - ONLINE_WINDOW
    idle_cutoff = now - IDLE_WINDOW
    users = (User.query
             .filter(User.last_seen_at.isnot(None))
             .filter(User.last_seen_at >= idle_cutoff)
             .order_by(User.last_seen_at.desc())
             .all())
    active_count = sum(1 for u in users if u.last_seen_at >= active_cutoff)
    return active_count, users


def _dashboard_order(user):
    import json
    saved = []
    if user and user.dash_order_json:
        try:
            parsed = json.loads(user.dash_order_json)
            if isinstance(parsed, list):
                seen_aliased = set()
                for k in parsed:
                    if not isinstance(k, str):
                        continue
                    # Forward legacy widget keys to their replacement so a
                    # saved order from before a widget merge still places
                    # the new widget where the user put the old one.
                    k = _DASHBOARD_WIDGET_ALIASES.get(k, k)
                    if k in DASHBOARD_WIDGET_KEYS and k not in seen_aliased:
                        seen_aliased.add(k)
                        saved.append(k)
        except (ValueError, TypeError):
            saved = []
    seen = set(saved)
    return saved + [k for k in DASHBOARD_WIDGET_KEYS if k not in seen]


def _forms_widget_data():
    """Aggregate every form the operator might need to action into a
    single ordered list for the dashboard Forms widget.

    Each row carries the form's display name, an icon, the link to
    its admin surface, a lifetime submission count, and an
    ``attention`` count for items that haven't been actioned yet
    (unread contact messages, pending event/announcement
    submissions, pending story submissions). Built-in forms
    (Submission, Story, Contact) each have their own dedicated
    landing surface — the row deep-links to *that* surface, not the
    generic Form Submissions index, so clicking through always lands
    where the work actually happens. Custom forms keep using the
    Form Submissions index since they have no dedicated holding
    tank.

    Returns ``(rows, total_attention, total_submissions)``. The rows
    are sorted attention-first so anything needing review floats to
    the top of the widget."""
    from datetime import timedelta as _td
    s = _get_site_setting()
    rows = []
    now = datetime.utcnow()
    week_cutoff = now - _td(days=7)
    # Submission form — events / announcements holding tank. The row
    # deep-links to the Posts admin's Pending tab where the admin can
    # approve / edit / reject each submission inline.
    if s and getattr(s, "posts_enabled", False):
        pending = (Post.query
                   .filter(Post.is_pending_review.is_(True),
                           Post.is_archived.is_(False)).count())
        recent_pending = (Post.query
                          .filter(Post.is_pending_review.is_(True),
                                  Post.is_archived.is_(False),
                                  Post.submitted_at.isnot(None))
                          .order_by(Post.submitted_at.desc()).first())
        last_at = recent_pending.submitted_at if recent_pending else None
        rows.append({
            "key": "submission",
            "name": "Announcements/Events Form",
            "subtitle": "Visitor submissions",
            "icon": "send",
            "url": url_for("main.posts", show="pending"),
            "attention": pending,
            "attention_label": "pending review",
            "total": (Post.query
                      .filter(Post.is_pending_review.isnot(None))
                      .filter(Post.submitted_at.isnot(None)).count()),
            "last_at": last_at,
            "enabled": bool(getattr(s, "submission_form_enabled", True)),
        })
    # Story submission form — recovery story holding tank. Same
    # shape as the events/announcements row above but pointing at
    # the Stories admin's Pending tab. Gated on the stories module
    # being on so the row doesn't dangle a link to a disabled
    # surface.
    if s and getattr(s, "stories_enabled", False):
        pending = (Story.query
                   .filter(Story.is_pending_review.is_(True),
                           Story.is_archived.is_(False)).count())
        recent_pending = (Story.query
                          .filter(Story.is_pending_review.is_(True),
                                  Story.is_archived.is_(False),
                                  Story.submitted_at.isnot(None))
                          .order_by(Story.submitted_at.desc()).first())
        last_at = recent_pending.submitted_at if recent_pending else None
        rows.append({
            "key": "story",
            "name": "Story Submission Form",
            "subtitle": "Recovery stories",
            "icon": "book-open",
            "url": url_for("main.stories", show="pending"),
            "attention": pending,
            "attention_label": "pending review",
            "total": (Story.query
                      .filter(Story.submitted_at.isnot(None)).count()),
            "last_at": last_at,
            "enabled": bool(getattr(s, "story_form_enabled", True)),
        })
    # Contact form — always listed once SiteSetting exists, since the
    # contact page is portal-wide and not module-gated.
    if s is not None:
        unread = ContactSubmission.query.filter_by(
            is_read=False, is_archived=False).count()
        total = ContactSubmission.query.count()
        last = (ContactSubmission.query
                .order_by(ContactSubmission.created_at.desc()).first())
        rows.append({
            "key": "contact",
            "name": "Contact Form",
            "subtitle": "Visitor messages",
            "icon": "mail",
            "url": url_for("main.contact_form"),
            "attention": unread,
            "attention_label": "unread",
            "total": total,
            "last_at": last.created_at if last else None,
            "enabled": bool(getattr(s, "contact_form_enabled", True)),
        })
    # Recovery Contacts — directory entries awaiting approval. Only listed when
    # the module is enabled; attention = entries still pending review.
    if s is not None and getattr(s, "recovery_contacts_enabled", False):
        pending = RecoveryContact.query.filter_by(approved=False).count()
        total = RecoveryContact.query.count()
        last = (RecoveryContact.query
                .order_by(RecoveryContact.created_at.desc()).first())
        rows.append({
            "key": "recovery_contacts",
            "name": "Recovery Contacts",
            "subtitle": "Directory entries",
            "icon": "phone",
            "url": url_for("main.recovery_contacts"),
            "attention": pending,
            "attention_label": "pending review",
            "total": total,
            "last_at": last.created_at if last else None,
            "enabled": True,
        })
    # Every CustomForm row. New custom forms surface here automatically;
    # the link routes through the form-submissions index pre-filtered to
    # that form so the operator lands directly on its submissions.
    try:
        custom_forms = CustomForm.query.order_by(CustomForm.title).all()
    except Exception:  # noqa: BLE001
        custom_forms = []
    for cf in custom_forms:
        total = (FormSubmission.query
                 .filter_by(form_id=cf.id).count())
        # "Attention" = un-archived, un-seen submissions (the same "new"
        # count the sidebar chip uses). Opening a submission's detail view
        # marks it seen and drops it from this count; archiving also clears
        # it. Lifetime total still shows alongside.
        new_count = (FormSubmission.query
                     .filter(FormSubmission.form_id == cf.id,
                             FormSubmission.is_archived.is_(False),
                             FormSubmission.is_seen.is_(False)).count())
        last = (FormSubmission.query
                .filter_by(form_id=cf.id)
                .order_by(FormSubmission.created_at.desc()).first())
        rows.append({
            "key": f"custom:{cf.id}",
            "name": cf.title or cf.slug,
            "subtitle": "Custom form",
            "icon": "file-text",
            "url": url_for("main.frontend_form_submissions", form=cf.id),
            "attention": new_count,
            "attention_label": "new",
            "total": total,
            "last_at": last.created_at if last else None,
            "enabled": bool(cf.enabled),
        })
    total_attention = sum(r["attention"] for r in rows)
    total_submissions = sum(r["total"] for r in rows)
    # Attention-first sort with most recent activity as the tiebreaker
    # so the widget reads top-down as a to-do list.
    rows.sort(key=lambda r: (-r["attention"],
                             -(r["last_at"].timestamp() if r["last_at"] else 0),
                             r["name"].lower()))
    return rows, total_attention, total_submissions


def _fe_dashboard_order(user):
    """Per-user order of widgets on the Web Frontend overview tab.
    Same shape as ``_dashboard_order`` — saved keys (from
    ``fe_dash_order_json``) first, then any widgets the user hasn't
    explicitly placed yet (newly-added widgets, or first-visit users)
    appended in the default order so they show up rather than
    silently being hidden."""
    import json
    saved = []
    if user and user.fe_dash_order_json:
        try:
            parsed = json.loads(user.fe_dash_order_json)
            if isinstance(parsed, list):
                saved = [k for k in parsed if k in FE_DASHBOARD_WIDGET_KEYS]
        except (ValueError, TypeError):
            saved = []
    seen = set(saved)
    return saved + [k for k in FE_DASHBOARD_WIDGET_KEYS if k not in seen]


@bp.route("/")
@login_required
def index():
    if current_user.is_admin():
        site = _get_site_setting()
        if not site.setup_complete:
            return redirect(url_for("main.setup_step", step=1))
    meetings = Meeting.query.filter(Meeting.archived_at.is_(None)).order_by(Meeting.name).all()
    # Mirror the /libraries page: exclude Intergroup-flagged libraries
    # from the dashboard widget. They're surfaced through the dedicated
    # Intergroup sidebar subsection, not the general Libraries module.
    libraries = (Library.query
                 .filter(Library.is_intergroup == False)  # noqa: E712
                 .order_by(Library.name).all())
    recent_files = MediaItem.query.order_by(MediaItem.created_at.desc()).limit(6).all()
    access_requests = []
    online_count = 0
    online_users = []
    locked_accounts = []
    recent_deletions = []
    visitor_summary = None
    visitor_sparkline = []
    backup_summary = None
    backup_recent_runs = []
    # Trusted Servants widget — always renders as a blank "join the
    # list" form for every signed-in user while the module is on. The
    # portal account may be shared by several people, so the form never
    # remembers a prior submission or offers a self-removal: each submit
    # creates a fresh admin-managed entry. Editing/removing entries is
    # admin-only on /email-list.
    site = _get_site_setting()
    trusted_servants_enabled = bool(site and getattr(site, "trusted_servants_enabled", False))
    trusted_servants_subscription = None
    if current_user.is_admin():
        access_requests = (AccessRequest.query
                           .filter_by(status="pending", is_archived=False)
                           .order_by(AccessRequest.created_at.desc())
                           .limit(6).all())
        # _online_users() now returns the full idle-window list
        # (1 hour) with active_count counting just the within-5-min
        # subset. The dashboard's server-metrics tile tooltip lists
        # only the active users so the count and the names match.
        # Drop the viewing admin too — they don't need to see their
        # own name in the tooltip, and the count should reflect
        # *other* people on the portal.
        _active_count, _online_full = _online_users()
        active_cutoff = datetime.utcnow() - ONLINE_WINDOW
        # Mirror the /api/online-users filter: only other people whose
        # current page is a backend ("/tspro") page — public Web
        # Frontend visits never appear in this admin widget.
        online_users = [u for u in _online_full
                        if u.id != current_user.id
                        and u.last_seen_at >= active_cutoff
                        and (u.last_path or "").startswith("/tspro")]
        online_count = len(online_users)
        from sqlalchemy import func as _sa_func
        from .auth import currently_locked_usernames, user_lockout_expires_in
        locked_set = currently_locked_usernames()
        if locked_set:
            for u in User.query.filter(_sa_func.lower(User.username).in_(locked_set)).all():
                locked_accounts.append({
                    "id": u.id,
                    "username": u.username,
                    "expires_in_minutes": (user_lockout_expires_in(u.username) // 60) + 1,
                })
        # Most recent deletions across the portal — drives the new
        # admin-only Recent Deletions widget. Capped at 6 so the
        # widget stays compact; the full list lives at /delete-log.
        from .models import DeletedFile as _DF
        recent_deletions = (_DF.query
                            .order_by(_DF.deleted_at.desc())
                            .limit(6).all())
        # Visitor-metrics widget — top-line summary + 14-day sparkline
        # for the public frontend. Defensive: a brand-new install with
        # zero VisitorEvent rows still renders the widget (showing
        # zeros across the board) so the customize toggle's effect is
        # visible from the very first page load.
        try:
            from . import visitor_metrics as _vm
            visitor_summary = _vm.summary(days=30)
            visitor_sparkline = _vm.sparkline_views(days=14)
        except Exception:  # noqa: BLE001
            visitor_summary = None
            visitor_sparkline = []
        # Off-site backups widget — counts targets by status, the most
        # recent successful run, and the next scheduled run so the
        # admin sees backup health at a glance. The full management
        # surface lives in the backups-modal on click.
        try:
            targets_all = BackupTarget.query.order_by(BackupTarget.created_at.desc()).all()
            ok_count = sum(1 for t in targets_all if t.last_status == "ok")
            failed_count = sum(1 for t in targets_all if t.last_status == "failed")
            never_count = sum(1 for t in targets_all if (t.last_status or "never_run") == "never_run")
            paused_count = sum(1 for t in targets_all if not t.enabled)
            enabled_targets = [t for t in targets_all if t.enabled and t.next_run_at]
            next_run = min((t.next_run_at for t in enabled_targets), default=None)
            last_ok_run = (BackupRun.query
                           .filter_by(status="ok")
                           .order_by(BackupRun.finished_at.desc())
                           .first())
            backup_summary = {
                "total": len(targets_all),
                "ok": ok_count,
                "failed": failed_count,
                "never": never_count,
                "paused": paused_count,
                "next_run_at": next_run,
                "last_ok_at": last_ok_run.finished_at if last_ok_run else None,
                "last_ok_target": last_ok_run.target.name if (last_ok_run and last_ok_run.target) else None,
            }
            backup_recent_runs = (BackupRun.query
                                  .order_by(BackupRun.started_at.desc())
                                  .limit(4).all())
        except Exception:  # noqa: BLE001
            backup_summary = None
            backup_recent_runs = []
    # Forms widget aggregates every form on the system (legacy
    # submission + contact forms plus any CustomForm rows). Admin-only:
    # the rest of the portal already gates per-form admin pages to
    # admins, so the widget mirrors that.
    forms_widget_rows = []
    forms_widget_attention = 0
    forms_widget_total = 0
    if current_user.is_admin():
        try:
            forms_widget_rows, forms_widget_attention, forms_widget_total = _forms_widget_data()
        except Exception:  # noqa: BLE001
            forms_widget_rows, forms_widget_attention, forms_widget_total = [], 0, 0
    dashboard_order = _dashboard_order(current_user)
    return render_template("index.html", meetings=meetings, libraries=libraries,
                           recent_files=recent_files, access_requests=access_requests,
                           online_count=online_count, online_users=online_users,
                           locked_accounts=locked_accounts,
                           recent_deletions=recent_deletions,
                           visitor_summary=visitor_summary,
                           visitor_sparkline=visitor_sparkline,
                           backup_summary=backup_summary,
                           backup_recent_runs=backup_recent_runs,
                           trusted_servants_enabled=trusted_servants_enabled,
                           trusted_servants_subscription=trusted_servants_subscription,
                           forms_widget_rows=forms_widget_rows,
                           forms_widget_attention=forms_widget_attention,
                           forms_widget_total=forms_widget_total,
                           dashboard_order=dashboard_order)


@bp.route("/dashboard/customize", methods=["POST"])
@login_required
def dashboard_customize():
    current_user.dash_show_stats = request.form.get("dash_show_stats") == "1"
    current_user.dash_show_meetings = request.form.get("dash_show_meetings") == "1"
    current_user.dash_show_libraries = request.form.get("dash_show_libraries") == "1"
    current_user.dash_show_files = request.form.get("dash_show_files") == "1"
    current_user.dash_show_server_metrics = request.form.get("dash_show_server_metrics") == "1"
    current_user.dash_show_release_notes = request.form.get("dash_show_release_notes") == "1"
    if current_user.is_admin():
        current_user.dash_show_access_requests = request.form.get("dash_show_access_requests") == "1"
        current_user.dash_show_forms = request.form.get("dash_show_forms") == "1"
        current_user.dash_show_deletions = request.form.get("dash_show_deletions") == "1"
        current_user.dash_show_currently_online = request.form.get("dash_show_currently_online") == "1"
        current_user.dash_show_visitor_metrics = request.form.get("dash_show_visitor_metrics") == "1"
        current_user.dash_show_backups = request.form.get("dash_show_backups") == "1"
    db.session.commit()
    flash("Dashboard updated", "success")
    return redirect(url_for("main.index"))


@bp.route("/api/server-metrics")
@admin_required
def api_server_metrics():
    from .metrics import snapshot
    return jsonify(snapshot(current_app.config.get("DATA_DIR")))


@bp.route("/api/version")
@login_required
def api_version():
    from .version import __version__, __build_id__
    return jsonify(version=__version__, build_id=__build_id__)


@bp.route("/api/updates")
@admin_required
def api_updates():
    """Settings > About, Check for updates: the newer release, or null."""
    import requests
    from . import updates
    from .version import __version__
    try:
        return jsonify(newer=updates.check(__version__))
    except (requests.RequestException, ValueError):
        return jsonify(error="GitHub could not be reached"), 502


@bp.route("/api/online-users")
@login_required
def api_online_users():
    if not current_user.is_admin():
        abort(403)
    _full_count, users = _online_users()
    # Drop the viewing admin from the list — they already know they're
    # signed in, and surfacing their own row inflates the count + adds
    # noise. Also drop anyone whose current location is a public Web
    # Frontend page: this widget is a backend operational view, so only
    # backend ("/tspro") pages should ever appear here. last_path holds
    # the most recent rendered HTML page, so a user who just navigated
    # out to the frontend falls off the list until they return.
    # Recompute the active count AFTER the filter so the header tally
    # matches what's visible.
    users = [u for u in users
             if u.id != current_user.id
             and (u.last_path or "").startswith("/tspro")]
    active_cutoff = datetime.utcnow() - ONLINE_WINDOW
    count = sum(1 for u in users if u.last_seen_at >= active_cutoff)
    return jsonify(count=count, users=[
        {"id": u.id,
         "username": u.username,
         "name": (u.name or "").strip(),
         "email": u.email or "",
         "role": u.role,
         "last_seen_at": u.last_seen_at.isoformat() + "Z" if u.last_seen_at else None,
         "last_endpoint": u.last_endpoint or "",
         "last_path": u.last_path or "",
         "location_label": _endpoint_label(u.last_endpoint, u.last_path),
         "is_self": False,  # filtered out above; kept for client back-compat
         # is_idle = on the list (within IDLE_WINDOW) but past
         # ONLINE_WINDOW. Widget greys these out + shows
         # "no activity in Xm" instead of the active "Xs ago" stamp.
         "is_idle": u.last_seen_at < active_cutoff}
        for u in users
    ])


# Friendly labels for the most common navigation endpoints so the
# live "currently online" widget can show readable destinations
# instead of raw paths. Falls back to a tidied path when the endpoint
# isn't in the table.
_ENDPOINT_LABELS = {
    "main.index":              "Dashboard",
    "main.meetings":           "Meetings",
    "main.meeting_detail":     "Meeting detail",
    "main.meeting_new":        "Creating a meeting",
    "main.libraries":          "Libraries",
    "main.library_detail":     "Library detail",
    "main.library_new":        "Creating a library",
    "main.intergroup_library_detail": "Intergroup library",
    "main.library_item_view":  "Library item detail",
    "main.library_item_new":   "Adding a library item",
    "main.intergroup":         "Intergroup",
    "main.zoom_tech":          "Zoom Tech",
    "main.zoom_accounts":      "Zoom Accounts",
    "main.posts":              "Announcements & Events",
    "main.post_new":           "Composing a post",
    "main.post_edit":          "Editing a post",
    "main.stories":            "Stories",
    "main.story_new":          "Composing a story",
    "main.story_edit":         "Editing a story",
    "main.wp_import_start":    "WordPress importer",
    "main.wp_import_map":      "WordPress importer · Map",
    "main.wp_import_fields":   "WordPress importer · Fields",
    "main.wp_import_dry_run":  "WordPress importer · Preview",
    "main.media":              "File browser",
    "main.locations":          "Meeting locations",
    "main.watchtower":         "Watchtower",
    "main.watchtower_visitors": "Watchtower · Visitors",
    "main.watchtower_access":  "Watchtower · Access",
    "main.watchtower_deletes": "Watchtower · Deletes",
    "main.watchtower_requests": "Watchtower · Requests",
    "main.watchtower_not_found": "Watchtower · 404s",
    "main.frontend_dashboard": "Web Frontend",
    "auth.users":              "Settings → Users",
}


def _endpoint_label(endpoint, path):
    if endpoint and endpoint in _ENDPOINT_LABELS:
        return _ENDPOINT_LABELS[endpoint]
    if endpoint and endpoint.startswith("main.frontend_"):
        return "Web Frontend"
    if not path:
        return "—"
    # Strip the /tspro prefix and trim trailing slashes for a tidier
    # fallback on routes the lookup table hasn't covered.
    stub = path
    if stub.startswith("/tspro"):
        stub = stub[len("/tspro"):] or "/"
    return stub


def _search_sections(tokens, per_section):
    """Backend-wide search. Returns grouped result sections across the
    content the user can already see in the sidebar — meetings,
    libraries + library items, meeting attachments, posts (when
    the module is enabled), media files, locations, and (admin-only)
    users.

    ``tokens`` is the whitespace-split query; every token must match
    somewhere in the row (case-insensitive ``LIKE %tok%`` on each
    searchable column, AND'd across tokens, OR'd across columns).
    ``per_section`` caps each section — the live palette passes a small
    cap (8) to stay compact; the full results page passes a large one.

    Each result carries a ``url`` (relative path navigated to on
    click), a ``label`` (the visible row), a ``snippet`` (small muted
    line), an optional ``date`` (short "Posted …" / "Event …" stamp on
    posts, stories, and blog posts), an ``icon`` (Lucide name), a
    ``_ts`` (epoch seconds of the
    row's last-touched timestamp, 0 when none — used by the full page's
    "Recently updated" sort), and the section carries a ``type``."""
    from sqlalchemy import or_, and_, func as _sa_func

    PER_SECTION = per_section

    def _match(cols):
        """Build the AND-of-tokens / OR-of-columns predicate. ``cols``
        is a list of SQLAlchemy column expressions; each token must
        match at least one column (LIKE %tok%, case-insensitive)."""
        clauses = []
        for tok in tokens:
            like = f"%{tok.lower()}%"
            clauses.append(or_(*[_sa_func.lower(c).like(like) for c in cols]))
        return and_(*clauses)

    def _ts_of(obj):
        """Epoch seconds of a row's last-touched time (updated_at then
        created_at), or 0.0 when the model carries neither."""
        dt = getattr(obj, "updated_at", None) or getattr(obj, "created_at", None)
        try:
            return dt.timestamp() if dt else 0.0
        except Exception:  # noqa: BLE001
            return 0.0

    sections = []

    # --- Meetings -----------------------------------------------------------
    meetings = (Meeting.query
                .filter(_match([Meeting.name, Meeting.description,
                                Meeting.location]))
                .order_by(Meeting.name)
                .limit(PER_SECTION).all())
    if meetings:
        sections.append({
            "type": "meeting",
            "label": "Meetings",
            "icon": "calendar",
            "items": [{
                "label": m.name,
                "snippet": (m.location or m.description or "").strip()[:140],
                "url": url_for("main.meeting_detail", slug=m.public_slug),
                "icon": "calendar",
                "_ts": _ts_of(m),
            } for m in meetings],
        })

    # --- Libraries ----------------------------------------------------------
    libraries = (Library.query
                 .filter(_match([Library.name, Library.description]))
                 .order_by(Library.name)
                 .limit(PER_SECTION).all())
    if libraries:
        sections.append({
            "type": "library",
            "label": "Libraries",
            "icon": "book",
            "items": [{
                "label": l.name,
                "snippet": (l.description or "").strip()[:140] or "Library",
                "url": (url_for("main.intergroup_library_detail", slug=l.public_slug)
                        if l.is_intergroup
                        else url_for("main.library_detail", slug=l.public_slug)),
                "icon": "book",
                "_ts": _ts_of(l),
            } for l in libraries],
        })

    # --- Library items (Reading rows) --------------------------------------
    items = (LibraryItem.query
             .filter(_match([LibraryItem.title, LibraryItem.body,
                             LibraryItem.original_filename, LibraryItem.url]))
             .order_by(LibraryItem.created_at.desc())
             .limit(PER_SECTION).all())
    # Filter out items whose library the current user can't see
    # (Intergroup libraries restricted to admins / IG members). The
    # gate is identical to ``can_edit_library`` minus the editor
    # tier — non-IG libraries are visible to every authenticated
    # user, so we skip the check there.
    visible_items = []
    for it in items:
        lib = it.library
        if lib is not None and lib.is_intergroup and not current_user.can_edit_intergroup_libraries():
            continue
        visible_items.append(it)
    if visible_items:
        sections.append({
            "type": "library_item",
            "label": "Library files",
            "icon": "file-text",
            "items": [{
                "label": it.title,
                "snippet": ((it.library.name + " · ") if it.library else "")
                           + (it.original_filename or (it.body or "")[:120]),
                "url": (url_for("main.intergroup_library_detail", slug=it.library.public_slug)
                        if (it.library and it.library.is_intergroup)
                        else url_for("main.library_detail", slug=it.library.public_slug)) if it.library else "#",
                "icon": "file-text",
                "_ts": _ts_of(it),
            } for it in visible_items],
        })

    # --- Meeting attachments (MeetingFile) ----------------------------------
    mfiles = (MeetingFile.query
              .filter(_match([MeetingFile.title, MeetingFile.description,
                              MeetingFile.original_filename, MeetingFile.url,
                              MeetingFile.body]))
              .order_by(MeetingFile.created_at.desc())
              .limit(PER_SECTION).all())
    if mfiles:
        sections.append({
            "type": "meeting_file",
            "label": "Meeting attachments",
            "icon": "file",
            "items": [{
                "label": f.title,
                "snippet": ((f.meeting.name + " · " + f.category.replace('_', ' '))
                            if f.meeting else "Meeting attachment"),
                "url": (url_for("main.meeting_detail", slug=f.meeting.public_slug)
                        + f"#{f.category}") if f.meeting else "#",
                "icon": "file",
                "_ts": _ts_of(f),
            } for f in mfiles],
        })

    # --- Content state/trim helpers (shared by posts/stories/blog) ---------
    def _state_label(obj):
        if getattr(obj, "is_pending_review", False):
            return "Pending review"
        if getattr(obj, "is_draft", False):
            return "Draft"
        if getattr(obj, "is_archived", False):
            return "Archived"
        return "Published"

    def _trim(text, n=110):
        return (text or "").strip()[:n]

    def _day(dt):
        """Short calendar date for a result row's ``date`` slot."""
        return dt.strftime("%b %-d, %Y") if dt else ""

    def _post_date(p):
        """Events are placed by when they happen; everything else by
        when it was posted."""
        if p.is_event and p.event_starts_at:
            return "Event " + _day(p.event_starts_at)
        return ("Posted " + _day(p.display_posted)) if p.display_posted else ""

    # --- Posts (announcements & events) — all states, exhaustive -----------
    s = _get_site_setting()
    if s and s.posts_enabled:
        posts = (Post.query
                 .filter(_match([Post.title, Post.summary, Post.body,
                                 Post.location_name]))
                 .order_by(Post.updated_at.desc())
                 .limit(PER_SECTION).all())
        if posts:
            def _post_kind(p):
                k = []
                if p.is_announcement:
                    k.append("Announcement")
                if p.is_event:
                    k.append("Event")
                return " / ".join(k) or "Post"
            sections.append({
                "type": "post",
                "label": "Announcements & events",
                "icon": "megaphone",
                "items": [{
                    "label": p.title,
                    "snippet": f"{_post_kind(p)} · {_state_label(p)}"
                               + (f" · {_trim(p.summary or p.body)}" if (p.summary or p.body) else ""),
                    "date": _post_date(p),
                    "url": url_for("main.post_edit", pid=p.id),
                    "icon": "megaphone",
                    "_ts": _ts_of(p),
                } for p in posts],
            })

    # --- Stories (editors+, module enabled) — all states -------------------
    if s and getattr(s, "stories_enabled", False) and current_user.can_edit():
        stories = (Story.query
                   .filter(_match([Story.title, Story.summary, Story.body,
                                   Story.author_name]))
                   .order_by(Story.updated_at.desc())
                   .limit(PER_SECTION).all())
        if stories:
            sections.append({
                "type": "story",
                "label": "Stories",
                "icon": "book-open",
                "items": [{
                    "label": st.title or "(untitled story)",
                    "snippet": _state_label(st)
                               + (f" · {st.author_name}" if st.author_name else ""),
                    "date": ("Posted " + _day(st.display_posted)) if st.display_posted else "",
                    "url": url_for("main.story_edit", sid=st.id),
                    "icon": "book-open",
                    "_ts": _ts_of(st),
                } for st in stories],
            })

    # --- Blog posts (editors+, module enabled) — all states ----------------
    if s and getattr(s, "blog_enabled", False) and current_user.can_edit():
        blogs = (BlogPost.query
                 .filter(_match([BlogPost.title, BlogPost.summary, BlogPost.body,
                                 BlogPost.author_name]))
                 .order_by(BlogPost.updated_at.desc())
                 .limit(PER_SECTION).all())
        if blogs:
            sections.append({
                "type": "blog",
                "label": "Blog posts",
                "icon": "rss",
                "items": [{
                    "label": b.title or "(untitled)",
                    "snippet": _state_label(b)
                               + (f" · {_trim(b.summary or b.body)}" if (b.summary or b.body) else ""),
                    "date": ("Posted " + _day(b.display_posted)) if b.display_posted else "",
                    "url": url_for("main.blog_edit", bid=b.id),
                    "icon": "rss",
                    "_ts": _ts_of(b),
                } for b in blogs],
            })

    # --- Media files (the File Browser) ------------------------------------
    media = (MediaItem.query
             .filter(_match([MediaItem.original_filename]))
             .order_by(MediaItem.created_at.desc())
             .limit(PER_SECTION).all())
    # Mirror the media_list filter — non-admin users don't see the
    # featured images attached to pending-review submissions in the
    # global search either.
    if not current_user.is_admin():
        pending_uploads = {p.featured_image_filename for p in
                           Post.query.filter(Post.is_pending_review.is_(True),
                                             Post.featured_image_filename.isnot(None)).all()
                           if p.featured_image_filename}
        if pending_uploads:
            media = [m for m in media if m.stored_filename not in pending_uploads]
    if media:
        sections.append({
            "type": "media",
            "label": "Files",
            "icon": "folder",
            "items": [{
                "label": m.original_filename or m.stored_filename,
                "snippet": (m.mime_type or "File"),
                "url": url_for("main.media_file", mid=m.id),
                "icon": "folder",
                "_ts": _ts_of(m),
            } for m in media],
        })

    # --- Locations ----------------------------------------------------------
    locs = (Location.query
            .filter(_match([Location.name, Location.address]))
            .order_by(Location.name)
            .limit(PER_SECTION).all())
    if locs:
        sections.append({
            "type": "location",
            "label": "Locations",
            "icon": "map-pin",
            "items": [{
                "label": l.name,
                "snippet": (l.address or "").strip()[:140] or "Meeting location",
                "url": url_for("main.locations"),
                "icon": "map-pin",
                "_ts": _ts_of(l),
            } for l in locs],
        })

    # --- Users (admin-only) -------------------------------------------------
    if current_user.is_admin():
        users = (User.query
                 .filter(_match([User.username, User.email]))
                 .order_by(User.username)
                 .limit(PER_SECTION).all())
        if users:
            sections.append({
                "type": "user",
                "label": "Users",
                "icon": "user",
                "items": [{
                    "label": u.username,
                    "snippet": (u.email or "") + " · " + u.role.replace("_", " "),
                    "url": url_for("main.watchtower_access") + "?user_id=" + str(u.id),
                    "icon": "user",
                    "_ts": _ts_of(u),
                } for u in users],
            })

    # --- Frontend pages (page builder) — frontend editors only -------------
    if current_user.can_edit_frontend():
        pages = (Page.query
                 .filter(_match([Page.title, Page.slug]))
                 .order_by(Page.updated_at.desc())
                 .limit(PER_SECTION).all())
        if pages:
            def _page_state(pg):
                st = "Published" if pg.is_published else "Unpublished"
                if pg.is_private:
                    st += " · Private"
                return st
            sections.append({
                "type": "page",
                "label": "Pages",
                "icon": "file",
                "items": [{
                    "label": pg.title or pg.slug or "(untitled page)",
                    "snippet": f"Page · {_page_state(pg)}"
                               + (f" · /{pg.slug}" if pg.slug else ""),
                    "url": url_for("main.frontend_page_edit", page_id=pg.id),
                    "icon": "file",
                    "_ts": _ts_of(pg),
                } for pg in pages],
            })

    # === Navigation: jump straight to a settings tab or a Web Frontend
    # section. Role-gated so a non-admin never sees an admin-only
    # destination. These trail the content sections so search stays
    # content-first; they turn the modal into a lightweight command
    # palette ("settings data", "branding", …). ----------------------------
    from werkzeug.routing import BuildError as _BuildError

    def _nav_match(*texts):
        hay = " ".join(t for t in texts if t).lower()
        return all(tok.lower() in hay for tok in tokens)

    def _safe_url(endpoint, **kw):
        try:
            return url_for(endpoint, **kw)
        except _BuildError:
            return None

    _is_admin = current_user.is_admin()

    # Settings modal tabs — appearance / your-access / about are visible to
    # everyone; the rest are admin-only, mirroring the tab gating in base.html.
    _settings_tabs = [
        ("appearance",  "Appearance",     "theme light dark mode", True),
        ("your-access", "Your Access",    "role permissions access what can i do", True),
        ("signature",   "Reply Signature", "signature contact form reply email sign off", False),
        ("users",       "Users",          "manage user accounts roles passwords disable", False),
        ("locations",   "Global",         "global meeting locations defaults", False),
        ("branding",    "Branding",       "branding logo footer logo open graph link preview home screen icon", False),
        ("login-screen", "Login Screen",  "login screen sign in background gradient particles fellowship logo", False),
        ("sidebar",     "Sidebar",        "sidebar layout order navigation modules", False),
        ("modules",     "Modules",        "enable disable modules features toggles", False),
        ("email",       "Domain / Email", "smtp email domain notifications relay sending", False),
        ("timezone",    "Timezone",       "server timezone clock", False),
        ("security",    "Security",       "login security sessions turnstile captcha lockout", False),
        ("data",        "Data",           "export import backup restore frontend bundle staging sync snapshots", False),
        ("about",       "About",          "version release notes updates", True),
    ]
    settings_items = []
    for key, label, kw, everyone in _settings_tabs:
        if not everyone and not _is_admin:
            continue
        if _nav_match("settings", label, kw):
            settings_items.append({
                "label": "Settings · " + label,
                "snippet": "Open Settings → " + label,
                "settings_tab": key,
                "icon": "settings",
                "_ts": 0.0,
            })
    if settings_items:
        sections.append({"type": "settings", "label": "Settings",
                         "icon": "settings", "items": settings_items[:PER_SECTION]})

    # Web Frontend module sections — frontend editors only.
    if current_user.can_edit_frontend():
        _fe_sections = [
            ("main.frontend_dashboard",          "Overview",           "web frontend dashboard status staging sync pull push"),
            ("main.frontend_branding",           "Branding",           "logo brand name seo favicon og meta search sharing"),
            ("main.frontend_fonts_icons",        "Font & icon library", "custom fonts icons typography upload"),
            ("main.frontend_design",             "Design",             "theme colors design palette fonts width header footer"),
            ("main.frontend_caching",            "Caching",            "cache performance speed"),
            ("main.frontend_cookie_compliance",  "Privacy & cookies",  "cookie banner consent gdpr privacy policy"),
            ("main.frontend_header",             "Header",             "header editor utility bar alert top menu nav mega menu links navigation"),
            ("main.frontend_footer",             "Footer",             "footer editor bottom"),
            ("main.frontend_templates",          "Page templates",     "page templates layouts"),
            ("main.frontend_forms",              "Forms",              "submission contact forms public"),
            ("main.frontend_redirects",          "Redirects",          "url redirects 301 moved"),
            ("main.frontend_pages",              "Pages",              "page builder pages list"),
            ("main.frontend_popups",             "Popups",             "popups modals"),
            ("main.frontend_404",                "404 page",           "404 not found missing page"),
        ]
        fe_items = []
        for endpoint, label, kw in _fe_sections:
            if not _nav_match("web frontend", label, kw):
                continue
            u = _safe_url(endpoint)
            if u:
                fe_items.append({
                    "label": "Web Frontend · " + label,
                    "snippet": "Open Web Frontend → " + label,
                    "url": u,
                    "icon": "layout-grid",
                    "_ts": 0.0,
                })
        if fe_items:
            sections.append({"type": "frontend_section", "label": "Web Frontend",
                            "icon": "layout-grid", "items": fe_items[:PER_SECTION]})

    # Snippets are sliced from raw stored text, which for some rows
    # (meeting/library descriptions, post bodies) carries inline HTML.
    # Flatten to plain text so neither the palette nor the results page
    # shows literal "<b><i>…" tags. A char-budget slice can also clip a
    # tag mid-token, so drop any dangling "<…" tail too.
    import re as _re
    import html as _html
    for sec in sections:
        for it in sec["items"]:
            snip = it.get("snippet")
            if not snip:
                continue
            snip = _re.sub(r"<[^>]*>", " ", snip)   # whole tags
            snip = _re.sub(r"<[^>]*$", "", snip)     # dangling truncated tag
            snip = _html.unescape(snip)
            it["snippet"] = _re.sub(r"\s+", " ", snip).strip()

    return sections


# How strongly the live palette and the full results page weight a row.
# Sorting on the full page reuses these tiers; "relevance" is the default.
_SEARCH_SCORE_LABEL_PREFIX = 5   # token starts the label ("zoom" → "Zoom tech")
_SEARCH_SCORE_LABEL = 3          # token appears anywhere in the label
_SEARCH_SCORE_SNIPPET = 1        # token only in the muted snippet line


def _search_relevance(item, toks_lower):
    """Cheap relevance score for one result against the lowercased query
    tokens. Label hits outrank snippet hits; a token that *starts* the
    label outranks one buried mid-string. Used to order the full results
    page; the DB order is the stable tiebreak."""
    label = (item.get("label") or "").lower()
    snip = (item.get("snippet") or "").lower()
    score = 0
    for tok in toks_lower:
        if tok in label:
            score += _SEARCH_SCORE_LABEL_PREFIX if label.startswith(tok) else _SEARCH_SCORE_LABEL
        elif tok in snip:
            score += _SEARCH_SCORE_SNIPPET
    return score


@bp.route("/api/search")
@login_required
def api_search():
    """Live search palette (⌘K). Thin wrapper over ``_search_sections``
    with a small per-section cap so the popup stays compact; the full
    results page (:func:`search_page`) shares the same backend."""
    raw = (request.args.get("q") or "").strip()
    if len(raw) < 2:
        return jsonify(query=raw, total=0, sections=[])
    tokens = [t for t in raw.split() if t]
    if not tokens:
        return jsonify(query=raw, total=0, sections=[])
    sections = _search_sections(tokens, 8)
    total = sum(len(s["items"]) for s in sections)
    return jsonify(query=raw, total=total, sections=sections)


@bp.route("/search")
@login_required
def search_page():
    """Full-page search — everything the palette finds, uncapped, with
    type filtering and sorting. ``q`` is the query; ``type`` narrows to a
    single section type (default ``all``); ``sort`` is one of
    ``relevance`` (default), ``name``, ``name_desc``, ``recent``."""
    raw = (request.args.get("q") or "").strip()
    type_filter = (request.args.get("type") or "all").strip()
    sort = (request.args.get("sort") or "relevance").strip()
    if sort not in ("relevance", "name", "name_desc", "recent"):
        sort = "relevance"

    tokens = [t for t in raw.split() if t] if len(raw) >= 2 else []
    # Generous per-section cap — the page is meant to show "all" results
    # without the palette's 8-row squeeze, while still bounding a runaway
    # query. Sections at the cap surface a "showing first N" note.
    PAGE_CAP = 100
    sections = _search_sections(tokens, PAGE_CAP) if tokens else []

    toks_lower = [t.lower() for t in tokens]
    for sec in sections:
        for it in sec["items"]:
            it["_score"] = _search_relevance(it, toks_lower)

    # Counts + chip metadata reflect the *unfiltered* result set so the
    # type pills always show the full breakdown.
    type_labels = [(s["type"], s["label"], s.get("icon", "search"), len(s["items"]))
                   for s in sections]
    total = sum(len(s["items"]) for s in sections)

    if type_filter != "all":
        sections = [s for s in sections if s["type"] == type_filter]

    def _sort_items(items):
        if sort == "name":
            return sorted(items, key=lambda i: (i.get("label") or "").lower())
        if sort == "name_desc":
            return sorted(items, key=lambda i: (i.get("label") or "").lower(), reverse=True)
        if sort == "recent":
            return sorted(items, key=lambda i: i.get("_ts") or 0, reverse=True)
        # relevance — stable sort keeps the DB order as the tiebreak
        return sorted(items, key=lambda i: i.get("_score") or 0, reverse=True)

    for s in sections:
        s["items"] = _sort_items(s["items"])

    ctx = dict(q=raw, sections=sections, type_filter=type_filter, sort=sort,
               type_labels=type_labels, total=total, page_cap=PAGE_CAP)
    # AJAX filter/sort changes (X-Requested-With set by the page's fetch) only
    # need the swappable results region, not the whole page chrome.
    if request.headers.get("X-Requested-With") == "fetch":
        return render_template("_search_results_region.html", **ctx)
    return render_template("search_results.html", **ctx)


@bp.route("/dashboard/order", methods=["POST"])
@login_required
def dashboard_order_save():
    import json
    payload = request.get_json(silent=True) or {}
    order = payload.get("order") or []
    cleaned = []
    seen = set()
    for key in order:
        if not isinstance(key, str):
            continue
        key = _DASHBOARD_WIDGET_ALIASES.get(key, key)
        if key in DASHBOARD_WIDGET_KEYS and key not in seen:
            cleaned.append(key); seen.add(key)
    current_user.dash_order_json = json.dumps(cleaned)
    db.session.commit()
    return jsonify(ok=True, order=cleaned)


# --- Notifications Center ---

@bp.route("/notifications")
@login_required
def notifications_list():
    """HTML fragment for the notifications modal body — the current
    user's uncleared notifications, newest first. Pruned on read so
    dismissals for resolved items don't linger."""
    from . import notifications as notif
    return render_template("_notifications_list.html",
                           items=notif.active(current_user, prune=True))


@bp.route("/notifications/clear", methods=["POST"])
@login_required
def notifications_clear():
    """Clear one notification by its stable key. Returns the new
    uncleared count so the sidebar chip can update live."""
    from . import notifications as notif
    payload = request.get_json(silent=True) or {}
    key = payload.get("key")
    if not key:
        return jsonify(ok=False, error="missing key"), 400
    notif.dismiss(current_user, key)
    return jsonify(ok=True, count=notif.unread_count(current_user))


@bp.route("/notifications/clear-all", methods=["POST"])
@login_required
def notifications_clear_all():
    """Clear every active notification for the current user."""
    from . import notifications as notif
    cleared = notif.dismiss_all(current_user)
    return jsonify(ok=True, cleared=cleared,
                   count=notif.unread_count(current_user))


# --- Meetings ---

def _schedule_runs(schedules, today=None):
    """A meeting's times for a list, with days that share a time merged:
    [{"days": "Mon–Fri", "start": "08:00", "end": "09:00", "today": bool}],
    in the order of each time's first day. Three or more days in a row
    become a range; anything else is a comma list."""
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    groups = {}
    for s in sorted(schedules, key=lambda s: (s.day_of_week, s.start_time)):
        groups.setdefault((s.start_time, s.end_time), []).append(s.day_of_week)
    out = []
    for (start, end), days in groups.items():
        days = sorted(set(days))
        runs, run = [], [days[0]]
        for d in days[1:]:
            if d == run[-1] + 1:
                run.append(d)
            else:
                runs.append(run)
                run = [d]
        runs.append(run)
        parts = []
        for r in runs:
            if len(r) >= 3:
                parts.append(f"{names[r[0]]}–{names[r[-1]]}")
            else:
                parts.extend(names[d] for d in r)
        out.append({"days": ", ".join(parts), "start": start, "end": end,
                    "today": today in days, "first": days[0]})
    out.sort(key=lambda g: (g["first"], g["start"]))
    return out


@bp.route("/meetings")
@login_required
def meetings():
    _expire_meeting_alerts()
    _apply_meeting_schedule_changes()
    # Sort, direction and view stick (cookies); the filters don't, so a
    # return visit starts on the whole list. A click on the current sort
    # reverses it; a new one starts A to Z (most first for counts).
    sort = request.args.get("sort") or request.cookies.get("view-meetings-sort") or "name"
    if sort not in ("name", "type", "day", "libraries", "files"):
        sort = "name"
    direction = request.args.get("dir") or request.cookies.get("view-meetings-dir") or "asc"
    if direction not in ("asc", "desc"):
        direction = "asc"
    # "cards" / "table" are the names older cookies carry.
    view = request.args.get("view") or request.cookies.get("view-meetings") or "list"
    view = "grid" if view in ("grid", "cards") else "list"
    show = "archived" if request.args.get("show") == "archived" else "active"
    mtype = request.args.get("type") or ""
    if mtype not in ("in_person", "online", "hybrid"):
        mtype = ""
    day = request.args.get("day", type=int)
    if day is not None and not 0 <= day <= 6:
        day = None
    q = (request.args.get("q") or "").strip()

    active_count = Meeting.query.filter(Meeting.archived_at.is_(None)).count()
    archived_count = Meeting.query.filter(Meeting.archived_at.isnot(None)).count()
    pool = Meeting.query.filter(
        Meeting.archived_at.isnot(None) if show == "archived" else Meeting.archived_at.is_(None)).all()
    if q:
        needle = q.lower()
        pool = [m for m in pool if needle in m.name.lower() or needle in (m.location or "").lower()]

    def on_day(m, d):
        return any(s.day_of_week == d for s in m.schedules)
    # Each filter's counts take the other filters as they stand, so a
    # number says what a click would show.
    type_counts = {"": 0, "in_person": 0, "online": 0, "hybrid": 0}
    for m in pool:
        if day is None or on_day(m, day):
            type_counts[""] += 1
            type_counts[m.meeting_type] = type_counts.get(m.meeting_type, 0) + 1
    day_counts = {d: sum(1 for m in pool if (not mtype or m.meeting_type == mtype) and on_day(m, d))
                  for d in range(7)}
    items = [m for m in pool
             if (not mtype or m.meeting_type == mtype) and (day is None or on_day(m, day))]

    files = {mid: n for mid, n in db.session.query(MeetingFile.meeting_id, db.func.count(MeetingFile.id))
             .group_by(MeetingFile.meeting_id).all()}
    def first_slot(m):
        slots = [(s.day_of_week, s.start_time) for s in m.schedules
                 if day is None or s.day_of_week == day]
        return min(slots) if slots else (99, "")
    name_key = lambda m: m.name.lower()
    if sort == "day":
        items.sort(key=lambda m: (first_slot(m), name_key(m)))
    elif sort == "type":
        items.sort(key=lambda m: (m.meeting_type or "", name_key(m)))
    elif sort == "libraries":
        items.sort(key=lambda m: (len(m.libraries), name_key(m)))
    elif sort == "files":
        items.sort(key=lambda m: (files.get(m.id, 0), name_key(m)))
    else:
        items.sort(key=name_key)
    if direction == "desc":
        items.reverse()
    from .timezone import now_local_naive
    today_dow = now_local_naive(_get_site_setting()).weekday()
    resp = current_app.make_response(
        render_template("meetings.html", meetings=items,
                        sort=sort, direction=direction, view=view,
                        show=show, mtype=mtype, day=day, q=q,
                        active_count=active_count, archived_count=archived_count,
                        type_counts=type_counts, day_counts=day_counts,
                        file_counts=files, today_dow=today_dow,
                        runs={m.id: _schedule_runs(m.schedules, today_dow) for m in items}))
    resp.set_cookie("view-meetings", view, max_age=60*60*24*365, samesite="Lax")
    resp.set_cookie("view-meetings-sort", sort, max_age=60*60*24*365, samesite="Lax")
    resp.set_cookie("view-meetings-dir", direction, max_age=60*60*24*365, samesite="Lax")
    return resp


def _parse_schedule_form(form, meeting_id=None):
    """Return (list[dict], error_str|None). Each dict: day, start_time, duration, opens_time, zoom_account_id."""
    mtype = form.get("meeting_type", "in_person")
    days = form.getlist("schedule_day", type=int)
    times = form.getlist("schedule_time")
    end_times = form.getlist("schedule_end")
    opens_times = form.getlist("schedule_opens")
    meeting_acct_raw = form.get("zoom_account_id", "")
    meeting_acct = int(meeting_acct_raw) if meeting_acct_raw else None
    if mtype == "in_person":
        meeting_acct = None
    out = []
    for i, day in enumerate(days):
        t = (times[i] if i < len(times) else "").strip()
        if not t:
            continue
        end_t = (end_times[i] if i < len(end_times) else "").strip()
        if end_t:
            sh, sm = t.split(":"); eh, em = end_t.split(":")
            start_min = int(sh) * 60 + int(sm)
            end_min = int(eh) * 60 + int(em)
            if end_min <= start_min:
                end_min += 24 * 60
            dur = end_min - start_min
        else:
            dur = 60
        opens_t = (opens_times[i] if i < len(opens_times) else "").strip() or None
        if mtype == "in_person":
            opens_t = None
        out.append({"day": int(day), "start_time": t,
                    "duration": int(dur or 60), "opens_time": opens_t,
                    "zoom_account_id": meeting_acct})
    # Validate conflicts on zoom account assignments
    err = _check_schedule_conflicts(out, exclude_meeting_id=meeting_id)
    return out, err


def _check_schedule_conflicts(entries, exclude_meeting_id=None):
    existing = MeetingSchedule.query.filter(MeetingSchedule.zoom_account_id.isnot(None))
    if exclude_meeting_id is not None:
        existing = existing.filter(MeetingSchedule.meeting_id != exclude_meeting_id)
    existing = existing.all()
    for e in entries:
        if not e["zoom_account_id"]:
            continue
        h, m = e["start_time"].split(":")
        start = int(h) * 60 + int(m)
        end = start + int(e["duration"])
        for s in existing:
            if s.zoom_account_id != e["zoom_account_id"]:
                continue
            if s.day_of_week != e["day"]:
                continue
            if s.start_minutes() < end and s.end_minutes() > start:
                acct = db.session.get(ZoomAccount, s.zoom_account_id)
                return (f"Zoom account '{acct.name if acct else '?'}' is already booked on "
                        f"{DAYS_OF_WEEK[s.day_of_week]} {s.start_time} "
                        f"({s.meeting.name}).")
        # also check within the submitted batch
        for f in entries:
            if f is e:
                continue
            if f["zoom_account_id"] != e["zoom_account_id"]:
                continue
            if f["day"] != e["day"]:
                continue
            fh, fm = f["start_time"].split(":")
            fstart = int(fh) * 60 + int(fm)
            fend = fstart + int(f["duration"])
            if fstart < end and fend > start:
                return "Two schedule entries use the same Zoom account at overlapping times."
    return None


def _apply_library_selections(m, form):
    ids = set(form.getlist("library_ids", type=int))
    # rebuild association rows
    m.library_assocs = []
    db.session.flush()
    selected_library_items = []
    public_library_items = []
    for lid in ids:
        lib = db.session.get(Library, lid)
        if not lib:
            continue
        mode = form.get(f"library_mode_{lid}", "all")
        if mode not in ("all", "granular"):
            mode = "all"
        # Whole-library Public toggle — only meaningful when mode='all',
        # but we capture it regardless so the value survives mode flips
        # without the admin having to re-tick the box.
        whole_public = form.get(f"library_public_{lid}") == "1"
        m.library_assocs.append(
            MeetingLibrary(library=lib, mode=mode, public_visible=whole_public)
        )
        if mode == "granular":
            rids = form.getlist(f"library_readings_{lid}", type=int)
            if rids:
                selected_library_items.extend(
                    LibraryItem.query.filter(LibraryItem.id.in_(rids),
                                         LibraryItem.library_id == lid).all()
                )
        # Per-reading public-frontend visibility — only honoured when the
        # library is in granular mode. In 'all' mode the whole-library
        # flag above is the source of truth.
        if mode == "granular":
            prids = form.getlist(f"library_public_library_items_{lid}", type=int)
            if prids:
                public_library_items.extend(
                    LibraryItem.query.filter(LibraryItem.id.in_(prids),
                                         LibraryItem.library_id == lid).all()
                )
    m.selected_library_items = selected_library_items
    m.public_library_items = public_library_items


def _normalize_slug(value):
    """Lowercase, replace any non-alphanumeric run with a single hyphen,
    strip leading/trailing hyphens, cap at 200 chars. Returns None for
    blank/empty input so callers can store NULL and let
    ``Meeting.public_slug`` / ``Post.public_slug`` fall back to the
    title-derived default."""
    import re as _re
    if not value:
        return None
    s = _re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")
    return (s[:200] or None)


def _record_slug_change(entity_type, entity_id, old_slug, new_slug):
    """Append a row to ``EntitySlugHistory`` capturing the before/after
    public slugs for an entity. Caller is responsible for skipping when
    they're equal."""
    from .models import EntitySlugHistory
    db.session.add(EntitySlugHistory(
        entity_type=entity_type,
        entity_id=entity_id,
        old_slug=old_slug,
        new_slug=new_slug,
        changed_by=getattr(current_user, "id", None) if hasattr(current_user, "id") else None,
    ))


def _unique_post_slug(base_slug, *, exclude_id=None):
    """Given a target slug, return one that's guaranteed not to collide
    with any other Post.public_slug. Appends ``-2``, ``-3``, ... until
    unique. Returns None when the input is blank.

    Two posts with the same ``public_slug`` would render the same URL
    (``/event/<slug>``, ``/announcement/<slug>``) — the route layer
    walks candidates in id order so the older one wins and the newer
    one becomes unreachable. Force uniqueness at save time so every
    post gets its own URL.
    """
    base = _normalize_slug(base_slug)
    if not base:
        return None
    q = Post.query
    if exclude_id is not None:
        q = q.filter(Post.id != exclude_id)
    used = {p.public_slug for p in q.all()}
    candidate = base
    n = 2
    while candidate in used:
        candidate = f"{base}-{n}"
        n += 1
    return candidate


def _unique_story_slug(base_slug, *, exclude_id=None):
    """Same uniqueness sweep as ``_unique_post_slug``, scoped to Story
    so the public ``/stories/<slug>`` route can rely on each row owning
    its URL."""
    base = _normalize_slug(base_slug)
    if not base:
        return None
    q = Story.query
    if exclude_id is not None:
        q = q.filter(Story.id != exclude_id)
    used = {st.public_slug for st in q.all()}
    candidate = base
    n = 2
    while candidate in used:
        candidate = f"{base}-{n}"
        n += 1
    return candidate


def _unique_blog_slug(base_slug, *, exclude_id=None):
    """Same uniqueness sweep as ``_unique_post_slug``, scoped to
    BlogPost so the public ``/blog/<slug>`` route can rely on each
    row owning its URL."""
    base = _normalize_slug(base_slug)
    if not base:
        return None
    q = BlogPost.query
    if exclude_id is not None:
        q = q.filter(BlogPost.id != exclude_id)
    used = {bp.public_slug for bp in q.all()}
    candidate = base
    n = 2
    while candidate in used:
        candidate = f"{base}-{n}"
        n += 1
    return candidate


def _unique_blog_taxonomy_slug(model, base_slug, *, exclude_id=None):
    """Slug uniqueness sweep for BlogCategory / BlogTag. Each taxonomy
    has a unique ``slug`` column with its own URL surface, so we
    auto-disambiguate by appending ``-2``, ``-3``, ... until free."""
    base = _normalize_slug(base_slug)
    if not base:
        return None
    q = model.query
    if exclude_id is not None:
        q = q.filter(model.id != exclude_id)
    used = {row.slug for row in q.all() if row.slug}
    candidate = base
    n = 2
    while candidate in used:
        candidate = f"{base}-{n}"
        n += 1
    return candidate


def _parse_date_only(value):
    """Parse a yyyy-mm-dd from the HTML5 date input. Returns None on
    empty / invalid input."""
    if not value:
        return None
    s = (value or "").strip()
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        return None


def _apply_meeting_schedule_changes():
    """Idempotent sweep that activates any pending schedule swaps that
    have reached their ``effective_date``. For each matching
    ``MeetingScheduleChange`` row:

      1. Delete the parent meeting's existing ``MeetingSchedule``
         rows.
      2. Materialise new ``MeetingSchedule`` rows from
         ``schedules_json``.
      3. Delete the change row itself.

    The "effective" comparison uses the *site-local* date — same
    convention the admin types when scheduling the change — so a
    change set for "Aug 15" goes live at the start of Aug 15 in the
    fellowship's timezone regardless of where the server lives.

    Safe to call on every meeting-related request; the query is a
    cheap index lookup and exits without writes when nothing's due."""
    from .timezone import now_local_naive
    import json as _json
    today = now_local_naive(_get_site_setting()).date()
    due = (MeetingScheduleChange.query
           .filter(MeetingScheduleChange.effective_date <= today)
           .all())
    if not due:
        return
    changed = False
    for chg in due:
        m = chg.meeting
        if m is None:
            # Orphaned (parent meeting was deleted before activation).
            db.session.delete(chg)
            changed = True
            continue
        try:
            entries = _json.loads(chg.schedules_json or "[]")
        except (ValueError, TypeError):
            entries = []
        # Wipe the current schedule set and rebuild from the stored
        # change payload. Loaded as MeetingSchedule rows (not raw SQL
        # delete) so SQLAlchemy's cascade + identity-map stays
        # consistent for any code still holding references.
        for s in list(m.schedules):
            db.session.delete(s)
        for e in entries:
            if not isinstance(e, dict):
                continue
            day = e.get("day")
            start_time = (e.get("start_time") or "").strip()
            if day is None or not start_time:
                continue
            duration = e.get("duration") or 60
            opens_time = (e.get("opens_time") or None)
            zacct = e.get("zoom_account_id")
            db.session.add(MeetingSchedule(
                meeting_id=m.id,
                day_of_week=int(day),
                start_time=start_time,
                duration_minutes=int(duration),
                opens_time=opens_time,
                zoom_account_id=zacct if zacct else None,
            ))
        db.session.delete(chg)
        changed = True
    if changed:
        try:
            db.session.commit()
        except Exception:  # noqa: BLE001
            db.session.rollback()


def _expire_meeting_alerts():
    """Idempotent sweep that clears any expired public alert messages
    on Meeting rows. When ``public_alert_expires_at`` is set and has
    passed in the site's local timezone, the message AND the expiry
    are both wiped so the alert disappears from public AND admin
    views without an admin having to clean it up. Safe to call on
    every request that surfaces meeting alerts."""
    from .timezone import now_local_naive
    cutoff = now_local_naive(_get_site_setting())
    q = Meeting.query.filter(Meeting.public_alert_expires_at.isnot(None),
                             Meeting.public_alert_expires_at <= cutoff)
    changed = False
    for m in q.all():
        m.public_alert_message = None
        m.public_alert_expires_at = None
        changed = True
    if changed:
        try:
            db.session.commit()
        except Exception:  # noqa: BLE001
            db.session.rollback()


def _apply_meeting_form(m, form, schedules, files=None):
    # Capture the previous effective slug *before* mutating name/slug so
    # the history row can record the URL the public site used to serve.
    _prev_public_slug = m.public_slug if m.id else None

    m.name = form["name"].strip()
    m.description = form.get("description", "").strip()
    m.alert_message = form.get("alert_message", "").strip() or None
    m.public_alert_message = form.get("public_alert_message", "").strip() or None
    # Public-alert expiration. Only honored when the admin checks the
    # "Expires" toggle AND types a datetime; otherwise the column is
    # cleared so the alert sticks until manually edited. Blank message
    # + an expiry doesn't make sense, so wipe the expiry when the
    # message itself is gone.
    if not m.public_alert_message:
        m.public_alert_expires_at = None
    elif form.get("public_alert_expires_enabled") == "1":
        m.public_alert_expires_at = _parse_post_dt(
            form.get("public_alert_expires_at"))
    else:
        m.public_alert_expires_at = None

    # Slug edits are gated to admins + frontend editors. Non-editors'
    # form submissions can't change the slug, even by hand-crafting a
    # POST — we silently ignore the field for them.
    if current_user.is_authenticated and current_user.can_edit_frontend():
        m.slug = _normalize_slug(form.get("slug"))
    mtype = form.get("meeting_type", "in_person")
    if mtype not in MEETING_TYPES:
        mtype = "in_person"
    m.meeting_type = mtype
    m.show_otp = form.get("show_otp") == "1"
    loc_choice = form.get("location_choice", "").strip()
    custom = form.get("location_custom", "").strip()
    if loc_choice == "__custom__":
        m.location = custom
    elif loc_choice:
        m.location = loc_choice
    else:
        m.location = custom  # fallback
    m.location_notes = form.get("location_notes", "").strip() or None
    # Extended-content blocks — toggle + per-block title/body fields.
    # Walk `ext_block_present` markers in submission order so the JS-
    # added cards persist in the order the admin arranged them.
    m.extended_content_enabled = form.get("extended_content_enabled") == "1"
    ext_blocks = []
    for raw_idx in form.getlist("ext_block_present"):
        try:
            i = int(raw_idx)
        except (TypeError, ValueError):
            continue
        title = (form.get(f"ext_block_{i}_title") or "").strip()
        body = (form.get(f"ext_block_{i}_body") or "").strip()
        if not (title or body):
            continue
        ext_blocks.append({"title": title[:200], "body": body[:20000]})
    if ext_blocks:
        import json as _json_ext
        m.extended_blocks_json = _json_ext.dumps(ext_blocks)
    else:
        m.extended_blocks_json = None
    if mtype == "in_person":
        m.zoom_enabled = False
        m.zoom_meeting_id = ""
        m.zoom_passcode = ""
        m.zoom_opens_time = ""
        m.zoom_link = ""
        m.zoom_account_id = None
        m.gmeet_enabled = False
        m.gmeet_link = ""
        m.gmeet_meeting_id = ""
        m.gmeet_passcode = ""
        m.teams_enabled = False
        m.teams_link = ""
        m.teams_meeting_id = ""
        m.teams_passcode = ""
    else:
        # Field values are always read/stored regardless of the per-platform
        # enable toggle, so disabling a platform keeps its details for an
        # easy re-enable. Display is gated by the *_enabled flags everywhere.
        m.zoom_enabled = form.get("zoom_enabled") == "1"
        m.zoom_meeting_id = form.get("zoom_meeting_id", "").strip()
        m.zoom_passcode = form.get("zoom_passcode", "").strip()
        m.zoom_opens_time = form.get("zoom_opens_time", "").strip()
        m.zoom_link = sanitize_url(form.get("zoom_link")) or ""
        acct_raw = form.get("zoom_account_id", "")
        m.zoom_account_id = int(acct_raw) if acct_raw else None
        m.gmeet_enabled = form.get("gmeet_enabled") == "1"
        m.gmeet_link = sanitize_url(form.get("gmeet_link")) or ""
        m.gmeet_meeting_id = form.get("gmeet_meeting_id", "").strip()
        m.gmeet_passcode = form.get("gmeet_passcode", "").strip()
        m.teams_enabled = form.get("teams_enabled") == "1"
        m.teams_link = sanitize_url(form.get("teams_link")) or ""
        m.teams_meeting_id = form.get("teams_meeting_id", "").strip()
        m.teams_passcode = form.get("teams_passcode", "").strip()
    if files is not None:
        uploaded = files.get("logo")
        if uploaded and uploaded.filename:
            if m.logo_filename:
                _delete_upload(m.logo_filename)
            m.logo_filename, _ = _save_upload(uploaded)
    if form.get("remove_logo") == "1" and m.logo_filename:
        _delete_upload(m.logo_filename)
        m.logo_filename = None
    # Replace schedules
    for s in list(m.schedules):
        db.session.delete(s)
    for e in schedules:
        db.session.add(MeetingSchedule(
            meeting=m, day_of_week=e["day"], start_time=e["start_time"],
            duration_minutes=e["duration"], opens_time=e.get("opens_time"),
            zoom_account_id=e["zoom_account_id"]))

    # Slug-change history. Only meaningful for existing meetings — new
    # ones have no "previous URL" to redirect from. Captures any change
    # to the effective public slug, whether it came from the explicit
    # ``slug`` field flipping or from the meeting being renamed (which
    # changes the auto-derived slug).
    if _prev_public_slug and _prev_public_slug != m.public_slug:
        _record_slug_change("meeting", m.id, _prev_public_slug, m.public_slug)


def _meeting_file_return(m, category):
    """Where a meeting file's add / edit / delete goes back to: the
    meeting editor's Files tab when it came from there (its forms send
    return_to=editor), otherwise the meeting's page at that category."""
    if request.form.get("return_to") == "editor":
        return url_for("main.meeting_edit", slug=m.public_slug) + "#files"
    return url_for("main.meeting_detail", slug=m.public_slug) + f"#{category}"


def _meeting_editor_context(meeting):
    """What meeting_edit.html needs besides the meeting itself."""
    return {
        "meeting": meeting,
        "zoom_accounts": ZoomAccount.query.order_by(ZoomAccount.name).all(),
        "locations": Location.query.order_by(Location.name).all(),
        "all_libraries": Library.query.order_by(Library.name).all(),
    }


@bp.route("/meetings/new", methods=["GET", "POST"])
@meeting_admin_required
def meeting_new():
    """The meeting editor for a new meeting (meeting_edit.html). Creating
    it lands on its own editor, where files can then be added."""
    if request.method == "GET":
        return render_template("meeting_edit.html", **_meeting_editor_context(None))
    schedules, err = _parse_schedule_form(request.form)
    if err:
        flash(err, "danger")
        return redirect(url_for("main.meeting_new"))
    name = (request.form.get("name") or "").strip()
    if not name:
        flash("Name is required", "danger")
        return redirect(url_for("main.meeting_new"))
    m = Meeting(name=name)
    _apply_meeting_form(m, request.form, schedules, request.files)
    if "library_ids" in request.form:
        db.session.add(m)
        db.session.flush()
        _apply_library_selections(m, request.form)
    db.session.add(m)
    db.session.commit()
    from . import activity
    activity.log("meeting.create", entity_type="meeting", entity_id=m.id,
                 summary=f"Created meeting “{m.name}”")
    flash("Meeting created", "success")
    return redirect(url_for("main.meeting_edit", slug=m.public_slug))


def _resolve_meeting_by_slug(slug):
    """Return the Meeting whose ``public_slug`` matches ``slug``, or
    ``None``. Mirrors ``_resolve_library_by_slug`` — case-insensitive
    on the URL side; first match wins on the rare collision."""
    target = (slug or "").lower()
    if not target:
        return None
    rows = Meeting.query.all()
    return next((m for m in rows if m.public_slug == target), None)


def _resolve_meeting_location(meeting, locations):
    """Match a meeting's free-text ``location`` string to a saved Location
    row and produce an "Open in Maps" URL.

    Tolerant of minor typos (e.g. "Triange Club" → "Triangle Club"): an
    exact normalized-name match wins; otherwise the closest name by
    difflib ratio above a high threshold (0.86) is accepted so a
    one-character slip still resolves while genuinely different names
    don't. Returns ``(location_record_or_None, maps_url_or_None)``."""
    import difflib
    from urllib.parse import quote_plus
    raw = (meeting.location or "").strip()
    if not raw:
        return None, None
    norm = raw.lower()
    record = next((l for l in locations if l.name and l.name.strip().lower() == norm), None)
    if record is None and locations:
        best, best_ratio = None, 0.0
        for l in locations:
            if not l.name:
                continue
            r = difflib.SequenceMatcher(None, norm, l.name.strip().lower()).ratio()
            if r > best_ratio:
                best, best_ratio = l, r
        if best_ratio >= 0.86:
            record = best
    # Maps URL: an explicit one on the record wins; otherwise build a
    # Google Maps search from the best address text available.
    if record and record.maps_url:
        maps_url = record.maps_url
    else:
        query = (" ".join([record.name or ""] + record.address_lines())
                 if record else raw).strip()
        maps_url = ("https://www.google.com/maps/search/?api=1&query=" + quote_plus(query)
                    if query else None)
    return record, maps_url


@bp.route("/meetings/<slug>")
@login_required
def meeting_detail(slug):
    _expire_meeting_alerts()
    _apply_meeting_schedule_changes()
    m = _resolve_meeting_by_slug(slug) or abort(404)
    locations = Location.query.order_by(Location.name).all()
    location_record, location_maps_url = _resolve_meeting_location(m, locations)
    # Site policy: every signed-in role may host — the host-account
    # password and OTP surfaces render for viewers too.
    zoom_password = decrypt(m.zoom_account.password_enc) if m.zoom_account else ""
    otp_email = ZoomOtpEmail.query.first()
    from .timezone import now_local_naive
    today_dow = now_local_naive(_get_site_setting()).weekday()  # 0 = Monday, as schedules
    return render_template("meeting_detail.html", meeting=m, today_dow=today_dow,
                           locations=locations, zoom_account_password=zoom_password,
                           location_record=location_record, location_maps_url=location_maps_url,
                           otp_email=otp_email)


@bp.route("/meetings/<int:mid>")
@login_required
def meeting_detail_legacy(mid):
    """Legacy id-based URL — 301 to the slug equivalent so external
    bookmarks survive the rename."""
    m = db.session.get(Meeting, mid) or abort(404)
    return redirect(url_for("main.meeting_detail", slug=m.public_slug), code=301)


@bp.route("/meetings/<slug>/edit", methods=["GET", "POST"])
@editor_required
def meeting_edit(slug):
    """The meeting editor (meeting_edit.html). Its save bar posts here
    through fetch and gets JSON back; a plain form post redirects."""
    m = _resolve_meeting_by_slug(slug) or abort(404)
    if request.method == "GET":
        return render_template("meeting_edit.html", **_meeting_editor_context(m))
    wants_json = _post_save_wants_json()
    if not (request.form.get("name") or "").strip():
        flash("Name is required", "danger")
        if wants_json:
            return _editor_save_failed()
        return redirect(url_for("main.meeting_edit", slug=m.public_slug))
    schedules, err = _parse_schedule_form(request.form, meeting_id=m.id)
    if err:
        flash(err, "danger")
        if wants_json:
            return _editor_save_failed()
        return redirect(url_for("main.meeting_edit", slug=m.public_slug))
    _apply_meeting_form(m, request.form, schedules, request.files)
    if "library_ids" in request.form:
        _apply_library_selections(m, request.form)
    db.session.commit()
    from . import activity
    activity.log("meeting.update", entity_type="meeting", entity_id=m.id,
                 summary=f"Updated meeting “{m.name}”")
    flash("Meeting saved", "success")
    if wants_json:
        payload = _editor_save_payload(m.public_slug, m.slug)
        # A new name or URL moves the editor: the next save posts to the
        # new address, and the address bar follows.
        payload["form_action"] = url_for("main.meeting_edit", slug=m.public_slug)
        payload["page_url"] = payload["form_action"]
        payload["logo"] = (url_for("main.meeting_logo", mid=m.id, v=int(time.time()))
                           if m.logo_filename else None)
        return jsonify(payload)
    return redirect(url_for("main.meeting_edit", slug=m.public_slug))


@bp.app_template_filter("serialize_schedule_change")
def _serialize_schedule_change(chg):
    """JSON shape the meeting modal's Scheduled-changes editor renders
    from. Entries gain an ``end_time`` (derived from start + duration)
    so the editor can refill its Start / End inputs when the admin
    edits a queued change."""
    import json as _json
    try:
        raw = _json.loads(chg.schedules_json or "[]")
    except (TypeError, ValueError):
        raw = []
    entries = []
    for e in raw if isinstance(raw, list) else []:
        start = (e.get("start_time") or "").strip()
        end = ""
        try:
            h, m = start.split(":")
            total = (int(h) * 60 + int(m) + int(e.get("duration") or 60)) % (24 * 60)
            end = f"{total // 60:02d}:{total % 60:02d}"
        except (ValueError, TypeError):
            pass
        entries.append({"day": e.get("day"), "start_time": start, "end_time": end,
                        "duration": e.get("duration"), "opens_time": e.get("opens_time") or ""})
    return {"id": chg.id,
            "effective_date": chg.effective_date.isoformat() if chg.effective_date else "",
            "note": chg.note or "",
            "entries": entries}


@bp.route("/meetings/<int:mid>/schedule-changes/sync", methods=["POST"])
@editor_required
def meeting_schedule_changes_sync(mid):
    """Commit the meeting modal's staged Scheduled-changes edits in one
    go, alongside the modal's main Save.

    JSON body::

        {"meeting_type": "...", "zoom_account_id": "..." | "",
         "upserts": [{"id": int | null, "effective_date": "YYYY-MM-DD",
                      "note": str,
                      "entries": [{"day", "start_time", "end_time",
                                   "opens_time"}]}],
         "deletes": [int, ...]}

    ``meeting_type`` / ``zoom_account_id`` come from the modal as
    currently edited (not the stored row) so a change queued in the
    same Save as a type switch validates against the new type. Every
    upsert runs through ``_parse_schedule_form`` like the live
    schedule does. All-or-nothing: the first bad entry rolls the whole
    batch back and comes back as ``{"ok": false, "error": …}``. On
    success, returns the meeting's full pending list."""
    import json as _json
    from werkzeug.datastructures import MultiDict
    m = db.session.get(Meeting, mid) or abort(404)
    payload = request.get_json(silent=True) or {}
    upserts = payload.get("upserts") or []
    deletes = payload.get("deletes") or []
    if not isinstance(upserts, list) or not isinstance(deletes, list):
        return jsonify(ok=False, error="Malformed schedule-change payload."), 400
    mtype = (payload.get("meeting_type") or m.meeting_type or "in_person")
    acct = payload.get("zoom_account_id")
    if acct is None:
        acct = str(m.zoom_account_id) if m.zoom_account_id else ""

    def _fail(msg):
        db.session.rollback()
        return jsonify(ok=False, error=msg), 400

    def _own(cid):
        try:
            chg = db.session.get(MeetingScheduleChange, int(cid))
        except (TypeError, ValueError):
            return None
        return chg if chg and chg.meeting_id == m.id else None

    created = updated = removed = 0
    for cid in deletes:
        chg = _own(cid)
        if chg:
            db.session.delete(chg)
            removed += 1
    for up in upserts:
        if not isinstance(up, dict):
            return _fail("Malformed schedule-change payload.")
        try:
            eff_date = datetime.strptime((up.get("effective_date") or "").strip(), "%Y-%m-%d").date()
        except (TypeError, ValueError):
            return _fail("Pick a valid effective date for each scheduled change.")
        sub_form = MultiDict()
        sub_form["meeting_type"] = mtype
        sub_form["zoom_account_id"] = str(acct or "")
        for e in up.get("entries") or []:
            if not isinstance(e, dict):
                continue
            sub_form.add("schedule_day", str(e.get("day", "")))
            sub_form.add("schedule_time", (e.get("start_time") or "").strip())
            sub_form.add("schedule_end", (e.get("end_time") or "").strip())
            sub_form.add("schedule_opens", (e.get("opens_time") or "").strip())
        try:
            entries, err = _parse_schedule_form(sub_form, meeting_id=m.id)
        except (TypeError, ValueError):
            return _fail("One of the scheduled-change times isn't valid.")
        when = eff_date.strftime("%b %-d, %Y")
        if err:
            return _fail(f"Change effective {when}: {err}")
        if not entries:
            return _fail(f"Change effective {when}: add at least one day + start time.")
        note = (up.get("note") or "").strip()[:500] or None
        chg = _own(up["id"]) if up.get("id") else None
        if up.get("id") and not chg:
            return _fail("That scheduled change no longer exists — reopen the meeting and try again.")
        if chg is None:
            chg = MeetingScheduleChange(
                meeting_id=m.id,
                created_by=current_user.id if current_user.is_authenticated else None,
            )
            db.session.add(chg)
            created += 1
        else:
            updated += 1
        chg.effective_date = eff_date
        chg.note = note
        chg.schedules_json = _json.dumps(entries)
    db.session.commit()
    from . import activity
    for verb, n in (("create", created), ("update", updated), ("delete", removed)):
        if n:
            label = {"create": "Queued", "update": "Updated", "delete": "Cancelled"}[verb]
            activity.log(f"meeting.schedule_change.{verb}",
                         entity_type="meeting", entity_id=m.id,
                         summary=f"{label} {n} scheduled change{'s' if n != 1 else ''} for “{m.name}”")
    db.session.refresh(m)
    return jsonify(ok=True, changes=[_serialize_schedule_change(c) for c in m.schedule_changes])


@bp.route("/meetings/<int:mid>.json")
@editor_required
def meeting_json(mid):
    """Asset endpoint — kept on the int:mid form because callers are
    JS fetches that already have the meeting id in hand. Editor-gated:
    the payload carries the Zoom passcode and account assignments."""
    m = db.session.get(Meeting, mid) or abort(404)
    return jsonify({
        "id": m.id, "name": m.name, "description": m.description or "",
        "location": m.location or "",
        "zoom_meeting_id": m.zoom_meeting_id or "",
        "zoom_passcode": m.zoom_passcode or "",
        "zoom_opens_time": m.zoom_opens_time or "",
        "schedules": [{"day": s.day_of_week, "start_time": s.start_time,
                       "duration": s.duration_minutes,
                       "zoom_account_id": s.zoom_account_id} for s in m.schedules],
    })


@bp.route("/meetings/<slug>/delete", methods=["POST"])
@meeting_admin_required
def meeting_delete(slug):
    m = _resolve_meeting_by_slug(slug) or abort(404)
    from . import activity
    activity.log("meeting.delete", entity_type="meeting", entity_id=m.id,
                 summary=f"Deleted meeting “{m.name}”")
    db.session.delete(m)
    db.session.commit()
    flash("Meeting deleted", "success")
    return redirect(url_for("main.meetings"))


@bp.route("/meetings/<slug>/archive", methods=["POST"])
@admin_required
def meeting_archive(slug):
    from datetime import datetime
    m = _resolve_meeting_by_slug(slug) or abort(404)
    m.archived_at = datetime.utcnow()
    db.session.commit()
    flash(f"Archived “{m.name}”", "success")
    return redirect(url_for("main.meetings"))


@bp.route("/meetings/<slug>/unarchive", methods=["POST"])
@admin_required
def meeting_unarchive(slug):
    m = _resolve_meeting_by_slug(slug) or abort(404)
    m.archived_at = None
    db.session.commit()
    flash(f"Restored “{m.name}”", "success")
    return redirect(url_for("main.meetings", show="archived"))


@bp.route("/meetings/<slug>/libraries", methods=["POST"])
@editor_required
def meeting_libraries(slug):
    m = _resolve_meeting_by_slug(slug) or abort(404)
    ids = request.form.getlist("library_ids", type=int)
    m.libraries = Library.query.filter(Library.id.in_(ids)).all() if ids else []
    db.session.commit()
    flash("Libraries updated for meeting", "success")
    return redirect(url_for("main.meeting_detail", slug=m.public_slug))


# --- Locations ---

def _location_address_payload():
    """Pull street/city/state/zip from the request form, sync the
    legacy `address` column from those parts so callers reading the
    single-string field stay correct, and return the dict that
    `Location` columns can be **-spread into."""
    street = (request.form.get("street") or "").strip() or None
    city   = (request.form.get("city") or "").strip() or None
    state  = (request.form.get("state") or "").strip() or None
    zipc   = (request.form.get("zip_code") or "").strip() or None
    csz_parts = [p for p in [city, " ".join(p for p in [state, zipc] if p) or None] if p]
    csz_line = ", ".join(p for p in [city, " ".join(p for p in [state, zipc] if p)] if p) \
               if (city or state or zipc) else ""
    address_lines = [p for p in [street, csz_line] if p]
    address = "\n".join(address_lines) if address_lines else None
    # Legacy single-line fallback — admins authoring with the old form
    # may still post `address` directly; honour it when none of the
    # split fields are filled in.
    if not address and (request.form.get("address") or "").strip():
        address = request.form.get("address").strip()
    return {"street": street, "city": city, "state": state, "zip_code": zipc,
            "address": address}


def _can_edit_locations():
    """Locations gate — admins always; frontend editors too once the
    capability is granted (admin-only today, semantically aligned
    with footer editing). Centralised so the listing route, the
    create/edit/delete handlers, and any future API all use the same
    rule."""
    return current_user.is_admin() or current_user.can_edit_frontend()


@bp.route("/locations")
@login_required
def locations():
    if not _can_edit_locations():
        flash("You don't have permission to manage Meeting Locations.", "danger")
        return redirect(url_for("main.index"))
    from .models import IntergroupOfficer, Fellowship
    items = Location.query.order_by(Location.name).all()
    # The Public Information Chair is always on the officers list, as its
    # card says (a no-op write when it already matches).
    _sync_pic_officer()
    db.session.commit()
    officers = (IntergroupOfficer.query
                .order_by(IntergroupOfficer.sort_order, IntergroupOfficer.id)
                .all())
    fellowships = (Fellowship.query
                   .order_by(Fellowship.sort_order, Fellowship.id)
                   .all())
    pic = _pic_officer()
    return render_template("locations.html", locations=items, officers=officers,
                           fellowships=fellowships, pic_officer_id=pic.id if pic else None)


# The officer that mirrors Settings → Global's Public Information Chair
# card: always on the officers list, under the card's title and with its
# name, phone and email, and never deleted from there. Marked is_pic;
# before that flag existed it was the row titled Public Information Chair,
# which is adopted the first time it's looked for.
PIC_OFFICER_ROLE = "Public Information Chair"


def _pic_officer(create=False):
    from .models import IntergroupOfficer
    o = (IntergroupOfficer.query.filter_by(is_pic=True)
         .order_by(IntergroupOfficer.sort_order, IntergroupOfficer.id).first())
    if o is None:
        s = _get_site_setting()
        titles = {PIC_OFFICER_ROLE.lower(), (s.pic_role_label if s else PIC_OFFICER_ROLE).lower()}
        o = next((x for x in IntergroupOfficer.query.order_by(IntergroupOfficer.sort_order, IntergroupOfficer.id)
                  if (x.role or "").strip().lower() in titles), None)
        if o is not None:
            o.is_pic = True
    if o is None and create:
        o = IntergroupOfficer(role=PIC_OFFICER_ROLE, sort_order=0, is_pic=True)
        db.session.add(o)
    return o


def _sync_pic_officer():
    """Copy the Public Information Chair card onto its officer row,
    adding the row if it's missing. The caller commits."""
    s = _get_site_setting()
    o = _pic_officer(create=True)
    o.role = s.pic_role_label if s else PIC_OFFICER_ROLE
    o.name = (s.pic_name if s else None) or None
    o.phone = (s.pic_phone if s else None) or None
    o.email = (s.pic_email if s else None) or None
    return o


@bp.route("/officers/save", methods=["POST"])
@login_required
def officers_save():
    """Save the repeatable Intergroup officers table from Settings →
    Global. Mirrors the form-array pattern used by /intergroupemail/edit:
    arrays of ids / roles / names / phones / emails, one slot per row.
    Empty rows are dropped. Existing rows whose ids aren't in the
    submission are deleted, so unchecking-by-removal works.
    """
    if not _can_edit_locations():
        flash("You don't have permission to manage Intergroup officers.", "danger")
        return redirect(url_for("main.index"))
    from .models import IntergroupOfficer
    ids = request.form.getlist("officer_id")
    roles = request.form.getlist("officer_role")
    names = request.form.getlist("officer_name")
    phones = request.form.getlist("officer_phone")
    emails = request.form.getlist("officer_email")
    existing = {o.id: o for o in IntergroupOfficer.query.all()}
    pic = _pic_officer()
    seen = {pic.id} if pic else set()
    for pos, (oid, role, name, phone, email) in enumerate(
        zip(ids, roles, names, phones, emails)
    ):
        role = (role or "").strip()
        name = (name or "").strip()
        phone = (phone or "").strip()
        email = (email or "").strip()
        # Drop rows where every cell is blank — they're empty placeholder
        # rows the admin opened with "+ Add officer" but never filled in.
        if not role and not name and not phone and not email:
            continue
        if pic and oid == str(pic.id):
            # Its details come from the Public Information Chair card;
            # only its place in the list is taken from here.
            pic.sort_order = pos
            continue
        if oid and oid.isdigit() and int(oid) in existing:
            o = existing[int(oid)]
            o.role = role
            o.name = name or None
            o.phone = phone or None
            o.email = email or None
            o.sort_order = pos
            seen.add(o.id)
        else:
            db.session.add(IntergroupOfficer(
                role=role,
                name=name or None,
                phone=phone or None,
                email=email or None,
                sort_order=pos,
            ))
    for oid, o in existing.items():
        if oid not in seen:
            db.session.delete(o)
    _sync_pic_officer()
    db.session.commit()
    flash("Intergroup officers updated", "success")
    return redirect(url_for("main.locations",
                            **({"embed": "1"} if request.values.get("embed") == "1" else {})))


@bp.route("/fellowships/save", methods=["POST"])
@login_required
def fellowships_save():
    """Save the repeatable Fellowships Index table from Settings →
    Global. Same form-array reconciliation pattern as officers_save:
    parallel ``fellowship_*`` arrays, one slot per row. Empty rows
    (no name) are dropped. Existing rows whose ids aren't in the
    submission are deleted, so unchecking-by-row-removal works.

    Each row submits exactly one ``fellowship_is_virtual`` value
    ("0" or "1") via a hidden input that the per-row JS keeps in
    lockstep with the visible Virtual toggle. That contract is what
    keeps the parallel arrays aligned — a missing or doubled-up
    submission would shift every subsequent row's virtual flag, so
    the template must always render the hidden input alongside the
    checkbox. Virtual rows have their country + state_region wiped
    at save time so a future toggle back to regional starts clean.
    """
    if not _can_edit_locations():
        flash("You don't have permission to manage the Fellowships Index.", "danger")
        return redirect(url_for("main.index"))
    from .models import Fellowship
    ids       = request.form.getlist("fellowship_id")
    names     = request.form.getlist("fellowship_name")
    countries = request.form.getlist("fellowship_country")
    regions   = request.form.getlist("fellowship_state_region")
    urls      = request.form.getlist("fellowship_url")
    raw_virtual = request.form.getlist("fellowship_is_virtual")
    virtuals = [v == "1" for v in raw_virtual]
    existing = {f.id: f for f in Fellowship.query.all()}
    seen = set()
    rows = list(zip(ids, names, virtuals, countries, regions, urls))
    for pos, (fid, name, is_virtual, country, region, url) in enumerate(rows):
        name = (name or "").strip()
        if not name:
            # Blank rows are placeholders the admin opened with
            # +Add but never filled in. Drop them silently.
            continue
        country = (country or "").strip()
        region = (region or "").strip()
        url = (url or "").strip()
        if is_virtual:
            country = ""
            region = ""
        if fid and fid.isdigit() and int(fid) in existing:
            f = existing[int(fid)]
            f.name = name
            f.is_virtual = bool(is_virtual)
            f.country = country or None
            f.state_region = region or None
            f.url = url or None
            f.sort_order = pos
            seen.add(f.id)
        else:
            db.session.add(Fellowship(
                name=name,
                is_virtual=bool(is_virtual),
                country=country or None,
                state_region=region or None,
                url=url or None,
                sort_order=pos,
            ))
    for fid, f in existing.items():
        if fid not in seen:
            db.session.delete(f)
    db.session.commit()
    flash("Fellowships Index updated", "success")
    return redirect(url_for("main.locations",
                            **({"embed": "1"} if request.values.get("embed") == "1" else {})))


@bp.route("/locations/new", methods=["POST"])
@login_required
def location_new():
    if not _can_edit_locations():
        flash("You don't have permission to manage Meeting Locations.", "danger")
        return redirect(url_for("main.index"))
    name = request.form["name"].strip()
    ltype = request.form.get("location_type", "in_person")
    if ltype not in ("in_person", "online"):
        ltype = "in_person"
    payload = _location_address_payload()
    from .safeurl import sanitize_url
    maps_url    = sanitize_url(request.form.get("maps_url"))
    website_url = sanitize_url(request.form.get("website_url"))
    notes       = request.form.get("notes", "").strip() or None
    if ltype == "online":
        payload = {"street": None, "city": None, "state": None, "zip_code": None, "address": None}
        maps_url = None
    if not name:
        flash("Name required", "danger")
    elif Location.query.filter_by(name=name).first():
        flash("Location already exists", "danger")
    else:
        db.session.add(Location(name=name, location_type=ltype,
                                maps_url=maps_url, website_url=website_url,
                                notes=notes, **payload))
        db.session.commit()
        flash("Location added", "success")
    return redirect(url_for("main.locations", **({"embed": "1"} if request.values.get("embed") == "1" else {})))


@bp.route("/locations/<int:lid>/edit", methods=["POST"])
@login_required
def location_edit(lid):
    if not _can_edit_locations():
        flash("You don't have permission to manage Meeting Locations.", "danger")
        return redirect(url_for("main.index"))
    loc = db.session.get(Location, lid) or abort(404)
    loc.name = request.form["name"].strip()
    ltype = request.form.get("location_type", "in_person")
    if ltype not in ("in_person", "online"):
        ltype = "in_person"
    loc.location_type = ltype
    # Notes + website URL apply to both in-person and online locations.
    from .safeurl import sanitize_url
    loc.notes       = request.form.get("notes", "").strip() or None
    loc.website_url = sanitize_url(request.form.get("website_url"))
    if ltype == "online":
        loc.street = loc.city = loc.state = loc.zip_code = None
        loc.address = None
        loc.maps_url = None
    else:
        payload = _location_address_payload()
        loc.street    = payload["street"]
        loc.city      = payload["city"]
        loc.state     = payload["state"]
        loc.zip_code  = payload["zip_code"]
        loc.address   = payload["address"]
        loc.maps_url  = sanitize_url(request.form.get("maps_url"))
    db.session.commit()
    flash("Location updated", "success")
    return redirect(url_for("main.locations", **({"embed": "1"} if request.values.get("embed") == "1" else {})))


@bp.route("/locations/<int:lid>/delete", methods=["POST"])
@login_required
def location_delete(lid):
    if not _can_edit_locations():
        flash("You don't have permission to manage Meeting Locations.", "danger")
        return redirect(url_for("main.index"))
    loc = db.session.get(Location, lid) or abort(404)
    db.session.delete(loc)
    db.session.commit()
    flash("Location deleted", "success")
    return redirect(url_for("main.locations", **({"embed": "1"} if request.values.get("embed") == "1" else {})))


# --- Custom Nav Links ---

def _navlinks_redirect():
    """Redirect after a nav-link CRUD operation. The modal-driven flow
    in the Settings → Sidebar tab posts from any page, so prefer the
    referrer over the standalone /nav-links page (which is no longer
    surfaced in the UI). Falls back to /nav-links for backward compat
    if request.referrer isn't set."""
    if request.values.get("embed") == "1":
        return redirect(url_for("main.nav_links", embed="1"))
    return redirect(_safe_referrer() or url_for("main.nav_links"))


@bp.route("/nav-links")
@login_required
def nav_links():
    if not current_user.is_admin():
        flash("Admins only", "danger")
        return redirect(url_for("main.index"))
    items = NavLink.query.order_by(NavLink.position, NavLink.id).all()
    return render_template("nav_links.html", nav_links=items)


@bp.route("/nav-links/new", methods=["POST"])
@admin_required
def nav_link_new():
    title = (request.form.get("title") or "").strip()
    url = (request.form.get("url") or "").strip()
    if not title or not url:
        flash("Title and URL required", "danger")
    else:
        pos = (db.session.query(db.func.coalesce(db.func.max(NavLink.position), -1)).scalar() or -1) + 1
        db.session.add(NavLink(title=title[:100], url=url[:1000], position=pos))
        db.session.commit()
        flash("Navigation link added", "success")
    return _navlinks_redirect()


@bp.route("/nav-links/<int:nid>/edit", methods=["POST"])
@admin_required
def nav_link_edit(nid):
    n = db.session.get(NavLink, nid) or abort(404)
    title = (request.form.get("title") or "").strip()
    url = (request.form.get("url") or "").strip()
    if not title or not url:
        flash("Title and URL required", "danger")
    else:
        n.title = title[:100]
        n.url = url[:1000]
        db.session.commit()
        flash("Navigation link updated", "success")
    return _navlinks_redirect()


@bp.route("/nav-links/reorder", methods=["POST"])
@admin_required
def nav_link_reorder():
    data = request.get_json(silent=True) or {}
    order = data.get("order") or []
    for pos, nid in enumerate(order):
        try:
            nid = int(nid)
        except (TypeError, ValueError):
            continue
        n = db.session.get(NavLink, nid)
        if n:
            n.position = pos
    db.session.commit()
    return jsonify({"ok": True})


@bp.route("/nav-links/<int:nid>/delete", methods=["POST"])
@admin_required
def nav_link_delete(nid):
    n = db.session.get(NavLink, nid) or abort(404)
    db.session.delete(n)
    db.session.commit()
    flash("Navigation link deleted", "success")
    return _navlinks_redirect()


@bp.route("/meetings/<int:mid>/logo")
@login_required
def meeting_logo(mid):
    m = db.session.get(Meeting, mid) or abort(404)
    if not m.logo_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], m.logo_filename)


# --- Zoom Accounts ---

def _zoom_busy(s):
    """When a meeting time holds its Zoom account, in minutes from
    midnight: from when the room opens (``opens_time``, else the start)
    to the end, cut at midnight."""
    start = s.start_minutes()
    if s.opens_time:
        try:
            h, m = s.opens_time.split(":")
            start = min(start, int(h) * 60 + int(m))
        except ValueError:
            pass
    return start, min(s.end_minutes(), 24 * 60)


def _zoom_conflicts(schedules):
    """Ids of the meeting times that overlap another on the same account
    and day (counting from when the room opens), and the accounts that
    have any."""
    by = {}
    for s in schedules:
        if s.zoom_account_id:
            by.setdefault((s.zoom_account_id, s.day_of_week), []).append(s)
    ids, accts = set(), set()
    for (acct, _day), slots in by.items():
        for i in range(len(slots)):
            for j in range(i + 1, len(slots)):
                (a0, a1), (b0, b1) = _zoom_busy(slots[i]), _zoom_busy(slots[j])
                if a0 < b1 and b0 < a1:
                    ids.update((slots[i].id, slots[j].id))
                    accts.add(acct)
    return ids, accts


def _short_range(a, b):
    """A compact time range for a calendar block: "7–9 AM", "8:45–10 AM",
    "11:30 AM–1 PM"."""
    def part(m):
        h, mm = (m // 60) % 24, m % 60
        return (str(h % 12 or 12) + (f":{mm:02d}" if mm else "")), ("AM" if h < 12 else "PM")
    (t0, p0), (t1, p1) = part(a), part(b)
    return f"{t0}–{t1} {p1}" if p0 == p1 else f"{t0} {p0}–{t1} {p1}"


# Account colors in the calendar, by the account's place in name order
# (so a color stays with its account whatever is filtered).
ZOOM_COLORS = 6


def _zoom_week(accounts, schedules, all_accounts):
    """The week grid: for each day (Sunday first) the blocks to place,
    each with its account's lane and color and its spot in time; plus
    the hours shown. Each account is a lane across every day; times
    that overlap on one account split that lane."""
    shown = [a.id for a in accounts]
    lane_of = {aid: i for i, aid in enumerate(shown)}
    color_of = {a.id: i % ZOOM_COLORS for i, a in enumerate(sorted(all_accounts, key=lambda a: a.name.lower()))}
    mine = [s for s in schedules if s.zoom_account_id in lane_of]
    if mine:
        lo = min(_zoom_busy(s)[0] for s in mine)
        hi = max(_zoom_busy(s)[1] for s in mine)
    else:
        lo, hi = 8 * 60, 20 * 60
    start = min(6 * 60, (lo // 60) * 60)
    end = min(24 * 60, max(22 * 60, -(-hi // 60) * 60))
    span = end - start
    days = []
    for d in (6, 0, 1, 2, 3, 4, 5):
        blocks = []
        for aid in shown:
            slots = sorted((s for s in mine if s.zoom_account_id == aid and s.day_of_week == d),
                           key=lambda s: _zoom_busy(s))
            # Overlapping times share the lane side by side: each takes
            # the first free column of its cluster.
            cluster, cols_end = [], []
            def flush():
                for blk in cluster:
                    blk["cols"] = len(cols_end)
                blocks.extend(cluster)
            for s in slots:
                b0, b1 = _zoom_busy(s)
                if cluster and b0 >= max(c for c in cols_end):
                    flush()
                    cluster, cols_end = [], []
                col = next((i for i, e in enumerate(cols_end) if e <= b0), None)
                if col is None:
                    col = len(cols_end)
                    cols_end.append(b1)
                else:
                    cols_end[col] = b1
                cluster.append({"s": s, "lane": lane_of[aid], "color": color_of.get(aid, 0),
                                "col": col, "start": b0, "end": b1, "label": _short_range(b0, b1),
                                "top": (b0 - start) / span * 100,
                                "height": max(b1 - b0, 15) / span * 100})
            if cluster:
                flush()
        days.append({"day": d, "blocks": blocks})
    return {"days": days, "start": start, "end": end, "hours": list(range(start // 60, end // 60)),
            "lanes": max(len(shown), 1), "color_of": color_of}


@bp.route("/zoom-accounts")
@login_required
def zoom_accounts():
    """Zoom accounts in the File Browser layout: search (name, sign-in or
    notes, live), an Overlaps filter, sort, List or Grid, and the
    one-time passcode tools in the sidebar. ``tab=calendar`` shows the
    weekly assignment calendar for the accounts found."""
    Z = ZoomAccount
    tab = "calendar" if request.args.get("tab") == "calendar" else "accounts"
    only = "overlaps" if request.args.get("only") == "overlaps" else ""
    sort = (request.args.get("sort") or request.cookies.get("view-zoom-sort") or "name_asc").strip()
    view = request.args.get("view") or request.cookies.get("view-zoom") or "list"
    view = "grid" if view == "grid" else "list"
    q_text = (request.args.get("q") or "").strip()

    schedules = (MeetingSchedule.query
                 .filter(MeetingSchedule.zoom_account_id.isnot(None)).all())
    conflict_ids, conflict_accts = _zoom_conflicts(schedules)
    base = Z.query
    if q_text:
        like = f"%{q_text}%"
        base = base.filter(db.or_(Z.name.ilike(like), Z.username.ilike(like), Z.notes.ilike(like)))
    found = base.all()
    only_counts = {"": len(found), "overlaps": sum(1 for a in found if a.id in conflict_accts)}
    accounts = [a for a in found if not only or a.id in conflict_accts]
    acct = request.args.get("acct", type=int)
    if acct and any(a.id == acct for a in accounts):
        accounts = [a for a in accounts if a.id == acct]
    else:
        acct = None
    uses = {}
    for s in schedules:
        uses[s.zoom_account_id] = uses.get(s.zoom_account_id, 0) + 1
    key, direction = sort.rsplit("_", 1) if "_" in sort else ("name", "asc")
    if key == "uses":
        accounts.sort(key=lambda a: (uses.get(a.id, 0), a.name.lower()), reverse=direction == "desc")
    else:
        sort = "name_desc" if sort == "name_desc" else "name_asc"
        accounts.sort(key=lambda a: a.name.lower(), reverse=sort == "name_desc")

    all_accounts = Z.query.all()
    week = _zoom_week(accounts, schedules, all_accounts) if tab == "calendar" else None
    from .timezone import now_local_naive
    now = now_local_naive(_get_site_setting())
    otp = _get_otp_email()
    resp = current_app.make_response(render_template(
        "zoom_accounts.html", accounts=accounts, uses=uses, week=week, acct=acct,
        all_accounts=sorted(all_accounts, key=lambda a: a.name.lower()),
        conflict_ids=conflict_ids, conflict_accts=conflict_accts,
        today_dow=now.weekday(), now_min=now.hour * 60 + now.minute,
        otp=otp, tab=tab, only=only, sort=sort, view=view, q=q_text,
        only_counts=only_counts, total=Z.query.count()))
    resp.set_cookie("view-zoom", view, max_age=60*60*24*365, samesite="Lax")
    resp.set_cookie("view-zoom-sort", sort, max_age=60*60*24*365, samesite="Lax")
    return resp


def _zoom_account_page(acct):
    """The editor page for a new (``acct`` None) or existing account,
    with the meetings using it and which of their times overlap."""
    slots, conflict_ids = [], set()
    if acct:
        slots = (MeetingSchedule.query.filter_by(zoom_account_id=acct.id).all())
        slots.sort(key=lambda s: ((s.day_of_week + 1) % 7, s.start_time or ""))
        conflict_ids, _ = _zoom_conflicts(slots)
    return render_template("zoom_account_edit.html", acct=acct, slots=slots,
                           conflict_ids=conflict_ids)


@bp.route("/zoom-accounts/new", methods=["GET", "POST"])
@admin_required
def zoom_account_new():
    if request.method == "GET":
        return _zoom_account_page(None)
    name = (request.form.get("name") or "").strip()[:128]
    username = (request.form.get("username") or "").strip()[:255]
    if not name or not username:
        flash("A name and a sign-in are required.", "danger")
        return redirect(url_for("main.zoom_account_new"))
    if ZoomAccount.query.filter_by(name=name).first():
        flash("A Zoom account with that name already exists", "danger")
        return redirect(url_for("main.zoom_account_new"))
    acct = ZoomAccount(
        name=name,
        username=username,
        password_enc=encrypt(request.form.get("password", "")),
        notes=(request.form.get("notes") or "").strip(),
    )
    db.session.add(acct)
    db.session.commit()
    flash("Zoom account created", "success")
    return redirect(url_for("main.zoom_account_edit", aid=acct.id))


@bp.route("/zoom-accounts/<int:aid>/edit", methods=["GET", "POST"])
@admin_required
def zoom_account_edit(aid):
    acct = db.session.get(ZoomAccount, aid) or abort(404)
    if request.method == "GET":
        return _zoom_account_page(acct)
    name = (request.form.get("name") or "").strip()[:128]
    username = (request.form.get("username") or "").strip()[:255]
    problem = None
    if not name or not username:
        problem = "A name and a sign-in are required."
    elif ZoomAccount.query.filter(ZoomAccount.name == name, ZoomAccount.id != acct.id).first():
        problem = "Another Zoom account already has that name."
    if problem:
        flash(problem, "danger")
        if _post_save_wants_json():
            return _editor_save_failed()
        return redirect(url_for("main.zoom_account_edit", aid=aid))
    acct.name = name
    acct.username = username
    pw = request.form.get("password", "")
    if pw:
        acct.password_enc = encrypt(pw)
    acct.notes = (request.form.get("notes") or "").strip()
    db.session.commit()
    flash("Zoom account updated", "success")
    if _post_save_wants_json():
        payload = _editor_save_payload(None, None)
        # A new password is stored; the page clears the box on reload.
        if pw:
            payload["redirect"] = url_for("main.zoom_account_edit", aid=aid)
        return jsonify(payload)
    return redirect(url_for("main.zoom_account_edit", aid=aid))


@bp.route("/zoom-accounts/<int:aid>/delete", methods=["POST"])
@admin_required
def zoom_account_delete(aid):
    acct = db.session.get(ZoomAccount, aid) or abort(404)
    # SQLite here doesn't enforce the ON DELETE SET NULL, so clear the
    # meetings and times that used the account by hand.
    MeetingSchedule.query.filter_by(zoom_account_id=aid).update({"zoom_account_id": None})
    Meeting.query.filter_by(zoom_account_id=aid).update({"zoom_account_id": None})
    db.session.delete(acct)
    db.session.commit()
    flash("Zoom account deleted", "success")
    ref = _safe_referrer()
    if ref and "/zoom-accounts/%d/" % aid not in ref:
        return redirect(ref)
    return redirect(url_for("main.zoom_accounts"))


@bp.route("/zoom-accounts/<int:aid>/reveal")
@login_required
def zoom_account_reveal(aid):
    acct = db.session.get(ZoomAccount, aid) or abort(404)
    return jsonify({"username": acct.username, "password": decrypt(acct.password_enc)})


@bp.route("/otp-email")
@login_required
def otp_email_view():
    if not current_user.is_admin():
        flash("Admins only", "danger")
        return redirect(url_for("main.index"))
    otp = _get_otp_email()
    return render_template("otp_email.html", otp=otp)


@bp.route("/otp-email", methods=["POST"])
@admin_required
def otp_email_save():
    otp = _get_otp_email()
    otp.email = request.form.get("email", "").strip() or None
    otp.login_url = request.form.get("login_url", "").strip() or None
    pw = request.form.get("password", "")
    if pw:
        otp.password_enc = encrypt(pw)
    if request.form.get("clear_password") == "1":
        otp.password_enc = None
    # IMAP mailbox settings — let the guided launcher pull codes directly.
    # Guarded by a sentinel so a POST from a form that doesn't carry the
    # IMAP inputs (e.g. the legacy standalone /otp-email page) leaves the
    # stored IMAP config untouched instead of silently wiping it.
    if request.form.get("has_imap_fields") == "1":
        otp.imap_host = request.form.get("imap_host", "").strip() or None
        port_raw = request.form.get("imap_port", "").strip()
        otp.imap_port = int(port_raw) if port_raw.isdigit() else None
        otp.imap_ssl = request.form.get("imap_ssl") == "1"
        otp.imap_username = request.form.get("imap_username", "").strip() or None
        otp.imap_mailbox = request.form.get("imap_mailbox", "").strip() or None
        imap_pw = request.form.get("imap_password", "")
        if imap_pw:
            otp.imap_password_enc = encrypt(imap_pw)
        if request.form.get("clear_imap_password") == "1":
            otp.imap_password_enc = None
    db.session.commit()
    flash("OTP email settings updated", "success")
    return redirect(url_for("main.zoom_accounts",
                            **({"embed": "1"} if request.values.get("embed") == "1" else {})))


@bp.route("/otp-email/fetch-code")
@login_required
def otp_email_fetch_code():
    """Log into the OTP inbox over IMAP and return the freshest Zoom code.

    Backs the guided Zoom launcher's Step 2 "Retrieve code" button. Any
    authenticated user who can view a meeting may pull a code — site
    policy is that viewer-role members host meetings too, and the same
    audience already sees the inbox credentials on the detail page. Codes
    older than 10 minutes are never returned (see otp_fetch)."""
    from .otp_fetch import fetch_latest_code
    otp = ZoomOtpEmail.query.first()
    result = fetch_latest_code(otp, max_age_minutes=10)
    if not result.get("ok"):
        return jsonify({"ok": False,
                        "retryable": bool(result.get("retryable")),
                        "error": result.get("error", "Could not retrieve a code.")})
    sent_at = result["sent_at"]  # aware UTC
    site = _get_site_setting()
    try:
        from .timezone import site_timezone
        local = sent_at.astimezone(site_timezone(site))
    except Exception:
        local = sent_at
    age = result["age_seconds"]
    if age < 60:
        age_label = f"{age}s ago"
    else:
        age_label = f"{age // 60} min ago"
    # Zoom sign-in codes expire 10 minutes after the email is sent. Hand the
    # client the seconds remaining at fetch time so it can run a live
    # countdown to expiry alongside the code.
    ZOOM_OTP_TTL = 10 * 60
    expires_in = max(0, ZOOM_OTP_TTL - age)
    return jsonify({
        "ok": True,
        "code": result["code"],
        "sent_at": local.strftime("%-I:%M:%S %p"),
        "sent_date": local.strftime("%b %-d"),
        "age_label": age_label,
        "age_seconds": age,
        "expires_in_seconds": expires_in,
    })


@bp.route("/otp-email/reveal")
@login_required
def otp_email_reveal():
    otp = _get_otp_email()
    if not otp.password_enc:
        return jsonify({"password": ""})
    return jsonify({"password": decrypt(otp.password_enc)})


# --- Site branding ---

@bp.route("/site-branding", methods=["POST"])
@admin_required
def site_branding_save():
    s = _get_site_setting()
    url = (request.form.get("footer_logo_url") or "").strip()
    s.footer_logo_url = url or None
    w = (request.form.get("footer_logo_width") or "").strip()
    s.footer_logo_width = int(w) if w.isdigit() and 16 <= int(w) <= 200 else None
    if request.form.get("clear_logo") == "1":
        old = s.footer_logo_filename
        s.footer_logo_filename = None
        _cleanup_retired_asset(old)
    uploaded = request.files.get("footer_logo")
    if uploaded and uploaded.filename:
        old = s.footer_logo_filename
        stored, _original = _save_upload(uploaded)
        s.footer_logo_filename = stored
        if old and old != stored:
            _cleanup_retired_asset(old)
    db.session.commit()
    if request.headers.get("X-Requested-With") == "fetch":
        logo_src = (url_for("public.site_footer_logo") + f"?v={int(time.time())}") if s.footer_logo_filename else ""
        return jsonify(
            ok=True,
            has_custom_logo=bool(s.footer_logo_filename),
            footer_logo_src=logo_src,
            footer_logo_link=s.footer_logo_url or "",
            footer_logo_width=s.footer_logo_width or 120,
        )
    flash("Branding updated", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/site-url", methods=["POST"])
@admin_required
def site_url_save():
    """Persist the canonical public URL used by outbound messages
    (welcome emails, access-request notifications, etc.). Stored
    without a trailing slash. Saving an empty string clears the
    override and falls back to the request's Host header."""
    s = _get_site_setting()
    raw = (request.form.get("site_url") or "").strip()
    if raw:
        # Tolerate users pasting "example.com" without a scheme — assume
        # https since http portals would just redirect anyway.
        if not raw.lower().startswith(("http://", "https://")):
            raw = "https://" + raw
        raw = raw.rstrip("/")
    s.site_url = raw or None
    db.session.commit()
    if request.headers.get("X-Requested-With") == "fetch":
        return jsonify(ok=True, site_url=s.site_url or "")
    flash("Site URL saved", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


def _public_url_for(endpoint, **values):
    """Build an absolute URL using the admin-configured site_url when
    set, falling back to Flask's request-context external URL builder
    when no override is present. Used by outbound emails so links
    don't surface internal IPs / Docker hostnames."""
    s = _get_site_setting()
    base = (getattr(s, "site_url", None) or "").rstrip("/")
    if base:
        # Build the path against an arbitrary external host first so
        # url_for emits the full path including the application root,
        # then splice in the configured host. The request's base URL is
        # discarded.
        path = url_for(endpoint, **values)
        return base + path
    return url_for(endpoint, _external=True, **values)


@bp.route("/intergroupemail")
@login_required
def intergroup():
    s = _get_site_setting()
    if not s.intergroup_enabled:
        abort(404)
    # The Email Accounts page is hard-gated to admins + intergroup_members
    # regardless of the per-module role setting on the Modules tab.
    # Surfacing 404 (rather than redirecting) keeps the page's existence
    # opaque to other roles, matching the abort-404 pattern used by
    # `_require_module_role` for module-disabled state.
    if not current_user.can_edit_intergroup_libraries():
        abort(404)
    _seed_intergroup_defaults(s)
    accounts = IntergroupAccount.query.order_by(IntergroupAccount.position,
                                                IntergroupAccount.id).all()
    return render_template("intergroup.html", site=s, accounts=accounts)


@bp.route("/intergroupemail/edit", methods=["GET", "POST"])
@admin_required
def intergroup_edit():
    s = _get_site_setting()
    _seed_intergroup_defaults(s)
    if request.method == "POST":
        s.ig_intro = request.form.get("ig_intro", "").strip() or None
        s.ig_webmail_url = request.form.get("ig_webmail_url", "").strip() or None
        s.ig_incoming_host = request.form.get("ig_incoming_host", "").strip() or None
        s.ig_incoming_port = request.form.get("ig_incoming_port", "").strip() or None
        s.ig_outgoing_host = request.form.get("ig_outgoing_host", "").strip() or None
        s.ig_outgoing_port = request.form.get("ig_outgoing_port", "").strip() or None
        s.ig_setup_notes = request.form.get("ig_setup_notes", "").strip() or None
        s.ig_learn_more_url = request.form.get("ig_learn_more_url", "").strip() or None
        s.ig_page_title = request.form.get("ig_page_title", "").strip() or None

        ids = request.form.getlist("account_id")
        roles = request.form.getlist("account_role")
        emails = request.form.getlist("account_email")
        # New rows get their ids on the reload the save bar does (below).
        adds_rows = any((r or "").strip() or (e or "").strip()
                        for i, r, e in zip(ids, roles, emails) if not i)
        existing = {a.id: a for a in IntergroupAccount.query.all()}
        seen = set()
        for pos, (aid, role, email) in enumerate(zip(ids, roles, emails)):
            role = (role or "").strip()
            email = (email or "").strip()
            if not role and not email:
                continue
            if aid and aid.isdigit() and int(aid) in existing:
                a = existing[int(aid)]
                a.role = role; a.email = email; a.position = pos
                seen.add(a.id)
            else:
                db.session.add(IntergroupAccount(role=role, email=email, position=pos))
        for aid, a in existing.items():
            if aid not in seen:
                db.session.delete(a)
        db.session.commit()
        flash("Intergroup page updated", "success")
        if _post_save_wants_json():
            payload = _editor_save_payload(None, None)
            if adds_rows:
                payload["redirect"] = url_for("main.intergroup_edit")
            return jsonify(payload)
        return redirect(url_for("main.intergroup_edit"))

    accounts = IntergroupAccount.query.order_by(IntergroupAccount.position,
                                                IntergroupAccount.id).all()
    return render_template("intergroup_edit.html", site=s, accounts=accounts)


@bp.route("/zoom-tech")
@login_required
def zoom_tech():
    from .zoom_tech_doc import load_design, page_format, render, stored_sections
    s = _get_site_setting()
    if not s.zoom_tech_enabled:
        abort(404)
    _require_module_role("zoom_tech_required_role")
    fmt = page_format(s)
    doc_html, toc, sections, legacy_html = "", [], [], None
    if fmt == "blocks":
        sections = stored_sections(s)
    elif (s.zoom_tech_body or "").strip():
        doc_html, toc = render(s.zoom_tech_body)
    elif s.zoom_tech_body is None:
        # The page's first form, plain HTML, shows only while nothing
        # newer was ever written: an emptied page stays empty.
        legacy_html = s.zoom_tech_content
    return render_template("zoom_tech.html", site=s, fmt=fmt, doc_html=doc_html,
                           toc=toc, sections=sections, legacy_html=legacy_html,
                           design=load_design(s))


@bp.route("/zoom-tech/edit")
@admin_required
def zoom_tech_edit():
    """The page's editor, laid out like the story and blog editors: the
    title and the text on the left, the format, sections and layout on
    the right. The text is the Markdown editor or the block editor,
    whichever version the page uses. Opens while the page is turned off
    too, so it can be written first."""
    from .zoom_tech_doc import (BLOCK_TYPES, DESIGN_CHOICES, DESIGN_COLORS,
                                DESIGN_FONTS, DESIGN_SWITCHES, design_switch,
                                has_blocks, has_markdown, load_design,
                                markdown_notes, page_format, stored_sections)
    s = _get_site_setting()
    fmt = page_format(s)
    sections = stored_sections(s)
    return render_template(
        "zoom_tech_edit.html", site=s, fmt=fmt,
        body=s.zoom_tech_body or "",
        blocks_json=json.dumps(sections),
        block_types=BLOCK_TYPES,
        has_markdown=has_markdown(s), has_blocks=has_blocks(s),
        markdown_notes=markdown_notes(sections) if fmt == "blocks" else [],
        design=load_design(s), design_colors=DESIGN_COLORS,
        design_choices=DESIGN_CHOICES, design_switches=DESIGN_SWITCHES,
        design_fonts=DESIGN_FONTS, design_switch=design_switch,
    )


@bp.route("/zoom-tech/save", methods=["POST"])
@admin_required
def zoom_tech_save():
    """Saves the title, layout and the version in use. ``then`` follows
    the save: ``convert`` writes the page out as the other format,
    replacing that kept version, and switches to it; ``switch`` goes
    back to the kept version as it is. Either way the version left is
    kept, to go back to."""
    from .zoom_tech_doc import (design_form, has_blocks, has_markdown,
                                markdown_to_sections, page_format,
                                sections_to_markdown, stored_sections)
    s = _get_site_setting()
    s.zoom_tech_title = (request.form.get("zoom_tech_title") or "").strip()[:120] or None
    tmpl = (request.form.get("zoom_tech_template") or "standard").strip()
    s.zoom_tech_template = tmpl if tmpl in ("standard", "wiki") else "standard"
    if request.form.get("ztd_present"):
        s.zoom_tech_design_json = json.dumps(design_form(request.form)) or None
    fmt = page_format(s)
    if fmt == "markdown":
        # Kept even when blank, so an emptied page stays empty.
        s.zoom_tech_body = (request.form.get("zoom_tech_body") or "").replace("\r\n", "\n")
    else:
        raw = request.form.get("blocks_json")
        if raw is not None:
            try:
                parsed = json.loads(raw)
                if not isinstance(parsed, list):
                    raise ValueError
            except (ValueError, TypeError):
                flash("The blocks couldn't be read, so nothing was saved.", "danger")
                if _post_save_wants_json():
                    return _editor_save_failed()
                return redirect(url_for("main.zoom_tech_edit"))
            s.zoom_tech_blocks_json = json.dumps(parsed)
    s.zoom_tech_format = fmt

    then = request.form.get("then")
    other = "blocks" if fmt == "markdown" else "markdown"
    if then == "convert":
        if fmt == "markdown":
            s.zoom_tech_blocks_json = json.dumps(markdown_to_sections(s.zoom_tech_body))
        else:
            s.zoom_tech_body = sections_to_markdown(stored_sections(s))
        s.zoom_tech_format = other
        flash("Saved, and converted to " + ("blocks" if other == "blocks" else "Markdown")
              + ". The " + ("Markdown" if fmt == "markdown" else "block")
              + " version is kept.", "success")
    elif then == "switch" and (has_blocks(s) if other == "blocks" else has_markdown(s)):
        s.zoom_tech_format = other
        flash("Saved, and back to the " + ("block" if other == "blocks" else "Markdown")
              + " version.", "success")
    else:
        flash("Zoom Tech page saved", "success")
    db.session.commit()
    if _post_save_wants_json() and not then:
        return jsonify(_editor_save_payload(None, None))
    return redirect(url_for("main.zoom_tech_edit"))


@bp.route("/settings/zoom-tech-toggle", methods=["POST"])
@admin_required
def zoom_tech_toggle():
    s = _get_site_setting()
    s.zoom_tech_enabled = request.form.get("zoom_tech_enabled") == "1"
    db.session.commit()
    flash("Zoom Tech page " + ("enabled" if s.zoom_tech_enabled else "disabled"), "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/sidebar-save", methods=["POST"])
@admin_required
def sidebar_save():
    """Persist sidebar mode + manual order. Mode validates against the
    known set; manual JSON is parsed and only known keys are kept so a
    handcrafted POST can't poison the sidebar with stray entries."""
    import json as _json
    from .sidebar import _MAIN_CATALOG  # noqa: WPS437
    s = _get_site_setting()
    mode = (request.form.get("sidebar_sort_mode") or "").strip()
    if mode not in {"auto-asc", "auto-desc", "manual"}:
        mode = "auto-asc"
    s.sidebar_sort_mode = mode

    if mode == "manual":
        raw = request.form.get("sidebar_order_json") or ""
        try:
            payload = _json.loads(raw) if raw else {}
        except (ValueError, TypeError):
            payload = {}
        from .sidebar import PINNED_KEYS as _PINNED  # noqa: WPS437
        from .sidebar import SECTION_KEYS as _SECTION_KEYS  # noqa: WPS437
        valid_section_keys = set(_SECTION_KEYS)
        # Pinned keys (Dashboard) are excluded from validation so they
        # can't be saved into the manual order — they're always rendered
        # first by the helper regardless of stored JSON.
        valid_main = {it["key"] for it in _MAIN_CATALOG if it["key"] not in _PINNED}
        # Intergroup keys are *dynamic* — the section's content includes
        # ``ig_email`` plus one ``ig_lib_<id>`` per Intergroup-flagged
        # library. Resolve the valid set from the live reorder catalog
        # so admin-added libraries don't get stripped out at save time.
        from .sidebar import admin_reorder_catalog  # noqa: WPS437
        valid_intergroup = {it["key"] for it
                            in admin_reorder_catalog(s).get("intergroup", [])}
        clean = {}
        sec = payload.get("sections")
        if isinstance(sec, list):
            clean["sections"] = [k for k in sec if isinstance(k, str) and k in valid_section_keys]
        m = payload.get("main")
        if isinstance(m, list):
            clean["main"] = [k for k in m if isinstance(k, str) and k in valid_main]
        ig = payload.get("intergroup")
        if isinstance(ig, list):
            clean["intergroup"] = [k for k in ig if isinstance(k, str) and k in valid_intergroup]
        s.sidebar_order_json = _json.dumps(clean) if clean else None
    db.session.commit()
    flash("Sidebar order saved", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/_live/counts")
@login_required
def live_counts():
    """JSON map of every attention count, keyed by ``data-live-chip``
    key. Polled by the sidebar/dashboard so the number chips appear,
    update, and disappear without a page reload. ``?dash=1`` adds the
    dashboard-only widget chips (failed backups, forms attention); the
    poller sets it only while the dashboard grid is on screen so other
    pages don't pay for those extra queries."""
    include_dash = request.args.get("dash") == "1"
    return jsonify(_attention_counts(include_dashboard=include_dash))


@bp.route("/_sidebar/nav")
@login_required
def sidebar_nav_fragment():
    """Return the rendered inner-HTML of the sidebar nav. Used by the
    live-refresh JS so the sidebar reflects role / toggle / order
    changes immediately without a full page reload."""
    s = _get_site_setting()
    nav_items = NavLink.query.order_by(NavLink.position, NavLink.id).all()
    pending = AccessRequest.query.filter_by(status="pending", is_archived=False).count()
    return render_template("_sidebar_nav.html",
                           site=s, nav_links=nav_items,
                           pending_access_count=pending)


@bp.route("/_sidebar/order-manual")
@admin_required
def sidebar_order_manual_fragment():
    """Inner HTML of the Settings → Sidebar tab's manual drag-drop
    section. Used by the live-refresh JS so the manual reorder list
    mirrors which module-gated items are on immediately after a
    module change, without a page reload."""
    s = _get_site_setting()
    nav_items = NavLink.query.order_by(NavLink.position, NavLink.id).all()
    return render_template("_sidebar_order_manual.html",
                           site=s, nav_links=nav_items)


@bp.route("/settings/module-role-save", methods=["POST"])
@admin_required
def module_role_save():
    """Update a single module's required-role gate. Form posts a hidden
    ``module`` key that maps to one of the four supported columns; only
    pre-validated keys are accepted so a handcrafted POST can't toggle
    arbitrary settings."""
    from .permissions import ROLE_TIER_KEYS
    s = _get_site_setting()
    module = (request.form.get("module") or "").strip()
    role = (request.form.get("required_role") or "").strip().lower()
    columns = {
        "intergroup":        "intergroup_required_role",
        "intergroup_module": "intergroup_module_required_role",
        "zoom_tech":         "zoom_tech_required_role",
        "posts":             "posts_required_role",
        "stories":           "stories_required_role",
        "blog":              "blog_required_role",
        "frontend_module":   "frontend_module_required_role",
        "trusted_servants":  "trusted_servants_required_role",
        "recovery_contacts":        "recovery_contacts_required_role",
    }
    col = columns.get(module)
    if col and role in ROLE_TIER_KEYS:
        setattr(s, col, role)
        db.session.commit()
        flash("Module access saved", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/posts-toggle", methods=["POST"])
@admin_required
def posts_toggle():
    s = _get_site_setting()
    s.posts_enabled = request.form.get("posts_enabled") == "1"
    db.session.commit()
    flash("Announcements & Events " + ("enabled" if s.posts_enabled else "disabled"), "success")
    return redirect(_safe_referrer() or url_for("main.index"))


def _require_posts_enabled():
    """Bail out early when the module is disabled or the current user's
    role isn't allowed by the admin's Modules-tab dropdown. The role
    gate replaces the @admin_required decorator on Posts routes — the
    default ``posts_required_role`` is ``admin`` so historic behavior
    holds until an admin loosens it."""
    from .permissions import user_meets_role
    s = _get_site_setting()
    if not s.posts_enabled:
        abort(404)
    if not user_meets_role(current_user, s.posts_required_role or "admin"):
        abort(404)


@bp.route("/settings/stories-toggle", methods=["POST"])
@admin_required
def stories_toggle():
    s = _get_site_setting()
    s.stories_enabled = request.form.get("stories_enabled") == "1"
    db.session.commit()
    flash("Stories " + ("enabled" if s.stories_enabled else "disabled"), "success")
    return redirect(_safe_referrer() or url_for("main.index"))


def _require_stories_enabled():
    """Bail out early when the Stories module is off or the user's role
    doesn't satisfy the admin's required-role dropdown. Mirrors
    ``_require_posts_enabled`` — admin-only by default; an admin can
    loosen it via the Modules tab."""
    from .permissions import user_meets_role
    s = _get_site_setting()
    if not s.stories_enabled:
        abort(404)
    if not user_meets_role(current_user, s.stories_required_role or "admin"):
        abort(404)


@bp.route("/settings/trusted-servants-toggle", methods=["POST"])
@admin_required
def trusted_servants_toggle():
    s = _get_site_setting()
    s.trusted_servants_enabled = request.form.get("trusted_servants_enabled") == "1"
    db.session.commit()
    flash("Trusted Servants Email List " + ("enabled" if s.trusted_servants_enabled else "disabled"), "success")
    return redirect(_safe_referrer() or url_for("main.index"))


def _require_trusted_servants_admin():
    """Gate the admin-facing Trusted Servants management surface. Module
    must be enabled AND the user must clear the admin-tunable role gate
    (defaults to ``admin``). The dashboard-widget user subscribe routes
    don't go through this — every signed-in user can submit their own
    contact info regardless of the role gate, since the gate only
    governs who can SEE the roster + send blasts."""
    from .permissions import user_meets_role
    s = _get_site_setting()
    if not s.trusted_servants_enabled:
        abort(404)
    if not user_meets_role(current_user, s.trusted_servants_required_role or "admin"):
        abort(404)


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
        base = base.filter(db.or_(T.name.ilike(like), T.email.ilike(like),
                                  T.phone.ilike(like), T.notes.ilike(like)))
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
    resp = current_app.make_response(render_template(
        "trusted_servants_list.html", subscribers=subs, blasts=blasts, selected=selected,
        blast_count=blast_count, people_count=T.query.count(), tab=tab, account=account,
        sort=sort, view=view, q=q_text, account_counts=account_counts))
    resp.set_cookie("view-ts", view, max_age=60*60*24*365, samesite="Lax")
    resp.set_cookie("view-ts-sort", sort, max_age=60*60*24*365, samesite="Lax")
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


# ---------------------------------------------------------------------------
# Recovery Contacts — admin management surface.
# Public visitors submit name + phone/email via /contactlist; rows arrive
# unapproved and stay hidden from the public directory until an admin
# approves them here. Each approved row has per-field display toggles so
# the admin controls whether the phone, the email, or both are shown.
# ---------------------------------------------------------------------------
@bp.route("/settings/recovery-contacts-toggle", methods=["POST"])
@admin_required
def recovery_contacts_toggle():
    s = _get_site_setting()
    s.recovery_contacts_enabled = request.form.get("recovery_contacts_enabled") == "1"
    db.session.commit()
    flash("Recovery Contacts " + ("enabled" if s.recovery_contacts_enabled else "disabled"), "success")
    return redirect(_safe_referrer() or url_for("main.index"))


def _require_recovery_contacts_admin():
    """Gate the Recovery Contacts admin surface. Module must be enabled AND the
    user must clear the admin-tunable role gate (defaults to ``admin``).
    The public /contactlist submit route doesn't go through this — any
    visitor can submit an entry; this gate only governs who can review,
    approve, and remove entries."""
    from .permissions import user_meets_role
    s = _get_site_setting()
    if not getattr(s, "recovery_contacts_enabled", False):
        abort(404)
    if not user_meets_role(current_user, getattr(s, "recovery_contacts_required_role", "admin") or "admin"):
        abort(404)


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
    from .models import RecoveryContactAbuse
    out = {}
    try:
        for a in (RecoveryContactAbuse.query
                  .filter(RecoveryContactAbuse.resolved.is_(False),
                          RecoveryContactAbuse.entry_id.isnot(None)).all()):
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
    from .models import RecoveryContactLog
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
    logs = (RecoveryContactLog.query
            .order_by(RecoveryContactLog.created_at.desc(), RecoveryContactLog.id.desc())
            .limit(100).all()) if tab == "log" else []
    resp = current_app.make_response(render_template(
        "recovery_contacts.html", site=s, entries=entries, logs=logs, tab=tab,
        show=show, only=only, sort=sort, view=view, q=q_text,
        show_counts=show_counts, only_counts=only_counts,
        abuse_by_entry=_rc_abuse_by_entry(), now=datetime.utcnow()))
    resp.set_cookie("view-rc", view, max_age=60*60*24*365, samesite="Lax")
    resp.set_cookie("view-rc-sort", sort, max_age=60*60*24*365, samesite="Lax")
    return resp


@bp.route("/recovery-contacts/new")
@login_required
def recovery_contacts_new():
    _require_recovery_contacts_admin()
    return render_template("recovery_contact_edit.html", e=None, logs=[], abuse=None,
                           now=datetime.utcnow())


@bp.route("/recovery-contacts/<int:eid>")
@login_required
def recovery_contacts_editor(eid):
    """One entry's page, laid out like the other editors. A submission
    still waiting opens with its review card (approve, apply the update
    or removal it asks for, or discard it) above the form."""
    _require_recovery_contacts_admin()
    from .models import RecoveryContactLog
    e = db.session.get(RecoveryContact, eid) or abort(404)
    names = {e.name} | ({e.matched_entry.name} if e.matched_entry else set())
    logs = (RecoveryContactLog.query.filter(RecoveryContactLog.entry_name.in_(names))
            .order_by(RecoveryContactLog.created_at.desc(), RecoveryContactLog.id.desc())
            .limit(40).all())
    return render_template("recovery_contact_edit.html", e=e, logs=logs,
                           abuse=_rc_abuse_by_entry().get(e.id), now=datetime.utcnow())


@bp.route("/recovery-contacts/bulk", methods=["POST"])
@login_required
def recovery_contacts_bulk():
    """Approve (new submissions only: requests about an existing entry
    are applied one at a time), unpublish, or delete the ticked rows."""
    _require_recovery_contacts_admin()
    action = request.form.get("action")
    ids = [int(i) for i in request.form.getlist("ids") if str(i).isdigit()]
    rows = RecoveryContact.query.filter(RecoveryContact.id.in_(ids)).all() if ids else []
    actor = f"admin: {current_user.username}"
    done = 0
    for e in rows:
        if action == "approve" and not e.approved and not (e.wants_update or e.wants_removal):
            e.approved, e.approved_at = True, datetime.utcnow()
            log_recovery_contact("approved", "Approved and published by admin", entry_name=e.name, actor=actor)
            done += 1
        elif action == "unpublish" and e.approved:
            e.approved, e.approved_at = False, None
            log_recovery_contact("unapproved", "Moved back to pending by admin", entry_name=e.name, actor=actor)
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
    flash(f"{verb} {done} {noun}." + (f" {skipped} skipped: requests are applied one at a time." if skipped and action == "approve" else ""),
          "success" if done else "info")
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
        name=name, email=email, phone=phone,
        show_phone=request.form.get("show_phone") == "1",
        show_email=request.form.get("show_email") == "1",
        available_to_sponsor=request.form.get("available_to_sponsor") == "1",
        contact_enabled=request.form.get("contact_enabled") == "1",
        note=(request.form.get("note") or "").strip() or None,
        approved=True, approved_at=datetime.utcnow(),
    )
    db.session.add(e)
    db.session.commit()
    log_recovery_contact("manual_add", "Added manually by admin",
                         entry_name=name, actor=f"admin: {current_user.username}")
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
    log_recovery_contact("approved", "Approved and published by admin",
                         entry_name=e.name, actor=f"admin: {current_user.username}")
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
        flash("That submission isn't matched to an existing entry — approve it as a new entry instead.", "danger")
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
    log_recovery_contact("update_applied", "Update applied to the listing by admin",
                         entry_name=target.name, actor=f"admin: {current_user.username}")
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
        RecoveryContact.query.filter_by(matched_entry_id=target.id).update(
            {"matched_entry_id": None})
        db.session.delete(target)
        db.session.commit()
        log_recovery_contact("removal_applied", "Removed from the list by admin (removal request)",
                             entry_name=name, actor=f"admin: {current_user.username}")
        flash(f"Removed {name} from the list per their request.", "success")
    else:
        db.session.commit()
        log_recovery_contact("dismissed", "Removal request dismissed by admin (no matching entry)",
                             entry_name=sub_name, actor=f"admin: {current_user.username}")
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
    log_recovery_contact("unapproved", "Moved back to pending by admin",
                         entry_name=e.name, actor=f"admin: {current_user.username}")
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
        log_recovery_contact("visibility",
                             f"Set {field} {'shown' if on else 'hidden'} by admin",
                             entry_name=e.name, actor=f"admin: {current_user.username}")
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
    log_recovery_contact("edited", "Edited by admin",
                         entry_name=e.name, actor=f"admin: {current_user.username}")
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
    RecoveryContact.query.filter_by(matched_entry_id=e.id).update(
        {"matched_entry_id": None})
    db.session.delete(e)
    db.session.commit()
    log_recovery_contact("deleted", "Deleted by admin",
                         entry_name=name, actor=f"admin: {current_user.username}")
    flash(f"Removed {name} from Recovery Contacts.", "info")
    return _rc_back(eid)


def _blast_compose_page(prefill=None, status=200):
    """The compose page, optionally filled in with what was posted (a
    refused send keeps everything typed and picked)."""
    # The subscriber rows themselves are listed (not just counted) so
    # the audience can pick specific people.
    subscribers = (TrustedServantSubscriber.query
                   .order_by(TrustedServantSubscriber.name.asc()).all())
    ig_count = User.query.filter(User.role == "intergroup_member").count()
    app_count = User.query.filter(
        User.role.notin_(("admin", "intergroup_member"))
    ).count()
    blasts = (TrustedServantBlast.query
              .order_by(TrustedServantBlast.started_at.desc()).limit(8).all())
    return render_template("trusted_servants_blast.html",
                           subscribers=subscribers,
                           subscriber_count=len(subscribers),
                           intergroup_count=ig_count,
                           app_user_count=app_count,
                           blasts=blasts, prefill=prefill), status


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
    from .mail import send_mail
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
                    "Pick at least one subscriber, or switch the subscribers "
                    "mode to All before sending.",
                    "danger")
                return _blast_compose_page(request.form, 400)
            q = q.filter(TrustedServantSubscriber.id.in_(selected_sub_ids))
        for sub in q.all():
            _add(sub.name, sub.email, "subscriber")
    if include_ig:
        for u in (User.query.filter(User.role == "intergroup_member")
                  .order_by(User.username.asc()).all()):
            _add(u.name or u.username, u.email, "intergroup")
    if include_app:
        for u in (User.query
                  .filter(User.role.notin_(("admin", "intergroup_member")))
                  .order_by(User.username.asc()).all()):
            _add(u.name or u.username, u.email, "app_user")

    if not recipients:
        flash(
            "No one is in the audience you picked — turn on at least one group "
            "(or pick Full list) before sending.",
            "danger")
        return _blast_compose_page(request.form, 400)

    body_html = _md_lib.markdown(body_md, extensions=["extra", "nl2br"])
    groups = [g for g, on in (("subscribers", include_subs), ("intergroup", include_ig),
                              ("app_users", include_app)) if on]
    blast = TrustedServantBlast(
        sent_by_user_id=current_user.id,
        subject=subject[:500],
        body_md=body_md,
        body_html=body_html,
        audience_json=json.dumps({"mode": mode, "groups": groups,
                                  "picked": len(selected_sub_ids) if subs_mode == "granular" else None}),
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
            current_app.logger.exception(
                "trusted_servants_blast: send to %s failed", email)
            ok, err = False, str(e)
        if ok:
            sent += 1
        else:
            failed += 1
        results.append({"name": name, "email": email, "group": group, "ok": bool(ok),
                        "error": (str(err)[:300] if (err and not ok) else None)})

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
        flash(f"All {failed} sends failed: see Who it went to, and check the email settings on the Domain / Email tab.", "danger")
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


_TS_IMPORT_MAX_ROWS = 5000
_TS_IMPORT_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def _ts_import_stash_dir():
    """Per-install temp folder for half-finished CSV imports. Mirrors
    the wp_importer.stash pattern: a small JSON file per token, purged
    after 24h."""
    upload = current_app.config["UPLOAD_FOLDER"].rstrip("/")
    data_dir = os.path.dirname(upload)
    path = os.path.join(data_dir, "ts_import")
    os.makedirs(path, exist_ok=True)
    return path


def _ts_import_stash_save(token, payload):
    p = os.path.join(_ts_import_stash_dir(), f"{token}.json")
    with open(p, "w") as f:
        json.dump(payload, f)


def _ts_import_stash_load(token):
    if not token or not _TS_IMPORT_TOKEN_RE.match(token):
        return None
    p = os.path.join(_ts_import_stash_dir(), f"{token}.json")
    if not os.path.isfile(p):
        return None
    try:
        with open(p) as f:
            return json.load(f)
    except (ValueError, OSError):
        return None


def _ts_import_stash_delete(token):
    if not token or not _TS_IMPORT_TOKEN_RE.match(token):
        return
    p = os.path.join(_ts_import_stash_dir(), f"{token}.json")
    if os.path.isfile(p):
        try:
            os.unlink(p)
        except OSError:
            pass


def _ts_import_stash_purge_old(max_age_seconds=86400):
    """Drop stash files older than 24h. Called opportunistically when
    the import modal POSTs, so abandoned imports don't accumulate."""
    d = _ts_import_stash_dir()
    cutoff = time.time() - max_age_seconds
    try:
        for name in os.listdir(d):
            if not name.endswith(".json"):
                continue
            full = os.path.join(d, name)
            try:
                if os.path.getmtime(full) < cutoff:
                    os.unlink(full)
            except OSError:
                pass
    except OSError:
        pass


def _ts_norm_header(h):
    """Header → lowercase-no-punct slug for fuzzy matching."""
    return re.sub(r"[^a-z0-9]", "", (h or "").lower())


_TS_NAME_ALIASES = {"name", "fullname", "displayname", "contactname", "subscribername"}
_TS_FIRST_ALIASES = {"firstname", "givenname", "first"}
_TS_LAST_ALIASES = {"lastname", "surname", "familyname", "last"}
_TS_EMAIL_ALIASES = {"email", "emailaddress", "mail", "mailaddress", "contactemail", "emailid"}
_TS_PHONE_ALIASES = {"phone", "phonenumber", "mobile", "mobilenumber", "cell", "cellnumber",
                     "tel", "telephone", "contactphone", "phonenum"}


def _ts_auto_map(headers):
    """Build the auto-detected column mapping for a list of headers.

    Returns a dict with keys ``name``, ``first``, ``last``, ``email``,
    ``phone``; values are column indices (int) or None when no header
    in the CSV looks like that field. The admin can override any of
    these on the preview page before committing.
    """
    out = {"name": None, "first": None, "last": None, "email": None, "phone": None}
    for idx, h in enumerate(headers):
        key = _ts_norm_header(h)
        if out["name"] is None and key in _TS_NAME_ALIASES:
            out["name"] = idx
        elif out["first"] is None and key in _TS_FIRST_ALIASES:
            out["first"] = idx
        elif out["last"] is None and key in _TS_LAST_ALIASES:
            out["last"] = idx
        elif out["email"] is None and key in _TS_EMAIL_ALIASES:
            out["email"] = idx
        elif out["phone"] is None and key in _TS_PHONE_ALIASES:
            out["phone"] = idx
    return out


def _ts_apply_mapping(rows, mapping, existing_emails):
    """Walk the parsed CSV rows under ``mapping`` and split them into
    actionable buckets. Returns a dict with the same shape for both
    preview and confirm:

        {"valid": [(name, email, phone), …],
         "skipped_blank": int,
         "skipped_missing": int,
         "skipped_duplicate": int}

    Email duplicates are detected against ``existing_emails`` (set of
    lowercased addresses already in the DB) and against earlier rows
    in the same CSV.
    """
    valid = []
    skipped_blank = 0
    skipped_missing = 0
    skipped_duplicate = 0
    seen_in_csv = set()
    name_col = mapping.get("name")
    first_col = mapping.get("first")
    last_col = mapping.get("last")
    email_col = mapping.get("email")
    phone_col = mapping.get("phone")
    if email_col is None:
        return {"valid": [], "skipped_blank": 0, "skipped_missing": len(rows),
                "skipped_duplicate": 0}

    def cell(row, idx):
        return (row[idx].strip() if idx is not None and 0 <= idx < len(row) else "")

    for row in rows:
        if not row or not any((c or "").strip() for c in row):
            skipped_blank += 1
            continue
        if name_col is not None:
            name = cell(row, name_col)
        else:
            parts = [p for p in (cell(row, first_col), cell(row, last_col)) if p]
            name = " ".join(parts)
        email = cell(row, email_col)
        phone = cell(row, phone_col)
        if not name or not email:
            skipped_missing += 1
            continue
        if "@" not in email or "." not in email.split("@", 1)[1]:
            skipped_missing += 1
            continue
        el = email.lower()
        if el in existing_emails or el in seen_in_csv:
            skipped_duplicate += 1
            continue
        seen_in_csv.add(el)
        valid.append((name[:120], email[:255], (phone[:64] or None)))
    return {"valid": valid, "skipped_blank": skipped_blank,
            "skipped_missing": skipped_missing,
            "skipped_duplicate": skipped_duplicate}


def _ts_import_embed():
    """True when the import wizard is being rendered inside the modal
    iframe (?embed=1 or embed=1 in the POST body). Each wizard step
    threads this through every redirect / form-action / postMessage
    so the modal stays open from upload all the way through done."""
    return (request.args.get("embed") == "1"
            or request.form.get("embed") == "1")


def _ts_import_embed_kwargs():
    """Spread into url_for(...) to preserve embed mode."""
    return {"embed": 1} if _ts_import_embed() else {}


@bp.route("/email-list/import", methods=["GET"])
@login_required
def trusted_servants_import_start():
    """Step 1 — render the upload form. Always rendered inside the
    iframe modal in embed mode; the non-embed path falls back to the
    plain list page in case someone hits the URL directly."""
    _require_trusted_servants_admin()
    embed = _ts_import_embed()
    if not embed:
        return redirect(url_for("main.trusted_servants_list"))
    return render_template("trusted_servants_import_start.html",
                           embed=embed,
                           active_step=1)


@bp.route("/email-list/import", methods=["POST"])
@login_required
def trusted_servants_import():
    """Step 1 POST — parse the upload, stash the rows, and redirect
    to the preview step where the admin reviews the auto-detected
    column mapping + a sample of what would be imported. Nothing is
    written to the subscriber table on this step."""
    import csv as _csv
    import io as _io
    import secrets as _secrets
    _require_trusted_servants_admin()
    _ts_import_stash_purge_old()
    embed = _ts_import_embed()
    def _bail(msg):
        flash(msg, "danger")
        if embed:
            return redirect(url_for("main.trusted_servants_import_start", embed=1))
        return redirect(url_for("main.trusted_servants_list"))

    upload = request.files.get("csv")
    if not upload or not upload.filename:
        return _bail("Choose a CSV file to import.")

    raw = upload.read()
    if not raw:
        return _bail("The CSV file is empty.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = raw.decode("utf-8", errors="replace")
        except UnicodeDecodeError:
            text = raw.decode("latin-1", errors="replace")

    sample = text[:4096]
    try:
        dialect = _csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except _csv.Error:
        class _Default(_csv.excel):
            delimiter = ","
        dialect = _Default

    reader = _csv.reader(_io.StringIO(text), dialect=dialect)
    all_rows = list(reader)
    if not all_rows:
        return _bail("The CSV file is empty.")
    headers = [h.strip() for h in all_rows[0]]
    data_rows = all_rows[1:_TS_IMPORT_MAX_ROWS + 1]
    truncated = len(all_rows[1:]) > _TS_IMPORT_MAX_ROWS

    token = _secrets.token_urlsafe(18)
    _ts_import_stash_save(token, {
        "filename": upload.filename,
        "headers": headers,
        "rows": data_rows,
        "truncated": truncated,
    })
    return redirect(url_for("main.trusted_servants_import_preview",
                            token=token, **_ts_import_embed_kwargs()))


@bp.route("/email-list/import/preview")
@login_required
def trusted_servants_import_preview():
    """Step 2 of the CSV import — render the dry-run preview. Shows
    the auto-detected (or admin-overridden) column mapping, the count
    of valid / skipped rows that mapping would produce, and the first
    handful of valid rows so the admin can sanity-check before
    committing.
    """
    _require_trusted_servants_admin()
    embed = _ts_import_embed()
    token = (request.args.get("token") or "").strip()
    stash = _ts_import_stash_load(token)
    if stash is None:
        flash("Import session expired — re-upload the CSV.", "danger")
        if embed:
            return redirect(url_for("main.trusted_servants_import_start", embed=1))
        return redirect(url_for("main.trusted_servants_list"))

    headers = stash.get("headers") or []
    rows = stash.get("rows") or []

    # Form-driven mapping overrides win over auto-detection. Treat
    # an empty / non-integer value as "(none)" so the admin can drop a
    # column the auto-detector picked.
    def _col_param(key):
        raw = request.args.get(key)
        if raw is None or raw == "" or raw == "-1":
            return None
        try:
            v = int(raw)
        except ValueError:
            return None
        if 0 <= v < len(headers):
            return v
        return None

    auto = _ts_auto_map(headers)
    has_override = any(request.args.get(k) is not None
                       for k in ("name_col", "first_col", "last_col", "email_col", "phone_col"))
    if has_override:
        mapping = {
            "name":  _col_param("name_col"),
            "first": _col_param("first_col"),
            "last":  _col_param("last_col"),
            "email": _col_param("email_col"),
            "phone": _col_param("phone_col"),
        }
    else:
        mapping = auto

    existing = {(e or "").strip().lower()
                for (e,) in db.session.query(TrustedServantSubscriber.email).all()}
    result = _ts_apply_mapping(rows, mapping, existing)

    return render_template("trusted_servants_import_preview.html",
                           token=token,
                           filename=stash.get("filename") or "uploaded.csv",
                           headers=headers,
                           mapping=mapping,
                           auto=auto,
                           total_rows=len(rows),
                           valid=result["valid"],
                           skipped_blank=result["skipped_blank"],
                           skipped_missing=result["skipped_missing"],
                           skipped_duplicate=result["skipped_duplicate"],
                           truncated=stash.get("truncated", False),
                           embed=embed,
                           active_step=2)


@bp.route("/email-list/import/confirm", methods=["POST"])
@login_required
def trusted_servants_import_confirm():
    """Step 3 — commit the rows the preview showed. The admin's chosen
    mapping comes back as form data; we re-apply it to the stashed
    rows server-side (never trust the preview's row list — recomputing
    is the only way to be sure the user's mapping change actually
    matches what we're about to write)."""
    _require_trusted_servants_admin()
    embed = _ts_import_embed()
    token = (request.form.get("token") or "").strip()
    stash = _ts_import_stash_load(token)
    if stash is None:
        flash("Import session expired — re-upload the CSV.", "danger")
        if embed:
            return redirect(url_for("main.trusted_servants_import_start", embed=1))
        return redirect(url_for("main.trusted_servants_list"))

    def _col_form(key):
        raw = request.form.get(key)
        if raw is None or raw == "" or raw == "-1":
            return None
        try:
            v = int(raw)
        except ValueError:
            return None
        return v if 0 <= v < len(stash.get("headers") or []) else None

    mapping = {
        "name":  _col_form("name_col"),
        "first": _col_form("first_col"),
        "last":  _col_form("last_col"),
        "email": _col_form("email_col"),
        "phone": _col_form("phone_col"),
    }
    if mapping["email"] is None:
        flash("Pick an email column before importing.", "danger")
        return redirect(url_for("main.trusted_servants_import_preview",
                                token=token, **_ts_import_embed_kwargs()))
    if mapping["name"] is None and mapping["first"] is None and mapping["last"] is None:
        flash("Pick a name column (or a First Name + Last Name pair) before importing.", "danger")
        return redirect(url_for("main.trusted_servants_import_preview",
                                token=token, **_ts_import_embed_kwargs()))

    existing = {(e or "").strip().lower()
                for (e,) in db.session.query(TrustedServantSubscriber.email).all()}
    result = _ts_apply_mapping(stash.get("rows") or [], mapping, existing)

    for (name, email, phone) in result["valid"]:
        db.session.add(TrustedServantSubscriber(
            user_id=None,
            name=name,
            email=email,
            phone=phone,
        ))
    db.session.commit()
    _ts_import_stash_delete(token)

    added = len(result["valid"])
    if embed:
        # Wizard finale — render the done template inside the iframe so
        # the modal can show "X added" and postMessage the parent to
        # close + reload. No redirect: the parent (the list page) is
        # the one that reloads, not the iframe.
        return render_template("trusted_servants_import_done.html",
                               embed=True,
                               active_step=3,
                               outcome="ok",
                               added=added,
                               skipped_duplicate=result["skipped_duplicate"],
                               skipped_missing=result["skipped_missing"],
                               skipped_blank=result["skipped_blank"])
    bits = [f"Imported {added}"]
    if result["skipped_duplicate"]:
        bits.append(f"skipped {result['skipped_duplicate']} duplicate{'s' if result['skipped_duplicate'] != 1 else ''}")
    if result["skipped_missing"]:
        bits.append(f"skipped {result['skipped_missing']} row{'s' if result['skipped_missing'] != 1 else ''} missing name or email")
    if result["skipped_blank"]:
        bits.append(f"skipped {result['skipped_blank']} blank row{'s' if result['skipped_blank'] != 1 else ''}")
    flash(" — ".join(bits) + ".", "success" if added else "info")
    return redirect(url_for("main.trusted_servants_list"))


@bp.route("/email-list/import/cancel", methods=["POST"])
@login_required
def trusted_servants_import_cancel():
    """Bin a stashed import without committing anything. Reachable
    from the Cancel button on the preview page."""
    _require_trusted_servants_admin()
    embed = _ts_import_embed()
    token = (request.form.get("token") or "").strip()
    _ts_import_stash_delete(token)
    if embed:
        # Render the done template in cancel variant so the wizard's
        # parent closes the modal cleanly. No flash — the parent didn't
        # actually receive an action it needs surfaced.
        return render_template("trusted_servants_import_done.html",
                               embed=True,
                               active_step=3,
                               outcome="cancel",
                               added=0,
                               skipped_duplicate=0,
                               skipped_missing=0,
                               skipped_blank=0)
    flash("Import cancelled — nothing was added.", "info")
    return redirect(url_for("main.trusted_servants_list"))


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


@bp.route("/settings/blog-toggle", methods=["POST"])
@admin_required
def blog_toggle():
    s = _get_site_setting()
    s.blog_enabled = request.form.get("blog_enabled") == "1"
    db.session.commit()
    flash("Blog " + ("enabled" if s.blog_enabled else "disabled"), "success")
    return redirect(_safe_referrer() or url_for("main.index"))


def _require_blog_enabled():
    """Module gate for the Blog admin section. Same shape as the Posts
    and Stories gates — admin-only by default; an admin loosens it via
    the Modules tab on the Settings page."""
    from .permissions import user_meets_role
    s = _get_site_setting()
    if not getattr(s, "blog_enabled", False):
        abort(404)
    if not user_meets_role(current_user, getattr(s, "blog_required_role", "admin") or "admin"):
        abort(404)


def _require_module_role(site_attr_role, site_attr_enabled=None):
    """Generic gate: aborts with 404 if the module is disabled or the
    current user's role doesn't satisfy the configured required role."""
    from .permissions import user_meets_role
    s = _get_site_setting()
    if site_attr_enabled and not getattr(s, site_attr_enabled, False):
        abort(404)
    if not user_meets_role(current_user, getattr(s, site_attr_role, None) or "admin"):
        abort(404)


@bp.route("/settings/export", methods=["POST"])
@admin_required
def data_export():
    """Full-portal export. POST-only: a GET-triggerable full-DB download
    is too easy to fire cross-site or from a prefetching browser, and
    CSRF protection only guards mutating verbs.

    Accepts an optional ``passphrase`` field; when non-empty the bundle
    is stream-encrypted with AES-256-GCM (key derived via PBKDF2-HMAC-
    SHA256 from the passphrase) and the download is ``.zip.enc``. The
    passphrase rides in the POST body, never the URL, so it can't leak
    via referrer / server logs / browser history. The encrypted format
    is documented in ``app/bundle_crypto.py``.
    """
    from flask import send_file
    from .backup import build_export_archive
    from .bundle_crypto import encrypt_file, EXT as _ENC_EXT

    passphrase = (request.form.get("passphrase") or "").strip()

    zip_path, archive_name, _size = build_export_archive(current_app._get_current_object())

    if not passphrase:
        response = send_file(zip_path, mimetype="application/zip",
                             as_attachment=True, download_name=archive_name)
        @response.call_on_close
        def _cleanup():
            try: os.unlink(zip_path)
            except OSError: pass
        return response

    enc_path = zip_path + _ENC_EXT
    try:
        encrypt_file(zip_path, enc_path, passphrase)
    finally:
        try: os.unlink(zip_path)
        except OSError: pass
    response = send_file(enc_path, mimetype="application/octet-stream",
                         as_attachment=True, download_name=archive_name + _ENC_EXT)
    @response.call_on_close
    def _cleanup_enc():
        try: os.unlink(enc_path)
        except OSError: pass
    return response


# Chunked-upload support for restore bundles larger than the proxy in
# front of us is willing to forward in a single request (Cloudflare's
# free plan caps request bodies at 100 MiB). The browser slices the file
# into ~90 MiB chunks, POSTs each to ``/settings/import/chunk``, then
# POSTs ``/settings/import/finalize`` to trigger the actual import. The
# direct-upload ``/settings/import`` route is kept as a no-JS fallback.
import re as _re
_UPLOAD_ID_RE = _re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def _safe_upload_id(s):
    return bool(s and _UPLOAD_ID_RE.match(s))


def _chunk_staging_root():
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    root = os.path.join(data_dir, "import-chunks")
    os.makedirs(root, exist_ok=True)
    return root


def _cleanup_stale_chunk_dirs(max_age_seconds=24 * 60 * 60):
    """Remove abandoned chunk-staging dirs (browser closed mid-upload,
    user navigated away, etc.) so they don't accumulate on disk."""
    import shutil as _shutil
    import time as _time
    cutoff = _time.time() - max_age_seconds
    root = _chunk_staging_root()
    try:
        for name in os.listdir(root):
            d = os.path.join(root, name)
            try:
                if os.path.getmtime(d) < cutoff:
                    _shutil.rmtree(d, ignore_errors=True)
            except OSError:
                pass
    except OSError:
        pass


def _decrypt_if_encrypted(zip_path, passphrase, private_key=""):
    """If ``zip_path`` looks like an encrypted bundle, decrypt it to a new
    tempfile and return that path. Otherwise return ``zip_path`` unchanged.
    Caller is responsible for unlinking the returned path (which may equal
    ``zip_path``).

    Handles two envelopes:
      * ``TSPEPK02`` / ``TSPEPK01`` — an end-to-end-encrypted TS Pro Backup
        archive, decrypted with the site's ``tspsk2_…`` (or, for an archive
        made before the keypair was rotated, ``tspsk_…``) private key. This is the
        manual-recovery path: download the ``.enc`` from the backup server
        and paste the private key, when the target's Restore page isn't
        available.
      * ``TSPENC01`` — a legacy passphrase bundle (``bundle_crypto``),
        decrypted with ``passphrase``.

    Returns ``(path, decrypted: bool, error_msg: str | None)``. On failure
    ``path`` is None and ``error_msg`` is a user-friendly explanation.
    """
    import tempfile
    from .bundle_crypto import is_encrypted, decrypt_file, BundleDecryptError
    from . import pubkey

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))

    # ── End-to-end-encrypted TS Pro Backup archive (public-key) ──
    try:
        with open(zip_path, "rb") as _fh:
            _is_e2ee = pubkey.head_is_e2ee(_fh.read(8))
    except OSError:
        _is_e2ee = False
    if _is_e2ee:
        private_key = (private_key or "").strip()
        if not private_key:
            return None, False, (
                "This is an end-to-end-encrypted TS Pro Backup archive. Paste the site's "
                "private key (tspsk2_… or tspsk_…) in the Import form to decrypt it here — or decrypt it "
                "first on Settings → Off-site backups → your target → Restore, then import "
                "the resulting .zip.")
        decrypted = tempfile.NamedTemporaryFile(
            prefix="tsp-import-e2ee-", suffix=".zip", delete=False, dir=data_dir)
        decrypted.close()
        try:
            pubkey.decrypt_with_privkey(zip_path, decrypted.name, private_key)
        except (pubkey.E2EEDecryptError, pubkey.E2EEKeyError) as exc:
            try: os.unlink(decrypted.name)
            except OSError: pass
            return None, False, f"Could not decrypt with that private key: {exc}"
        return decrypted.name, True, None

    # ── Legacy passphrase bundle ──
    if not is_encrypted(zip_path):
        if passphrase:
            # Operator typed a passphrase but the bundle isn't encrypted
            # — proceeding anyway is safe, but warn so they catch
            # mismatched bundles before they overwrite the destination.
            flash("Passphrase ignored — uploaded bundle is not encrypted.", "warning")
        return zip_path, False, None
    if not passphrase:
        return None, False, ("This bundle is encrypted — supply the decryption "
                             "passphrase in the Import form and retry.")
    decrypted = tempfile.NamedTemporaryFile(
        prefix="tsp-import-decrypted-", suffix=".zip", delete=False, dir=data_dir)
    decrypted.close()
    try:
        decrypt_file(zip_path, decrypted.name, passphrase)
    except BundleDecryptError as exc:
        try: os.unlink(decrypted.name)
        except OSError: pass
        return None, False, str(exc)
    return decrypted.name, True, None


def _perform_data_import(zip_path):
    """Apply a full-portal import from a zip already saved on disk.
    Returns ``(ok: bool, redirect_url: str)``. Used by both the
    direct-upload ``data_import`` route and the chunked-upload
    ``data_import_finalize`` route so the import logic stays single-
    sourced. Flashes status messages; caller just follows the redirect.
    """
    import json, shutil, tempfile, zipfile
    from datetime import datetime

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    db_path = os.path.join(data_dir, "tsp.db")

    staging = tempfile.mkdtemp(prefix="tsp-import-", dir=data_dir)
    try:
        try:
            with zipfile.ZipFile(zip_path) as z:
                names = z.namelist()
                if "tsp.db" not in names or "manifest.json" not in names:
                    flash("Archive is missing tsp.db or manifest.json — not a valid export", "danger")
                    return False, _safe_referrer() or url_for("main.index")
                for n in names:
                    if n.startswith("/") or ".." in n.split("/"):
                        flash(f"Archive contains unsafe path: {n}", "danger")
                        return False, _safe_referrer() or url_for("main.index")
                try:
                    manifest = json.loads(z.read("manifest.json").decode("utf-8"))
                    if manifest.get("app") not in ("trusted-servants-pro", "trusted-servants-portal"):
                        flash("Archive manifest does not identify a Trusted Servants Pro export", "danger")
                        return False, _safe_referrer() or url_for("main.index")
                except (ValueError, UnicodeDecodeError):
                    flash("Archive manifest.json is invalid", "danger")
                    return False, _safe_referrer() or url_for("main.index")
                extract_dir = os.path.join(staging, "extracted")
                os.makedirs(extract_dir, exist_ok=True)
                z.extractall(extract_dir)
        except zipfile.BadZipFile:
            flash("File is not a valid zip archive", "danger")
            return False, _safe_referrer() or url_for("main.index")

        new_db = os.path.join(extract_dir, "tsp.db")
        new_uploads = os.path.join(extract_dir, "uploads")
        new_zoom_key = os.path.join(extract_dir, "zoom.key")

        stamp = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
        backup_dir = os.path.join(data_dir, f"backup-{stamp}")
        os.makedirs(backup_dir, exist_ok=True)

        db.session.remove()
        db.engine.dispose()

        if os.path.isfile(db_path):
            shutil.move(db_path, os.path.join(backup_dir, "tsp.db"))
        for sfx in ("-wal", "-shm"):
            extra = db_path + sfx
            if os.path.isfile(extra):
                shutil.move(extra, os.path.join(backup_dir, "tsp.db" + sfx))
        zoom_key_path = os.path.join(data_dir, "zoom.key")
        if os.path.isfile(zoom_key_path):
            shutil.move(zoom_key_path, os.path.join(backup_dir, "zoom.key"))
        if os.path.isdir(upload_dir):
            shutil.move(upload_dir, os.path.join(backup_dir, "uploads"))

        shutil.copy2(new_db, db_path)
        if os.path.isfile(new_zoom_key):
            shutil.copy2(new_zoom_key, zoom_key_path)
            try: os.chmod(zoom_key_path, 0o600)
            except OSError: pass
        os.makedirs(upload_dir, exist_ok=True)
        if os.path.isdir(new_uploads):
            for entry in os.listdir(new_uploads):
                src = os.path.join(new_uploads, entry)
                dst = os.path.join(upload_dir, entry)
                if os.path.isdir(src):
                    shutil.copytree(src, dst)
                else:
                    shutil.copy2(src, dst)

        from . import _migrate_sqlite, _backfill_media
        from .crypto import init_fernet
        init_fernet(current_app)
        _migrate_sqlite(current_app)
        _backfill_media(current_app)

        # Domain-bound state safety sweep. Turnstile sitekey/secret are
        # registered against the source's hostname at Cloudflare; carrying
        # them into a different host locks the admin out — the widget fails
        # to issue a token and ``_verify_turnstile`` rejects every login
        # attempt BEFORE password check. Disable when the destination's host
        # differs from the manifest's source_host (or when either side is
        # unknown). Pre-format_version-2 bundles have no source_host hint,
        # so default to scrubbing — same-host re-imports cost the admin one
        # toggle flip; cross-host imports are unlocked. Sitekey + secret are
        # preserved so a same-host operator can flip the toggle back without
        # re-entering credentials.
        from .models import SiteSetting, LoginFailure
        src_host = manifest.get("source_host") if isinstance(manifest, dict) else None
        dst_host = request.host if request else None
        host_changed = (not src_host) or (not dst_host) or (src_host != dst_host)
        ss = SiteSetting.query.first()
        if ss and ss.turnstile_enabled and host_changed:
            ss.turnstile_enabled = False
            db.session.commit()
            flash(
                f"Turnstile was enabled at the source"
                f"{f' ({src_host})' if src_host else ''} but disabled here "
                f"to prevent a login lockout — the sitekey is bound to the "
                f"source's domain. Re-enable from Settings → Security after "
                f"verifying the sitekey matches this host"
                f"{f' ({dst_host})' if dst_host else ''}.",
                "warning",
            )

        # Wipe any rate-limit lockouts the admin may have accumulated
        # bouncing off Turnstile (or other pre-restore login churn) so
        # they can sign back in immediately on the new install.
        LoginFailure.query.delete()
        db.session.commit()

        # Gunicorn worker recycle. We just swapped the SQLite file under
        # the running process — `db.engine.dispose()` cleared THIS worker's
        # pool, but sibling sync workers still hold connection handles to
        # the pre-restore file (Linux keeps the moved file readable through
        # the open fd), so requests routed to them after this point serve
        # stale rows / 404 on uploaded media intermittently depending on
        # which worker gunicorn picks. SIGHUP to the master triggers a
        # graceful recycle — new workers spawn against the restored file
        # before the old ones exit, and the current worker finishes
        # serving the redirect below before honouring the shutdown signal.
        # Guarded by a parent-cmdline check so this is a no-op under
        # `python run.py` (debug, single process) — sending SIGHUP to bash
        # would close the terminal.
        try:
            import signal as _signal
            ppid = os.getppid()
            if ppid > 1:
                with open(f"/proc/{ppid}/cmdline", "rb") as _f:
                    _ppid_cmd = _f.read().decode("utf-8", errors="ignore")
            else:
                # PID-1 is the gunicorn master itself (the Docker case).
                with open("/proc/1/cmdline", "rb") as _f:
                    _ppid_cmd = _f.read().decode("utf-8", errors="ignore")
                ppid = 1
            if "gunicorn" in _ppid_cmd:
                os.kill(ppid, _signal.SIGHUP)
        except (OSError, FileNotFoundError):
            pass

        flash(f"Import complete. Previous data backed up to {os.path.basename(backup_dir)}/ in the data directory. You will be signed out.", "success")
        return True, url_for("auth.logout")
    finally:
        shutil.rmtree(staging, ignore_errors=True)


@bp.route("/settings/import", methods=["POST"])
@admin_required
def data_import():
    """Direct single-POST upload — no-JS fallback. Subject to the proxy's
    request-body cap (Cloudflare free = 100 MiB) and our own
    ``MAX_CONTENT_LENGTH``. The browser-side JS in base.html intercepts
    the form and uses the chunked-upload pair below instead so this
    route only handles the no-JS case or scripted clients."""
    import tempfile
    f = request.files.get("archive")
    if not f or not f.filename:
        flash("Choose an export archive (.zip) to import", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    if request.form.get("confirm") != "REPLACE":
        flash('Type REPLACE in the confirmation box to proceed — import overwrites all data', "danger")
        return redirect(_safe_referrer() or url_for("main.index"))

    passphrase = (request.form.get("passphrase") or "").strip()
    private_key = (request.form.get("private_key") or "").strip()

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    tmp_zip = tempfile.NamedTemporaryFile(
        prefix="tsp-import-direct-", suffix=".zip", delete=False, dir=data_dir)
    tmp_zip.close()
    decrypted_path = None
    try:
        f.save(tmp_zip.name)
        import_path, was_decrypted, err = _decrypt_if_encrypted(tmp_zip.name, passphrase, private_key)
        if err:
            flash(err, "danger")
            return redirect(_safe_referrer() or url_for("main.index"))
        if was_decrypted:
            decrypted_path = import_path
        _ok, target = _perform_data_import(import_path)
        return redirect(target)
    finally:
        try: os.unlink(tmp_zip.name)
        except OSError: pass
        if decrypted_path:
            try: os.unlink(decrypted_path)
            except OSError: pass


@bp.route("/settings/import/chunk", methods=["POST"])
@admin_required
def data_import_chunk():
    """Receive one chunk of a multi-part bundle upload. The browser
    slices the .zip into ~90 MiB chunks (under Cloudflare's 100 MiB cap)
    and POSTs each here keyed by a per-upload UUID. Chunks land at
    ``<data_dir>/import-chunks/<upload_id>/<chunk_index:08d>.bin`` so
    finalize can concat them in order."""
    upload_id = (request.form.get("upload_id") or "").strip().lower()
    if not _safe_upload_id(upload_id):
        return jsonify(error="invalid upload_id"), 400
    try:
        chunk_index = int(request.form.get("chunk_index", ""))
        total_chunks = int(request.form.get("total_chunks", ""))
    except ValueError:
        return jsonify(error="bad chunk metadata"), 400
    if chunk_index < 0 or total_chunks < 1 or chunk_index >= total_chunks:
        return jsonify(error="chunk index out of range"), 400
    chunk = request.files.get("chunk")
    if not chunk:
        return jsonify(error="no chunk file"), 400

    _cleanup_stale_chunk_dirs()
    staging = os.path.join(_chunk_staging_root(), upload_id)
    os.makedirs(staging, exist_ok=True)
    chunk_path = os.path.join(staging, f"{chunk_index:08d}.bin")
    chunk.save(chunk_path)
    return jsonify(ok=True, chunk_index=chunk_index, total_chunks=total_chunks)


@bp.route("/settings/import/finalize", methods=["POST"])
@admin_required
def data_import_finalize():
    """Assemble the chunks deposited under the given ``upload_id`` into
    a single .zip on disk and hand it to ``_perform_data_import``. Same
    REPLACE confirmation gate as the direct route; same redirect to
    ``auth.logout`` on success (post-import flash + worker recycle live
    in the shared helper)."""
    import shutil, tempfile
    upload_id = (request.form.get("upload_id") or "").strip().lower()
    if not _safe_upload_id(upload_id):
        flash("Invalid upload session — please retry the upload", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    if request.form.get("confirm") != "REPLACE":
        flash('Type REPLACE in the confirmation box to proceed — import overwrites all data', "danger")
        return redirect(_safe_referrer() or url_for("main.index"))

    staging = os.path.join(_chunk_staging_root(), upload_id)
    if not os.path.isdir(staging):
        flash("Upload session not found — please retry the upload", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))

    chunks = sorted(n for n in os.listdir(staging) if n.endswith(".bin"))
    try:
        expected = int(request.form.get("expected_chunks", "0"))
    except ValueError:
        expected = 0
    if expected and len(chunks) != expected:
        shutil.rmtree(staging, ignore_errors=True)
        flash(
            f"Upload incomplete — expected {expected} chunks but only "
            f"{len(chunks)} arrived. Please retry.", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))

    passphrase = (request.form.get("passphrase") or "").strip()
    private_key = (request.form.get("private_key") or "").strip()

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    tmp_zip = tempfile.NamedTemporaryFile(
        prefix="tsp-import-chunked-", suffix=".zip", delete=False, dir=data_dir)
    try:
        for name in chunks:
            with open(os.path.join(staging, name), "rb") as src:
                while True:
                    block = src.read(8 * 1024 * 1024)
                    if not block:
                        break
                    tmp_zip.write(block)
    finally:
        tmp_zip.close()

    decrypted_path = None
    try:
        import_path, was_decrypted, err = _decrypt_if_encrypted(tmp_zip.name, passphrase, private_key)
        if err:
            flash(err, "danger")
            return redirect(_safe_referrer() or url_for("main.index"))
        if was_decrypted:
            decrypted_path = import_path
        _ok, target = _perform_data_import(import_path)
        return redirect(target)
    finally:
        try: os.unlink(tmp_zip.name)
        except OSError: pass
        if decrypted_path:
            try: os.unlink(decrypted_path)
            except OSError: pass
        shutil.rmtree(staging, ignore_errors=True)


# ─────────────────────────────────────────────────────────────────────
# Inbound remote restore (push from a paired TS Pro Backup server)
# ─────────────────────────────────────────────────────────────────────
# Out-of-band disaster recovery: when this portal's data is corrupted or
# the admin is locked out, the operator triggers a restore from the *backup
# server's* console; it pushes a stored backup here and these endpoints
# apply it. They are deliberately NOT @admin_required (browser auth is the
# very thing that's unavailable). Two independent secrets gate them: the
# shared restore token (X-Restore-Token header) AND the operator's private
# key, which must both decrypt the archive and derive to the public key on
# file. CSRF-exempt because they're machine-to-machine, like the upload API.


def _restore_chunk_root():
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    root = os.path.join(data_dir, "restore-chunks")
    os.makedirs(root, exist_ok=True)
    return root


def _cleanup_stale_restore_chunk_dirs(max_age_seconds=6 * 60 * 60):
    import shutil as _shutil, time as _time
    cutoff = _time.time() - max_age_seconds
    root = _restore_chunk_root()
    try:
        for name in os.listdir(root):
            d = os.path.join(root, name)
            try:
                if os.path.getmtime(d) < cutoff:
                    _shutil.rmtree(d, ignore_errors=True)
            except OSError:
                pass
    except OSError:
        pass


def _restore_target_for_token(token):
    """The BackupTarget that authorized this push, or None. Constant-time
    match across every target that has remote restore enabled."""
    if not token:
        return None
    for t in BackupTarget.query.filter_by(kind="tspro_backup",
                                          allow_remote_restore=True).all():
        if t.verify_restore_token(token):
            return t
    return None


def _restore_rate_limited(ip):
    """Light defence-in-depth on top of the 256-bit token: cap failed
    restore auth attempts per IP. Uses a distinct LoginFailure ``kind`` so
    it never interferes with (or is cleared by) the console login limiter."""
    from .models import LoginFailure
    window = datetime.utcnow() - timedelta(minutes=15)
    return LoginFailure.query.filter(
        LoginFailure.kind == "restore",
        LoginFailure.key == (ip or "?"),
        LoginFailure.failed_at >= window).count() >= 10


def _record_restore_failure(ip):
    from .models import LoginFailure
    try:
        db.session.add(LoginFailure(kind="restore", key=(ip or "?")))
        db.session.commit()
    except Exception:  # noqa: BLE001
        db.session.rollback()


def _apply_remote_restore(target, archive_path, private_key):
    """Decrypt (verifying the key matches the target's public key) and apply
    a pushed restore via the shared ``_perform_data_import``. Returns a JSON
    response tuple. The private key is used in-memory only — never logged."""
    import tempfile
    from . import pubkey

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))

    try:
        with open(archive_path, "rb") as fh:
            is_e2ee = pubkey.head_is_e2ee(fh.read(8))
    except OSError:
        is_e2ee = False

    decrypted_path = None
    try:
        if is_e2ee:
            private_key = (private_key or "").strip()
            if not private_key:
                return jsonify(ok=False, error="private key required to decrypt this archive"), 400
            # Second factor: the supplied private key must derive to the
            # public key we hold for this target. Blocks a stolen token from
            # pushing an attacker-crafted archive under a foreign key.
            if target.e2ee_public_key:
                try:
                    derived = pubkey.public_from_private(private_key)
                except pubkey.E2EEKeyError as e:
                    return jsonify(ok=False, error=f"invalid private key: {e}"), 400
                if derived != target.e2ee_public_key:
                    current_app.logger.warning(
                        "remote restore rejected: private key does not match target %s key", target.id)
                    return jsonify(ok=False,
                                   error="private key does not match this target's encryption key"), 403
            dec = tempfile.NamedTemporaryFile(prefix="tsp-remote-dec-", suffix=".zip",
                                              delete=False, dir=data_dir)
            dec.close()
            decrypted_path = dec.name
            try:
                pubkey.decrypt_with_privkey(archive_path, decrypted_path, private_key)
            except (pubkey.E2EEDecryptError, pubkey.E2EEKeyError) as e:
                return jsonify(ok=False, error=f"could not decrypt: {e}"), 400
            import_path = decrypted_path
        else:
            # E2EE-only: the bearer token alone must never be enough to
            # replace the whole portal. Requiring the encrypted format
            # means the pusher also has to hold the site's private key
            # (verified against our stored public key above).
            current_app.logger.warning(
                "remote restore rejected: plain (non-E2EE) archive for target %s", target.id)
            return jsonify(ok=False,
                           error="unencrypted archives are not accepted over remote "
                                 "restore — push an end-to-end-encrypted TS Pro "
                                 "Backup archive"), 400

        current_app.logger.warning("remote restore: applying archive to target %s", target.id)
        # _perform_data_import swaps the DB + uploads + keys, runs migrations,
        # clears login lockouts and SIGHUPs the workers. It removes the
        # session/engine, so we must NOT touch the ORM after it returns.
        ok, _redirect = _perform_data_import(import_path)
        if not ok:
            return jsonify(ok=False, error="archive rejected — not a valid TS Pro export"), 400
        return jsonify(ok=True, message="restore applied; TS Pro is recycling its workers")
    finally:
        if decrypted_path:
            try: os.unlink(decrypted_path)
            except OSError: pass


@restore_bp.route("/api/v1/restore", methods=["POST"])
def remote_restore():
    """Single-shot inbound restore pushed by a paired backup server."""
    import tempfile
    ip = request.remote_addr
    if _restore_rate_limited(ip):
        return jsonify(ok=False, error="too many restore attempts; try again later"), 429
    target = _restore_target_for_token((request.headers.get("X-Restore-Token") or "").strip())
    if target is None:
        _record_restore_failure(ip)
        current_app.logger.warning("remote restore rejected: bad token from %s", ip)
        return jsonify(ok=False, error="invalid restore token"), 401

    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify(ok=False, error="missing 'file' part"), 400
    if (request.form.get("scope") or "full").strip() != "full":
        return jsonify(ok=False, error="only full (whole-site) backups can be restored remotely"), 400
    private_key = (request.form.get("private_key") or "").strip()

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    tmp = tempfile.NamedTemporaryFile(prefix="tsp-remote-restore-", suffix=".bin",
                                      delete=False, dir=data_dir)
    tmp.close()
    try:
        f.save(tmp.name)
        return _apply_remote_restore(target, tmp.name, private_key)
    finally:
        try: os.unlink(tmp.name)
        except OSError: pass
        private_key = None


@restore_bp.route("/api/v1/restore/chunk", methods=["POST"])
def remote_restore_chunk():
    """One chunk of a large inbound restore. Staged per (target, upload_id)."""
    ip = request.remote_addr
    # Same per-IP failure cap as the single-shot and finalize routes —
    # without it this endpoint accepted unlimited token guesses under
    # the limiter's radar.
    if _restore_rate_limited(ip):
        return jsonify(ok=False, error="too many restore attempts; try again later"), 429
    target = _restore_target_for_token((request.headers.get("X-Restore-Token") or "").strip())
    if target is None:
        _record_restore_failure(ip)
        return jsonify(ok=False, error="invalid restore token"), 401
    upload_id = (request.form.get("upload_id") or "").strip().lower()
    if not _safe_upload_id(upload_id):
        return jsonify(ok=False, error="invalid upload_id"), 400
    try:
        chunk_index = int(request.form.get("chunk_index", ""))
        total_chunks = int(request.form.get("total_chunks", ""))
    except ValueError:
        return jsonify(ok=False, error="bad chunk metadata"), 400
    if chunk_index < 0 or total_chunks < 1 or chunk_index >= total_chunks:
        return jsonify(ok=False, error="chunk index out of range"), 400
    chunk = request.files.get("chunk")
    if not chunk:
        return jsonify(ok=False, error="no chunk file"), 400

    _cleanup_stale_restore_chunk_dirs()
    staging = os.path.join(_restore_chunk_root(), f"{target.id}-{upload_id}")
    os.makedirs(staging, exist_ok=True)
    chunk.save(os.path.join(staging, f"{chunk_index:08d}.bin"))
    return jsonify(ok=True, chunk_index=chunk_index, total_chunks=total_chunks)


@restore_bp.route("/api/v1/restore/finalize", methods=["POST"])
def remote_restore_finalize():
    """Reassemble a chunked inbound restore and apply it."""
    import shutil, tempfile
    ip = request.remote_addr
    if _restore_rate_limited(ip):
        return jsonify(ok=False, error="too many restore attempts; try again later"), 429
    target = _restore_target_for_token((request.headers.get("X-Restore-Token") or "").strip())
    if target is None:
        _record_restore_failure(ip)
        return jsonify(ok=False, error="invalid restore token"), 401
    upload_id = (request.form.get("upload_id") or "").strip().lower()
    if not _safe_upload_id(upload_id):
        return jsonify(ok=False, error="invalid upload_id"), 400
    if (request.form.get("scope") or "full").strip() != "full":
        return jsonify(ok=False, error="only full (whole-site) backups can be restored remotely"), 400
    private_key = (request.form.get("private_key") or "").strip()

    staging = os.path.join(_restore_chunk_root(), f"{target.id}-{upload_id}")
    if not os.path.isdir(staging):
        return jsonify(ok=False, error="upload session not found"), 400
    chunks = sorted(n for n in os.listdir(staging) if n.endswith(".bin"))
    try:
        expected = int(request.form.get("total_chunks", "0"))
    except ValueError:
        expected = 0
    if expected and len(chunks) != expected:
        shutil.rmtree(staging, ignore_errors=True)
        return jsonify(ok=False,
                       error=f"upload incomplete — expected {expected} chunks, got {len(chunks)}"), 400

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    tmp = tempfile.NamedTemporaryFile(prefix="tsp-remote-restore-", suffix=".bin",
                                      delete=False, dir=data_dir)
    try:
        for name in chunks:
            with open(os.path.join(staging, name), "rb") as src:
                while True:
                    block = src.read(8 * 1024 * 1024)
                    if not block:
                        break
                    tmp.write(block)
    finally:
        tmp.close()

    try:
        return _apply_remote_restore(target, tmp.name, private_key)
    finally:
        try: os.unlink(tmp.name)
        except OSError: pass
        shutil.rmtree(staging, ignore_errors=True)
        private_key = None


# ─── Frontend staging sync — inbound API + shared helpers ────────────
# Mirrors the remote-restore security shape (shared token, per-IP rate
# limit) but applies only the scoped frontend bundle. See FrontendSyncPeer
# in models.py for the pairing model.

def _frontend_sync_peer_for_token(token):
    """The FrontendSyncPeer that authorized this request, or None.
    Constant-time match across every peer with inbound sync enabled."""
    from .models import FrontendSyncPeer
    if not token:
        return None
    for p in FrontendSyncPeer.query.filter_by(allow_inbound=True).all():
        if p.verify_token(token):
            return p
    return None


def _frontend_sync_rate_limited(ip):
    """Cap failed sync-auth attempts per IP — defence-in-depth on top of
    the shared token. Distinct LoginFailure ``kind`` so it never touches
    the console login or restore limiters."""
    from .models import LoginFailure
    window = datetime.utcnow() - timedelta(minutes=15)
    return LoginFailure.query.filter(
        LoginFailure.kind == "frontend_sync",
        LoginFailure.key == (ip or "?"),
        LoginFailure.failed_at >= window).count() >= 10


def _record_frontend_sync_failure(ip):
    from .models import LoginFailure
    try:
        db.session.add(LoginFailure(kind="frontend_sync", key=(ip or "?")))
        db.session.commit()
    except Exception:  # noqa: BLE001
        db.session.rollback()


def _frontend_sync_snapshot_dir():
    """Directory holding the pre-sync rollback bundles. Lives next to
    ``uploads/`` under the data dir so it rides the same volume + backups."""
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    return os.path.join(data_dir, "frontend-sync-snapshots")


def _frontend_sync_snapshot():
    """Write a FULL frontend bundle (incl. stories) of the current state to
    the snapshots dir and return its filename. The rollback point taken
    before a sync overwrites this install's frontend — an admin can restore
    it via the Frontend bundle import form. Pruned to the most recent 10."""
    root = _frontend_sync_snapshot_dir()
    os.makedirs(root, exist_ok=True)
    stamp = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    name = f"frontend-pre-sync-{stamp}.zip"
    _write_frontend_bundle_zip(os.path.join(root, name), include_stories=True)
    # Prune oldest beyond the 10 most recent.
    try:
        snaps = sorted(n for n in os.listdir(root)
                       if n.startswith("frontend-pre-sync-") and n.endswith(".zip"))
        for old in snaps[:-10]:
            try: os.unlink(os.path.join(root, old))
            except OSError: pass
    except OSError:
        pass
    return name


@frontend_sync_bp.route("/api/v1/frontend-sync/ping")
def frontend_sync_ping():
    """Reachability + compatibility probe for the peer's "Test connection"
    button. Token-authenticated so a stranger can't fingerprint the install."""
    from .version import __version__
    ip = request.remote_addr
    if _frontend_sync_rate_limited(ip):
        return jsonify(ok=False, error="too many attempts; try again later"), 429
    peer = _frontend_sync_peer_for_token((request.headers.get("X-Frontend-Sync-Token") or "").strip())
    if peer is None:
        _record_frontend_sync_failure(ip)
        return jsonify(ok=False, error="invalid sync token"), 401
    s = _get_site_setting()
    return jsonify(ok=True, app="trusted-servants-pro", version=__version__,
                   format_version=5,
                   name=(getattr(s, "frontend_title", None) or "Trusted Servants Pro"))


@frontend_sync_bp.route("/api/v1/frontend-sync/pull")
def frontend_sync_pull():
    """Stream our scoped frontend bundle (presentation + Pages, no Stories)
    to a paired peer that's pulling our live frontend down to work on."""
    import tempfile
    from flask import send_file
    ip = request.remote_addr
    if _frontend_sync_rate_limited(ip):
        return jsonify(ok=False, error="too many attempts; try again later"), 429
    peer = _frontend_sync_peer_for_token((request.headers.get("X-Frontend-Sync-Token") or "").strip())
    if peer is None:
        _record_frontend_sync_failure(ip)
        return jsonify(ok=False, error="invalid sync token"), 401

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    tmp = tempfile.NamedTemporaryFile(prefix="tsp-fe-sync-pull-", suffix=".zip",
                                      delete=False, dir=data_dir)
    tmp.close()
    _write_frontend_bundle_zip(tmp.name, include_stories=False)
    peer.last_inbound_at = datetime.utcnow()
    db.session.commit()

    stamp = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    response = send_file(tmp.name, mimetype="application/zip",
                         as_attachment=True, download_name=f"tsp-frontend-sync-{stamp}.zip")
    @response.call_on_close
    def _cleanup():
        try: os.unlink(tmp.name)
        except OSError: pass
    return response


@frontend_sync_bp.route("/api/v1/frontend-sync/push", methods=["POST"])
def frontend_sync_push():
    """Accept a frontend bundle pushed by a paired peer, snapshot our
    current frontend first (rollback point), then apply it. Returns a JSON
    summary of what changed."""
    import tempfile
    ip = request.remote_addr
    if _frontend_sync_rate_limited(ip):
        return jsonify(ok=False, error="too many attempts; try again later"), 429
    peer = _frontend_sync_peer_for_token((request.headers.get("X-Frontend-Sync-Token") or "").strip())
    if peer is None:
        _record_frontend_sync_failure(ip)
        return jsonify(ok=False, error="invalid sync token"), 401

    f = request.files.get("archive")
    if not f or not f.filename:
        return jsonify(ok=False, error="missing 'archive' part"), 400

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    fd, zip_path = tempfile.mkstemp(prefix="tsp-fe-sync-push-", suffix=".zip", dir=data_dir)
    os.close(fd)
    try:
        f.save(zip_path)
        snapshot = _frontend_sync_snapshot()
        ok, result = _import_frontend_bundle_zip(zip_path)
    finally:
        try: os.unlink(zip_path)
        except OSError: pass

    if not ok:
        return jsonify(ok=False, error=result), 400
    peer.last_inbound_at = datetime.utcnow()
    db.session.commit()
    return jsonify(ok=True, applied=result, snapshot=snapshot)


# Settings on SiteSetting that make up the public frontend. Used by the
# scoped frontend export/import so a single site can ship its look-and-feel
# (content + navigation + assets) without carrying the whole database.
def _frontend_setting_keys():
    """Comprehensive list of every SiteSetting column that belongs to
    the public-facing frontend.

    Derived from the model's column list at call time so a new column
    added to ``SiteSetting`` is automatically included in the next
    export — no manual list maintenance, no quiet drift between what
    the model declares and what the export captures. Selection is by
    prefix: any column starting with ``frontend_``, ``footer_``,
    ``utility_bar_``, ``header_alert_``, ``hero_``, ``mega_``,
    ``submission_form_``, or ``contact_form_`` is in scope. Admin-only
    / sensitive columns live under unrelated prefixes (``smtp_``,
    ``zoom_``, ``intergroup_``, ``dash_``, ``turnstile_``, ``ig_``,
    ``pic_``, ``og_``) so this prefix-based selector never accidentally
    exfiltrates them.

    Recipient columns inside the included prefixes (anything ending in
    ``_to`` — e.g. ``contact_form_to``) are dropped: those are
    deployment routing config, not look-and-feel, and shipping them
    in a frontend bundle would silently re-route mail to the source
    install's recipients. Excluded explicitly here, recreated locally
    on the destination's own settings page.
    """
    from .models import SiteSetting
    prefixes = ("frontend_", "footer_", "utility_bar_",
                "header_alert_", "hero_", "mega_",
                "submission_form_", "contact_form_",
                # Module-gate flags + per-role visibility controls for
                # the public Events / Announcements / Stories / Blog
                # surfaces. Frontend behaviour columns even though they
                # don't carry a `frontend_` prefix in the schema.
                "posts_", "stories_", "blog_")
    return tuple(sorted(
        c.name for c in SiteSetting.__table__.columns
        if any(c.name.startswith(p) for p in prefixes)
        and not c.name.endswith("_to")))


def _frontend_asset_keys():
    """SiteSetting columns whose value is an uploaded filename — drives
    asset bundling. Same prefix filter as ``_frontend_setting_keys``,
    narrowed to columns ending in ``_filename``."""
    return tuple(c for c in _frontend_setting_keys() if c.endswith("_filename"))


# UUID-prefixed stored-filename pattern. All uploads land in the
# uploads dir as ``<32 hex chars>.<ext>`` (see the ``upload_dir``
# usage above and ``_backfill_media``). Walking content blobs with
# this regex finds every embedded reference — image src in pasted
# Markdown, icon refs in custom layouts, file refs in utility bar
# items, etc. — without per-blob schema knowledge.
_ASSET_REF_RE = re.compile(r"[0-9a-f]{32}(?:\.[A-Za-z0-9]{1,8})?", re.IGNORECASE)


def _collect_asset_refs(value):
    """Return a set of stored-filename strings referenced anywhere
    inside ``value``. ``value`` may be a JSON-encoded string, a Python
    structure, or None. Returns an empty set for falsy / unmatched
    input."""
    if not value:
        return set()
    text = value if isinstance(value, str) else json.dumps(value)
    return set(_ASSET_REF_RE.findall(text))


def _frontend_export_payload(include_stories=True):
    """Build a content-complete frontend bundle.

    ``include_stories=False`` drops the recovery-stories list (and its
    asset scan) from the payload. The frontend *staging sync* uses this:
    stories are often submitted/edited on the production copy, so a
    dev→prod push must not clobber them. The import side already no-ops
    when the ``stories`` key is absent, so omitting it here is enough.

    The payload covers everything that shapes the public site:

      * **settings** — every ``frontend_*`` / ``footer_*`` /
        ``utility_bar_*`` / ``header_alert_*`` / ``hero_*`` / ``mega_*`` /
        ``submission_form_*`` / ``contact_form_*`` column on
        ``SiteSetting`` (derived dynamically so new columns join the
        export automatically; ``*_to`` recipient columns are excluded
        as deployment routing).
      * **nav_items** — every top-level nav row + its columns + links.
      * **hero_buttons** — admin-defined CTAs under the hero subheading.
      * **custom_layouts** — drag-drop creations for homepage / footer /
        page (skipping prebuilts which are seeded fresh on every install).
      * **custom_fonts** — uploaded fonts AND Google-fetched CSS bundles
        (the binary asset list rides along so the import side can place
        every woff2 in the right spot).
      * **custom_icons** — uploaded SVG / PNG icons used by the nav and
        feature blocks.
      * **pages** — admin-authored content pages (``Page`` rows). Their
        ``blocks_json`` plus background colour / image / dynbg config
        plus typography overrides plus per-page Open Graph overrides
        (title / description / image) ride along; layout_key is preserved
        so the picker shows the right preset on the destination.
      * **intergroup_officers** — roster surfaced by the ``intergroup_member``
        and ``officer_roster`` page blocks. Pages reference these by
        id, so they ship together to keep the references intact.
      * **stories** — recovery stories on /stories, with author byline,
        sobriety / story dates, body, summary, featured image.
      * **media_items** — catalog of every uploaded file referenced from
        frontend content. The import side re-creates the rows so the
        backfill scan doesn't have to re-derive sha256 / size for each
        file from scratch.

    Posts (announcements + events) are intentionally **excluded** —
    they're per-deployment editorial content, not look-and-feel.
    Slug-history is also excluded since the only entity type it carries
    here was ``post``. Old bundles that contained posts still import
    them via the existing import path; new bundles produced by this
    function omit them.
      * **assets** — union of every stored filename referenced by any of
        the above. The export route writes one file per name into the
        bundle's ``assets/`` folder.

    Asset collection has two sources:
      1. ``_filename`` columns on SiteSetting + ``Page.bg_image_filename``
         + ``Story.featured_image_filename`` + ``Post.featured_image_filename``.
      2. ``_collect_asset_refs`` regex-scan of every JSON content blob —
         catches images embedded in homepage feature blocks, icons in
         utility bar items, references inside custom layouts'
         ``blocks_json``, page ``blocks_json``, story bodies, etc.

    Anything matched in (2) is cross-checked against the MediaItem
    catalog before being included so a false-positive 32-hex match in
    a non-asset string can't try to ship a phantom file.
    """
    from .models import (SiteSetting, CustomLayout, CustomFont, CustomIcon,
                         FrontendHeroButton, MediaItem, Page, Story,
                         IntergroupOfficer)
    s = _get_site_setting()
    setting_keys = _frontend_setting_keys()
    asset_keys = _frontend_asset_keys()
    settings = {k: getattr(s, k, None) for k in setting_keys}
    # Homepage designation — `SiteSetting.homepage_page_id` is a Page FK
    # but page IDs aren't stable across installs. Resolve to the page's
    # slug at export time; the import side looks the page up by slug
    # after pages are restored and re-points the column. The key is
    # absent when no homepage is designated (rare — the auto-seed
    # writes one on every install).
    _hp_slug = None
    if s and s.homepage_page_id:
        _hp = Page.query.get(s.homepage_page_id)
        if _hp is not None:
            _hp_slug = _hp.slug
    settings["homepage_page_slug"] = _hp_slug

    # ---- nav_items (existing shape) -----------------------------------
    nav_items = []
    items = FrontendNavItem.query.order_by(FrontendNavItem.position).all()
    for it in items:
        cols = []
        for c in sorted(it.columns, key=lambda x: x.position):
            links = []
            for l in sorted(c.links, key=lambda x: x.position):
                links.append({
                    "position": l.position, "kind": l.kind, "label": l.label,
                    "url": l.url, "icon_before": l.icon_before,
                    "icon_after": l.icon_after,
                    "icon_before_color": l.icon_before_color,
                    "icon_after_color": l.icon_after_color,
                    "icon_before_size": l.icon_before_size,
                    "icon_after_size": l.icon_after_size,
                    "link_size": l.link_size,
                    "link_size_pct": l.link_size_pct,
                    "override_color": bool(l.override_color),
                    "custom_color": l.custom_color,
                    "button_style": l.button_style,
                    "open_in_new_tab": bool(l.open_in_new_tab),
                    "form_trigger": l.form_trigger,
                })
            cols.append({
                "position": c.position, "heading": c.heading, "links": links,
            })
        nav_items.append({
            "position": it.position, "style": it.style, "label": it.label,
            "line1": it.line1, "line2": it.line2, "url": it.url,
            "has_megamenu": bool(it.has_megamenu),
            "open_in_new_tab": bool(it.open_in_new_tab),
            "form_trigger": it.form_trigger,
            "columns": cols,
        })

    # ---- hero_buttons -------------------------------------------------
    hero_buttons = [
        {"position": b.position, "label": b.label, "url": b.url,
         "style": b.style,
         "custom_bg_color": b.custom_bg_color,
         "custom_text_color": b.custom_text_color,
         "icon_before": b.icon_before, "icon_after": b.icon_after,
         "icon_before_color": b.icon_before_color,
         "icon_after_color": b.icon_after_color,
         "icon_before_size": b.icon_before_size,
         "icon_after_size": b.icon_after_size,
         "open_in_new_tab": bool(b.open_in_new_tab)}
        for b in FrontendHeroButton.query.order_by(FrontendHeroButton.position).all()
    ]

    # ---- custom_layouts (homepage / footer / page) --------------------
    # Prebuilts are skipped — they're seeded fresh on every install and
    # round-tripping them would just create duplicate rows on import.
    custom_layouts = [
        {"key": cl.key, "name": cl.name, "description": cl.description,
         "kind": cl.kind, "blocks_json": cl.blocks_json}
        for cl in CustomLayout.query.filter_by(is_prebuilt=False).all()
    ]

    # ---- custom_fonts -------------------------------------------------
    custom_fonts = [
        {"name": cf.name, "family": cf.family, "source": cf.source,
         "stored_filename": cf.stored_filename,
         "google_url": cf.google_url,
         "asset_files_json": cf.asset_files_json,
         "mime_type": cf.mime_type, "size_bytes": cf.size_bytes}
        for cf in CustomFont.query.all()
    ]

    # ---- custom_icons -------------------------------------------------
    custom_icons = [
        {"name": ci.name, "stored_filename": ci.stored_filename,
         "mime_type": ci.mime_type, "size_bytes": ci.size_bytes}
        for ci in CustomIcon.query.all()
    ]

    # ---- pages -------------------------------------------------------
    # Admin-authored content pages (/<slug>). Carries everything that
    # shapes how the page renders: blocks_json, layout key, page
    # background (colour + image + dynbg), width formatting, hero
    # typography overrides, visibility flags. Created/updated_at fields
    # are preserved so import-side ordering reflects the source.
    pages = []
    for p in Page.query.order_by(Page.id).all():
        pages.append({
            "slug": p.slug, "title": p.title,
            "blocks_json": p.blocks_json,
            "template": p.template,
            "is_published": bool(p.is_published),
            "is_private": bool(p.is_private),
            "layout_key": p.layout_key,
            "bg_image_filename": p.bg_image_filename,
            "bg_mode": p.bg_mode,
            "bg_tile_scale": p.bg_tile_scale,
            "bg_color": p.bg_color,
            "bg_color_dark": p.bg_color_dark,
            "bg_color_dark_mode": p.bg_color_dark_mode,
            "bg_dynamic_key": p.bg_dynamic_key,
            "bg_dynbg_config_json": p.bg_dynbg_config_json,
            "width_mode": p.width_mode,
            "max_width": p.max_width,
            "full_padding_pct": p.full_padding_pct,
            "heading_color": p.heading_color,
            "heading_align": p.heading_align,
            "heading_font": p.heading_font,
            "subheading_color": p.subheading_color,
            "subheading_font": p.subheading_font,
            # Per-page spacing controls (added during the page-builder
            # cycle). Each defaults to a sensible value at the model
            # level, so older v3 bundles round-trip without these keys.
            "pad_top": p.pad_top,
            "pad_bottom": p.pad_bottom,
            "pad_x": p.pad_x,
            "section_gap": p.section_gap,
            "block_margin_y": p.block_margin_y,
            # Per-page Open Graph overrides (social-share card). Empty
            # values fall back to the site-wide frontend_og_* defaults
            # at render time. og_image_filename is also collected as an
            # asset below so the image ships with the bundle.
            "og_title": p.og_title,
            "og_description": p.og_description,
            "og_image_filename": p.og_image_filename,
        })

    # ---- intergroup_officers ----------------------------------------
    # Public-facing roster pulled by intergroup_member / officer_roster
    # blocks. Pages reference rows by id, so the import side preserves
    # the ids when possible (clears the table first, then re-inserts
    # with the source's ids) so block references survive the round-trip.
    intergroup_officers = [
        {"id": o.id, "role": o.role, "name": o.name,
         "phone": o.phone, "email": o.email,
         "sort_order": o.sort_order}
        for o in IntergroupOfficer.query.order_by(
            IntergroupOfficer.sort_order, IntergroupOfficer.id).all()
    ]

    # ---- stories -----------------------------------------------------
    # /stories content. Drafts + archives ride along (admins cloning
    # a frontend usually want the full editorial state) but body /
    # summary blobs feed asset_refs so embedded images come along.
    stories = []
    for st in (Story.query.order_by(Story.id).all() if include_stories else []):
        stories.append({
            "slug": st.slug, "title": st.title,
            "summary": st.summary, "body": st.body,
            "featured_image_filename": st.featured_image_filename,
            "author_name": st.author_name, "author_bio": st.author_bio,
            "sobriety_date": st.sobriety_date.isoformat() if st.sobriety_date else None,
            "story_date": st.story_date.isoformat() if st.story_date else None,
            "is_featured": bool(st.is_featured),
            "is_draft": bool(st.is_draft),
            "is_archived": bool(st.is_archived),
            # Editorial publication timestamp (drives the public
            # "posted on" stamp via Story.display_posted). Preserved so
            # imported stories keep their original date instead of
            # resetting to the import time.
            "published_at": st.published_at.isoformat() if st.published_at else None,
        })

    # ---- posts + slug_history intentionally OMITTED -------------------
    # Posts (announcements + events) are per-deployment editorial
    # content, not "frontend look-and-feel" — shipping them in this
    # bundle would silently overwrite the destination's editorial state
    # on import. Slug-history (driving 301 redirects) only carried
    # `post` entity types, so it goes too. The import side keeps its
    # backwards-compat path so old bundles that DO contain posts still
    # restore them; this export just stops producing them.

    # ---- asset collection --------------------------------------------
    # Layer 1: explicit filename columns.
    asset_refs = set()
    for k in asset_keys:
        v = settings.get(k)
        if v:
            asset_refs.add(v)

    # Layer 2: scan every JSON content blob for stored-filename
    # references.
    blob_columns = (
        "frontend_blocks_json", "frontend_footer_blocks_json",
        "frontend_design_json", "frontend_fonts_json",
        "frontend_template_settings_json",
        "frontend_meetings_list_protips_json",
        "frontend_hero_sinewave_colors",
        "utility_bar_left_json", "utility_bar_right_json",
    )
    for k in blob_columns:
        asset_refs |= _collect_asset_refs(getattr(s, k, None))
    for cl in custom_layouts:
        asset_refs |= _collect_asset_refs(cl.get("blocks_json"))
    for cf in custom_fonts:
        if cf.get("stored_filename"):
            asset_refs.add(cf["stored_filename"])
        # asset_files_json is a JSON list of stored filenames for the
        # Google-fetched woff2 binaries.
        try:
            extras = json.loads(cf.get("asset_files_json") or "[]")
            if isinstance(extras, list):
                for fn in extras:
                    if isinstance(fn, str) and fn:
                        asset_refs.add(fn)
        except (ValueError, TypeError):
            pass
    for ci in custom_icons:
        if ci.get("stored_filename"):
            asset_refs.add(ci["stored_filename"])

    # Layer 3: assets referenced by the new content entities. Each row
    # may carry an explicit ``*_filename`` plus markdown / JSON bodies
    # whose embedded images need to ride along with the bundle.
    for p in pages:
        if p.get("bg_image_filename"):
            asset_refs.add(p["bg_image_filename"])
        if p.get("og_image_filename"):
            asset_refs.add(p["og_image_filename"])
        asset_refs |= _collect_asset_refs(p.get("blocks_json"))
        asset_refs |= _collect_asset_refs(p.get("bg_dynbg_config_json"))
    for st in stories:
        if st.get("featured_image_filename"):
            asset_refs.add(st["featured_image_filename"])
        asset_refs |= _collect_asset_refs(st.get("body"))
        asset_refs |= _collect_asset_refs(st.get("summary"))
    # Posts are excluded from this bundle (see the notes above) so no
    # per-post asset scan runs here. Story / page / settings / nav /
    # custom-layouts scans below remain.

    # Every collected ref is kept here regardless of whether it matches
    # a MediaItem row — the export-route zip step is the real filter: it
    # only writes names that exist on disk (``if os.path.isfile``), so
    # regex false-positives (a bare 32-hex coincidence inside a non-asset
    # string, with no matching file) are silently skipped at write time
    # and never ship. Keeping non-MediaItem refs here is deliberate so
    # pre-MediaItem uploads (older installs whose files were never
    # indexed) still ride along; the import-side backfill re-indexes them.
    # Net effect: ``final_assets`` may list more names than the bundle
    # actually contains, but it never omits a real referenced file.
    known_media = {m.stored_filename: m for m in MediaItem.query.all()}
    final_assets = set(asset_refs)

    # ---- media_items catalog ------------------------------------------
    # Ride along with the bundle so the import side can re-populate
    # MediaItem rows for the assets we shipped, instead of relying on
    # the boot-time backfill scan to recompute hashes for every file.
    media_items = []
    for fn in sorted(final_assets):
        m = known_media.get(fn)
        if m is None:
            continue
        media_items.append({
            "stored_filename": m.stored_filename,
            "original_filename": m.original_filename,
            "content_hash": m.content_hash,
            "size_bytes": m.size_bytes,
            "mime_type": m.mime_type,
        })

    payload = {
        "kind": "frontend", "format_version": 5,
        "settings": settings,
        "nav_items": nav_items,
        "hero_buttons": hero_buttons,
        "custom_layouts": custom_layouts,
        "custom_fonts": custom_fonts,
        "custom_icons": custom_icons,
        "pages": pages,
        "intergroup_officers": intergroup_officers,
        "media_items": media_items,
        "assets": sorted(final_assets),
    }
    # Omit the key entirely (not an empty list) when stories are excluded,
    # so the import side's "stories in payload" guard leaves them alone.
    if include_stories:
        payload["stories"] = stories
    return payload


@bp.route("/settings/db-snapshot/<name>")
@admin_required
def data_snapshot_download(name):
    """Download a single SQLite snapshot. Filename is validated against
    the snapshot naming pattern so this can't be used to read arbitrary
    files out of the data directory."""
    from .backup import SNAPSHOT_PREFIX, SNAPSHOT_SUFFIX
    from pathlib import Path
    safe = secure_filename(name)
    if not safe.startswith(SNAPSHOT_PREFIX) or not safe.endswith(SNAPSHOT_SUFFIX):
        abort(404)
    stem = safe[len(SNAPSHOT_PREFIX):-len(SNAPSHOT_SUFFIX)]
    if not (stem.isdigit() and len(stem) == 8):
        abort(404)
    backups_dir = Path(current_app.config["DATA_DIR"]) / "backups"
    target = backups_dir / safe
    if not target.is_file():
        abort(404)
    return send_from_directory(str(backups_dir), safe,
                               as_attachment=True,
                               download_name=safe,
                               mimetype="application/x-sqlite3")


@bp.route("/settings/db-snapshot-now", methods=["POST"])
@admin_required
def data_snapshot_now():
    """Take an on-demand snapshot. Idempotent for the same calendar day —
    if today's snapshot already exists, this is a no-op (matches the
    automatic daily behavior)."""
    from .backup import daily_snapshot
    target = daily_snapshot(current_app)
    if target is not None:
        flash(f"Snapshot saved: {target.name}", "success")
    else:
        flash("Today's snapshot already exists — nothing to do.", "info")
    return redirect(_safe_referrer() or url_for("main.index"))


# ---------------------------------------------------------------------------
# Off-site backups — 5-step setup wizard + list / restore / history.
# Archive payload comes from app.backup.build_export_archive (DB + uploads
# + zoom.key). Backends in app.backup_backends. Scheduler in
# app.backup_scheduler runs due jobs once a minute.
# ---------------------------------------------------------------------------

SCHEDULE_PRESETS = {
    "hourly": ("0 * * * *", "Top of every hour"),
    "daily-3am": ("0 3 * * *", "Every day at 03:00 UTC"),
    "daily-noon": ("0 12 * * *", "Every day at 12:00 UTC"),
    "weekly-sun": ("0 3 * * 0", "Every Sunday at 03:00 UTC"),
    "monthly": ("0 3 1 * *", "First of the month at 03:00 UTC"),
}


def _backup_embed():
    """True when the wizard request came in via the modal iframe."""
    return (request.args.get("embed") == "1"
            or request.form.get("embed") == "1")


def _backup_embed_kwargs():
    """Spread into url_for(...) inside wizard redirects so embed mode survives."""
    return {"embed": 1} if _backup_embed() else {}


def _validate_cron(expr):
    """Returns None if ok, else an error string. Used at form-validate time."""
    try:
        from croniter import croniter
        croniter(expr)
        return None
    except Exception as e:  # noqa: BLE001
        return f"Not a valid cron expression: {e}"


def _exchange_dropbox_auth_code(app_key, app_secret, auth_code):
    """Exchange a Dropbox one-time authorization code for a long-lived
    refresh token. Returns ``(refresh_token, None)`` on success or
    ``(None, error_message)`` on failure — caller flashes the error and
    rejects the form. The Dropbox SDK provides a higher-level
    ``DropboxOAuth2FlowNoRedirect`` helper, but a raw POST is enough
    here and keeps the dependency surface tight."""
    if not (app_key and app_secret and auth_code):
        return None, "App key, app secret, and authorization code are all required."
    import requests
    try:
        resp = requests.post(
            "https://api.dropboxapi.com/oauth2/token",
            data={
                "code": auth_code,
                "grant_type": "authorization_code",
                "client_id": app_key,
                "client_secret": app_secret,
            },
            timeout=15,
        )
    except requests.RequestException as e:
        return None, f"Couldn't reach Dropbox to exchange the code: {e}"
    try:
        body = resp.json()
    except ValueError:
        return None, f"Dropbox returned a non-JSON response ({resp.status_code})."
    if resp.status_code != 200:
        err = body.get("error_description") or body.get("error") or f"HTTP {resp.status_code}"
        # Map the common cases to actionable copy.
        if "invalid_grant" in str(err).lower() or "expired" in str(err).lower() or "code" in str(err).lower():
            err = (f"Dropbox rejected the authorization code ({err}). "
                   f"Codes are single-use and expire quickly — open the "
                   f"authorization page again, allow access, and paste the "
                   f"fresh code.")
        elif "invalid_client" in str(err).lower():
            err = (f"Dropbox rejected the app credentials ({err}). "
                   f"Double-check the App key and App secret from your "
                   f"app's Settings tab.")
        return None, f"Dropbox auth-code exchange failed: {err}"
    refresh_token = body.get("refresh_token")
    if not refresh_token:
        return None, ("Dropbox didn't return a refresh token. Make sure "
                      "the authorization URL included "
                      "`token_access_type=offline` — use the "
                      "auto-generated button above the code field "
                      "rather than a hand-crafted URL.")
    return refresh_token, None


@bp.route("/settings/backups")
@admin_required
def backups_list():
    targets = BackupTarget.query.order_by(BackupTarget.created_at.desc()).all()
    recent = (BackupRun.query
              .order_by(BackupRun.started_at.desc())
              .limit(20).all())
    return render_template("backups_list.html",
                           targets=targets,
                           recent_runs=recent,
                           embed=_backup_embed())


@bp.route("/settings/backups/new")
@admin_required
def backups_new():
    """Step 1 — pick a backend kind. Creates a stub BackupTarget so the
    wizard has somewhere to write each step's data; the stub is left
    disabled until the wizard completes."""
    return render_template("backups_wizard_step1.html",
                           kinds=BACKUP_KINDS,
                           embed=_backup_embed())


@bp.route("/settings/backups/new", methods=["POST"])
@admin_required
def backups_new_post():
    kind = (request.form.get("kind") or "").strip()
    name = (request.form.get("name") or "").strip() or f"New {kind.upper()} backup"
    if kind not in BACKUP_KINDS:
        flash("Pick a destination type to continue.", "danger")
        return redirect(url_for("main.backups_new", **_backup_embed_kwargs()))
    t = BackupTarget(name=name, kind=kind, enabled=False,
                     remote_path="/" if kind in ("dropbox", "tspro_backup") else "/backups/tsp",
                     schedule_cron="0 3 * * *",
                     retain_count=14,
                     use_tls=True)
    db.session.add(t)
    db.session.commit()
    return redirect(url_for("main.backups_wizard", target_id=t.id, step=2,
                            **_backup_embed_kwargs()))


@bp.route("/settings/backups/<int:target_id>/wizard/<int:step>")
@admin_required
def backups_wizard(target_id, step):
    t = db.session.get(BackupTarget, target_id) or abort(404)
    embed = _backup_embed()
    if step == 2:
        return render_template("backups_wizard_step2.html", t=t, embed=embed)
    if step == 3:
        return render_template("backups_wizard_step3.html", t=t,
                               presets=SCHEDULE_PRESETS, embed=embed)
    if step == 4:
        return render_template("backups_wizard_step4.html", t=t, embed=embed)
    if step == 5:
        return render_template("backups_wizard_step5.html", t=t,
                               presets=SCHEDULE_PRESETS, embed=embed)
    abort(404)


def _sftp_review_host_key(t, prev_host, prev_port):
    """Drop the saved SFTP server key when the target now points somewhere
    else, or the admin asked to forget it. The next connection saves a new one."""
    moved = (t.host, t.port or 22) != (prev_host, prev_port or 22)
    if moved or request.form.get("forget_host_key") == "1":
        t.sftp_host_key = None


def _tspro_backup_pin_pubkey(t):
    """Ping a TS Pro Backup target and pin the site's current public key on
    the row. Returns (ok, message): on success ``message`` is the key's
    fingerprint; on failure a user-readable error. Pinning here (rather than
    silently adopting whatever the server advertises at upload time) means a
    later server-side key rotation is surfaced to the admin instead of
    quietly re-pointing backups at a new key."""
    import requests
    from . import pubkey
    base = (t.api_base_url or "").rstrip("/")
    api_key = decrypt(t.api_key_enc) if t.api_key_enc else ""
    if not base or not api_key:
        return False, "Enter the API endpoint and API key first."
    from .backup_backends import TSPRO_BACKUP_E2EE_HEADERS
    headers = {"Authorization": f"Bearer {api_key}", **TSPRO_BACKUP_E2EE_HEADERS}
    try:
        r = requests.get(f"{base}/ping", headers=headers, timeout=30)
    except requests.RequestException as e:
        return False, f"Could not reach the backup server: {e}"
    if r.status_code in (401, 403):
        return False, "The backup server rejected this API key."
    if r.status_code != 200:
        return False, f"Unexpected response from the backup server (HTTP {r.status_code})."
    try:
        caps = r.json()
    except ValueError:
        return False, "The backup server returned an unreadable response."
    server_pub = caps.get("e2ee_public_key")
    if not server_pub:
        return False, ("This site has no encryption key yet — rotate its keypair in the "
                       "backup server's console, then test again.")
    try:
        pubkey.key_version(server_pub)
        if not server_pub.startswith((pubkey.PUB_PREFIX, pubkey.PUB_PREFIX_V1)):
            raise pubkey.E2EEKeyError("not a public key")
    except pubkey.E2EEKeyError:
        return False, "The backup server sent an encryption key this version of TS Pro cannot read."
    if pubkey.is_post_quantum(t.e2ee_public_key or "") and not pubkey.is_post_quantum(server_pub):
        # Never step down: a server restored from an old copy, or an
        # impostor, must not move this target back to an X25519-only key.
        return False, ("The backup server offered an older key that is not post-quantum, but "
                       "this target already has a post-quantum one. The key was not changed. "
                       "Rotate the site's keypair in the backup server's console, then test again.")
    t.e2ee_public_key = server_pub

    # Publish (or clear) our remote-restore pairing while we have a live,
    # authenticated session. Best-effort: a registration hiccup must never
    # fail the connection test — remote restore is a recovery convenience.
    if caps.get("remote_restore"):
        try:
            if t.allow_remote_restore and t.public_url:
                payload = {"restore_enabled": True,
                           "callback_url": t.public_url.rstrip("/"),
                           "restore_token": t.ensure_restore_token()}
            else:
                payload = {"restore_enabled": False}
            requests.post(f"{base}/register", headers=headers,
                          json=payload, timeout=30)
        except requests.RequestException:
            pass

    db.session.commit()
    return True, pubkey.fingerprint(server_pub)


@bp.route("/settings/backups/<int:target_id>/wizard/2", methods=["POST"])
@admin_required
def backups_wizard_step2_post(target_id):
    """Connection details. Kind-specific fields, all credential columns
    are encrypted via app.crypto.encrypt before save."""
    t = db.session.get(BackupTarget, target_id) or abort(404)
    t.name = (request.form.get("name") or t.name).strip()
    prev_host, prev_port = t.host, t.port
    t.host = (request.form.get("host") or "").strip() or None
    port_raw = (request.form.get("port") or "").strip()
    t.port = int(port_raw) if port_raw.isdigit() else None
    t.username = (request.form.get("username") or "").strip() or None
    t.remote_path = (request.form.get("remote_path") or "/").strip() or "/"

    if t.kind == "ftp":
        t.use_tls = (request.form.get("use_tls") == "1")
        password = request.form.get("password") or ""
        if password:
            t.password_enc = encrypt(password)
    elif t.kind == "sftp":
        password = request.form.get("password") or ""
        if password:
            t.password_enc = encrypt(password)
        key_file = request.files.get("private_key")
        key_text = (request.form.get("private_key_text") or "").strip()
        if key_file and key_file.filename:
            try:
                key_text = key_file.read().decode("utf-8", errors="replace")
            except Exception:
                key_text = ""
        if key_text:
            t.private_key_enc = encrypt(key_text)
        t.sftp_require_pq = (request.form.get("sftp_require_pq") == "1")
        _sftp_review_host_key(t, prev_host, prev_port)
    elif t.kind == "dropbox":
        # Dropbox refresh-token flow. The wizard collects three things:
        # app_key (public client id), app_secret (encrypted at rest),
        # and an optional one-time authorization code which we exchange
        # for a refresh token here. Legacy oauth_token field still
        # accepted so a paste-the-access-token workflow keeps working
        # for back-compat, but is no longer surfaced in the UI.
        new_app_key = (request.form.get("app_key") or "").strip()
        if new_app_key:
            t.app_key = new_app_key
        new_app_secret = (request.form.get("app_secret") or "").strip()
        if new_app_secret:
            t.app_secret_enc = encrypt(new_app_secret)
        auth_code = (request.form.get("auth_code") or "").strip()
        if auth_code:
            secret_plain = (new_app_secret
                            or (decrypt(t.app_secret_enc) if t.app_secret_enc else None))
            refresh, err = _exchange_dropbox_auth_code(
                t.app_key, secret_plain, auth_code)
            if refresh:
                t.refresh_token_enc = encrypt(refresh)
                # Refresh token supersedes any legacy short-lived access
                # token — clear it so DropboxBackend doesn't fall back.
                t.oauth_token_enc = None
            elif not t.refresh_token_enc:
                # No usable token and the code didn't exchange — genuinely
                # can't connect yet. Surface the error and stay on step 2.
                flash(err, "danger")
                return redirect(url_for("main.backups_wizard",
                                        target_id=t.id, step=2,
                                        **_backup_embed_kwargs()))
            # else: exchange failed but a refresh token is already stored.
            # A Dropbox auth code is single-use, and the wizard's "Test
            # connection" button already submits this form (consuming the
            # code and storing the refresh token) before the user clicks
            # "Continue". So on Continue the field still holds the spent
            # code; re-exchanging it fails, but the connection already
            # works — treat the stale code as a no-op and proceed rather
            # than blocking with a misleading error.
        legacy_token = (request.form.get("oauth_token") or "").strip()
        if legacy_token:
            t.oauth_token_enc = encrypt(legacy_token)
    elif t.kind == "tspro_backup":
        t.api_base_url = (request.form.get("api_base_url") or "").strip() or None
        api_key = (request.form.get("api_key") or "").strip()
        if api_key:
            t.api_key_enc = encrypt(api_key)
        db.session.commit()
        # Best-effort: pin the server's public key now so the fingerprint
        # shows and the first run has a key. Failures are non-fatal — the
        # "Test connection" button surfaces them, and the backend re-pings
        # at runtime if the key is still unset.
        _tspro_backup_pin_pubkey(t)

    db.session.commit()
    return redirect(url_for("main.backups_wizard", target_id=t.id, step=3,
                            **_backup_embed_kwargs()))


@bp.route("/settings/backups/<int:target_id>/wizard/3", methods=["POST"])
@admin_required
def backups_wizard_step3_post(target_id):
    """Schedule + retention."""
    t = db.session.get(BackupTarget, target_id) or abort(404)
    preset = request.form.get("schedule_preset") or ""
    custom = (request.form.get("schedule_cron") or "").strip()
    if preset in SCHEDULE_PRESETS:
        t.schedule_cron = SCHEDULE_PRESETS[preset][0]
    elif custom:
        err = _validate_cron(custom)
        if err:
            flash(err, "danger")
            return redirect(url_for("main.backups_wizard", target_id=t.id, step=3,
                                    **_backup_embed_kwargs()))
        t.schedule_cron = custom
    retain_raw = (request.form.get("retain_count") or "14").strip()
    try:
        t.retain_count = max(1, min(365, int(retain_raw)))
    except ValueError:
        t.retain_count = 14
    db.session.commit()
    return redirect(url_for("main.backups_wizard", target_id=t.id, step=4,
                            **_backup_embed_kwargs()))


@bp.route("/settings/backups/<int:target_id>/wizard/4", methods=["POST"])
@admin_required
def backups_wizard_step4_post(target_id):
    """Encryption-at-rest opt-in."""
    t = db.session.get(BackupTarget, target_id) or abort(404)
    # TS Pro Backup is always end-to-end encrypted to the site's public key
    # by the backend itself, so the passphrase layer is neither offered nor
    # applicable — never double-wrap.
    if t.kind == "tspro_backup":
        t.encrypt_archive = False
        t.archive_passphrase_enc = None
        db.session.commit()
        return redirect(url_for("main.backups_wizard", target_id=t.id, step=5,
                                **_backup_embed_kwargs()))
    want = (request.form.get("encrypt_archive") == "1")
    if want:
        passphrase = request.form.get("passphrase") or ""
        confirm = request.form.get("passphrase_confirm") or ""
        if not passphrase or len(passphrase) < 8:
            flash("Passphrase must be at least 8 characters.", "danger")
            return redirect(url_for("main.backups_wizard", target_id=t.id, step=4,
                                    **_backup_embed_kwargs()))
        if passphrase != confirm:
            flash("Passphrases don't match.", "danger")
            return redirect(url_for("main.backups_wizard", target_id=t.id, step=4,
                                    **_backup_embed_kwargs()))
        if not request.form.get("ack_saved"):
            flash("Please confirm you've saved the passphrase — there's no recovery.", "danger")
            return redirect(url_for("main.backups_wizard", target_id=t.id, step=4,
                                    **_backup_embed_kwargs()))
        t.encrypt_archive = True
        t.archive_passphrase_enc = encrypt(passphrase)
    else:
        t.encrypt_archive = False
        t.archive_passphrase_enc = None
    db.session.commit()
    return redirect(url_for("main.backups_wizard", target_id=t.id, step=5,
                            **_backup_embed_kwargs()))


@bp.route("/settings/backups/<int:target_id>/wizard/5", methods=["POST"])
@admin_required
def backups_wizard_step5_post(target_id):
    """Finalize. Enables the target, seeds next_run_at, optionally fires
    a first run synchronously so the admin sees ok/fail before leaving
    the wizard.

    In embed mode we render a tiny "done" template that postMessages the
    parent to close the modal + refresh, so the user doesn't see a
    redirect cascade inside the iframe.
    """
    from .backup_scheduler import compute_next_run, run_target
    t = db.session.get(BackupTarget, target_id) or abort(404)
    t.enabled = True
    t.next_run_at = compute_next_run(t.schedule_cron)
    db.session.commit()
    success = True
    detail = None
    if request.form.get("run_now") == "1":
        run = run_target(current_app._get_current_object(), t.id, triggered_by="manual")
        if run and run.status == "ok":
            detail = f"Backup saved to {t.name}."
        else:
            success = False
            detail = (run.error_message if run else None) or "unknown error"
    else:
        # Render next_run_at in the site's configured tz so the
        # confirmation matches the wall clock the rest of the admin
        # uses. ``next_run_at`` is naive-UTC per scheduler convention;
        # attach tz, convert, format with %Z so the abbreviation
        # ("PDT" / "EST" / etc.) sits on the end instead of "UTC".
        from datetime import timezone as _tz
        from .timezone import site_timezone as _stz
        _site = _get_site_setting()
        _aware = t.next_run_at.replace(tzinfo=_tz.utc) if t.next_run_at and t.next_run_at.tzinfo is None else t.next_run_at
        _stamp = _aware.astimezone(_stz(_site)).strftime("%Y-%m-%d %H:%M %Z") if _aware else "(unscheduled)"
        detail = f"Backup target '{t.name}' is set up — next run {_stamp}."

    if _backup_embed():
        return render_template("backups_wizard_done.html",
                               t=t, success=success, detail=detail, embed=True)
    flash(detail, "success" if success else "danger")
    return redirect(url_for("main.backups_list"))


@bp.route("/settings/backups/<int:target_id>/edit", methods=["GET"])
@admin_required
def backups_edit(target_id):
    """Single-page edit for an already-configured target. Combines the
    three editable wizard panels (connection, schedule, encryption) on
    one form so the admin doesn't have to walk through the whole
    add-target chain to flip one field. ``kind`` is read-only — switching
    backends mid-life would orphan the existing remote archives."""
    t = db.session.get(BackupTarget, target_id) or abort(404)
    return render_template("backups_edit.html", t=t,
                           presets=SCHEDULE_PRESETS,
                           embed=_backup_embed())


@bp.route("/settings/backups/<int:target_id>/edit", methods=["POST"])
@admin_required
def backups_edit_post(target_id):
    """Consolidated save for the edit page. Mirrors the step 2/3/4 POST
    handlers but stays on the same row + redirects back to the list
    (no run-now, no enable-flip, no wizard chain). Schedule changes
    re-seed ``next_run_at`` if the target is currently enabled so the
    new cron takes effect on the next scheduler tick rather than the
    next save / restart."""
    from .backup_scheduler import compute_next_run
    t = db.session.get(BackupTarget, target_id) or abort(404)

    # ── Connection (same field-write pattern as step 2) ──
    t.name = (request.form.get("name") or t.name).strip()
    prev_host, prev_port = t.host, t.port
    t.host = (request.form.get("host") or "").strip() or None
    port_raw = (request.form.get("port") or "").strip()
    t.port = int(port_raw) if port_raw.isdigit() else None
    t.username = (request.form.get("username") or "").strip() or None
    t.remote_path = (request.form.get("remote_path") or "/").strip() or "/"

    if t.kind == "ftp":
        t.use_tls = (request.form.get("use_tls") == "1")
        password = request.form.get("password") or ""
        if password:
            t.password_enc = encrypt(password)
    elif t.kind == "sftp":
        password = request.form.get("password") or ""
        if password:
            t.password_enc = encrypt(password)
        key_file = request.files.get("private_key")
        key_text = (request.form.get("private_key_text") or "").strip()
        if key_file and key_file.filename:
            try:
                key_text = key_file.read().decode("utf-8", errors="replace")
            except Exception:
                key_text = ""
        if key_text:
            t.private_key_enc = encrypt(key_text)
        t.sftp_require_pq = (request.form.get("sftp_require_pq") == "1")
        _sftp_review_host_key(t, prev_host, prev_port)
    elif t.kind == "dropbox":
        # Mirror of the wizard step 2 Dropbox flow — see comments there.
        # Pulls app_key / app_secret / auth_code from the form; when an
        # auth_code is present we exchange it for a refresh token.
        new_app_key = (request.form.get("app_key") or "").strip()
        if new_app_key:
            t.app_key = new_app_key
        new_app_secret = (request.form.get("app_secret") or "").strip()
        if new_app_secret:
            t.app_secret_enc = encrypt(new_app_secret)
        auth_code = (request.form.get("auth_code") or "").strip()
        if auth_code:
            secret_plain = (new_app_secret
                            or (decrypt(t.app_secret_enc) if t.app_secret_enc else None))
            refresh, err = _exchange_dropbox_auth_code(
                t.app_key, secret_plain, auth_code)
            if err:
                flash(err, "danger")
                return redirect(url_for("main.backups_edit", target_id=t.id,
                                        **_backup_embed_kwargs()))
            t.refresh_token_enc = encrypt(refresh)
            t.oauth_token_enc = None
        legacy_token = (request.form.get("oauth_token") or "").strip()
        if legacy_token:
            t.oauth_token_enc = encrypt(legacy_token)
    elif t.kind == "tspro_backup":
        t.api_base_url = (request.form.get("api_base_url") or t.api_base_url or "").strip() or None
        api_key = (request.form.get("api_key") or "").strip()
        if api_key:
            t.api_key_enc = encrypt(api_key)
        # Remote restore opt-in. Requires this portal's public URL so the
        # backup server knows where to push a restore back to.
        allow_restore = (request.form.get("allow_remote_restore") == "1")
        t.public_url = (request.form.get("public_url") or "").strip().rstrip("/") or None
        if allow_restore and not t.public_url:
            flash("Set this TS Pro install's public URL to enable remote restore.", "danger")
            return redirect(url_for("main.backups_edit", target_id=t.id,
                                    **_backup_embed_kwargs()))
        t.allow_remote_restore = allow_restore
        if allow_restore:
            t.ensure_restore_token()
        else:
            t.clear_restore_token()
        _tspro_backup_pin_pubkey(t)  # best-effort re-pin + (de)register restore pairing

    # ── Schedule (same as step 3) ──
    preset = request.form.get("schedule_preset") or ""
    custom = (request.form.get("schedule_cron") or "").strip()
    if preset in SCHEDULE_PRESETS:
        t.schedule_cron = SCHEDULE_PRESETS[preset][0]
    elif custom:
        err = _validate_cron(custom)
        if err:
            flash(err, "danger")
            return redirect(url_for("main.backups_edit", target_id=t.id,
                                    **_backup_embed_kwargs()))
        t.schedule_cron = custom
    retain_raw = (request.form.get("retain_count") or "14").strip()
    try:
        t.retain_count = max(1, min(365, int(retain_raw)))
    except ValueError:
        t.retain_count = 14

    # ── Encryption (same as step 4) ──
    # Three meaningful submit shapes: leave-as-is (encrypt_archive
    # unchanged, no passphrase typed), rotate-passphrase (encrypt_archive
    # already on + new passphrase typed), enable-or-disable. The
    # wizard's step-4 ack_saved gate only kicks in when a new passphrase
    # is being set — toggling an already-stored passphrase off doesn't
    # need re-acknowledgement.
    # TS Pro Backup encrypts to the site's public key in the backend, so
    # the passphrase layer never applies — keep it off, skip the block.
    if t.kind == "tspro_backup":
        t.encrypt_archive = False
        t.archive_passphrase_enc = None
        if t.enabled:
            t.next_run_at = compute_next_run(t.schedule_cron)
        db.session.commit()
        flash(f"Updated '{t.name}'.", "success")
        return redirect(url_for("main.backups_list", **_backup_embed_kwargs()))

    want_encrypt = (request.form.get("encrypt_archive") == "1")
    new_passphrase = request.form.get("passphrase") or ""
    confirm = request.form.get("passphrase_confirm") or ""
    if want_encrypt:
        # Setting encryption ON (or rotating an existing passphrase).
        # Allow leaving the passphrase blank to keep the current one
        # when encryption is already on; require it on first turn-on.
        if new_passphrase or not t.archive_passphrase_enc:
            if not new_passphrase or len(new_passphrase) < 8:
                flash("Passphrase must be at least 8 characters.", "danger")
                return redirect(url_for("main.backups_edit", target_id=t.id,
                                        **_backup_embed_kwargs()))
            if new_passphrase != confirm:
                flash("Passphrases don't match.", "danger")
                return redirect(url_for("main.backups_edit", target_id=t.id,
                                        **_backup_embed_kwargs()))
            if not request.form.get("ack_saved"):
                flash("Please confirm you've saved the passphrase — there's no recovery.", "danger")
                return redirect(url_for("main.backups_edit", target_id=t.id,
                                        **_backup_embed_kwargs()))
            t.archive_passphrase_enc = encrypt(new_passphrase)
        t.encrypt_archive = True
    else:
        # Turning encryption OFF — drop the stored passphrase too so we
        # don't keep an unused secret on disk.
        t.encrypt_archive = False
        t.archive_passphrase_enc = None

    # Re-seed next_run_at when the schedule has changed AND the target is
    # currently enabled — otherwise the new cron only takes effect on the
    # next scheduler restart / first natural tick that crosses the saved
    # next_run_at. Cheap to always recompute.
    if t.enabled:
        t.next_run_at = compute_next_run(t.schedule_cron)

    db.session.commit()
    flash(f"Updated '{t.name}'.", "success")
    return redirect(url_for("main.backups_list", **_backup_embed_kwargs()))


@bp.route("/settings/backups/<int:target_id>/test", methods=["POST"])
@admin_required
def backups_test(target_id):
    """Round-trip a 1-byte sentinel file to the backend so we surface
    auth/path failures before the user advances the wizard."""
    from .backup_backends import make_backend, BackendError, ssh_host_key_fingerprint
    t = db.session.get(BackupTarget, target_id) or abort(404)
    # TS Pro Backup: a ping authenticates and yields the encryption key —
    # no need to round-trip a probe file (and create a throwaway backup
    # row). Pin the server's current key and report its fingerprint so the
    # admin can confirm it against the backup server's console.
    if t.kind == "tspro_backup":
        ok, msg = _tspro_backup_pin_pubkey(t)
        if ok:
            from . import pubkey as _pubkey
            kind_note = ("" if _pubkey.is_post_quantum(t.e2ee_public_key) else
                         " This key is not post-quantum: rotate the site's keypair in the "
                         "backup server's console (TS Pro Backup 2.0 or newer), then test again.")
            return jsonify({"ok": True,
                            "message": f"Connection ok — encryption key fingerprint {msg}. "
                                       "Confirm this matches the backup server's console."
                                       + kind_note})
        return jsonify({"ok": False, "message": msg})
    backend = None
    try:
        backend = make_backend(t)
        backend.open()
        sentinel_name = f"{__import__('app.backup', fromlist=['EXPORT_PREFIX']).EXPORT_PREFIX}probe.zip"
        import tempfile as _tempfile
        with _tempfile.NamedTemporaryFile(prefix="tsp-probe-", suffix=".zip", delete=False) as tmp:
            tmp.write(b"x")
            tmp_path = tmp.name
        try:
            backend.put(tmp_path, sentinel_name)
            backend.delete(sentinel_name)
        finally:
            try: os.unlink(tmp_path)
            except OSError: pass
        message = "Connection ok — wrote and removed a probe file."
        if t.kind == "sftp":
            message += (f" Server key fingerprint {ssh_host_key_fingerprint(backend.host_key)}."
                        " Confirm this matches the server.")
            offers_pq = True if backend.require_pq else backend.offers_post_quantum()
            if offers_pq:
                message += " Post-quantum key exchange is in use."
            elif offers_pq is False:
                message += (" This server does not offer post-quantum key exchange (OpenSSH 9.9"
                            " and newer do), so the connection uses classical key exchange.")
        return jsonify({"ok": True, "message": message})
    except BackendError as e:
        return jsonify({"ok": False, "message": str(e)}), 200
    except Exception as e:  # noqa: BLE001
        return jsonify({"ok": False, "message": f"{type(e).__name__}: {e}"}), 200
    finally:
        if backend is not None:
            try: backend.close()
            except Exception: pass


@bp.route("/settings/backups/<int:target_id>/run-now", methods=["POST"])
@admin_required
def backups_run_now(target_id):
    """Manual one-off run. Synchronous so the result lands in the
    flash before the redirect — backups are small enough (~MB to low
    hundreds of MB) that doing this inside a request is fine."""
    from .backup_scheduler import run_target
    t = db.session.get(BackupTarget, target_id) or abort(404)
    run = run_target(current_app._get_current_object(), t.id, triggered_by="manual")
    if run and run.status == "ok":
        flash(f"Backup uploaded to {t.name} ({(run.bytes_uploaded or 0) // 1024} KB).", "success")
    else:
        err = (run.error_message if run else None) or "unknown error"
        flash(f"Backup to {t.name} failed: {err}", "danger")
    return redirect(_safe_referrer() or url_for("main.backups_list"))


@bp.route("/settings/backups/<int:target_id>/enable", methods=["POST"])
@admin_required
def backups_toggle(target_id):
    from .backup_scheduler import compute_next_run
    t = db.session.get(BackupTarget, target_id) or abort(404)
    t.enabled = not t.enabled
    if t.enabled and not t.next_run_at:
        t.next_run_at = compute_next_run(t.schedule_cron)
    db.session.commit()
    flash(f"'{t.name}' is now {'enabled' if t.enabled else 'paused'}.", "success")
    return redirect(_safe_referrer() or url_for("main.backups_list"))


@bp.route("/settings/backups/<int:target_id>/delete", methods=["POST"])
@admin_required
def backups_delete(target_id):
    t = db.session.get(BackupTarget, target_id) or abort(404)
    name = t.name
    db.session.delete(t)
    db.session.commit()
    flash(f"Removed backup target '{name}'. Existing remote files were left intact.", "info")
    return redirect(url_for("main.backups_list", **_backup_embed_kwargs()))


@bp.route("/settings/backups/<int:target_id>/runs")
@admin_required
def backups_runs(target_id):
    t = db.session.get(BackupTarget, target_id) or abort(404)
    runs = (BackupRun.query.filter_by(target_id=t.id)
            .order_by(BackupRun.started_at.desc())
            .limit(200).all())
    return render_template("backups_runs.html", t=t, runs=runs,
                           embed=_backup_embed())


@bp.route("/settings/backups/<int:target_id>/restore")
@admin_required
def backups_restore(target_id):
    """List remote archives so the admin can pull one back and restore."""
    from .backup_backends import make_backend, BackendError
    t = db.session.get(BackupTarget, target_id) or abort(404)
    files, error = [], None
    backend = None
    try:
        backend = make_backend(t)
        backend.open()
        files = backend.list()
    except BackendError as e:
        error = str(e)
    except Exception as e:  # noqa: BLE001
        error = f"{type(e).__name__}: {e}"
    finally:
        if backend is not None:
            try: backend.close()
            except Exception: pass
    return render_template("backups_restore.html", t=t, files=files, error=error,
                           embed=_backup_embed())


@bp.route("/settings/backups/<int:target_id>/restore", methods=["POST"])
@admin_required
def backups_restore_post(target_id):
    """Pull a chosen remote archive, decrypt if needed, then hand the
    resulting zip back to the existing import flow.

    The existing data_import() route consumes ``request.files['archive']``
    — rather than rebuild it here, we redirect with a flash explaining
    that the user should upload the freshly-downloaded archive via the
    existing 'Import data' form. That's a smaller surface than two
    parallel import implementations.
    """
    from .backup_backends import make_backend, BackendError
    from .backup import decrypt_archive_file
    from flask import send_file
    import tempfile as _tempfile

    t = db.session.get(BackupTarget, target_id) or abort(404)
    remote_name = (request.form.get("archive") or "").strip()
    if not remote_name:
        flash("Pick an archive to download.", "danger")
        return redirect(url_for("main.backups_restore", target_id=t.id, **_backup_embed_kwargs()))

    passphrase = request.form.get("passphrase") or ""
    tmp = _tempfile.NamedTemporaryFile(prefix="tsp-restore-", suffix=".bin", delete=False)
    tmp.close()
    backend = None
    try:
        backend = make_backend(t)
        backend.open()
        backend.put  # noqa — sanity ref so static analysis doesn't gripe about unused
        backend.fetch(remote_name, tmp.name)
    except BackendError as e:
        try: os.unlink(tmp.name)
        except OSError: pass
        flash(f"Could not download {remote_name}: {e}", "danger")
        return redirect(url_for("main.backups_restore", target_id=t.id, **_backup_embed_kwargs()))
    finally:
        if backend is not None:
            try: backend.close()
            except Exception: pass

    out_path = tmp.name
    out_name = remote_name

    # Detect the envelope by content, not extension. A TS Pro Backup archive
    # is a public-key (TSPEPK02 or TSPEPK01) blob and is decrypted with the site's
    # private key; legacy ``.enc`` archives use the passphrase path.
    with open(tmp.name, "rb") as _fh:
        _head = _fh.read(8)
    from . import pubkey
    if pubkey.head_is_e2ee(_head):
        private_key = (request.form.get("private_key") or "").strip()
        if not private_key:
            try: os.unlink(tmp.name)
            except OSError: pass
            flash("This archive is end-to-end encrypted — enter the site's private key to decrypt it.", "danger")
            return redirect(url_for("main.backups_restore", target_id=t.id, **_backup_embed_kwargs()))
        dec = _tempfile.NamedTemporaryFile(prefix="tsp-restore-dec-", suffix=".zip", delete=False)
        dec.close()
        try:
            pubkey.decrypt_with_privkey(tmp.name, dec.name, private_key)
            out_path = dec.name
            out_name = remote_name[:-4] if remote_name.endswith(".enc") else remote_name
        except (pubkey.E2EEDecryptError, pubkey.E2EEKeyError) as e:
            for p in (tmp.name, dec.name):
                try: os.unlink(p)
                except OSError: pass
            flash(f"Decryption failed: {e}", "danger")
            return redirect(url_for("main.backups_restore", target_id=t.id, **_backup_embed_kwargs()))
        finally:
            try: os.unlink(tmp.name)
            except OSError: pass
    elif remote_name.endswith(".enc"):
        if not passphrase:
            try: os.unlink(tmp.name)
            except OSError: pass
            flash("This archive is encrypted — enter the passphrase to download it decrypted.", "danger")
            return redirect(url_for("main.backups_restore", target_id=t.id, **_backup_embed_kwargs()))
        try:
            out_path = decrypt_archive_file(tmp.name, passphrase)
            out_name = remote_name[:-4]  # drop .enc
        except ValueError as e:
            try: os.unlink(tmp.name)
            except OSError: pass
            flash(f"Decryption failed: {e}", "danger")
            return redirect(url_for("main.backups_restore", target_id=t.id, **_backup_embed_kwargs()))
        finally:
            try: os.unlink(tmp.name)
            except OSError: pass

    response = send_file(out_path, mimetype="application/zip",
                         as_attachment=True, download_name=out_name)

    @response.call_on_close
    def _cleanup():
        try: os.unlink(out_path)
        except OSError: pass
    return response


# ---------------------------------------------------------------------------
# WordPress importer wizard — multi-step flow that pulls posts from a WP
# REST endpoint or a WP All Export CSV and lets the admin map each post
# (or every post in a category) onto Stories / Announcements / Events,
# with a dry-run preview before committing. Mounted in two ways:
#   /tspro/settings/wp-import          — full-page wizard
#   /tspro/settings/wp-import?embed=1  — chromeless wizard for the modal
# Embed mode flows through every redirect via _embed() / _embed_kwargs()
# so refreshing or following a flash redirect doesn't drop chrome.
# ---------------------------------------------------------------------------
def _wp_embed():
    """True when the wizard request came in via the modal iframe.
    Carried through forms as a hidden input + on every redirect URL."""
    return (request.args.get("embed") == "1"
            or request.form.get("embed") == "1")


def _wp_embed_kwargs():
    """Spread into ``url_for(...)`` calls inside wizard redirects so the
    next step keeps embed mode on."""
    return {"embed": 1} if _wp_embed() else {}


@bp.route("/settings/wp-import")
@admin_required
def wp_import_start():
    """Step 1 — source picker. Also opportunistically purges stash files
    older than 24h so an abandoned wizard doesn't leave junk in the data
    directory."""
    from . import wp_importer
    wp_importer.stash_purge_old()
    return render_template("wp_import_start.html", embed=_wp_embed())


@bp.route("/settings/wp-import/connect", methods=["POST"])
@admin_required
def wp_import_connect():
    """Step 2a — fetch from WP REST. Persists the normalized payload to
    a stash JSON, then redirects into the mapping page."""
    from . import wp_importer
    site = (request.form.get("site_url") or "").strip()
    user = (request.form.get("wp_user") or "").strip() or None
    pw = (request.form.get("wp_password") or "").strip() or None
    posts, cats, tags, err = wp_importer.fetch_wp(site, user, pw)
    if err:
        flash(err, "danger")
        return redirect(url_for("main.wp_import_start", **_wp_embed_kwargs()))
    if not posts:
        flash("No posts found at that WordPress site. The REST API returned an empty list.", "warning")
        return redirect(url_for("main.wp_import_start", **_wp_embed_kwargs()))
    token = wp_importer.new_token()
    # Split the rich category/tag dicts into a flat name list (used by
    # the mapping UI's per-category form keys) and a parallel meta map
    # (used by apply_plan's BlogCategory / BlogTag resolver to carry
    # source slug + description through).
    cat_names = [c["name"] for c in (cats or [])]
    cat_meta = {c["name"]: {"slug": c.get("slug", ""), "description": c.get("description", "")}
                for c in (cats or [])}
    tag_names = [t["name"] for t in (tags or [])]
    tag_meta = {t["name"]: {"slug": t.get("slug", "")} for t in (tags or [])}
    wp_importer.stash_save(token, {
        "source": "rest",
        "site_url": site,
        "wp_user": user,
        "posts": posts,
        "categories": cat_names,
        "category_meta": cat_meta,
        "tags": tag_names,
        "tag_meta": tag_meta,
        "mapping": {},
        "category_mapping": {},
        "created_at": datetime.utcnow().isoformat() + "Z",
    })
    flash(f"Connected — fetched {len(posts)} post{'s' if len(posts) != 1 else ''}.", "success")
    # The import commits in chunks, so post count is no longer the limit —
    # but the single fetch is ceilinged so the connect request can't run
    # forever. Warn only when we actually hit that ceiling.
    if len(posts) >= wp_importer.MAX_FETCH_POSTS:
        flash(f"This site has at least {wp_importer.MAX_FETCH_POSTS:,} posts — fetched the "
              f"newest {len(posts):,}. To bring in older posts beyond that, narrow the set "
              "on the WordPress side (e.g. by date) and run the wizard again.", "warning")
    return redirect(url_for("main.wp_import_map", token=token, **_wp_embed_kwargs()))


@bp.route("/settings/wp-import/upload-csv", methods=["POST"])
@admin_required
def wp_import_upload_csv():
    """Step 2b — parse a CSV. Same shape as the REST connect endpoint:
    persists the normalized payload to a stash JSON and redirects into
    the mapping page."""
    from . import wp_importer
    f = request.files.get("csv")
    if not f or not f.filename:
        flash("Please choose a CSV file.", "danger")
        return redirect(url_for("main.wp_import_start", **_wp_embed_kwargs()))
    posts, cats, tags, err = wp_importer.parse_csv(f)
    if err:
        flash(err, "danger")
        return redirect(url_for("main.wp_import_start", **_wp_embed_kwargs()))
    token = wp_importer.new_token()
    cat_names = [c["name"] for c in (cats or [])]
    cat_meta = {c["name"]: {"slug": c.get("slug", ""), "description": c.get("description", "")}
                for c in (cats or [])}
    tag_names = [t["name"] for t in (tags or [])]
    tag_meta = {t["name"]: {"slug": t.get("slug", "")} for t in (tags or [])}
    wp_importer.stash_save(token, {
        "source": "csv",
        "filename": f.filename,
        "posts": posts,
        "categories": cat_names,
        "category_meta": cat_meta,
        "tags": tag_names,
        "tag_meta": tag_meta,
        "mapping": {},
        "category_mapping": {},
        "created_at": datetime.utcnow().isoformat() + "Z",
    })
    flash(f"Parsed {len(posts)} row{'s' if len(posts) != 1 else ''} from {f.filename}.", "success")
    return redirect(url_for("main.wp_import_map", token=token, **_wp_embed_kwargs()))


@bp.route("/settings/wp-import/<token>/map", methods=["GET", "POST"])
@admin_required
def wp_import_map(token):
    """Step 3 — review parsed posts and assign each one (or each
    category) to a target. POST persists the mapping back to the stash
    and redirects into the dry-run preview."""
    from . import wp_importer
    stash = wp_importer.stash_load(token)
    if not stash:
        flash("That import wizard session has expired. Start over.", "warning")
        return redirect(url_for("main.wp_import_start", **_wp_embed_kwargs()))

    if request.method == "POST":
        # Per-category mapping — when an admin sets a category to a
        # target, every post tagged with that category inherits the
        # target unless they've also been mapped individually.
        cat_map = {}
        for cat in stash.get("categories") or []:
            v = (request.form.get(f"cat:{cat}") or "skip").strip()
            if v in wp_importer.TARGETS:
                cat_map[cat] = v
        # Per-post mapping wins when set to anything other than the
        # special sentinel "category" (which means "use the category
        # default below"). Default is "category".
        post_map = {}
        for p in stash.get("posts") or []:
            v = (request.form.get(f"post:{p['key']}") or "category").strip()
            if v in wp_importer.TARGETS:
                post_map[p["key"]] = v
            # else "category" — leave the resolved value to be derived
            # from the post's first matching category at compile time.
        # Resolve effective per-post mapping: explicit per-post value
        # wins; otherwise the first category whose value isn't "skip"
        # wins; falls back to "skip".
        effective = {}
        for p in stash.get("posts") or []:
            if p["key"] in post_map:
                effective[p["key"]] = post_map[p["key"]]
            else:
                chosen = "skip"
                for c in p.get("categories") or []:
                    if cat_map.get(c) and cat_map[c] != "skip":
                        chosen = cat_map[c]
                        break
                effective[p["key"]] = chosen
        stash["mapping"] = effective
        stash["category_mapping"] = cat_map
        stash["post_mapping"] = post_map
        wp_importer.stash_save(token, stash)
        return redirect(url_for("main.wp_import_fields", token=token, **_wp_embed_kwargs()))

    # GET — render the mapping table. Precompute per-category post
    # counts here (Jinja doesn't have list comprehensions, so doing
    # this in the template requires a namespace dance).
    cat_counts = {}
    for cat in stash.get("categories") or []:
        cat_counts[cat] = sum(1 for p in (stash.get("posts") or [])
                              if cat in (p.get("categories") or []))
    # Hide the Blog target pill when the module is off so an admin can't
    # accidentally route imports into a disabled module. The mapping UI
    # iterates ``targets`` for the radio group, so trimming the tuple
    # keeps the choice off the form entirely.
    site = _get_site_setting()
    blog_on = bool(site and getattr(site, "blog_enabled", False))
    if blog_on:
        targets = wp_importer.TARGETS
    else:
        targets = tuple(t for t in wp_importer.TARGETS if t != "blog")
    # Stale-stash detection. A wizard token created before the ACF
    # capture path was added has a stash whose posts are all missing
    # the ``acf`` key — re-using such a stash would silently produce
    # ACF-less imports. We surface a banner with a Re-connect link so
    # the admin can start a fresh fetch instead of clicking through.
    posts_for_check = stash.get("posts") or []
    stale_acf_stash = (
        (stash.get("source") == "rest")
        and bool(posts_for_check)
        and not any(p.get("acf") for p in posts_for_check)
    )
    return render_template("wp_import_map.html", token=token, stash=stash,
                           targets=targets,
                           target_labels=wp_importer.TARGET_LABELS,
                           cat_counts=cat_counts,
                           blog_enabled=blog_on,
                           stale_acf_stash=stale_acf_stash,
                           embed=_wp_embed())


def _wp_site_key(stash):
    """Stable key for the reusable field-mapping profile. REST imports key
    by host; CSV uploads share one ``csv`` profile."""
    if (stash or {}).get("source") == "rest":
        from urllib.parse import urlparse
        url = (stash.get("site_url") or "").strip()
        host = (urlparse(url).netloc or url).lower().strip()
        return ("rest:" + host) if host else None
    return "csv"


def _wp_load_field_profile(stash):
    """Last saved ``{target: {dest: wp_key}}`` mapping for this site, or
    None."""
    key = _wp_site_key(stash)
    if not key:
        return None
    from .models import WpFieldMapping
    row = WpFieldMapping.query.filter_by(site_key=key).first()
    if not row or not row.mapping_json:
        return None
    import json
    try:
        data = json.loads(row.mapping_json)
        return data if isinstance(data, dict) else None
    except (ValueError, TypeError):
        return None


def _wp_save_field_profile(stash, field_mapping):
    """Persist the field mapping as the site's reusable profile."""
    key = _wp_site_key(stash)
    if not key:
        return
    import json
    from .models import db, WpFieldMapping
    row = WpFieldMapping.query.filter_by(site_key=key).first()
    if not row:
        row = WpFieldMapping(site_key=key)
        db.session.add(row)
    row.mapping_json = json.dumps(field_mapping or {})
    db.session.commit()


@bp.route("/settings/wp-import/<token>/fields", methods=["GET", "POST"])
@admin_required
def wp_import_fields(token):
    """Step 3 — map the WordPress custom fields discovered on the source
    onto each target post type's destination fields. Auto-fills smart
    defaults (saved per-site profile, else field-name detection); the
    admin can override every one. Skipped automatically when the source
    exposes no custom fields or nothing is routed anywhere mappable."""
    from . import wp_importer
    stash = wp_importer.stash_load(token)
    if not stash:
        flash("That import wizard session has expired. Start over.", "warning")
        return redirect(url_for("main.wp_import_start", **_wp_embed_kwargs()))

    mapping = stash.get("mapping") or {}
    in_use = set(mapping.values())
    targets = [t for t in wp_importer.TARGETS
               if t != "skip" and t in in_use and wp_importer.TARGET_FIELDS.get(t)]
    discovered = wp_importer.discover_fields(stash.get("posts") or [])

    if request.method == "POST":
        fm = {}
        valid_keys = {f["key"] for f in discovered}
        for t in targets:
            tm = {}
            for f in wp_importer.TARGET_FIELDS.get(t) or []:
                val = (request.form.get(f"map:{t}:{f['key']}") or "").strip()
                # Only accept a real discovered field; "" = leave unmapped.
                if val and val in valid_keys:
                    tm[f["key"]] = val
            fm[t] = tm
        stash["field_mapping"] = fm
        wp_importer.stash_save(token, stash)
        _wp_save_field_profile(stash, fm)
        return redirect(url_for("main.wp_import_dry_run", token=token, **_wp_embed_kwargs()))

    # GET — nothing to map ⇒ skip straight to the dry run.
    if not discovered or not targets:
        return redirect(url_for("main.wp_import_dry_run", token=token, **_wp_embed_kwargs()))

    # Current mapping precedence: this wizard's saved choice → the site's
    # saved profile → auto-suggested defaults from field-name detection.
    current = stash.get("field_mapping")
    profile_used = False
    if not current:
        current = _wp_load_field_profile(stash)
        profile_used = bool(current)
    if not current:
        current = wp_importer.suggest_mapping(stash.get("posts") or [], targets)
    return render_template("wp_import_fields.html", token=token, stash=stash,
                           targets=targets,
                           target_labels=wp_importer.TARGET_LABELS,
                           target_fields=wp_importer.TARGET_FIELDS,
                           discovered=discovered,
                           current=current,
                           profile_used=profile_used,
                           embed=_wp_embed())


@bp.route("/settings/wp-import/<token>/dry-run", methods=["GET", "POST"])
@admin_required
def wp_import_dry_run(token):
    """Step 4 — preview the plan. POST commits it; GET renders the
    preview table."""
    from . import wp_importer
    stash = wp_importer.stash_load(token)
    if not stash:
        flash("That import wizard session has expired. Start over.", "warning")
        return redirect(url_for("main.wp_import_start", **_wp_embed_kwargs()))

    actions = wp_importer.compile_plan(stash.get("posts") or [],
                                       stash.get("mapping") or {})

    chunk_size = wp_importer.COMMIT_CHUNK_SIZE
    total_actions = len(actions)

    if request.method == "POST":
        # Two POST shapes:
        #   • First commit — carries the IMPORT confirmation + per-row
        #     archive checkboxes from the dry-run form.
        #   • Continue chunk — carries ``continue_chunk=1`` from the
        #     auto-advancing progress page (no confirm / checkboxes).
        is_continue = request.form.get("continue_chunk") == "1"
        if not is_continue:
            # Per-row archive overrides ride along on the dry-run form,
            # named ``archive:<post_key>`` and validated against real,
            # non-skip post keys so a tampered form can't smuggle flags.
            valid_keys = {a["post"]["key"] for a in actions if a["target"] != "skip"}
            sel = set()
            for raw in request.form.keys():
                if raw.startswith("archive:"):
                    k = raw[len("archive:"):]
                    if k in valid_keys:
                        sel.add(k)
            stash["archive_keys"] = sorted(sel)
            # Reset the commit cursor + accumulators for a fresh run.
            stash["commit_cursor"] = 0
            stash["commit_counts"] = {}
            stash["commit_warnings"] = []
            stash["commit_rows"] = []
            wp_importer.stash_save(token, stash)
            if request.form.get("confirm") != "IMPORT":
                flash("Type IMPORT in the confirmation field to proceed.", "warning")
                return redirect(url_for("main.wp_import_dry_run", token=token, **_wp_embed_kwargs()))

        archive_keys = set(stash.get("archive_keys") or [])

        def _img_cb(url):
            # Returns ``(stored_filename, original_filename)`` so both
            # the featured-image apply step (uses stored) and the
            # inline-image rewriter (uses original to build /pub/<…>)
            # can share one callback.
            return wp_importer._download_image_full(
                url, uploaded_by=getattr(current_user, "id", None))

        # Commit ONE chunk of the plan this request, so large sites can't
        # blow the request timeout on image downloads. Slug uniqueness
        # stays correct across chunks because apply_plan re-reads existing
        # rows (incl. ones committed by earlier chunks) each call.
        cursor = int(stash.get("commit_cursor") or 0)
        chunk = actions[cursor:cursor + chunk_size]
        result = wp_importer.apply_plan(
            chunk, dry_run=False, image_cb=_img_cb,
            created_by=getattr(current_user, "id", None),
            category_meta=stash.get("category_meta") or {},
            tag_meta=stash.get("tag_meta") or {},
            archive_keys=archive_keys,
            field_mapping=stash.get("field_mapping"),
        )
        # Accumulate running totals across chunks.
        acc = stash.get("commit_counts") or {}
        for k, v in result["counts"].items():
            acc[k] = acc.get(k, 0) + v
        stash["commit_counts"] = acc
        warns = (stash.get("commit_warnings") or []) + result.get("warnings", [])
        stash["commit_warnings"] = warns[:200]
        # Keep up to 400 row details for the done-page table (single-chunk
        # imports show every row; large ones show the first 400).
        acc_rows = stash.get("commit_rows") or []
        if len(acc_rows) < 400:
            acc_rows = acc_rows + result.get("rows", [])
        stash["commit_rows"] = acc_rows[:400]
        cursor += len(chunk)
        stash["commit_cursor"] = cursor

        if cursor < total_actions:
            wp_importer.stash_save(token, stash)
            return render_template("wp_import_progress.html",
                                   token=token, done=cursor, total=total_actions,
                                   counts=acc, embed=_wp_embed())

        # All chunks done — log, clean up, show the summary.
        from . import activity
        activity.log("wp_import.commit", entity_type="wp_import",
                     summary=(f"Imported {acc.get('stories', 0)} stor{'y' if acc.get('stories', 0) == 1 else 'ies'}, "
                              f"{acc.get('announcements', 0)} announcement(s), "
                              f"{acc.get('events', 0)} event(s), "
                              f"{acc.get('blog', 0)} blog post(s) from "
                              f"{stash.get('source','?')}"))
        wp_importer.stash_delete(token)
        result_final = {"counts": acc, "rows": acc_rows[:400], "warnings": warns}
        return render_template("wp_import_done.html", result=result_final,
                               source=stash.get("source"),
                               embed=_wp_embed())

    archive_keys = set(stash.get("archive_keys") or [])
    posts_for_check = stash.get("posts") or []
    # Skip the per-post inline-image BeautifulSoup count on large previews
    # — it's the slow part and the real total is reported during import.
    big_preview = len(posts_for_check) > 400
    preview = wp_importer.apply_plan(
        actions, dry_run=True,
        category_meta=stash.get("category_meta") or {},
        tag_meta=stash.get("tag_meta") or {},
        archive_keys=archive_keys,
        field_mapping=stash.get("field_mapping"),
        count_inline=not big_preview,
    )
    stale_acf_stash = (
        (stash.get("source") == "rest")
        and bool(posts_for_check)
        and not any(p.get("acf") for p in posts_for_check)
    )
    import math
    will_chunk = total_actions > chunk_size
    batches = max(1, math.ceil(total_actions / chunk_size)) if chunk_size else 1
    return render_template("wp_import_dry_run.html",
                           token=token, stash=stash,
                           actions=actions, preview=preview,
                           archive_keys=archive_keys,
                           target_labels=wp_importer.TARGET_LABELS,
                           stale_acf_stash=stale_acf_stash,
                           will_chunk=will_chunk, batches=batches,
                           import_total=total_actions, chunk_size=chunk_size,
                           inline_count_skipped=big_preview,
                           embed=_wp_embed())


@bp.route("/settings/wp-import/<token>/cancel", methods=["POST"])
@admin_required
def wp_import_cancel(token):
    from . import wp_importer
    wp_importer.stash_delete(token)
    flash("Import cancelled — nothing was changed.", "info")
    return redirect(url_for("main.wp_import_start", **_wp_embed_kwargs()))


def _write_frontend_bundle_zip(dest_path, *, include_stories=True):
    """Build a frontend bundle (``manifest.json`` + ``frontend.json`` +
    ``assets/``) and write it to ``dest_path``. Shared by the manual
    export route, the staging-sync pull/push, and the pre-apply snapshot.

    ``include_stories`` rides through to ``_frontend_export_payload`` and
    is recorded in the manifest as ``sync_scope`` so the receiving side
    can tell a presentation-only sync from a full bundle.
    """
    import json, zipfile
    from datetime import datetime

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    payload = _frontend_export_payload(include_stories=include_stories)
    manifest = {
        "app": "trusted-servants-pro",
        "kind": "frontend",
        "format_version": 5,
        "sync_scope": "full" if include_stories else "presentation_pages",
        "exported_at": datetime.utcnow().isoformat() + "Z",
        "content_filename": "frontend.json",
        "assets_dir": "assets/",
        "note": ("Scoped frontend bundle (v5). Includes every "
                 "look-and-feel SiteSetting column (frontend_, footer_, "
                 "utility_bar_, header_alert_, hero_, mega_, "
                 "submission_form_, contact_form_; recipient *_to "
                 "columns excluded as deployment routing), the homepage "
                 "designation (resolved through page slug for "
                 "portability), nav, hero buttons, custom layouts "
                 "(homepage / footer / page), custom fonts, custom "
                 "icons, content pages (full schema including the "
                 "per-page spacing controls pad_top / pad_bottom / "
                 "pad_x / section_gap / block_margin_y and the per-page "
                 "Open Graph title / description / image overrides), "
                 "intergroup officers, " +
                 ("stories (with publication timestamp), " if include_stories
                  else "(stories omitted — presentation+pages sync scope), ") +
                 "MediaItem catalog, plus every uploaded "
                 "file referenced from any of the above. Import via "
                 "the Data tab on another install to overlay the "
                 "public site without touching users, meetings, or "
                 "libraries. Older bundles (v3 / v4) still import — the "
                 "newer spacing / OG columns fall back to Page defaults "
                 "and the homepage stays whatever the destination's "
                 "auto-seed wrote."),
    }

    with zipfile.ZipFile(dest_path, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True) as z:
        z.writestr("manifest.json", json.dumps(manifest, indent=2))
        z.writestr("frontend.json", json.dumps(payload, indent=2))
        for fn in payload["assets"]:
            src = os.path.join(upload_dir, fn)
            if os.path.isfile(src):
                z.write(src, arcname=os.path.join("assets", fn))
    return dest_path


@bp.route("/settings/frontend-export")
@admin_required
def data_frontend_export():
    import tempfile
    from datetime import datetime
    from flask import send_file

    tmp_zip = tempfile.NamedTemporaryFile(prefix="tsp-fe-export-", suffix=".zip", delete=False)
    tmp_zip.close()
    _write_frontend_bundle_zip(tmp_zip.name, include_stories=True)

    stamp = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    response = send_file(tmp_zip.name, mimetype="application/zip",
                         as_attachment=True, download_name=f"tsp-frontend-{stamp}.zip")
    @response.call_on_close
    def _cleanup():
        try: os.unlink(tmp_zip.name)
        except OSError: pass
    return response


def _import_frontend_bundle_zip(zip_path):
    """Validate + apply a frontend bundle ``.zip`` already saved at
    ``zip_path``. Returns ``(ok, result)`` — ``result`` is a summary dict
    of what was applied on success, or a human-readable error string on
    failure. Shared by the admin import form (``data_frontend_import``)
    and the staging-sync push endpoint, so the apply logic lives in one
    place. Stories are only touched when the payload carries a ``stories``
    key — a presentation+pages sync omits it and leaves them alone.
    """
    import json, shutil, tempfile, zipfile

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    staging = tempfile.mkdtemp(prefix="tsp-fe-import-", dir=data_dir)
    try:
        try:
            with zipfile.ZipFile(zip_path) as z:
                names = z.namelist()
                for n in names:
                    if n.startswith("/") or ".." in n.split("/"):
                        return (False, f"Archive contains unsafe path: {n}")
                if "frontend.json" not in names or "manifest.json" not in names:
                    return (False, "Archive is missing frontend.json or manifest.json — not a valid frontend bundle")
                try:
                    manifest = json.loads(z.read("manifest.json").decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    return (False, "Archive manifest.json is invalid")
                if manifest.get("app") not in ("trusted-servants-pro", "trusted-servants-portal"):
                    return (False, "Archive manifest does not identify a Trusted Servants Pro export")
                if manifest.get("kind") != "frontend":
                    return (False, "This looks like a full archive, not a frontend bundle.")
                try:
                    payload = json.loads(z.read("frontend.json").decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    return (False, "Archive frontend.json is invalid")
                extract_dir = os.path.join(staging, "extracted")
                os.makedirs(extract_dir, exist_ok=True)
                z.extractall(extract_dir)
        except zipfile.BadZipFile:
            return (False, "File is not a valid zip archive")

        # 1. Copy assets into uploads/ (preserve filenames — they're already
        #    UUID-prefixed on the source install and won't collide in practice).
        assets_copied = 0
        assets_src = os.path.join(extract_dir, "assets")
        os.makedirs(upload_dir, exist_ok=True)
        if os.path.isdir(assets_src):
            for entry in os.listdir(assets_src):
                src = os.path.join(assets_src, entry)
                if os.path.isfile(src):
                    shutil.copy2(src, os.path.join(upload_dir, entry))
                    assets_copied += 1

        # 2. Apply settings onto the singleton SiteSetting row.
        # Use the dynamic key list so a column added after the bundle
        # was exported doesn't trip an AttributeError; only assign keys
        # that the bundle actually carries AND the model still defines.
        s = _get_site_setting()
        incoming = payload.get("settings") or {}
        valid_keys = set(_frontend_setting_keys())
        settings_applied = 0
        for key in valid_keys:
            if key in incoming:
                setattr(s, key, incoming[key])
                settings_applied += 1

        # 3. Rebuild the nav tree. Cascade deletes columns + links.
        for it in FrontendNavItem.query.all():
            db.session.delete(it)
        db.session.flush()

        for ni in payload.get("nav_items") or []:
            item = FrontendNavItem(
                position=int(ni.get("position") or 0),
                style=(ni.get("style") or "text"),
                label=ni.get("label"),
                line1=ni.get("line1"), line2=ni.get("line2"),
                url=ni.get("url"),
                has_megamenu=bool(ni.get("has_megamenu")),
                open_in_new_tab=bool(ni.get("open_in_new_tab")),
                form_trigger=(ni.get("form_trigger") or None),
            )
            db.session.add(item)
            db.session.flush()
            for nc in (ni.get("columns") or []):
                col = FrontendNavColumn(
                    nav_item_id=item.id,
                    position=int(nc.get("position") or 0),
                    heading=nc.get("heading"),
                )
                db.session.add(col)
                db.session.flush()
                for nl in (nc.get("links") or []):
                    # link_size is the legacy small/large value (kept for
                    # round-trip JSON compat — no longer drives sizing).
                    # link_size_pct is the new per-link percent override
                    # (50–200, NULL = inherit global slider).
                    _lsz = (nl.get("link_size") or "").strip().lower() or None
                    _lpct_raw = nl.get("link_size_pct")
                    try:
                        _lpct = int(_lpct_raw) if _lpct_raw not in (None, "", "null") else None
                    except (TypeError, ValueError):
                        _lpct = None
                    if _lpct is not None:
                        _lpct = max(50, min(_lpct, 200))
                        if _lpct == 100:
                            _lpct = None
                    link = FrontendNavLink(
                        column_id=col.id,
                        position=int(nl.get("position") or 0),
                        kind=(nl.get("kind") or "link"),
                        label=(nl.get("label") or ""),
                        url=nl.get("url"),
                        icon_before=nl.get("icon_before"),
                        icon_after=nl.get("icon_after"),
                        icon_before_color=_sanitize_icon_color(nl.get("icon_before_color")),
                        icon_after_color=_sanitize_icon_color(nl.get("icon_after_color")),
                        icon_before_size=_sanitize_icon_size(nl.get("icon_before_size")),
                        icon_after_size=_sanitize_icon_size(nl.get("icon_after_size")),
                        link_size=_lsz if _lsz in _NAV_LINK_SIZES else None,
                        link_size_pct=_lpct,
                        override_color=bool(nl.get("override_color")),
                        custom_color=_sanitize_icon_color(nl.get("custom_color")),
                        button_style=(nl.get("button_style") or "pill"),
                        open_in_new_tab=bool(nl.get("open_in_new_tab")),
                        form_trigger=(nl.get("form_trigger") or None),
                    )
                    db.session.add(link)

        # 4. Hero buttons — replace wholesale.
        for b in FrontendHeroButton.query.all():
            db.session.delete(b)
        db.session.flush()
        for b in (payload.get("hero_buttons") or []):
            db.session.add(FrontendHeroButton(
                position=int(b.get("position") or 0),
                label=(b.get("label") or "")[:200],
                url=b.get("url"),
                style=(b.get("style") or "primary"),
                custom_bg_color=_sanitize_icon_color(b.get("custom_bg_color")),
                custom_text_color=_sanitize_icon_color(b.get("custom_text_color")),
                icon_before=b.get("icon_before"),
                icon_after=b.get("icon_after"),
                icon_before_color=_sanitize_icon_color(b.get("icon_before_color")),
                icon_after_color=_sanitize_icon_color(b.get("icon_after_color")),
                icon_before_size=_sanitize_icon_size(b.get("icon_before_size")),
                icon_after_size=_sanitize_icon_size(b.get("icon_after_size")),
                open_in_new_tab=bool(b.get("open_in_new_tab")),
            ))

        # 5. CustomLayout — drag-drop creations only. Prebuilts are
        # left alone (they're seeded fresh on every install). Replace
        # any existing non-prebuilt with the matching key, and create
        # rows for keys not present locally.
        from .models import CustomLayout, CustomFont, CustomIcon
        for cl in CustomLayout.query.filter_by(is_prebuilt=False).all():
            db.session.delete(cl)
        db.session.flush()
        for cl in (payload.get("custom_layouts") or []):
            key = (cl.get("key") or "").strip()
            if not key:
                continue
            # Don't collide with seeded prebuilts.
            existing_prebuilt = CustomLayout.query.filter_by(
                key=key, is_prebuilt=True).first()
            if existing_prebuilt:
                continue
            db.session.add(CustomLayout(
                key=key[:64],
                name=(cl.get("name") or key)[:120],
                description=cl.get("description"),
                kind=(cl.get("kind") or "homepage")[:16],
                blocks_json=(cl.get("blocks_json") or "[]"),
                is_prebuilt=False,
            ))

        # 6. CustomFont — replace by family name. Skip rows whose
        # asset files are missing on disk (the bundle either never
        # carried them or the paths got mangled in transit) so we
        # don't leave dangling references.
        for cf in CustomFont.query.all():
            db.session.delete(cf)
        db.session.flush()
        for cf in (payload.get("custom_fonts") or []):
            stored = cf.get("stored_filename") or ""
            if stored and not os.path.isfile(os.path.join(upload_dir, stored)):
                continue
            db.session.add(CustomFont(
                name=(cf.get("name") or "")[:120],
                family=(cf.get("family") or "")[:120],
                source=(cf.get("source") or "upload")[:16],
                stored_filename=stored or None,
                google_url=cf.get("google_url"),
                asset_files_json=cf.get("asset_files_json"),
                mime_type=cf.get("mime_type"),
                size_bytes=int(cf.get("size_bytes") or 0),
            ))

        # 7. CustomIcon — replace wholesale.
        for ci in CustomIcon.query.all():
            db.session.delete(ci)
        db.session.flush()
        for ci in (payload.get("custom_icons") or []):
            stored = ci.get("stored_filename") or ""
            if not stored or not os.path.isfile(os.path.join(upload_dir, stored)):
                continue
            db.session.add(CustomIcon(
                name=(ci.get("name") or "")[:120],
                stored_filename=stored,
                mime_type=(ci.get("mime_type") or "application/octet-stream"),
                size_bytes=int(ci.get("size_bytes") or 0),
            ))

        # 8. MediaItem catalog — upsert by stored_filename so we don't
        # duplicate rows when the same file already exists locally.
        # This skips the boot-time backfill having to re-hash every
        # incoming asset; it just slots the rows in directly.
        for m in (payload.get("media_items") or []):
            stored = m.get("stored_filename")
            if not stored or not os.path.isfile(os.path.join(upload_dir, stored)):
                continue
            existing = MediaItem.query.filter_by(stored_filename=stored).first()
            if existing:
                # Patch missing metadata; don't overwrite a fuller
                # local row with a leaner imported one.
                if not existing.original_filename and m.get("original_filename"):
                    existing.original_filename = m["original_filename"]
                if not existing.content_hash and m.get("content_hash"):
                    existing.content_hash = m["content_hash"]
                if not existing.size_bytes and m.get("size_bytes"):
                    existing.size_bytes = int(m.get("size_bytes") or 0)
                if not existing.mime_type and m.get("mime_type"):
                    existing.mime_type = m["mime_type"]
            else:
                db.session.add(MediaItem(
                    stored_filename=stored,
                    original_filename=(m.get("original_filename") or stored),
                    content_hash=m.get("content_hash"),
                    size_bytes=int(m.get("size_bytes") or 0),
                    mime_type=m.get("mime_type"),
                ))

        # 9. Pages (admin-authored content pages). Replace by slug —
        # the source's slug becomes the destination's. Existing rows
        # with the same slug are dropped first so the import is a
        # clean overlay rather than a partial merge.
        from .models import (Page, IntergroupOfficer, Story, Post,
                             EntitySlugHistory)
        page_payload = payload.get("pages") or []
        if page_payload:
            slugs_to_replace = {p.get("slug") for p in page_payload if p.get("slug")}
            if slugs_to_replace:
                Page.query.filter(Page.slug.in_(slugs_to_replace)).delete(
                    synchronize_session=False)
                db.session.flush()
            for p in page_payload:
                slug = (p.get("slug") or "").strip()
                if not slug:
                    continue
                # `_opt_int` preserves explicit 0 values (the bare
                # `int(p.get(key) or default)` pattern silently rewrote
                # 0 → default because `0 or default` is `default` —
                # which broke full-bleed pages that explicitly set
                # `full_padding_pct: 0`, `pad_x: 0`, etc.). Falls back
                # to the Page model's default only when the key is
                # missing (v3 bundle) or non-numeric. Used for every
                # int column on Page so the round-trip is verbatim.
                def _opt_int(key, default):
                    v = p.get(key)
                    if v is None:
                        return default
                    try:
                        return int(v)
                    except (TypeError, ValueError):
                        return default
                db.session.add(Page(
                    slug=slug[:120],
                    title=(p.get("title") or slug)[:200],
                    blocks_json=p.get("blocks_json"),
                    template=(p.get("template") or "standard")[:16],
                    is_published=bool(p.get("is_published", True)),
                    is_private=bool(p.get("is_private", False)),
                    layout_key=(p.get("layout_key") or "custom")[:64],
                    bg_image_filename=p.get("bg_image_filename"),
                    bg_mode=(p.get("bg_mode") or "cover")[:16],
                    bg_tile_scale=_opt_int("bg_tile_scale", 100),
                    bg_color=p.get("bg_color"),
                    bg_color_dark=p.get("bg_color_dark"),
                    bg_color_dark_mode=(p.get("bg_color_dark_mode") or "same")[:16],
                    bg_dynamic_key=(p.get("bg_dynamic_key") or None),
                    bg_dynbg_config_json=p.get("bg_dynbg_config_json"),
                    width_mode=(p.get("width_mode") or "boxed")[:16],
                    max_width=_opt_int("max_width", 1160),
                    full_padding_pct=_opt_int("full_padding_pct", 4),
                    heading_color=p.get("heading_color"),
                    heading_align=(p.get("heading_align") or "auto")[:16],
                    heading_font=p.get("heading_font"),
                    subheading_color=p.get("subheading_color"),
                    subheading_font=p.get("subheading_font"),
                    pad_top=_opt_int("pad_top", 80),
                    pad_bottom=_opt_int("pad_bottom", 96),
                    pad_x=_opt_int("pad_x", 16),
                    section_gap=_opt_int("section_gap", 32),
                    block_margin_y=_opt_int("block_margin_y", 12),
                    # Per-page Open Graph overrides (v5+ bundles). Absent
                    # in older bundles → None, which falls back to the
                    # site-wide frontend_og_* defaults at render time.
                    og_title=(p.get("og_title") or None),
                    og_description=(p.get("og_description") or None),
                    og_image_filename=(p.get("og_image_filename") or None),
                ))
            # Flush so the freshly-inserted pages have ids before we
            # look them up by slug for the homepage assignment below.
            db.session.flush()

        # 9b. Homepage designation — the export stores the homepage's
        # SLUG (not its ID, which isn't portable across installs). Now
        # that pages are restored, resolve the slug → new id and pin
        # SiteSetting.homepage_page_id. When the slug is missing or
        # doesn't match any imported page, leave the column whatever
        # the auto-seed wrote on the destination — the public `/`
        # stays 200 either way.
        _hp_slug = (payload.get("settings") or {}).get("homepage_page_slug")
        if _hp_slug:
            _hp_page = Page.query.filter_by(slug=_hp_slug).first()
            if _hp_page is not None:
                s.homepage_page_id = _hp_page.id

        # 10. IntergroupOfficer roster — replace wholesale with the
        # source's ids preserved so block references survive (the
        # `intergroup_member` block stores officer_id verbatim, so
        # renumbering would silently break every reference).
        if "intergroup_officers" in payload:
            for o in IntergroupOfficer.query.all():
                db.session.delete(o)
            db.session.flush()
            for o in (payload.get("intergroup_officers") or []):
                role = (o.get("role") or "").strip()
                if not role:
                    continue
                row = IntergroupOfficer(
                    role=role[:200],
                    name=(o.get("name") or None),
                    phone=(o.get("phone") or None),
                    email=(o.get("email") or None),
                    sort_order=int(o.get("sort_order") or 0),
                )
                src_id = o.get("id")
                if src_id is not None:
                    try: row.id = int(src_id)
                    except (TypeError, ValueError): pass
                db.session.add(row)

        # 11. Stories — replace by slug (preserving the source's
        # creator pointers is impossible cross-install, so created_by
        # is left null).
        from datetime import date as _date, datetime as _dt
        def _parse_date(v):
            if not v: return None
            try: return _date.fromisoformat(v)
            except (TypeError, ValueError): return None
        def _parse_dt(v):
            if not v: return None
            try: return _dt.fromisoformat(v)
            except (TypeError, ValueError): return None
        story_payload = payload.get("stories") or []
        if story_payload:
            slugs_to_replace = {st.get("slug") for st in story_payload if st.get("slug")}
            if slugs_to_replace:
                Story.query.filter(Story.slug.in_(slugs_to_replace)).delete(
                    synchronize_session=False)
                db.session.flush()
            for st in story_payload:
                title = (st.get("title") or "").strip()
                if not title:
                    continue
                db.session.add(Story(
                    slug=(st.get("slug") or None),
                    title=title[:255],
                    summary=st.get("summary"),
                    body=st.get("body"),
                    featured_image_filename=st.get("featured_image_filename"),
                    author_name=(st.get("author_name") or None),
                    author_bio=st.get("author_bio"),
                    sobriety_date=_parse_date(st.get("sobriety_date")),
                    story_date=_parse_date(st.get("story_date")),
                    is_featured=bool(st.get("is_featured")),
                    is_draft=bool(st.get("is_draft")),
                    is_archived=bool(st.get("is_archived")),
                    published_at=_parse_dt(st.get("published_at")),
                ))

        # 12. Posts — preserve source ids so the slug_history entries
        # ride along with the right entity_id. Pending submissions
        # were already filtered out on the export side. (_parse_dt / _dt
        # are defined in the Stories section above.)
        post_payload = payload.get("posts") or []
        if post_payload:
            for po in Post.query.filter(Post.is_pending_review.is_(False)).all():
                db.session.delete(po)
            db.session.flush()
            for po in post_payload:
                title = (po.get("title") or "").strip()
                if not title:
                    continue
                row = Post(
                    slug=(po.get("slug") or None),
                    title=title[:255],
                    summary=po.get("summary"),
                    body=po.get("body"),
                    featured_image_filename=po.get("featured_image_filename"),
                    is_announcement=bool(po.get("is_announcement")),
                    is_event=bool(po.get("is_event")),
                    event_starts_at=_parse_dt(po.get("event_starts_at")),
                    event_ends_at=_parse_dt(po.get("event_ends_at")),
                    is_online=bool(po.get("is_online")),
                    location_name=po.get("location_name"),
                    location_address=po.get("location_address"),
                    google_maps_url=po.get("google_maps_url"),
                    website_url=po.get("website_url"),
                    website_label=po.get("website_label"),
                    zoom_meeting_id=po.get("zoom_meeting_id"),
                    zoom_passcode=po.get("zoom_passcode"),
                    zoom_url=po.get("zoom_url"),
                    contact_name=po.get("contact_name"),
                    contact_phone=po.get("contact_phone"),
                    contact_email=po.get("contact_email"),
                    is_draft=bool(po.get("is_draft")),
                    is_archived=bool(po.get("is_archived")),
                )
                src_id = po.get("id")
                if src_id is not None:
                    try: row.id = int(src_id)
                    except (TypeError, ValueError): pass
                db.session.add(row)

        # 13. Slug history — append-only redirect log. Filter to
        # entity types we ship so we don't drop in dangling references
        # to entities the bundle didn't carry.
        kept_types = {"post"}
        if payload.get("slug_history"):
            EntitySlugHistory.query.filter(
                EntitySlugHistory.entity_type.in_(kept_types)
            ).delete(synchronize_session=False)
            db.session.flush()
            for h in payload["slug_history"]:
                etype = (h.get("entity_type") or "").strip()
                if etype not in kept_types:
                    continue
                old_slug = (h.get("old_slug") or "").strip()
                new_slug = (h.get("new_slug") or "").strip()
                if not old_slug or not new_slug:
                    continue
                try: ent_id = int(h.get("entity_id"))
                except (TypeError, ValueError): continue
                db.session.add(EntitySlugHistory(
                    entity_type=etype[:16],
                    entity_id=ent_id,
                    old_slug=old_slug[:255],
                    new_slug=new_slug[:255],
                    changed_at=_parse_dt(h.get("changed_at")) or _dt.utcnow(),
                ))

        db.session.commit()

        # Final pass: index any assets that weren't already in the
        # MediaItem catalog (e.g. files referenced but never paired
        # with a media row on the source install). Hashes get
        # recomputed here so the local catalog is consistent.
        from . import _backfill_media
        _backfill_media(current_app)

        summary = {
            "sync_scope": manifest.get("sync_scope")
                          or ("full" if "stories" in payload else "presentation_pages"),
            "settings": settings_applied,
            "nav_items": len(payload.get("nav_items") or []),
            "hero_buttons": len(payload.get("hero_buttons") or []),
            "custom_layouts": len(payload.get("custom_layouts") or []),
            "custom_fonts": len(payload.get("custom_fonts") or []),
            "custom_icons": len(payload.get("custom_icons") or []),
            "pages": len(payload.get("pages") or []),
            "stories": len(payload.get("stories") or []),
            "assets": assets_copied,
        }
        return (True, summary)
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        current_app.logger.exception("frontend bundle import failed")
        return (False, f"Import failed: {exc}")
    finally:
        shutil.rmtree(staging, ignore_errors=True)


@bp.route("/settings/frontend-import", methods=["POST"])
@admin_required
def data_frontend_import():
    import tempfile

    f = request.files.get("archive")
    if not f or not f.filename:
        flash("Choose a frontend bundle (.zip) to import", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    if request.form.get("confirm") != "REPLACE":
        flash('Type REPLACE in the confirmation box to overwrite frontend content', "danger")
        return redirect(_safe_referrer() or url_for("main.index"))

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    fd, zip_path = tempfile.mkstemp(prefix="tsp-fe-import-", suffix=".zip", dir=data_dir)
    os.close(fd)
    try:
        f.save(zip_path)
        ok, result = _import_frontend_bundle_zip(zip_path)
    finally:
        try: os.unlink(zip_path)
        except OSError: pass

    if not ok:
        flash(result, "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    flash("Frontend bundle imported — content, navigation, layouts, fonts, icons, and assets are in place.", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_dashboard"))


# ─── Frontend staging sync — admin (outbound) routes ────────────────
def _get_frontend_sync_peer(create=False):
    """The single configured sync peer (or None). One pairing per install
    keeps the UI simple; the model could hold more if that ever changes."""
    from .models import FrontendSyncPeer
    peer = FrontendSyncPeer.query.order_by(FrontendSyncPeer.id).first()
    if peer is None and create:
        peer = FrontendSyncPeer()
        db.session.add(peer)
    return peer


def _fe_sync_summary_msg(applied):
    """Human one-liner from an apply-summary dict for the flash."""
    parts = []
    for key, label in (("pages", "pages"), ("nav_items", "nav items"),
                       ("custom_layouts", "layouts"), ("custom_fonts", "fonts"),
                       ("custom_icons", "icons"), ("assets", "assets")):
        n = applied.get(key)
        if n:
            parts.append(f"{n} {label}")
    return ", ".join(parts) if parts else "settings only"


def _fe_sync_wants_json():
    """The wizard submits via fetch with an X-Requested-With header so it can
    stay in the settings modal (no full-page reload). Anything else — a
    no-JS form post — falls back to the flash + redirect path."""
    return request.headers.get("X-Requested-With") == "fetch"


def _fe_sync_state(peer):
    """Snapshot of the peer used to drive the wizard client-side."""
    return dict(self_role=peer.self_role if peer else "",
                has_token=bool(peer and peer.token_enc),
                has_url=bool(peer and peer.base_url),
                token=(peer.token if (peer and peer.token_enc) else ""),
                base_url=(peer.base_url if peer else ""),
                allow_inbound=bool(peer and peer.allow_inbound))


@bp.route("/settings/frontend-sync/save", methods=["POST"])
@admin_required
def frontend_sync_save():
    peer = _get_frontend_sync_peer(create=True)
    # Role drives the asymmetric pairing: a Live install mints the token and
    # serves/accepts syncs (inbound on); a Staging install pastes the token,
    # stores the Live URL, and initiates pull/push (inbound off). Deriving
    # allow_inbound from the role keeps the two consistent without a checkbox.
    role = (request.form.get("self_role") or "").strip().lower()
    if role in ("live", "staging"):
        peer.self_role = role
        peer.allow_inbound = (role == "live")
        # The Live install never initiates, so it carries no peer URL; clear
        # any stale value left from a prior Staging setup on this install.
        if role == "live":
            peer.base_url = ""
            peer.label = peer.label or "Staging copy"
        else:
            peer.label = peer.label or "Live site"
    # Only overwrite fields actually present in this (role-scoped) POST so a
    # form that omits a field doesn't wipe it.
    if "base_url" in request.form:
        peer.base_url = (request.form.get("base_url") or "").strip()[:500]
    if "label" in request.form:
        peer.label = (request.form.get("label") or "").strip()[:128]
    # Token: "generate" mints a fresh one to paste into the peer; otherwise a
    # non-blank token field is stored verbatim (paired from the peer). A blank
    # token field with no generate leaves the existing token alone.
    generated = False
    if request.form.get("generate"):
        peer.token_enc = None  # force a brand-new value even if one existed
        peer.ensure_token()
        generated = True
    else:
        token_field = (request.form.get("token") or "").strip()
        if token_field:
            peer.set_token(token_field)
    db.session.commit()
    if _fe_sync_wants_json():
        state = _fe_sync_state(peer)
        state["ok"] = True
        state["generated"] = generated
        state["message"] = "New shared token generated." if generated else "Saved."
        return jsonify(state)
    if generated:
        flash(f"New sync token generated — copy it into the peer install: {peer.token}", "success")
    else:
        flash("Frontend sync peer saved.", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/frontend-sync/test", methods=["POST"])
@admin_required
def frontend_sync_test():
    from . import frontend_sync as fs
    peer = _get_frontend_sync_peer()
    if peer is None or not peer.base_url:
        msg = "Enter your Live site's address and token first."
        if _fe_sync_wants_json():
            return jsonify(ok=False, message=msg)
        flash(msg, "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    try:
        info = fs.ping(peer)
    except fs.FrontendSyncError as exc:
        if _fe_sync_wants_json():
            return jsonify(ok=False, message=f"Connection test failed: {exc}")
        flash(f"Connection test failed: {exc}", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    msg = f"Connected to “{info.get('name')}” (v{info.get('version')})."
    if _fe_sync_wants_json():
        return jsonify(ok=True, message=msg)
    flash(msg, "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/frontend-sync/pull", methods=["POST"])
@admin_required
def frontend_sync_pull():
    from . import frontend_sync as fs
    if request.form.get("confirm") != "REPLACE":
        msg = "Type REPLACE to confirm overwriting this install's frontend."
        if _fe_sync_wants_json():
            return jsonify(ok=False, message=msg)
        flash(msg, "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    peer = _get_frontend_sync_peer()
    if peer is None or not peer.base_url:
        msg = "Enter your Live site's address and token first."
        if _fe_sync_wants_json():
            return jsonify(ok=False, message=msg)
        flash(msg, "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    try:
        applied, snapshot = fs.pull_from_peer(peer)
    except fs.FrontendSyncError as exc:
        if _fe_sync_wants_json():
            return jsonify(ok=False, message=f"Pull failed: {exc}")
        flash(f"Pull failed: {exc}", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    msg = (f"Pulled frontend from peer ({_fe_sync_summary_msg(applied)}). "
           f"Rollback snapshot saved as {snapshot}.")
    if _fe_sync_wants_json():
        return jsonify(ok=True, message=msg,
                       last_pulled_at=peer.last_pulled_at.strftime('%Y-%m-%d %H:%M')
                       if peer.last_pulled_at else None)
    flash(msg, "success")
    return redirect(_safe_referrer() or url_for("main.frontend_dashboard"))


@bp.route("/settings/frontend-sync/push", methods=["POST"])
@admin_required
def frontend_sync_push():
    from . import frontend_sync as fs
    if request.form.get("confirm") != "REPLACE":
        msg = "Type REPLACE to confirm overwriting the peer's frontend."
        if _fe_sync_wants_json():
            return jsonify(ok=False, message=msg)
        flash(msg, "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    peer = _get_frontend_sync_peer()
    if peer is None or not peer.base_url:
        msg = "Enter your Live site's address and token first."
        if _fe_sync_wants_json():
            return jsonify(ok=False, message=msg)
        flash(msg, "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    try:
        applied = fs.push_to_peer(peer)
    except fs.FrontendSyncError as exc:
        if _fe_sync_wants_json():
            return jsonify(ok=False, message=f"Push failed: {exc}")
        flash(f"Push failed: {exc}", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    snap = applied.get("snapshot")
    msg = (f"Pushed frontend to peer ({_fe_sync_summary_msg(applied)})."
           + (f" Peer saved rollback snapshot {snap}." if snap else ""))
    if _fe_sync_wants_json():
        return jsonify(ok=True, message=msg,
                       last_pushed_at=peer.last_pushed_at.strftime('%Y-%m-%d %H:%M')
                       if peer.last_pushed_at else None)
    flash(msg, "success")
    return redirect(_safe_referrer() or url_for("main.index"))


def _fe_snapshot_human_size(n):
    """Compact size label for a snapshot zip (KB / MB / GB)."""
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return (f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}")
        n /= 1024


@bp.route("/settings/frontend-sync/snapshots")
@admin_required
def frontend_sync_snapshots():
    """JSON list of the pre-sync rollback bundles, newest first, for the
    dashboard snapshots modal. Each entry carries a download URL."""
    root = _frontend_sync_snapshot_dir()
    try:
        names = [n for n in os.listdir(root)
                 if n.startswith("frontend-pre-sync-") and n.endswith(".zip")]
    except OSError:
        names = []
    items = []
    for n in sorted(names, reverse=True):
        try:
            size = os.path.getsize(os.path.join(root, n))
        except OSError:
            continue
        stamp = n[len("frontend-pre-sync-"):-len(".zip")]
        try:
            date = datetime.strptime(stamp, "%Y%m%d-%H%M%S").strftime("%Y-%m-%d %H:%M UTC")
        except ValueError:
            date = ""
        items.append({"name": n, "size": _fe_snapshot_human_size(size), "date": date,
                      "url": url_for("main.frontend_sync_snapshot_download", name=n)})
    return jsonify(ok=True, snapshots=items)


@bp.route("/settings/frontend-sync/snapshots/<name>")
@admin_required
def frontend_sync_snapshot_download(name):
    """Download one rollback bundle. Filename is validated against the
    snapshot naming pattern so this can't read arbitrary files."""
    safe = secure_filename(name)
    if not (safe.startswith("frontend-pre-sync-") and safe.endswith(".zip")):
        abort(404)
    root = _frontend_sync_snapshot_dir()
    if not os.path.isfile(os.path.join(root, safe)):
        abort(404)
    return send_from_directory(root, safe, as_attachment=True,
                               download_name=safe, mimetype="application/zip")


@bp.route("/uploads/<path:stored>")
@login_required
def upload_raw(stored):
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], stored)


# Back-compat alias for content saved before the admin moved under
# /tspro in 1.6.0 — Zoom Tech blocks (and any other rich-content area)
# stored image src values like "/uploads/<stored>" that resolved at the
# root when the admin lived there. Without this shim those URLs 404.
# Same login_required guard as /tspro/uploads/<stored> so anonymous
# visitors can't probe upload filenames.
@public_bp.route("/uploads/<path:stored>")
@login_required
def upload_raw_root(stored):
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], stored)


@public_bp.route("/pub/page-bg/<int:page_id>")
def public_page_bg(page_id):
    """Serve the configured background image for a Page. The bg is
    stored as a UUID-prefixed filename in UPLOAD_FOLDER; this route
    fronts it on a public path so the rendered <style> rule on /<slug>
    can reference it."""
    from .models import Page
    page = Page.query.get(page_id)
    if not page or not page.bg_image_filename or not page.is_published:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"],
                               page.bg_image_filename)


@public_bp.route("/pub/form-og-image/<int:form_id>")
def custom_form_og_image(form_id):
    """Serve a CustomForm's Open Graph preview image. Crawlers (Slack /
    iMessage / Facebook) fetch it anonymously so a shared form link gets a
    per-form preview. 404s when the form is disabled or has no OG image —
    the public form route then advertises the site-wide frontend OG image
    instead."""
    cf = CustomForm.query.get(form_id)
    if not cf or not cf.og_image_filename or not cf.enabled:
        abort(404)
    response = send_from_directory(current_app.config["UPLOAD_FOLDER"],
                                   cf.og_image_filename)
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


@public_bp.route("/pub/page-og-image/<int:page_id>")
def public_page_og_image(page_id):
    """Serve a Page's per-page Open Graph preview image. The page edit
    screen uploads it as a UUID-prefixed filename in UPLOAD_FOLDER;
    crawlers (Slack / iMessage / Facebook) fetch it anonymously through
    this route so visitors get a per-page link preview before they
    sign in. Falls back to a 404 when the page is unpublished or has
    no OG image set — the public detail route then renders the
    site-wide ``frontend_og_image_filename`` instead."""
    from .models import Page
    page = Page.query.get(page_id)
    if not page or not page.og_image_filename or not page.is_published:
        abort(404)
    response = send_from_directory(current_app.config["UPLOAD_FOLDER"],
                                   page.og_image_filename)
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


# Active content types that must never be served inline on the public
# origin: when opened directly, an inline text/html or image/svg+xml
# response executes any embedded script with the portal's cookies/CSRF
# token. Current uploads can't produce these (BLOCKED_UPLOAD_EXTENSIONS /
# admin-only sanitized SVG), but rows uploaded before the guard — or via
# any path that misses it (e.g. imports) — still exist in the DB.
# Content-Disposition: attachment only affects top-level navigation;
# <img src> embeds of SVG logos keep rendering.
PUBLIC_INLINE_BLOCKED_EXTENSIONS = {".html", ".htm", ".xhtml", ".xml", ".svg"}


@public_bp.route("/pub/<path:filename>")
def public_file(filename):
    if ".." in filename or filename.startswith("/"):
        abort(404)
    m = MediaItem.query.filter_by(original_filename=filename)\
                       .order_by(MediaItem.created_at.desc()).first()
    if not m:
        abort(404)
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], m.stored_filename)
    if not os.path.isfile(path):
        abort(404)
    ext = os.path.splitext(m.stored_filename)[1].lower()
    resp = send_from_directory(current_app.config["UPLOAD_FOLDER"], m.stored_filename,
                               download_name=m.original_filename,
                               as_attachment=ext in PUBLIC_INLINE_BLOCKED_EXTENSIONS)
    if ext in PUBLIC_INLINE_BLOCKED_EXTENSIONS:
        # Belt-and-braces for clients that ignore Content-Disposition:
        # no script execution whatever the content claims to be.
        resp.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'"
    return resp


THEME_PREFS = ("system", "light", "dark")


@bp.route("/account/theme", methods=["POST"])
@login_required
def account_theme_save():
    """Save the signed-in user's admin look: system, light or dark."""
    data = request.get_json(silent=True) or request.form
    pref = (data.get("pref") or "").strip().lower()
    if pref not in THEME_PREFS:
        return jsonify(ok=False, error="Unknown theme"), 400
    current_user.theme_pref = pref
    db.session.commit()
    return jsonify(ok=True, pref=pref)


@bp.route("/settings/pic-save", methods=["POST"])
@admin_required
def pic_save():
    s = _get_site_setting()
    s.pic_name = request.form.get("pic_name", "").strip() or None
    s.pic_email = request.form.get("pic_email", "").strip() or None
    s.pic_phone = request.form.get("pic_phone", "").strip() or None
    if "pic_title" in request.form:
        s.pic_title = request.form.get("pic_title", "").strip()[:200] or None
    _sync_pic_officer()
    db.session.commit()
    flash("Public Information Chair updated", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/intergroup-toggle", methods=["POST"])
@admin_required
def intergroup_toggle():
    s = _get_site_setting()
    s.intergroup_enabled = request.form.get("intergroup_enabled") == "1"
    db.session.commit()
    flash("Intergroup page " + ("enabled" if s.intergroup_enabled else "disabled"), "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/intergroup-module-toggle", methods=["POST"])
@admin_required
def intergroup_module_toggle():
    """Flip the umbrella Intergroup module on/off. Independent of
    ``intergroup_enabled`` (the page-level toggle for the Email page);
    this controls whether the Intergroup *subsection* of the sidebar
    appears at all.

    Side effect on enable: ensure the two libraries the section links to
    (``Intergroup Minutes`` and ``Intergroup Documents``) exist, so the
    sidebar's sub-entries show up immediately. Existing libraries with
    those names are left alone."""
    s = _get_site_setting()
    enabling = request.form.get("intergroup_module_enabled") == "1"
    s.intergroup_module_enabled = enabling
    if enabling:
        # Seed the two default Intergroup libraries flagged so the
        # permission gate (now keyed on ``is_intergroup``) and the
        # sidebar discovery query both pick them up immediately.
        for name in INTERGROUP_LIBRARY_NAMES:
            existing = Library.query.filter_by(name=name).first()
            if existing is None:
                db.session.add(Library(name=name, is_intergroup=True))
            elif not existing.is_intergroup:
                # Pre-existing rows that pre-date the column should
                # still resolve as Intergroup — backfill them here too.
                existing.is_intergroup = True
    db.session.commit()
    flash("Intergroup module " + ("enabled" if s.intergroup_module_enabled else "disabled"), "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@public_bp.route("/site-branding/footer-logo")
def site_footer_logo():
    s = _get_site_setting()
    if not s.footer_logo_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], s.footer_logo_filename)


@public_bp.route("/site-branding/footer-logo.png")
def site_footer_logo_png():
    """Raster (PNG) version of the footer logo for HTML emails — email
    clients don't render SVG. Serves the original when it's already a
    raster, otherwise a same-stem ``.png`` sibling generated alongside an
    uploaded SVG (see scripts/gen_email_logos.py / the upload handler)."""
    s = _get_site_setting()
    fn = s.footer_logo_filename
    if not fn:
        abort(404)
    folder = current_app.config["UPLOAD_FOLDER"]
    ext = fn.rsplit(".", 1)[-1].lower() if "." in fn else ""
    if ext in ("png", "jpg", "jpeg", "gif", "webp"):
        return send_from_directory(folder, fn)
    stem = fn.rsplit(".", 1)[0] if "." in fn else fn
    png = stem + ".png"
    if os.path.isfile(os.path.join(folder, png)):
        return send_from_directory(folder, png)
    abort(404)


_HERO_BG_STYLES = {"frosty", "solid", "gradient", "image", "sinewave", "video", "dynamic"}
_HERO_VIDEO_SPEEDS = {50, 100, 150, 200, 300}
_HERO_HEADING_FONTS = {"fraunces", "inter"}
_HERO_IMAGE_MODES = {"cover", "tile"}
_HERO_BUTTON_STYLES = {"primary", "ghost"}
_HERO_PARTICLE_EFFECTS = ("off", "network", "stars", "fireflies", "bubbles", "snow", "waves", "orbits", "rain")


def _clamp_int(raw, lo, hi, default):
    try:
        n = int(raw)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, n))


from .widths import WIDTH_MODES as _WIDTH_MODES  # noqa: E402


@bp.route("/frontend/preview", methods=["POST"])
@admin_required
def frontend_staged_preview():
    """Render a public page with unsaved settings applied, for the live
    previews on the Web Frontend pages. JSON body:
    ``{"path": "/meetings", "forms": [{"action": url, "fields": [[k, v]]}]}``.
    Nothing is saved: see ``app/staged_preview.py``."""
    from .staged_preview import render_staged
    payload = request.get_json(silent=True) or {}
    html = render_staged(str(payload.get("path") or "/"), payload.get("forms") or [],
                         overlays=("popups" if payload.get("overlays") == "popups" else bool(payload.get("overlays"))))
    from flask import make_response
    resp = make_response(html)
    resp.headers["Content-Type"] = "text/html; charset=utf-8"
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.route("/frontend/thumb")
@admin_required
def frontend_thumb():
    """A public page as the index screens' card previews show it: the
    staged preview renderer with nothing staged, overlays hidden (or the
    popup kept, ``overlays=popups``) and no scrollbars. ``path`` is a
    public address or an editor preview such as ``/_preview/page/3``."""
    from flask import make_response
    from .staged_preview import render_staged
    overlays = "popups" if request.args.get("overlays") == "popups" else False
    html = render_staged(request.args.get("path") or "/", [], overlays=overlays)
    html = html.replace("</head>", "<style>html,body{overflow:hidden!important;scrollbar-width:none}"
                        "::-webkit-scrollbar{display:none}.fe-preview-banner{display:none!important}"
                        "</style></head>", 1)
    resp = make_response(html)
    resp.headers["Content-Type"] = "text/html; charset=utf-8"
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.route("/frontend/toggle", methods=["POST"])
@admin_required
def frontend_toggle():
    """Flip the public-frontend on/off switch without touching content fields."""
    s = _get_site_setting()
    s.frontend_enabled = request.form.get("frontend_enabled") == "1"
    db.session.commit()
    flash(
        "Public frontend enabled" if s.frontend_enabled else "Public frontend disabled",
        "success"
    )
    return redirect(url_for("main.frontend_dashboard"))


@bp.route("/frontend/autohide-sidebar-save", methods=["POST"])
@admin_required
def frontend_autohide_sidebar_save():
    """Per-user pref — collapse the outer app sidebar to a hamburger
    while the user is inside /frontend/… Saves to User.fe_admin_autohide_sidebar
    (default True). Body.fe-admin-autohide on every Web Frontend page
    drives the existing mobile-hide CSS at all viewport widths when on."""
    current_user.fe_admin_autohide_sidebar = (
        request.form.get("fe_admin_autohide_sidebar") == "1")
    db.session.commit()
    # The Hide main sidebar switch in the Web Frontend subnav flips the layout
    # in place and saves in the background: no flash, no redirect.
    if request.headers.get("X-Requested-With") == "fetch":
        return jsonify(ok=True, on=current_user.fe_admin_autohide_sidebar)
    flash("Sidebar auto-hide " + ("enabled" if current_user.fe_admin_autohide_sidebar else "disabled"), "success")
    return redirect(_safe_referrer() or url_for("main.frontend_dashboard"))


@bp.route("/frontend/module-toggle", methods=["POST"])
@admin_required
def frontend_module_toggle():
    """Enable or disable the Web Frontend module entirely. When disabled the
    sidebar entry is hidden, the admin editor routes are blocked, and the
    public homepage stops serving regardless of the public-visibility toggle."""
    s = _get_site_setting()
    s.frontend_module_enabled = request.form.get("frontend_module_enabled") == "1"
    db.session.commit()
    flash(
        "Web Frontend module enabled" if s.frontend_module_enabled
        else "Web Frontend module disabled",
        "success",
    )
    # When disabling from the settings modal we stay on the current page;
    # when enabling, jump into the dashboard so the admin can keep going.
    if s.frontend_module_enabled:
        return redirect(url_for("main.frontend_dashboard"))
    return redirect(_safe_referrer() or url_for("main.index"))


ALERT_ICONS = {
    "", "info", "alert-triangle", "bell", "megaphone", "star", "heart",
    "calendar", "zap", "mail", "phone", "help-circle",
}
HEX_RE = None


def _apply_alert_form(s, form, prefix):
    """Save one alert-bar (top or header) from a POST form. prefix is 'top' or 'header'."""
    import re
    global HEX_RE
    if HEX_RE is None:
        HEX_RE = re.compile(r"#[0-9a-fA-F]{6}")
    setattr(s, f"{prefix}_alert_enabled", form.get(f"{prefix}_alert_enabled") == "1")
    setattr(s, f"{prefix}_alert_message",
            (form.get(f"{prefix}_alert_message") or "").strip() or None)
    # Colors are set on Design → Header now; only write them when this
    # post carries them.
    for color_col in ("bg_color", "text_color"):
        if f"{prefix}_alert_{color_col}" not in form:
            continue
        val = (form.get(f"{prefix}_alert_{color_col}") or "").strip()
        setattr(s, f"{prefix}_alert_{color_col}", val if HEX_RE.fullmatch(val) else None)
    icon = (form.get(f"{prefix}_alert_icon") or "").strip()
    setattr(s, f"{prefix}_alert_icon", icon if icon in ALERT_ICONS and icon else None)
    pos = (form.get(f"{prefix}_alert_icon_position") or "before").strip()
    setattr(s, f"{prefix}_alert_icon_position", pos if pos in ("before", "after") else "before")


@bp.route("/frontend/utility-bar-save", methods=["POST"])
@admin_required
def frontend_utility_bar_save():
    """Persist the utility-bar config: enable toggle, palette, left/right
    item lists (parsed out of repeating ``utility_<side>_*[]`` arrays),
    and the live-meeting-bar toggle."""
    import re
    from .utility_bar import parse_form_items, parse_form_payload, serialise_items
    s = _get_site_setting()
    s.utility_bar_enabled = request.form.get("utility_bar_enabled") == "1"
    s.utility_bar_live_meetings = request.form.get("utility_bar_live_meetings") == "1"
    hex_re = re.compile(r"#[0-9a-fA-F]{6}")
    # Colors are set on Design → Header; only write them when posted.
    for color_col in ("bg_color", "text_color"):
        if f"utility_bar_{color_col}" not in request.form:
            continue
        val = (request.form.get(f"utility_bar_{color_col}") or "").strip()
        setattr(s, f"utility_bar_{color_col}", val if hex_re.fullmatch(val) else None)
    # JSON-payload submission (new shape, supports containers) takes
    # priority. When it's missing — older browsers, JS disabled, or a
    # programmatic POST — fall back to the legacy parallel-arrays
    # parser. The legacy parser doesn't know about containers; it
    # returns the flat item list it always has.
    left  = parse_form_payload(request.form, "left")
    right = parse_form_payload(request.form, "right")
    if left is None:  left  = parse_form_items(request.form, "left")
    if right is None: right = parse_form_items(request.form, "right")
    s.utility_bar_left_json = serialise_items(left)
    s.utility_bar_right_json = serialise_items(right)
    # Mobile-default selector — validate the posted value against the
    # items the admin just saved so a stale selector (e.g. they removed
    # the row that used to be the default) doesn't survive. Accepts
    # per-item ("left:N" / "right:N") or whole-side ("left" / "right").
    raw_default = (request.form.get("utility_bar_mobile_default") or "").strip().lower()
    chosen = ""
    if raw_default == "left" and left:
        chosen = "left"
    elif raw_default == "right" and right:
        chosen = "right"
    elif ":" in raw_default:
        side, _, idx = raw_default.partition(":")
        try: i = int(idx)
        except (TypeError, ValueError): i = -1
        if side == "left" and 0 <= i < len(left):   chosen = f"left:{i}"
        if side == "right" and 0 <= i < len(right): chosen = f"right:{i}"
    s.utility_bar_mobile_default = chosen or None
    db.session.commit()
    flash("Utility bar saved", "success")
    return redirect(url_for("main.frontend_header") + "#utility")


@bp.route("/frontend/header-alert-save", methods=["POST"])
@admin_required
def frontend_header_alert_save():
    s = _get_site_setting()
    _apply_alert_form(s, request.form, "header")
    db.session.commit()
    flash("Alert bar saved", "success")
    return redirect(url_for("main.frontend_header") + "#alert")


# ------------------------------------------------------------------
# Navigation CRUD (top-level items, mega-menu columns, mega-menu links)
# ------------------------------------------------------------------
import re as _re
_HEX = _re.compile(r"#[0-9a-fA-F]{6}")


def _all_fonts_list():
    from .fonts import all_fonts
    return all_fonts()


def _font_overrides(s):
    try:
        return json.loads(s.frontend_fonts_json or "{}") or {}
    except (ValueError, TypeError):
        return {}


def _font_theme_defaults(theme_key):
    from .fonts import THEME_DEFAULTS
    return THEME_DEFAULTS.get(theme_key) or THEME_DEFAULTS.get("classic") or {}


def _save_header_appearance(s, form):
    """Apply Design → Header: the bar's width, height and logo size, and
    the utility and alert bar colors in light and dark. A dark color equal
    to its light one is stored empty, which means "same as light". The
    caller commits."""
    from .widths import normalize_width_mode

    def _int(name, lo, hi, default):
        try:
            v = int(form.get(name) or default)
        except ValueError:
            v = default
        return max(lo, min(v, hi))

    s.frontend_header_width_mode = normalize_width_mode(
        form.get("frontend_header_width_mode"), s.frontend_header_width_mode or "boxed")
    s.frontend_header_max_width = _int("frontend_header_max_width", 600, 2400, 1160)
    s.frontend_header_padding_pct = _int("frontend_header_padding_pct", 0, 20, 5)
    s.frontend_header_height = _int("frontend_header_height", 48, 100, 72)
    s.frontend_logo_width = _int("frontend_logo_width", 16, 200, 40)
    for base in ("utility_bar_bg_color", "utility_bar_text_color",
                 "header_alert_bg_color", "header_alert_text_color"):
        light = (form.get(base) or "").strip()
        dark = (form.get(base + "_dark") or "").strip()
        if _HEX.fullmatch(light):
            setattr(s, base, light)
        if base + "_dark" in form:
            setattr(s, base + "_dark",
                    dark if _HEX.fullmatch(dark) and dark.lower() != (light or "").lower() else None)


def _save_mega_appearance(s, form):
    """Apply the mega menu panel settings from the Design page's Mega menu
    tab to ``s``. Every field posts on each save, so an unchecked switch
    reads as off. The caller commits."""
    bg = (form.get("frontend_mega_bg_color") or "").strip()
    fg = (form.get("frontend_mega_text_color") or "").strip()
    if _HEX.fullmatch(bg): s.frontend_mega_bg_color = bg
    if _HEX.fullmatch(fg): s.frontend_mega_text_color = fg
    # Independent dark-mode colours.
    bgd = (form.get("frontend_mega_bg_color_dark") or "").strip()
    fgd = (form.get("frontend_mega_text_color_dark") or "").strip()
    if _HEX.fullmatch(bgd): s.frontend_mega_bg_color_dark = bgd
    if _HEX.fullmatch(fgd): s.frontend_mega_text_color_dark = fgd
    try:
        bl = int(form.get("frontend_mega_radius_bl") or 18)
        br = int(form.get("frontend_mega_radius_br") or 18)
    except ValueError:
        bl, br = 18, 18
    s.frontend_mega_radius_bl = max(0, min(bl, 60))
    s.frontend_mega_radius_br = max(0, min(br, 60))
    # Optional dynamic background for the mega-menu panel (same dynbg picker
    # used by the hero / pages). normalize() gates the key against the catalog;
    # _dynbg_config_from_form bundles the overlay + colours + flags into JSON.
    from . import dynbg as _dynbg
    s.frontend_mega_bg_dynamic_key = _dynbg.normalize(form.get("frontend_mega_bg_dynamic_key"))
    s.frontend_mega_bg_dynbg_config_json = _dynbg_config_from_form(
        form, "frontend_mega_bg_dynbg_config_json")
    s.frontend_mega_bg_dynbg_dark = form.get("frontend_mega_bg_dynbg_dark") == "1"
    try:
        blend = int(form.get("frontend_mega_bg_dynbg_blend") or 100)
    except ValueError:
        blend = 100
    s.frontend_mega_bg_dynbg_blend = max(0, min(blend, 100))
    s.frontend_megamenu_animate = form.get("frontend_megamenu_animate") == "1"
    try:
        ms = int(form.get("frontend_megamenu_animate_ms") or 320)
    except ValueError:
        ms = 320
    s.frontend_megamenu_animate_ms = max(100, min(ms, 1500))
    # Panel-level fade (independent of the staggered link reveal).
    s.frontend_megamenu_panel_fade = form.get("frontend_megamenu_panel_fade") == "1"
    try:
        fms = int(form.get("frontend_megamenu_panel_fade_ms") or 180)
    except ValueError:
        fms = 180
    s.frontend_megamenu_panel_fade_ms = max(0, min(fms, 1500))
    # Mobile-only overrides — independent toggle + speeds applied via
    # the existing @media (max-width: 720px) breakpoint. Clamped to
    # the same ranges as the desktop sliders so a forged POST can't
    # push wild values into the JSON column.
    s.frontend_megamenu_animate_mobile = form.get("frontend_megamenu_animate_mobile") == "1"
    try:
        ams_m = int(form.get("frontend_megamenu_animate_mobile_ms") or 320)
    except ValueError:
        ams_m = 320
    s.frontend_megamenu_animate_mobile_ms = max(100, min(ams_m, 1500))
    try:
        fms_m = int(form.get("frontend_megamenu_panel_fade_mobile_ms") or 180)
    except ValueError:
        fms_m = 180
    s.frontend_megamenu_panel_fade_mobile_ms = max(0, min(fms_m, 1500))
    # Heading + link font-size overrides as integer percentages
    # (50 – 200, 100 = theme default). The sliders are centered at 100
    # so a value of exactly 100 is also treated as "no override" — it
    # persists as NULL so the theme's baked CSS base re-engages and
    # we don't store a redundant value. Out-of-range values clamp to
    # the band rather than being rejected.
    def _read_pct(field, lo, hi):
        raw = (form.get(field) or "").strip()
        if not raw:
            return None
        try:
            v = int(round(float(raw)))
        except ValueError:
            return None
        v = max(lo, min(v, hi))
        return None if v == 100 else v
    s.frontend_megamenu_heading_size    = _read_pct("frontend_megamenu_heading_size", 50, 200)
    s.frontend_megamenu_subheading_size = _read_pct("frontend_megamenu_subheading_size", 50, 200)


# The mega menu layouts are drawn for up to three columns side by side.
MEGAMENU_MAX_COLUMNS = 3


def _apply_nav_item_form(item, form):
    from .forms_registry import form_keys as _form_keys
    style = (form.get("style") or "text").strip()
    item.style = style if style in ("text", "button", "button-rounded", "two-line") else "text"
    item.url = (form.get("url") or "").strip() or None
    item.has_megamenu = form.get("has_megamenu") == "1"
    item.open_in_new_tab = form.get("open_in_new_tab") == "1"
    # form_trigger — when set to a registered key, the rendered link
    # opens that form's modal instead of (or in addition to) navigating.
    # Validate against the live registry so a stale value can't sneak
    # through if a form was retired.
    trig = (form.get("form_trigger") or "").strip()
    item.form_trigger = trig if trig in _form_keys() else None
    if item.style == "two-line":
        item.line1 = (form.get("line1") or "").strip() or None
        item.line2 = (form.get("line2") or "").strip() or None
        item.label = item.line1 or item.line2
    else:
        # The modal renders one `<input name="label">` per style pane (text,
        # button, button-rounded). The pane-toggle JS disables inactive
        # panes' inputs so only one value posts — but if that JS hasn't
        # run (or some other client submits the bare form), every pane's
        # label posts. Pick the one whose pane matches the chosen style;
        # fall back to the first non-empty value, then to None.
        labels = form.getlist("label") or []
        pane_index = {"text": 0, "button": 1, "button-rounded": 2}.get(item.style, 0)
        chosen = labels[pane_index] if pane_index < len(labels) else ""
        if not chosen.strip():
            chosen = next((l for l in labels if l.strip()), "")
        item.label = chosen.strip() or None
        item.line1 = item.line2 = None


@bp.route("/frontend/nav-item/new", methods=["POST"])
@admin_required
def frontend_nav_item_new():
    max_pos = db.session.query(db.func.max(FrontendNavItem.position)).scalar() or 0
    item = FrontendNavItem(position=max_pos + 1)
    _apply_nav_item_form(item, request.form)
    db.session.add(item)
    db.session.commit()
    flash("Menu item added", "success")
    if item.has_megamenu:
        return redirect(url_for("main.frontend_header", item=item.id) + "#menu")
    return redirect(url_for("main.frontend_header") + "#menu")


@bp.route("/frontend/nav-item/<int:nid>/edit", methods=["POST"])
@admin_required
def frontend_nav_item_edit(nid):
    item = db.session.get(FrontendNavItem, nid) or abort(404)
    _apply_nav_item_form(item, request.form)
    db.session.commit()
    flash("Menu item updated", "success")
    return redirect(_safe_referrer() or (url_for("main.frontend_header") + "#menu"))


@bp.route("/frontend/nav-item/<int:nid>/delete", methods=["POST"])
@admin_required
def frontend_nav_item_delete(nid):
    item = db.session.get(FrontendNavItem, nid) or abort(404)
    db.session.delete(item)
    db.session.commit()
    flash("Menu item deleted", "success")
    return redirect(url_for("main.frontend_header") + "#menu")


@bp.route("/frontend/nav-items/reorder", methods=["POST"])
@admin_required
def frontend_nav_item_reorder():
    payload = request.get_json(silent=True) or {}
    for pos, iid in enumerate(payload.get("order") or []):
        row = db.session.get(FrontendNavItem, int(iid)) if str(iid).isdigit() else None
        if row:
            row.position = pos
    db.session.commit()
    return jsonify(ok=True)


@bp.route("/frontend/nav-item/<int:nid>/megamenu")
@admin_required
def frontend_nav_megamenu(nid):
    """Each item's mega menu is edited on the Header page's Menu tab."""
    item = db.session.get(FrontendNavItem, nid) or abort(404)
    return redirect(url_for("main.frontend_header", item=item.id) + "#menu")


# ---- Columns ----
@bp.route("/frontend/nav-item/<int:nid>/column/new", methods=["POST"])
@admin_required
def frontend_nav_column_new(nid):
    item = db.session.get(FrontendNavItem, nid) or abort(404)
    if len(item.columns) >= MEGAMENU_MAX_COLUMNS:
        msg = f"A mega menu holds up to {MEGAMENU_MAX_COLUMNS} columns."
        if request.headers.get("X-Requested-With") == "fetch":
            return jsonify(ok=False, error=msg), 400
        flash(msg, "danger")
        return redirect(url_for("main.frontend_header", item=item.id) + "#menu")
    max_pos = max([c.position for c in item.columns] + [-1]) + 1
    col = FrontendNavColumn(nav_item_id=item.id, position=max_pos,
                            heading=(request.form.get("heading") or "New column").strip())
    db.session.add(col)
    db.session.commit()
    if request.headers.get("X-Requested-With") == "fetch":
        html = render_template("_nav_megacol.html", col=col)
        return jsonify(ok=True, id=col.id, html=html)
    return redirect(url_for("main.frontend_nav_megamenu", nid=item.id))


@bp.route("/frontend/nav-column/<int:cid>/edit", methods=["POST"])
@admin_required
def frontend_nav_column_edit(cid):
    col = db.session.get(FrontendNavColumn, cid) or abort(404)
    col.heading = (request.form.get("heading") or "").strip() or None
    db.session.commit()
    return redirect(url_for("main.frontend_nav_megamenu", nid=col.nav_item_id))


@bp.route("/frontend/nav-column/<int:cid>/delete", methods=["POST"])
@admin_required
def frontend_nav_column_delete(cid):
    col = db.session.get(FrontendNavColumn, cid) or abort(404)
    nid = col.nav_item_id
    db.session.delete(col)
    db.session.commit()
    if request.headers.get("X-Requested-With") == "fetch":
        return jsonify(ok=True)
    return redirect(url_for("main.frontend_nav_megamenu", nid=nid))


@bp.route("/frontend/nav-item/<int:nid>/columns/reorder", methods=["POST"])
@admin_required
def frontend_nav_columns_reorder(nid):
    item = db.session.get(FrontendNavItem, nid) or abort(404)
    payload = request.get_json(silent=True) or {}
    valid_ids = {c.id for c in item.columns}
    for pos, cid in enumerate(payload.get("order") or []):
        try:
            cid_int = int(cid)
        except (TypeError, ValueError):
            continue
        if cid_int not in valid_ids:
            continue
        col = db.session.get(FrontendNavColumn, cid_int)
        if col:
            col.position = pos
    db.session.commit()
    return jsonify(ok=True)


# ---- Links (blocks) ----
from .icons import icon_names as _icon_names
_NAV_BLOCK_KINDS = {"link", "title", "button", "section", "search", "admin_login"}
_NAV_BUTTON_STYLES = {"pill", "rounded"}
_NAV_LINK_SIZES = {"small", "large"}
# `admin_login` is special — the renderer ignores the stored label/url
# and swaps in "Login" → /auth/login for anonymous visitors, or
# "Back to TS Pro dashboard" → /tspro for signed-in users. Storage
# defaults so admin-side UI placeholders have something to show.
_NAV_DEFAULT_LABEL = {
    "link": "New link", "title": "Section title",
    "button": "Call to action", "section": "Group heading",
    "search": "Search…",
    "admin_login": "Login",
}
_HEX_COLOR_RE = _re.compile(r"^#[0-9a-fA-F]{3,8}$")
_CUSTOM_ICON_RE = _re.compile(r"^custom:(\d+)$")
_ICON_SIZE_MIN = 12
_ICON_SIZE_MAX = 64


def _sanitize_icon_color(raw):
    if not raw:
        return None
    s = raw.strip()
    if not s:
        return None
    return s if _HEX_COLOR_RE.match(s) else None


def _sanitize_icon_name(raw):
    if not raw:
        return None
    s = raw.strip()
    if not s:
        return None
    m = _CUSTOM_ICON_RE.match(s)
    if m:
        cid = int(m.group(1))
        if db.session.get(CustomIcon, cid):
            return s
        return None
    return s if s in _icon_names() else None


def _sanitize_icon_size(raw):
    if raw in (None, ""):
        return None
    try:
        n = int(raw)
    except (TypeError, ValueError):
        return None
    if n < _ICON_SIZE_MIN or n > _ICON_SIZE_MAX:
        return None
    return n


def _apply_nav_link_form(link, form):
    kind = (form.get("kind") or link.kind or "link").strip()
    link.kind = kind if kind in _NAV_BLOCK_KINDS else "link"
    raw_label = (form.get("label") or "").strip()
    if link.kind == "search":
        # `label` doubles as the search input's placeholder text.
        link.label = raw_label or link.label or "Search…"
    else:
        link.label = raw_label or link.label
    if link.kind in ("link", "button"):
        link.url = (form.get("url") or "").strip() or None
        link.open_in_new_tab = form.get("open_in_new_tab") == "1"
        link.icon_before = _sanitize_icon_name(form.get("icon_before"))
        link.icon_after = _sanitize_icon_name(form.get("icon_after"))
        link.icon_before_color = _sanitize_icon_color(form.get("icon_before_color"))
        link.icon_after_color = _sanitize_icon_color(form.get("icon_after_color"))
        link.icon_before_size = _sanitize_icon_size(form.get("icon_before_size"))
        link.icon_after_size = _sanitize_icon_size(form.get("icon_after_size"))
    else:
        link.url = None
        link.open_in_new_tab = False
        link.icon_before = None
        link.icon_after = None
        link.icon_before_color = None
        link.icon_after_color = None
        link.icon_before_size = None
        link.icon_after_size = None
    if link.kind == "link":
        # The legacy small/large radio is gone; per-link size is now a
        # toggle + percentage slider that scopes a custom scale to one
        # link. Toggle off → no override (NULL); toggle on → clamp the
        # slider value to 50–200, treat exactly 100 as no-override.
        link.link_size = None
        if form.get("link_size_override") == "1":
            try:
                pct = int(round(float(form.get("link_size_pct") or 100)))
            except (TypeError, ValueError):
                pct = 100
            pct = max(50, min(pct, 200))
            link.link_size_pct = None if pct == 100 else pct
        else:
            link.link_size_pct = None
        link.override_color = form.get("override_color") == "1"
        link.custom_color = _sanitize_icon_color(form.get("custom_color")) if link.override_color else None
    else:
        link.link_size = None
        link.link_size_pct = None
        link.override_color = False
        link.custom_color = None
    if link.kind == "button":
        bs = (form.get("button_style") or "pill").strip()
        link.button_style = bs if bs in _NAV_BUTTON_STYLES else "pill"
    else:
        link.button_style = "pill"
    # form_trigger applies to anything that renders as a clickable
    # element on the public site (link / button). Other kinds keep
    # NULL — a "title" or "section" divider can't be clicked anyway.
    if link.kind in ("link", "button"):
        from .forms_registry import form_keys as _form_keys
        trig = (form.get("form_trigger") or "").strip()
        link.form_trigger = trig if trig in _form_keys() else None
    else:
        link.form_trigger = None


@bp.route("/frontend/nav-column/<int:cid>/link/new", methods=["POST"])
@admin_required
def frontend_nav_link_new(cid):
    col = db.session.get(FrontendNavColumn, cid) or abort(404)
    max_pos = max([l.position for l in col.links] + [-1]) + 1
    kind = (request.form.get("kind") or "link").strip()
    if kind not in _NAV_BLOCK_KINDS:
        kind = "link"
    link = FrontendNavLink(
        column_id=col.id, position=max_pos, kind=kind,
        label=_NAV_DEFAULT_LABEL[kind],
    )
    _apply_nav_link_form(link, request.form)
    db.session.add(link)
    db.session.commit()
    if request.headers.get("X-Requested-With") == "fetch":
        html = render_template("_nav_megalink.html", link=link)
        return jsonify(ok=True, id=link.id, html=html)
    return redirect(url_for("main.frontend_nav_megamenu", nid=col.nav_item_id))


@bp.route("/frontend/nav-link/<int:lid>/edit", methods=["POST"])
@admin_required
def frontend_nav_link_edit(lid):
    link = db.session.get(FrontendNavLink, lid) or abort(404)
    _apply_nav_link_form(link, request.form)
    db.session.commit()
    return redirect(url_for("main.frontend_nav_megamenu", nid=link.column.nav_item_id))


@bp.route("/frontend/nav-link/<int:lid>/delete", methods=["POST"])
@admin_required
def frontend_nav_link_delete(lid):
    link = db.session.get(FrontendNavLink, lid) or abort(404)
    nid = link.column.nav_item_id
    db.session.delete(link)
    db.session.commit()
    if request.headers.get("X-Requested-With") == "fetch":
        return jsonify(ok=True)
    return redirect(url_for("main.frontend_nav_megamenu", nid=nid))


@bp.route("/frontend/nav/<int:nid>/megamenu/save-all", methods=["POST"])
@admin_required
def frontend_nav_megamenu_save_all(nid):
    item = db.session.get(FrontendNavItem, nid) or abort(404)
    payload = request.get_json(silent=True) or {}
    valid_ids = {l.id for col in item.columns for l in col.links}
    updated = 0
    for block in payload.get("blocks") or []:
        try:
            lid = int(block.get("id"))
        except (TypeError, ValueError):
            continue
        if lid not in valid_ids:
            continue
        link = db.session.get(FrontendNavLink, lid)
        if not link:
            continue
        form = {k: ("1" if v is True else "" if v is False else ("" if v is None else str(v)))
                for k, v in block.items() if k != "id"}
        _apply_nav_link_form(link, form)
        updated += 1
    db.session.commit()
    return jsonify(ok=True, updated=updated)


@bp.route("/frontend/nav-column/<int:cid>/links/reorder", methods=["POST"])
@admin_required
def frontend_nav_links_reorder(cid):
    col = db.session.get(FrontendNavColumn, cid) or abort(404)
    payload = request.get_json(silent=True) or {}
    valid_ids = {l.id for l in col.links}
    for pos, lid in enumerate(payload.get("order") or []):
        try:
            lid_int = int(lid)
        except (TypeError, ValueError):
            continue
        if lid_int not in valid_ids:
            continue
        link = db.session.get(FrontendNavLink, lid_int)
        if link:
            link.position = pos
    db.session.commit()
    return jsonify(ok=True)


# ---- Custom icon uploads (mega-menu icon picker) ----
_CUSTOM_ICON_MAX_BYTES = 512 * 1024  # 512 KB per icon
_CUSTOM_ICON_EXT_MIME = {".svg": "image/svg+xml", ".png": "image/png"}
_SVG_SANITIZE_PATTERNS = (
    _re.compile(r"<script\b[^>]*>.*?</script\s*>", _re.IGNORECASE | _re.DOTALL),
    _re.compile(r"<script\b[^>]*/\s*>", _re.IGNORECASE),
    _re.compile(r"\s+on\w+\s*=\s*\"[^\"]*\"", _re.IGNORECASE),
    _re.compile(r"\s+on\w+\s*=\s*'[^']*'", _re.IGNORECASE),
    _re.compile(r"\s+on\w+\s*=\s*[^\s>]+", _re.IGNORECASE),
    _re.compile(r"(href|xlink:href)\s*=\s*\"\s*javascript:[^\"]*\"", _re.IGNORECASE),
    _re.compile(r"(href|xlink:href)\s*=\s*'\s*javascript:[^']*'", _re.IGNORECASE),
)


# Element local names removed wholesale (with their subtrees) by the
# parser-based sanitizer. foreignObject embeds arbitrary HTML (and thus
# arbitrary script surface); the rest are non-SVG active content.
_SVG_STRIP_ELEMENTS = {"script", "foreignobject", "iframe", "embed", "object"}
# Dangerous scheme substrings looked for in *decoded* attribute values —
# after the XML parser has resolved character references, so encodings
# like "java&#115;cript:" can't slip past the way they did the regex.
_SVG_BAD_SCHEMES = ("javascript:", "vbscript:", "data:text/html")


def _svg_regex_scrub(text_bytes):
    """Legacy regex pass — retained only as the fallback for files the
    XML parser rejects (browsers render some malformed SVGs anyway)."""
    try:
        s = text_bytes.decode("utf-8")
    except UnicodeDecodeError:
        s = text_bytes.decode("utf-8", errors="ignore")
    for pat in _SVG_SANITIZE_PATTERNS:
        s = pat.sub("", s)
    return s.encode("utf-8")


def _sanitize_svg(text_bytes):
    """Parser-based SVG sanitizer.

    Parses the document as XML and prunes on the decoded tree: script /
    foreignObject subtrees, every ``on*`` event-handler attribute, and
    any attribute whose decoded value smuggles a javascript:/vbscript:
    scheme (covers href, xlink:href, and animation targets alike —
    character-reference encodings are already resolved at this point).
    Documents carrying DOCTYPE/ENTITY machinery are refused outright
    (nothing legitimate needs a DTD; it's how XML bombs arrive) and
    collapse to an empty SVG. Files the parser can't read at all fall
    back to the old regex scrub rather than passing through untouched."""
    import xml.etree.ElementTree as ET

    lowered = text_bytes[:65536].lower()
    if b"<!doctype" in lowered or b"<!entity" in lowered:
        return b'<svg xmlns="http://www.w3.org/2000/svg"/>'

    try:
        root = ET.fromstring(text_bytes)
    except ET.ParseError:
        return _svg_regex_scrub(text_bytes)

    def _local(name):
        return name.rsplit("}", 1)[-1].lower()

    def _prune(elem):
        for child in list(elem):
            if _local(child.tag) in _SVG_STRIP_ELEMENTS:
                elem.remove(child)
                continue
            _prune(child)
        for attr in list(elem.attrib):
            aname = _local(attr)
            if aname.startswith("on"):
                del elem.attrib[attr]
                continue
            # Normalise the decoded value the way browsers do (strip
            # whitespace + control chars) before the scheme check.
            val = "".join(c for c in str(elem.attrib[attr])
                          if not c.isspace() and ord(c) >= 0x20).lower()
            if any(bad in val for bad in _SVG_BAD_SCHEMES):
                del elem.attrib[attr]

    if _local(root.tag) in _SVG_STRIP_ELEMENTS:
        return b'<svg xmlns="http://www.w3.org/2000/svg"/>'
    _prune(root)

    ET.register_namespace("", "http://www.w3.org/2000/svg")
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    return ET.tostring(root, encoding="utf-8")


# Affinity Designer / Serif tools export with `width="100%" height="100%"`
# on the root <svg>, which leaves the file with no intrinsic pixel size —
# only an aspect ratio from the viewBox. An <img> pointing at such a file
# collapses to 0 width when placed inside a flex/grid item without a
# definite parent width. The normalizer below rewrites the root tag's
# width + height to the viewBox dimensions so the SVG has real intrinsic
# pixels and renders the same in any container.
_SVG_ROOT_TAG_RE = _re.compile(r'<svg\b([^>]*)>', _re.IGNORECASE)
_SVG_VIEWBOX_RE = _re.compile(
    r'viewBox\s*=\s*["\']\s*([-\d.eE]+)\s+([-\d.eE]+)\s+([-\d.eE]+)\s+([-\d.eE]+)\s*["\']',
    _re.IGNORECASE,
)
_SVG_WIDTH_PCT_RE = _re.compile(r'(\bwidth\s*=\s*)(["\'])100%\2', _re.IGNORECASE)
_SVG_HEIGHT_PCT_RE = _re.compile(r'(\bheight\s*=\s*)(["\'])100%\2', _re.IGNORECASE)


def _normalize_svg_dimensions(svg_bytes):
    """Conservative rewrite: only fires when the root <svg> has BOTH
    width="100%" AND height="100%" AND a parseable viewBox. Partial or
    pixel-valued dimensions, inner <svg> elements, and viewBox-less files
    are left untouched."""
    try:
        s = svg_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return svg_bytes
    m = _SVG_ROOT_TAG_RE.search(s)
    if not m:
        return svg_bytes
    attrs = m.group(1)
    if not (_SVG_WIDTH_PCT_RE.search(attrs) and _SVG_HEIGHT_PCT_RE.search(attrs)):
        return svg_bytes
    vb = _SVG_VIEWBOX_RE.search(attrs)
    if not vb:
        return svg_bytes
    try:
        w = float(vb.group(3))
        h = float(vb.group(4))
    except (ValueError, TypeError):
        return svg_bytes
    if w <= 0 or h <= 0:
        return svg_bytes
    def _fmt(n):
        return str(int(n)) if n == int(n) else str(n)
    new_attrs = _SVG_WIDTH_PCT_RE.sub(rf'\g<1>"{_fmt(w)}"', attrs)
    new_attrs = _SVG_HEIGHT_PCT_RE.sub(rf'\g<1>"{_fmt(h)}"', new_attrs)
    return (s[:m.start(1)] + new_attrs + s[m.end(1):]).encode("utf-8")


def _custom_icon_json(ci):
    return {
        "id": ci.id, "name": ci.name, "mime_type": ci.mime_type,
        "url": f"/pub/icon/{ci.id}",
        "ref": f"custom:{ci.id}",
    }


@bp.route("/frontend/custom-icons.json")
@admin_required
def frontend_custom_icons_list():
    rows = CustomIcon.query.order_by(CustomIcon.created_at.desc()).all()
    return jsonify(icons=[_custom_icon_json(ci) for ci in rows])


@bp.route("/frontend/custom-icon/upload", methods=["POST"])
@admin_required
def frontend_custom_icon_upload():
    uploaded = request.files.get("icon")
    if not uploaded or not uploaded.filename:
        return jsonify(ok=False, error="No file uploaded"), 400
    original = secure_filename(uploaded.filename) or "icon"
    ext = os.path.splitext(original)[1].lower()
    if ext not in _CUSTOM_ICON_EXT_MIME:
        return jsonify(ok=False, error="Only SVG and PNG icons are allowed"), 400
    data = uploaded.read(_CUSTOM_ICON_MAX_BYTES + 1)
    if len(data) > _CUSTOM_ICON_MAX_BYTES:
        return jsonify(ok=False, error="Icon is larger than 512 KB"), 400
    if ext == ".svg":
        data = _sanitize_svg(data)
        data = _normalize_svg_dimensions(data)
    stored = f"{uuid.uuid4().hex}{ext}"
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], stored)
    with open(path, "wb") as f:
        f.write(data)
    name = os.path.splitext(original)[0][:120] or "icon"
    ci = CustomIcon(
        name=name, stored_filename=stored,
        mime_type=_CUSTOM_ICON_EXT_MIME[ext],
        size_bytes=len(data),
        uploaded_by=getattr(current_user, "id", None),
    )
    db.session.add(ci)
    imgcache.note_image_change()  # bust cached icon URLs
    db.session.commit()
    return jsonify(ok=True, icon=_custom_icon_json(ci))


@bp.route("/frontend/custom-icon/<int:cid>/delete", methods=["POST"])
@admin_required
def frontend_custom_icon_delete(cid):
    ci = db.session.get(CustomIcon, cid) or abort(404)
    ref = f"custom:{cid}"
    # Clear any nav-link references so we don't leave dangling pointers.
    FrontendNavLink.query.filter_by(icon_before=ref).update({"icon_before": None, "icon_before_color": None, "icon_before_size": None})
    FrontendNavLink.query.filter_by(icon_after=ref).update({"icon_after": None, "icon_after_color": None, "icon_after_size": None})
    _delete_upload(ci.stored_filename)
    db.session.delete(ci)
    db.session.commit()
    return jsonify(ok=True)


@public_bp.route("/pub/icon/<int:cid>")
def public_custom_icon(cid):
    ci = db.session.get(CustomIcon, cid)
    if not ci:
        abort(404)
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    path = os.path.join(upload_dir, ci.stored_filename)
    if not os.path.isfile(path):
        abort(404)
    response = send_from_directory(upload_dir, ci.stored_filename, mimetype=ci.mime_type)
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


# ---- Custom fonts (uploaded files + Google Fonts links) ----

_CUSTOM_FONT_MAX_BYTES = 4 * 1024 * 1024  # 4 MB
_CUSTOM_FONT_EXT_MIME = {
    ".ttf":   "font/ttf",
    ".otf":   "font/otf",
    ".woff":  "font/woff",
    ".woff2": "font/woff2",
}


def _clear_font_overrides_for(fid):
    """Remove any heading/body role override that pointed at this font so a
    deleted font doesn't leave the public site rendering an unknown family."""
    import json as _json
    s = _get_site_setting()
    raw = (s.frontend_fonts_json or "").strip()
    if not raw:
        return
    try:
        ov = _json.loads(raw)
    except (ValueError, TypeError):
        return
    ref = f"custom:{fid}"
    changed = False
    for role in list(ov.keys()):
        if ov[role] == ref:
            del ov[role]
            changed = True
    if changed:
        s.frontend_fonts_json = _json.dumps(ov) if ov else None


@bp.route("/frontend/custom-font/upload", methods=["POST"])
@admin_required
def frontend_custom_font_upload():
    uploaded = request.files.get("font")
    if not uploaded or not uploaded.filename:
        flash("No font file uploaded", "error")
        return redirect(url_for("main.frontend_fonts_icons"))
    original = secure_filename(uploaded.filename) or "font"
    ext = os.path.splitext(original)[1].lower()
    if ext not in _CUSTOM_FONT_EXT_MIME:
        flash("Only TTF, OTF, WOFF, and WOFF2 fonts are allowed", "error")
        return redirect(url_for("main.frontend_fonts_icons"))
    data = uploaded.read(_CUSTOM_FONT_MAX_BYTES + 1)
    if len(data) > _CUSTOM_FONT_MAX_BYTES:
        flash("Font is larger than 4 MB", "error")
        return redirect(url_for("main.frontend_fonts_icons"))
    stored = f"{uuid.uuid4().hex}{ext}"
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], stored)
    with open(path, "wb") as f:
        f.write(data)
    base = os.path.splitext(original)[0][:120] or "Font"
    name = (request.form.get("name") or "").strip()[:120] or base
    family = (request.form.get("family") or "").strip()[:120] or base
    cf = CustomFont(
        name=name, family=family, source="upload",
        stored_filename=stored,
        mime_type=_CUSTOM_FONT_EXT_MIME[ext],
        size_bytes=len(data),
        uploaded_by=getattr(current_user, "id", None),
    )
    db.session.add(cf)
    db.session.commit()
    flash(f"Font '{name}' uploaded", "success")
    return redirect(url_for("main.frontend_fonts_icons"))


@bp.route("/frontend/custom-font/google", methods=["POST"])
@admin_required
def frontend_custom_font_google():
    """Add a font from a Google Fonts CSS URL. We do NOT serve anything
    from Google at runtime — we fetch the CSS, download every referenced
    woff2 binary to local storage, rewrite the @font-face src URLs to
    point at our own /site-branding/font-asset/<name> route, and persist
    the rewritten CSS as the CustomFont's stored file."""
    import json as _json
    import requests as _requests
    url = (request.form.get("google_url") or "").strip()
    if not url.startswith("https://fonts.googleapis.com/"):
        flash("Paste a Google Fonts CSS URL (https://fonts.googleapis.com/…)", "error")
        return redirect(url_for("main.frontend_fonts_icons"))
    if len(url) > 500:
        flash("Google Fonts URL is too long (max 500 chars)", "error")
        return redirect(url_for("main.frontend_fonts_icons"))
    m = _re.search(r"family=([^&:]+)", url)
    if not m:
        flash("Couldn't parse a font family from that URL", "error")
        return redirect(url_for("main.frontend_fonts_icons"))
    family = m.group(1).replace("+", " ").strip()[:120] or "Font"
    name = (request.form.get("name") or "").strip()[:120] or family

    # Pretend to be a modern browser so Google's CSS endpoint serves the
    # woff2 variant rather than the ttf-fallback for ancient browsers.
    ua = ("Mozilla/5.0 (X11; Linux x86_64; rv:120.0) Gecko/20100101 Firefox/120.0")
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    try:
        css_resp = _requests.get(url, headers={"User-Agent": ua}, timeout=15)
        css_resp.raise_for_status()
        css_text = css_resp.text
    except Exception as e:  # noqa: BLE001
        flash(f"Couldn't fetch the Google Fonts CSS: {e}", "error")
        return redirect(url_for("main.frontend_fonts_icons"))

    # Find every gstatic font URL referenced by the CSS. There's typically
    # one per @font-face block; multi-weight families produce several.
    font_urls = list(dict.fromkeys(_re.findall(
        r"url\((https://fonts\.gstatic\.com/[^)\s]+)\)", css_text)))
    if not font_urls:
        flash("Google Fonts CSS didn't reference any font files — try a different URL.", "error")
        return redirect(url_for("main.frontend_fonts_icons"))

    asset_files = []
    total_bytes = 0
    try:
        for furl in font_urls:
            ext = os.path.splitext(furl.split("?", 1)[0])[1].lower() or ".woff2"
            if ext not in (".woff2", ".woff", ".ttf", ".otf"):
                ext = ".woff2"
            stored = f"{uuid.uuid4().hex}{ext}"
            r = _requests.get(furl, headers={"User-Agent": ua}, timeout=20)
            r.raise_for_status()
            data = r.content
            if len(data) > _CUSTOM_FONT_MAX_BYTES:
                raise ValueError(f"font file from {furl} exceeds 4 MB limit")
            with open(os.path.join(upload_dir, stored), "wb") as f:
                f.write(data)
            asset_files.append({"url": furl, "stored": stored})
            total_bytes += len(data)
            css_text = css_text.replace(
                furl,
                url_for("public.site_custom_font_asset", asset=stored, _external=False),
            )
    except Exception as e:  # noqa: BLE001
        # Roll back any partially-saved binaries before bailing.
        for af in asset_files:
            _delete_upload(af["stored"])
        flash(f"Couldn't download a font file: {e}", "error")
        return redirect(url_for("main.frontend_fonts_icons"))

    # Persist the rewritten CSS as the CustomFont's primary stored file.
    css_stored = f"{uuid.uuid4().hex}.css"
    with open(os.path.join(upload_dir, css_stored), "w", encoding="utf-8") as f:
        f.write(css_text)
    total_bytes += len(css_text.encode("utf-8"))

    cf = CustomFont(
        name=name, family=family, source="google",
        google_url=url,
        stored_filename=css_stored,
        asset_files_json=_json.dumps([af["stored"] for af in asset_files]),
        mime_type="text/css",
        size_bytes=total_bytes,
        uploaded_by=getattr(current_user, "id", None),
    )
    db.session.add(cf)
    db.session.commit()
    flash(f"Font '{name}' downloaded and installed locally ({len(asset_files)} file{'s' if len(asset_files) != 1 else ''}, {round(total_bytes/1024)} KB).", "success")
    return redirect(url_for("main.frontend_fonts_icons"))


@bp.route("/frontend/custom-font/<int:fid>/delete", methods=["POST"])
@admin_required
def frontend_custom_font_delete(fid):
    import json as _json
    cf = db.session.get(CustomFont, fid) or abort(404)
    _clear_font_overrides_for(fid)
    if cf.stored_filename:
        _delete_upload(cf.stored_filename)
    if cf.asset_files_json:
        try:
            for stored in _json.loads(cf.asset_files_json):
                if stored:
                    _delete_upload(stored)
        except (ValueError, TypeError):
            pass
    db.session.delete(cf)
    db.session.commit()
    flash("Font deleted", "success")
    return redirect(url_for("main.frontend_fonts_icons"))


_FONT_ASSET_EXTS = {".woff2", ".woff", ".ttf", ".otf", ".css"}


@public_bp.route("/pub/font/<int:fid>")
def public_custom_font(fid):
    """Serves the primary stored file for a CustomFont:
        - source=upload: the font binary (TTF/OTF/WOFF/WOFF2)
        - source=google: the rewritten CSS file with @font-face blocks
          referencing locally-stored binaries (served by site_custom_font_asset)
    """
    cf = db.session.get(CustomFont, fid)
    if not cf or not cf.stored_filename:
        abort(404)
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    path = os.path.join(upload_dir, cf.stored_filename)
    if not os.path.isfile(path):
        abort(404)
    mimetype = cf.mime_type or ("text/css" if cf.source == "google" else None)
    response = send_from_directory(upload_dir, cf.stored_filename, mimetype=mimetype)
    response.headers["Cache-Control"] = "public, max-age=86400"
    response.headers["Access-Control-Allow-Origin"] = "*"
    return response


@public_bp.route("/site-branding/font-asset/<asset>")
def site_custom_font_asset(asset):
    """Serves the locally-cached font binaries that Google-Fonts CustomFonts
    point at. We validate the filename extension and check that the asset
    is referenced by some CustomFont.asset_files_json so this can't be
    used to read arbitrary files out of the uploads directory."""
    import json as _json
    name = secure_filename(asset)
    if not name or os.path.splitext(name)[1].lower() not in _FONT_ASSET_EXTS:
        abort(404)
    # Confirm this filename was registered as a font asset by some CustomFont.
    rows = CustomFont.query.filter(CustomFont.asset_files_json.isnot(None)).all()
    referenced = False
    for cf in rows:
        try:
            if name in (_json.loads(cf.asset_files_json) or []):
                referenced = True
                break
        except (ValueError, TypeError):
            continue
    if not referenced:
        abort(404)
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    path = os.path.join(upload_dir, name)
    if not os.path.isfile(path):
        abort(404)
    response = send_from_directory(upload_dir, name)
    response.headers["Cache-Control"] = "public, max-age=86400"
    response.headers["Access-Control-Allow-Origin"] = "*"
    return response


@bp.route("/frontend/")
@admin_required
def frontend_dashboard():
    """Web Frontend overview tab. Same dashboard-widget pattern as the
    home dashboard: a draggable grid of section widgets, each gated by
    a ``fe_dash_show_<slug>`` user pref. Per-user order persisted in
    ``fe_dash_order_json`` and drained back into ``_fe_dashboard_order``.
    Visitor-metrics widget reuses the summary aggregator that backs the
    full /tspro/frontend/metrics page so the numbers match."""
    from . import visitor_metrics as _vm
    from . import watchtower as _wt
    from .forms_overview import form_rows
    from .frontend import THEMES

    s = _get_site_setting()
    fe_order = _fe_dashboard_order(current_user)

    # Visitor metrics use the same 30-day window as the full metrics page
    # so the numbers match. Best-effort: an empty table or a DB hiccup
    # must not 500 the overview.
    vm_window = 30
    try:
        vm_summary = _vm.summary(days=vm_window)
        vm_daily = _vm.daily_series(days=vm_window)
    except Exception:  # noqa: BLE001
        vm_summary = None
        vm_daily = []

    theme_key = s.frontend_theme or "classic"
    theme = next((t for t in THEMES if t["key"] == theme_key), {"name": theme_key})
    page_counts = {
        "published": Page.query.filter(Page.is_published.is_(True), Page.is_private.is_(False)).count(),
        "private": Page.query.filter(Page.is_private.is_(True)).count(),
        "draft": Page.query.filter(Page.is_published.is_(False), Page.is_private.is_(False)).count(),
        "unpublished_changes": Page.query.filter(Page.draft_json.isnot(None)).count(),
    }
    recent_pages = Page.query.order_by(Page.updated_at.desc()).limit(6).all()
    try:
        missing = _wt.top_missing_paths(days=30, limit=5)
        missing_total = (_wt.not_found_summary(days=30) or {}).get("total_window", 0)
    except Exception:  # noqa: BLE001
        missing, missing_total = [], 0
    nav_items = FrontendNavItem.query.order_by(FrontendNavItem.position).all()

    return render_template("frontend_dashboard.html",
                           site=s,
                           fe_dashboard_order=fe_order,
                           fe_widget_keys=FE_DASHBOARD_WIDGET_KEYS,
                           vm_window=vm_window,
                           vm_summary=vm_summary,
                           vm_daily=vm_daily,
                           theme_name=theme.get("name") or theme_key,
                           recent_pages=recent_pages,
                           page_counts=page_counts,
                           pages_count=Page.query.count(),
                           redirects_count=UrlRedirect.query.count(),
                           recent_redirects=(UrlRedirect.query
                                             .order_by(UrlRedirect.created_at.desc()).limit(5).all()),
                           missing_paths=missing,
                           missing_total=missing_total,
                           nav_items=nav_items,
                           form_rows=form_rows(s))


@bp.route("/frontend/customize", methods=["POST"])
@admin_required
def fe_dashboard_customize():
    """Save the per-user Web Frontend widget visibility toggles. Same
    shape as ``dashboard_customize`` — each checkbox value=1 → True,
    missing → False."""
    for slug in FE_DASHBOARD_WIDGET_KEYS:
        col = "fe_dash_show_" + slug.replace("fe-", "").replace("-", "_")
        setattr(current_user, col, request.form.get(col) == "1")
    current_user.fe_admin_autohide_sidebar = request.form.get("fe_admin_autohide_sidebar") == "1"
    db.session.commit()
    flash("Web Frontend overview updated", "success")
    return redirect(url_for("main.frontend_dashboard"))


@bp.route("/frontend/order", methods=["POST"])
@admin_required
def fe_dashboard_order_save():
    """JSON POST from the drag-reorder JS — same protocol as
    ``dashboard_order_save``: ``{"order": ["fe-status", …]}``. Unknown
    keys filtered, duplicates dropped; the result is stored as a JSON
    array on ``User.fe_dash_order_json``."""
    import json
    payload = request.get_json(silent=True) or {}
    order = payload.get("order") or []
    cleaned, seen = [], set()
    for key in order:
        if isinstance(key, str) and key in FE_DASHBOARD_WIDGET_KEYS and key not in seen:
            cleaned.append(key); seen.add(key)
    current_user.fe_dash_order_json = json.dumps(cleaned)
    db.session.commit()
    return jsonify(ok=True, order=cleaned)


@bp.route("/frontend/branding")
@admin_required
def frontend_branding():
    s = _get_site_setting()
    return render_template("frontend_branding.html", site=s)


@bp.route("/frontend/fonts-icons")
@admin_required
def frontend_fonts_icons():
    s = _get_site_setting()
    custom_icons = CustomIcon.query.order_by(CustomIcon.created_at.desc()).all()
    custom_fonts = CustomFont.query.order_by(CustomFont.created_at.desc()).all()
    return render_template("frontend_fonts_icons.html",
                           site=s, custom_icons=custom_icons, custom_fonts=custom_fonts)


@bp.route("/frontend/forms")
@admin_required
def frontend_forms():
    """Every form, built in and your own, as cards or a list; each opens
    its settings, where the selector menu moves between forms."""
    from .content_index import form_groups
    s = _get_site_setting()
    return render_template("frontend_content_index.html", site=s, kind="form",
                           groups=form_groups(s))


# Routes/slugs we refuse to let a CustomForm claim. Mirrors the same
# set Page.slug uniqueness already protects against — adding a new
# top-level public route should also update this list (cheap to keep
# in sync, since the page builder already references the same names).
_RESERVED_FORM_SLUGS = {
    "tspro", "static", "auth", "login", "logout", "pub", "site-branding",
    "request-access", "contact", "siteindex", "submissionform",
    "meetings", "events", "library", "stories", "blog", "announcements",
    "page-og-image", "page-content", "frontend",
}

# Field types the form builder allows. Anything else in incoming blocks
# JSON gets coerced to "text" so a poked-with-curl payload can't store
# a renderer the public template doesn't know about.
_FORM_FIELD_TYPES = {"name", "text", "email", "phone", "textarea",
                     "select", "radio", "checkboxes", "file"}
_FORM_FIELD_TYPES_WITH_OPTIONS = {"select", "radio", "checkboxes"}
# Dropdown order for the Custom Form builder. "name" is a full-name
# field, offered first; the rest follow in a natural data-entry order.
# The built-in forms offer their own types (form_specs.SPECS).
_CUSTOM_FORM_FIELD_TYPE_ORDER = ("name", "text", "email", "phone",
                                 "textarea", "select", "radio",
                                 "checkboxes", "file")


def _name_from_label(label, existing_names=()):
    """snake_case slug from a label, used as the form-field name.
    Reserved characters and runs of underscores collapsed; appends
    ``_2``, ``_3``, … on collision against ``existing_names`` so two
    fields with identical labels don't clobber each other on submit."""
    out = []
    for ch in (label or "").lower():
        if ch.isalnum():
            out.append(ch)
        elif ch in (" ", "-", "_", "."):
            out.append("_")
    base = "".join(out).strip("_")
    while "__" in base:
        base = base.replace("__", "_")
    base = base[:60] or "field"
    if base not in existing_names:
        return base
    n = 2
    while f"{base}_{n}" in existing_names:
        n += 1
    return f"{base}_{n}"


def _parse_form_fields(form):
    """Pull the field-builder's submitted shape out of a Flask form
    object and produce the canonical blocks_json payload — a list of
    field dicts. The builder serializes its state via parallel-array
    inputs keyed by ``field_<idx>_<attr>``; this helper walks the
    indices in submission order so reorders survive the round-trip.

    Returns a Python list (caller json.dumps it onto the model).
    """
    import json as _json
    fields = []
    used_names = set()
    # The builder also posts a hidden ordering input "field_order" with
    # comma-separated indices so client-side reorders persist; fall back
    # to numeric ordering of the field_<idx>_type keys if that's absent.
    order_raw = (form.get("field_order") or "").strip()
    if order_raw:
        indices = []
        for tok in order_raw.split(","):
            tok = tok.strip()
            if tok.isdigit():
                indices.append(int(tok))
    else:
        indices = []
        for key in form.keys():
            if key.startswith("field_") and key.endswith("_type"):
                try:
                    indices.append(int(key.split("_", 2)[1]))
                except (IndexError, ValueError):
                    continue
        indices.sort()

    for idx in indices:
        ftype = (form.get(f"field_{idx}_type") or "").strip().lower()
        if ftype not in _FORM_FIELD_TYPES:
            ftype = "text"
        label = (form.get(f"field_{idx}_label") or "").strip()[:200]
        if not label:
            continue
        # Name: prefer the user-supplied value, fall back to derived
        # from label, fall back to ``field_<idx>`` so we never lose
        # the column on submit.
        manual_name = (form.get(f"field_{idx}_name") or "").strip()[:80]
        if manual_name:
            name = manual_name.lower().replace(" ", "_")
            # Ensure uniqueness even when the operator manually typed
            # a colliding name — quietly suffix.
            if name in used_names:
                n = 2
                while f"{name}_{n}" in used_names:
                    n += 1
                name = f"{name}_{n}"
        else:
            name = _name_from_label(label, used_names)
        used_names.add(name)
        placeholder = (form.get(f"field_{idx}_placeholder") or "").strip()[:200]
        # Help-text ceiling is generous (2000 chars) so the checkboxes
        # variant's markdown body has room. Non-checkbox inputs cap at
        # maxlength=500 client-side; this server cap kicks in only for
        # the multi-line checkboxes variant and as a hard upper bound
        # against curl-crafted payloads.
        helptext = (form.get(f"field_{idx}_help") or "").strip()[:2000]
        required = (form.get(f"field_{idx}_required") == "1")
        block = {
            "id": f"f-{idx}",
            "type": ftype,
            "name": name,
            "label": label,
            "required": required,
        }
        if placeholder:
            block["placeholder"] = placeholder
        if helptext:
            block["help"] = helptext
        if ftype in _FORM_FIELD_TYPES_WITH_OPTIONS:
            opts_raw = form.get(f"field_{idx}_options") or ""
            opts = [o.strip()[:200] for o in opts_raw.splitlines() if o.strip()]
            block["options"] = opts[:50]  # hard ceiling per field
        if ftype == "file":
            # Accepted file types — comma-separated list of MIME
            # types or extensions (e.g. ``.pdf,.doc,image/*``). The
            # HTML5 ``accept`` attribute drives client-side picker
            # filtering; the server-side handler enforces the same
            # list on submit so a tampered POST can't smuggle a
            # disallowed type through.
            accept = (form.get(f"field_{idx}_accept") or "").strip()[:500]
            if accept:
                block["accept"] = accept
        fields.append(block)

    return fields


def _load_form_fields(cf):
    """Decode CustomForm.blocks_json into a list of field dicts (or
    empty list when unset / malformed). Trust nothing — strip any
    field whose ``type`` isn't in the allowlist, in case a downgrade
    rolled the schema back through this row."""
    return _decode_blocks_json(cf.blocks_json or "")


def _decode_blocks_json(raw):
    """Shared blocks_json → field-list decoder. Reused by CustomForm
    and the three built-in module forms whose blocks_json columns
    live on SiteSetting."""
    import json as _json
    if not raw:
        return []
    try:
        data = _json.loads(raw)
    except (ValueError, TypeError):
        return []
    if not isinstance(data, list):
        return []
    out = []
    for entry in data:
        if not isinstance(entry, dict):
            continue
        if entry.get("type") not in _FORM_FIELD_TYPES:
            continue
        out.append(entry)
    return out


_MODULE_FORM_DEFAULT_SLUGS = {
    "submission_form_slug": "submissionform",
    "story_form_slug": "storyform",
    "contact_form_slug": "contact",
}


def _normalise_module_form_slug(raw, exclude_attr=None):
    """Sanitise a user-typed module-form slug and reject it when it
    would collide with another reserved or already-claimed slug.

    Returns the cleaned slug (lowercase, ``[a-z0-9-]`` only) or
    None when blank / rejected. Collisions are flashed via Flask's
    flash so the admin sees why the value didn't save, but the
    rest of the settings still persist.

    Saving the canonical built-in slug for the same column (e.g.
    typing ``submissionform`` into the Announcements/Events form's
    URL field) round-trips to None, so the DB doesn't accumulate
    redundant overrides — the built-in route handles those paths
    natively and the catch-all only kicks in for *different*
    slugs.

    ``exclude_attr`` names the SiteSetting column the caller is
    saving into so we don't conflict against the very value we're
    about to overwrite — e.g. saving ``submission_form_slug`` =
    ``story-submit`` shouldn't reject itself just because it
    previously held the same value."""
    # Blank keeps the built-in address. (_slugify_form_title turns an
    # empty string into "form", so check before calling it.)
    if not (raw or "").strip():
        return None
    cleaned = _slugify_form_title((raw or "").strip().lower())
    if not cleaned:
        return None
    # The canonical default round-trips to None — no alias needed,
    # the built-in route serves that path natively.
    if cleaned == _MODULE_FORM_DEFAULT_SLUGS.get(exclude_attr):
        return None
    # Reserved against the rest of the routing table.
    if cleaned in _RESERVED_FORM_SLUGS:
        flash(f"'{cleaned}' is a reserved URL — slug unchanged.", "danger")
        return _peek_existing_module_form_slug(exclude_attr)
    # Conflict against existing Pages / CustomForms.
    if Page.query.filter_by(slug=cleaned).first():
        flash(f"'{cleaned}' is taken by a Page — slug unchanged.", "danger")
        return _peek_existing_module_form_slug(exclude_attr)
    if CustomForm.query.filter_by(slug=cleaned).first():
        flash(f"'{cleaned}' is taken by a custom form — slug unchanged.", "danger")
        return _peek_existing_module_form_slug(exclude_attr)
    # Conflict against the OTHER module-form slugs. (Skipping the
    # one we're about to overwrite ourselves via ``exclude_attr``.)
    s = _get_site_setting()
    for attr in ("submission_form_slug", "story_form_slug", "contact_form_slug"):
        if attr == exclude_attr:
            continue
        if (getattr(s, attr, None) or "").strip().lower() == cleaned:
            flash(f"'{cleaned}' is taken by another module form — slug unchanged.", "danger")
            return _peek_existing_module_form_slug(exclude_attr)
    return cleaned


def _peek_existing_module_form_slug(attr):
    """Return the previously-stored value of a module-form slug
    column so the conflict-guard helper can restore it when the new
    value is rejected."""
    if not attr:
        return None
    try:
        s = _get_site_setting()
        return getattr(s, attr, None) or None
    except Exception:  # noqa: BLE001
        return None


def _slugify_form_title(title):
    """Lowercase + hyphen-separated slug from a title. Strips characters
    outside ``[a-z0-9-]`` and collapses runs of dashes. Mirrors the
    slug derivation Pages already uses so the two namespaces feel
    consistent — this is the slug an operator gets if they leave the
    slug field blank on create."""
    out = []
    for ch in (title or "").lower():
        if ch.isalnum():
            out.append(ch)
        elif ch in (" ", "-", "_"):
            out.append("-")
    s = "".join(out).strip("-")
    while "--" in s:
        s = s.replace("--", "-")
    return s[:120] or "form"


@bp.route("/frontend/forms/custom/new", methods=["POST"])
@admin_required
def frontend_custom_form_new():
    """Create a CustomForm stub with placeholder title + slug and drop
    the operator straight onto its edit page. The previous variant
    asked for title + slug inline on the index — the new flow gives
    the builder a single zero-input "+ Add form" button and treats
    naming + URL as the first thing to do on the edit page, alongside
    field building.

    The stub starts disabled so the placeholder URL doesn't get
    surfaced to the public before the operator has filled in fields.
    Slug is auto-suffixed (``untitled-form``, ``untitled-form-2``, …)
    so two quick clicks don't collide on the slug uniqueness index."""
    base_slug = "untitled-form"
    slug = base_slug
    suffix = 2
    while CustomForm.query.filter_by(slug=slug).first():
        slug = f"{base_slug}-{suffix}"
        suffix += 1
    title = "Untitled form" if slug == base_slug else f"Untitled form {suffix - 1}"
    cf = CustomForm(slug=slug, title=title, enabled=False)
    db.session.add(cf)
    db.session.commit()
    return redirect(url_for("main.frontend_custom_form_edit", form_id=cf.id))


@bp.route("/frontend/forms/custom/<int:form_id>/edit", methods=["GET", "POST"])
@admin_required
def frontend_custom_form_edit(form_id):
    """A custom form's settings, in the shared form studio
    (frontend_form_studio.html): fields, page, delivery, look, sharing
    and who can see its inbox."""
    cf = db.session.get(CustomForm, form_id) or abort(404)
    if request.method == "POST":
        cf.title = (request.form.get("title") or cf.title).strip()
        new_slug = _slugify_form_title((request.form.get("slug") or cf.slug).strip().lower())
        if new_slug != cf.slug:
            # Re-run conflict guard on slug change.
            if (new_slug in _RESERVED_FORM_SLUGS
                    or Page.query.filter_by(slug=new_slug).first()
                    or CustomForm.query.filter(CustomForm.slug == new_slug,
                                                CustomForm.id != cf.id).first()):
                flash(f"'{new_slug}' is taken or reserved — slug unchanged.", "danger")
            else:
                cf.slug = new_slug
        cf.description = (request.form.get("description") or "").strip() or None
        cf.recipients_csv = (request.form.get("recipients_csv") or "").strip() or None
        cf.redirect_url = (request.form.get("redirect_url") or "").strip() or None
        cf.thank_you_message = (request.form.get("thank_you_message") or "").strip() or None
        cf.enabled = request.form.get("enabled") == "1"
        # Per-form submission access for non-admin roles. Admins always
        # qualify, so they're not a checkbox option; only valid non-admin
        # roles are stored.
        if "submission_roles_present" in request.form or "submission_roles" in request.form:
            _picked = set(request.form.getlist("submission_roles"))
            _allowed = [r for r in ("editor", "intergroup_member", "viewer") if r in _picked]
            cf.submission_roles_csv = ",".join(_allowed) or None
        # Optional per-form dynamic background. Same picker macro + save
        # path the page / site surfaces use: a normalised base key plus
        # the bundled overlay/colour/knob config JSON. Tampered values
        # collapse to None via the dynbg normalisers.
        from . import dynbg as _dynbg
        cf.bg_dynamic_key = _dynbg.normalize(request.form.get("bg_dynamic_key")) or None
        cf.bg_dynbg_config_json = _dynbg_config_from_form(request.form, "bg_dynbg_config_json")
        # Open Graph / link-preview image. Clear or replace the per-form
        # image; when unset the public page falls back to the frontend OG
        # image. Same upload + retired-asset cleanup the page editor uses.
        if request.form.get("clear_og_image") == "1":
            _old_og = cf.og_image_filename
            cf.og_image_filename = None
            _cleanup_retired_asset(_old_og)
        _og_upload = request.files.get("og_image")
        if _og_upload and _og_upload.filename:
            _old_og = cf.og_image_filename
            _stored_og, _ = _save_upload(_og_upload)
            cf.og_image_filename = _stored_og
            if _old_og and _old_og != _stored_og:
                _cleanup_retired_asset(_old_og)
        # Field builder payload — the page's JS serialises into
        # ``field_<idx>_<attr>`` inputs + a ``field_order`` index list.
        # We always rebuild blocks_json from the incoming form so an
        # empty builder cleanly clears the previous fields.
        import json as _json
        fields = _parse_form_fields(request.form)
        cf.blocks_json = _json.dumps(fields) if fields else None
        db.session.commit()
        flash("Form saved", "success")
        return redirect(url_for("main.frontend_custom_form_edit", form_id=cf.id))
    return render_template("frontend_form_studio.html", site=_get_site_setting(),
                           cf=cf, fs=_form_studio_ctx("custom", cf))


def _summarise_form_submission(sub):
    """Build a per-row preview dict for the Form Submissions list.

    Walks the parent CustomForm's blocks_json to find the right fields
    by type + name heuristics (rather than guessing from the payload
    alone, which has snake_case field-names not labels). Returns:

      display_name — best guess at the submitter (name-type fields,
                     then email local-part, then "Anonymous"). Drives
                     the row's avatar initial + bold title.
      email        — the first email-field value, when present;
                     surfaces as a click-to-mail mailto link.
      phone        — first phone-field value, used as secondary contact.
      headline     — a short snippet from a subject / message / textarea
                     field. Long values are trimmed to ~140 chars.
      field_count  — how many fields the submitter actually answered
                     (non-empty values), used for the "N fields" badge.
      file_count   — number of file attachments (drives the paperclip
                     pill).
    """
    import json as _json
    try:
        payload = _json.loads(sub.payload_json or "{}")
    except (ValueError, TypeError):
        payload = {}
    fvals = payload.get("fields") or {}
    files = payload.get("files") or {}

    cf = sub.form
    blocks = []
    if cf and cf.blocks_json:
        try:
            blocks = _json.loads(cf.blocks_json)
        except (ValueError, TypeError):
            blocks = []
    if not isinstance(blocks, list):
        blocks = []

    # Heuristic match on the field NAME (which is auto-derived from
    # the operator's label via _name_from_label, so "Your Name" →
    # "your_name", "Full name" → "full_name", etc.). Compose a list of
    # name substrings to look for in priority order.
    NAME_HINTS = ("full_name", "your_name", "submitter_name", "name", "contact_name")
    PHONE_HINTS = ("phone", "tel", "mobile")
    SUBJECT_HINTS = ("subject", "title", "topic")
    BODY_HINTS = ("message", "comments", "body", "details", "description", "notes")

    def _first_by(types=None, name_hints=()):
        """First field in declared order whose type is in ``types`` (when set)
        and whose name CONTAINS one of ``name_hints`` (when set). Returns
        the (block, value) pair, or (None, None)."""
        for block in blocks:
            if not isinstance(block, dict):
                continue
            bn = (block.get("name") or "").lower()
            if not bn:
                continue
            if types and block.get("type") not in types:
                continue
            if name_hints and not any(h in bn for h in name_hints):
                continue
            val = fvals.get(bn)
            if val:
                return block, val
        return None, None

    # display_name resolution order:
    # 1. a composite "name" field (first+last, stored joined) — the most
    #    authoritative submitter name when the operator added one
    # 2. text field with "name" in the slug
    # 3. local part of any email field
    # 4. "Anonymous"
    _, name_val = _first_by(types={"name"})
    if not name_val:
        _, name_val = _first_by(types={"text"}, name_hints=NAME_HINTS)
    _, email_val = _first_by(types={"email"})
    _, phone_val = _first_by(types={"text", "phone"}, name_hints=PHONE_HINTS)

    if name_val:
        display_name = str(name_val).strip()
    elif email_val:
        display_name = str(email_val).split("@", 1)[0]
    else:
        display_name = "Anonymous"

    # headline: prefer subject-like field, then textarea body-like field,
    # then any textarea.
    _, headline = _first_by(types={"text", "textarea"}, name_hints=SUBJECT_HINTS)
    if not headline:
        _, headline = _first_by(types={"textarea"}, name_hints=BODY_HINTS)
    if not headline:
        _, headline = _first_by(types={"textarea"})
    if headline:
        headline = str(headline).strip().replace("\n", " ")
        if len(headline) > 140:
            headline = headline[:137].rstrip() + "…"

    # Field count: count non-empty payload values, including
    # checkbox arrays (one entry is "answered", empty arrays aren't).
    answered = 0
    for v in fvals.values():
        if v is None:
            continue
        if isinstance(v, (list, tuple)):
            if v: answered += 1
        elif str(v).strip():
            answered += 1

    return {
        "display_name": display_name,
        "email": str(email_val).strip() if email_val else None,
        "phone": str(phone_val).strip() if phone_val else None,
        "headline": headline,
        "field_count": answered,
        "file_count": len(files),
    }


def _accessible_forms(user):
    """CustomForms whose submissions ``user`` may manage, by title. Admins
    → every form; other roles → only forms whose ``submission_roles_csv``
    grants their role. Mirrors the sidebar "Forms" list."""
    forms = CustomForm.query.order_by(CustomForm.title).all()
    if user.is_admin():
        return forms
    return [f for f in forms if user.role in f.submission_role_set()]


def _form_access_or_403(form):
    """Abort 403 unless the current user may manage ``form``'s submissions."""
    if not form or not current_user.can_access_form_submissions(form):
        abort(403)


def _submission_payload(sub):
    import json as _json
    try:
        data = _json.loads(sub.payload_json or "{}")
    except (ValueError, TypeError):
        data = {}
    return {"fields": data.get("fields") or {}, "files": data.get("files") or {}}


def _submission_text(payload):
    """Every answer in a submission as one lowercase string, for search."""
    parts = []
    for v in (payload.get("fields") or {}).values():
        parts.extend(v if isinstance(v, list) else [v])
    return " ".join(str(p) for p in parts if p is not None).lower()


@bp.route("/frontend/forms/submissions")
@login_required
def frontend_form_submissions():
    """A form's submissions in the File Browser layout: search over the
    answers (live), Inbox / New / Archived with counts, sort, List or
    Grid, bulk actions, and the CSV download. Access is per form: admins
    see every form, other roles the forms whose ``submission_roles_csv``
    grants their role. Scoped to one form (``?form=<id>``); a missing or
    inaccessible id lands on the first form the user can reach. Each
    submission opens on its own page."""
    accessible = _accessible_forms(current_user)
    if not accessible:
        abort(403)
    show = (request.args.get("show") or ("archived" if request.args.get("archived") == "1" else "inbox")).strip()
    if show not in ("inbox", "new", "archived"):
        show = "inbox"
    form_id_raw = (request.args.get("form") or "").strip()
    form_id = int(form_id_raw) if form_id_raw.isdigit() else None
    cf = next((f for f in accessible if f.id == form_id), None)
    if cf is None:
        return redirect(url_for("main.frontend_form_submissions", form=accessible[0].id,
                                show=show if show != "inbox" else None))
    sort = (request.args.get("sort") or request.cookies.get("view-subs-sort") or "received_desc").strip()
    view = request.args.get("view") or request.cookies.get("view-subs") or "list"
    view = "grid" if view == "grid" else "list"
    q_text = (request.args.get("q") or "").strip()

    rows = (FormSubmission.query.filter_by(form_id=cf.id)
            .order_by(FormSubmission.created_at.desc(), FormSubmission.id.desc()).all())
    payloads = {sub.id: _submission_payload(sub) for sub in rows}
    if q_text:
        needle = q_text.lower()
        rows = [r for r in rows if needle in _submission_text(payloads[r.id]) or needle in (r.ip or "")]

    def in_show(r, k):
        if k == "archived":
            return r.is_archived
        if k == "new":
            return not r.is_archived and not r.is_seen
        return not r.is_archived
    show_counts = {k: sum(1 for r in rows if in_show(r, k)) for k in ("inbox", "new", "archived")}
    submissions = [r for r in rows if in_show(r, show)]
    previews = {sub.id: _summarise_form_submission(sub) for sub in submissions}
    if sort == "received_asc":
        submissions.reverse()
    elif sort in ("name_asc", "name_desc"):
        submissions.sort(key=lambda r: (previews[r.id].get("display_name") or "").lower(),
                         reverse=sort == "name_desc")
    else:
        sort = "received_desc"
    resp = current_app.make_response(render_template(
        "frontend_form_submissions.html", submissions=submissions, previews=previews,
        forms=accessible, selected_form=cf, selected_form_id=cf.id, show=show,
        sort=sort, view=view, q=q_text, show_counts=show_counts,
        can_edit_form=current_user.is_admin()))
    resp.set_cookie("view-subs", view, max_age=60*60*24*365, samesite="Lax")
    resp.set_cookie("view-subs-sort", sort, max_age=60*60*24*365, samesite="Lax")
    return resp


@bp.route("/frontend/forms/submissions/<int:sub_id>")
@login_required
def frontend_form_submission_detail(sub_id):
    """One submission on its own page: each answer under the field label
    from the form's blocks_json (the labels are what the operator wrote;
    the submitter never saw the raw field names). Opening it marks it
    seen, which clears it from the form's "new" count."""
    sub = db.session.get(FormSubmission, sub_id) or abort(404)
    cf = sub.form
    _form_access_or_403(cf)
    if not sub.is_seen:
        sub.is_seen = True
        sub.seen_at = datetime.utcnow()
        db.session.commit()
    fields = _load_form_fields(cf) if cf else []
    label_for = {f["name"]: f["label"] for f in fields if isinstance(f, dict) and "name" in f}
    payload = _submission_payload(sub)
    summary = _summarise_form_submission(sub) if cf else None
    return render_template("frontend_form_submission_detail.html",
                           sub=sub, cf=cf, fields=fields,
                           payload=payload, label_for=label_for,
                           summary=summary)


def _submission_back(sub_id, form_id, leave=False):
    """Where a submission action returns: the page it came from, except
    the submission's own page when the action means leaving it
    (``leave``: deleted, or marked unread, which opening would undo)."""
    ref = _safe_referrer()
    on_page = bool(ref and re.search(r"/frontend/forms/submissions/%d(?:[/?#]|$)" % sub_id, ref))
    if ref and not (leave and on_page):
        return redirect(ref)
    return redirect(url_for("main.frontend_form_submissions", form=form_id))


@bp.route("/frontend/forms/submissions/<int:sub_id>/delete", methods=["POST"])
@login_required
def frontend_form_submission_delete(sub_id):
    sub = db.session.get(FormSubmission, sub_id) or abort(404)
    _form_access_or_403(sub.form)
    form_id = sub.form_id
    db.session.delete(sub)
    db.session.commit()
    flash("Submission deleted.", "success")
    return _submission_back(sub_id, form_id, leave=True)


@bp.route("/frontend/forms/submissions/<int:sub_id>/archive", methods=["POST"])
@login_required
def frontend_form_submission_archive(sub_id):
    """Archive (or, with ``target=0``, restore) one submission."""
    sub = db.session.get(FormSubmission, sub_id) or abort(404)
    _form_access_or_403(sub.form)
    restore = request.form.get("target") == "0"
    sub.is_archived = not restore
    sub.archived_at = None if restore else datetime.utcnow()
    db.session.commit()
    flash("Submission restored." if restore else "Submission archived.", "success")
    return _submission_back(sub_id, sub.form_id)


@bp.route("/frontend/forms/submissions/<int:sub_id>/seen", methods=["POST"])
@login_required
def frontend_form_submission_seen(sub_id):
    """Mark one submission read (seen) or, with ``target=0``, unread."""
    sub = db.session.get(FormSubmission, sub_id) or abort(404)
    _form_access_or_403(sub.form)
    unread = request.form.get("target") == "0"
    sub.is_seen = not unread
    sub.seen_at = None if unread else datetime.utcnow()
    db.session.commit()
    return _submission_back(sub_id, sub.form_id, leave=unread)


@bp.route("/frontend/forms/submissions/bulk", methods=["POST"])
@login_required
def frontend_form_submissions_bulk():
    """Archive, restore, mark read or unread, or delete the ticked
    submissions. Rows on a form the user can't manage are skipped, so a
    crafted POST can't reach another form's submissions."""
    action = request.form.get("action")
    ids = [int(i) for i in request.form.getlist("ids") if str(i).isdigit()]
    subs = [s for s in (FormSubmission.query.filter(FormSubmission.id.in_(ids)).all() if ids else [])
            if current_user.can_access_form_submissions(s.form)]
    now = datetime.utcnow()
    for sub in subs:
        if action == "archive":
            sub.is_archived, sub.archived_at = True, now
        elif action == "restore":
            sub.is_archived, sub.archived_at = False, None
        elif action == "read":
            sub.is_seen, sub.seen_at = True, now
        elif action == "unread":
            sub.is_seen, sub.seen_at = False, None
        elif action == "delete":
            db.session.delete(sub)
    db.session.commit()
    verb = {"archive": "Archived", "restore": "Restored", "read": "Marked read",
            "unread": "Marked unread", "delete": "Deleted"}.get(action)
    if verb and subs:
        flash(f"{verb}: {len(subs)} submission{'' if len(subs) == 1 else 's'}.", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_form_submissions"))


def _csv_cell(value):
    """Neutralise spreadsheet formula injection in CSV exports: a cell
    beginning with =, +, -, @ (or a stray tab/CR) executes as a formula
    when the file is opened in Excel/Sheets, so visitor-supplied text
    gets a leading apostrophe (rendered as literal text, formula dead)."""
    s = "" if value is None else str(value)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


@bp.route("/frontend/forms/submissions/export.csv")
@login_required
def frontend_form_submissions_csv():
    """Download one form's submissions as CSV. Columns are the form's
    fields (by label), in builder order, preceded by Submitted + IP.
    Respects the active/archived tab so the export matches the view.
    Available to any role that may manage the form's submissions."""
    import csv as _csv
    import json as _json
    from io import StringIO
    from datetime import timezone as _tz
    from flask import make_response
    from .timezone import site_timezone
    form_id_raw = (request.args.get("form") or "").strip()
    if not form_id_raw.isdigit():
        flash("Pick a form from the dropdown before exporting to CSV.", "danger")
        return redirect(url_for("main.frontend_form_submissions"))
    cf = db.session.get(CustomForm, int(form_id_raw)) or abort(404)
    _form_access_or_403(cf)
    show_archived = request.args.get("archived") == "1"
    subs = (FormSubmission.query
            .filter_by(form_id=cf.id, is_archived=show_archived)
            .order_by(FormSubmission.created_at.desc())
            .all())
    fields = _load_form_fields(cf)

    zone = site_timezone(_get_site_setting())
    def _local(dt):
        if not dt:
            return ""
        return dt.replace(tzinfo=_tz.utc).astimezone(zone).strftime("%Y-%m-%d %H:%M %Z")

    buf = StringIO()
    w = _csv.writer(buf)
    w.writerow(["Submitted", "IP"] + [f.get("label") or f.get("name") for f in fields])
    for s in subs:
        try:
            payload = _json.loads(s.payload_json or "{}")
        except (ValueError, TypeError):
            payload = {}
        fvals = payload.get("fields") or {}
        files = payload.get("files") or {}
        row = [_local(s.created_at), s.ip or ""]
        for f in fields:
            name, ftype = f.get("name"), f.get("type")
            if ftype == "file":
                info = files.get(name) or {}
                row.append(_csv_cell(info.get("original") or ""))
            else:
                v = fvals.get(name)
                if isinstance(v, (list, tuple)):
                    v = "; ".join(str(x) for x in v)
                row.append(_csv_cell(v))
        w.writerow(row)

    resp = make_response(buf.getvalue())
    resp.headers["Content-Type"] = "text/csv; charset=utf-8"
    suffix = "-archived" if show_archived else ""
    filename = f"{cf.slug}-submissions{suffix}-{datetime.utcnow():%Y%m%d}.csv"
    resp.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.route("/frontend/forms/custom/<int:form_id>/delete", methods=["POST"])
@admin_required
def frontend_custom_form_delete(form_id):
    cf = db.session.get(CustomForm, form_id) or abort(404)
    title = cf.title
    db.session.delete(cf)
    db.session.commit()
    flash(f"Form '{title}' deleted.", "success")
    return redirect(url_for("main.frontend_forms"))


@bp.route("/frontend/forms/custom/<int:form_id>/toggle", methods=["POST"])
@admin_required
def frontend_custom_form_toggle(form_id):
    """Inline enable/disable switch for a custom form on the Forms list.
    JSON in / JSON out so the per-row toggle can fire-and-forget — mirrors
    ``frontend_form_toggle`` for the registered built-in forms."""
    cf = db.session.get(CustomForm, form_id) or abort(404)
    payload = request.get_json(silent=True) or {}
    cf.enabled = bool(payload.get("enabled"))
    db.session.commit()
    return jsonify(id=cf.id, enabled=cf.enabled)


@bp.route("/frontend/forms/custom/bulk-delete", methods=["POST"])
@admin_required
def frontend_custom_forms_bulk_delete():
    """Delete several custom forms at once (the multi-select on the Forms
    page). Each form's submissions cascade away via the CustomForm →
    FormSubmission ``delete-orphan`` relationship, same as the single
    delete. Ids that no longer exist are simply skipped."""
    ids = set(request.form.getlist("form_ids", type=int))
    if not ids:
        flash("Pick at least one form to delete.", "danger")
        return redirect(url_for("main.frontend_forms"))
    forms = CustomForm.query.filter(CustomForm.id.in_(ids)).all()
    deleted = 0
    for cf in forms:
        db.session.delete(cf)
        deleted += 1
    db.session.commit()
    if deleted:
        flash(f"Deleted {deleted} form{'' if deleted == 1 else 's'}.", "success")
    else:
        flash("No matching forms found.", "warning")
    return redirect(url_for("main.frontend_forms"))


@bp.route("/frontend/forms/<key>/toggle", methods=["POST"])
@admin_required
def frontend_form_toggle(key):
    """Inline enable/disable toggle for a registered form. Posts JSON
    in / returns JSON out so the Forms admin's per-row switch can
    fire-and-forget. The form's registry entry must declare an
    ``enabled_setting`` column for this to be meaningful — without
    one we 404 since there's nothing to flip."""
    from .forms_registry import form_by_key
    entry = form_by_key(key)
    if entry is None or not entry.get("enabled_setting"):
        abort(404)
    payload = request.get_json(silent=True) or {}
    s = _get_site_setting()
    enabled = bool(payload.get("enabled"))
    setattr(s, entry["enabled_setting"], enabled)
    db.session.commit()
    return jsonify(key=key, enabled=enabled)



# ---------------------------------------------------------------------------
# Form studio: one settings page shape for every public form
# (frontend_form_studio.html). _form_studio_ctx describes a form for it.
# ---------------------------------------------------------------------------
_BUILTIN_FORM_STUDIO = {
    "submission": dict(
        name="Announcements/Events form", prefix="submission_form",
        action="main.frontend_form_submission", public="frontend.submission_form",
        slug_field="submission_form_slug", default_slug="submissionform",
        enabled_field="submission_form_enabled", to_field="submission_to",
        submit_field="submission_form_submit_label", submit_default="Submit for review",
        success_field="submission_form_success_message",
        success_default="Thank you: your submission was received and will be reviewed before publishing.",
        heading_default="Submit an event or announcement",
        subheading_default="Fill out the form below and an admin will review your submission before publishing it.",
        template_anchor="submission_form", template_label="Submission form", template_name="Submission form",
        template_shared="the Story form and every custom form",
        about="Visitors send events and announcements; each waits for review on Announcements & Events."),
    "story": dict(
        name="Story form", prefix="story_form",
        action="main.frontend_form_story", public="frontend.story_submission_form",
        slug_field="story_form_slug", default_slug="storyform",
        enabled_field="story_form_enabled", to_field="story_form_to",
        submit_field="story_form_submit_label", submit_default="Submit your story",
        success_field="story_form_success_message",
        success_default="Thank you for sharing your story. It will be reviewed before it is published.",
        heading_default="Share your story", subheading_default="",
        template_anchor="submission_form", template_label="Submission form", template_name="Submission form",
        template_shared="the Announcements/Events form and every custom form",
        about="Visitors send recovery stories; each waits as a draft on Stories."),
    "contact": dict(
        name="Contact form", prefix="contact_form",
        action="main.frontend_form_contact", public="frontend.contact",
        slug_field="contact_form_slug", default_slug="contact",
        enabled_field="contact_form_enabled", to_field="contact_form_to",
        submit_field="contact_form_submit_label", submit_default="Send message",
        success_field="contact_form_success_message",
        success_default="Thanks: your message has been sent. We'll be in touch shortly.",
        heading_default="Get in touch",
        subheading_default="Send the public information committee a note. Replies come straight to your email.",
        template_anchor="contact", template_label="Contact", template_name="Contact",
        template_shared="",
        about="Visitors send the public information committee a message by email; each is also kept in the Contact Form inbox."),
    "recovery_contacts": dict(
        name="Recovery Contacts form", prefix="recovery_contacts",
        action="main.frontend_form_recovery_contacts", public="frontend.recovery_contacts",
        slug_field=None, default_slug="contactlist",
        enabled_field="recovery_contacts_enabled", to_field="recovery_contacts_to",
        submit_field="recovery_contacts_submit_label", submit_default="Add me to the list",
        success_field="recovery_contacts_success_message",
        success_default="Thanks! Your entry will show once an admin approves it.",
        heading_default="Recovery contacts", subheading_default="",
        template_anchor="recovery_contacts", template_label="Recovery Contacts",
        template_name="Recovery Contacts", template_shared="",
        about="A public phone and email list members add themselves to; entries show once approved on Recovery Contacts."),
}


def _picker_pages(current_id):
    """Every page for the page editor's selector: the homepage, then
    published, private and draft pages (_item_picker.html)."""
    s = _get_site_setting()
    hp = s.homepage_page_id
    def item(p):
        return {"href": url_for("main.frontend_page_edit", page_id=p.id), "label": p.title or "Untitled",
                "sub": "/" if p.id == hp else "/" + (p.slug or ""), "active": p.id == current_id, "off": False}
    pages = Page.query.order_by(Page.title.asc()).all()
    rest = [p for p in pages if p.id != hp]
    return [
        ("Homepage", [item(p) for p in pages if p.id == hp]),
        ("Published", [item(p) for p in rest if p.is_published and not p.is_private]),
        ("Private", [item(p) for p in rest if p.is_published and p.is_private]),
        ("Drafts", [item(p) for p in rest if not p.is_published]),
    ]


def _picker_popups(current_id):
    """Every popup for the popup editor's selector."""
    from .models import Popup
    return [("", [{"href": url_for("main.frontend_popup_edit", popup_id=p.id), "label": p.title or "Untitled",
                   "sub": "#" + (p.name or "") + ("" if p.is_enabled else " · off"),
                   "active": p.id == current_id, "off": not p.is_enabled}
                  for p in Popup.query.order_by(Popup.title.asc()).all()])]


def _picker_forms(current_key):
    """Every form for a form page's selector: built in, then your own.
    ``current_key`` is a built-in key or ``custom-<id>``."""
    from .forms_overview import form_rows
    rows = form_rows(_get_site_setting())
    def item(r):
        waiting = f" · {r['count']} {r.get('count_label') or 'new'}" if r.get("count") else ""
        return {"href": r["settings_url"], "label": r["name"],
                "sub": (r.get("public_url") or "") + ("" if r["enabled"] else " · off") + waiting,
                "active": r["key"] == current_key, "off": not r["enabled"]}
    return [("Built in", [item(r) for r in rows if not r["custom"]]),
            ("Your forms", [item(r) for r in rows if r["custom"]])]


def _form_studio_ctx(key, cf=None):
    from markupsafe import escape
    from .forms_overview import form_rows
    from .form_specs import resolve_fields, SPECS
    s = _get_site_setting()
    rows = {r["key"]: r for r in form_rows(s)}
    if key == "custom":
        row = rows.get(f"custom-{cf.id}", {})
        fs = dict(
            key="custom", name=cf.title, prefix=None, is_custom=True,
            action=url_for("main.frontend_custom_form_edit", form_id=cf.id),
            public_path="/" + cf.slug, enabled_field="enabled", enabled=cf.enabled,
            to_field="recipients_csv", to_fallback="",
            to_note="Leave blank to only keep submissions in the inbox, with no email.",
            fields=_load_form_fields(cf), field_types=list(_CUSTOM_FORM_FIELD_TYPE_ORDER),
            fb_mode="custom", fields_note="",
            template_anchor="submission_form", template_label="Submission form", template_name="Submission form",
            template_shared="every form except Contact and Recovery Contacts",
            about="A form of your own. Its answers are kept in its inbox and, if you like, emailed.",
            inbox_url=row.get("inbox_url"), inbox_label="Open the inbox",
            inbox_about="Submissions to this form are kept in its own inbox, where they can be read, archived, deleted and exported.",
            count=row.get("count", 0), count_label="new",
            links=[], picker=_picker_forms(f"custom-{cf.id}"),
            delete_url=url_for("main.frontend_custom_form_delete", form_id=cf.id))
        session["fe_last_form"] = f"custom-{cf.id}"
        return fs
    meta = dict(_BUILTIN_FORM_STUDIO[key])
    row = rows.get(key, {})
    fs = dict(meta, key=key, is_custom=False,
              action=url_for(meta["action"]),
              public_path=row.get("public_url") or ("/" + meta["default_slug"]),
              enabled=bool(getattr(s, meta["enabled_field"], False)),
              inbox_url=row.get("inbox_url"), count=row.get("count", 0),
              count_label=row.get("count_label", "new"))
    fallback = {
        "submission": ("access_request_to", "Blank sends to the access-request address in Settings"),
        "story": ("submission_to", "Blank sends to the Announcements/Events form's addresses, then the access-request address in Settings"),
        "contact": ("pic_email", "Blank sends to the public information chair's email in Settings, then the access-request address"),
        "recovery_contacts": ("access_request_to", "Blank sends to the access-request address in Settings"),
    }[key]
    fb_value = (getattr(s, fallback[0], None) or "").strip()
    if key == "story" and not fb_value:
        fb_value = (s.access_request_to or "").strip()
    if key == "contact" and not fb_value:
        fb_value = (s.access_request_to or "").strip()
    fs["to_fallback"] = fb_value
    fs["to_note"] = fallback[1] + (f" (now <b>{escape(fb_value)}</b>)." if fb_value else ", which is empty: set one in Settings or here.")
    labels = {"submission": "Open Announcements & Events", "story": "Open Stories",
              "contact": "Open the Contact Form inbox", "recovery_contacts": "Open Recovery Contacts"}
    fs["inbox_label"] = labels[key]
    fs["inbox_about"] = {
        "submission": "Submissions wait under <b>Pending review</b> on Announcements &amp; Events, where they are edited and published.",
        "story": "Stories wait as drafts under <b>Pending review</b> on Stories, where they are edited and published.",
        "contact": "Every message is emailed and also kept in the Contact Form inbox, so nothing is lost to a spam folder.",
        "recovery_contacts": "New entries and changes wait for approval on the Recovery Contacts page.",
    }[key]
    if key in SPECS:
        spec = SPECS[key]
        fs["fields"] = resolve_fields(key, getattr(s, f"{meta['prefix']}_blocks_json", None))
        fs["fb_mode"] = spec["mode"]
        fs["field_types"] = spec.get("types", [])
        fs["fields_note"] = {
            "submission": "These fields are set by the form. Change what they say; the event fields show once a visitor picks Event.",
            "story": "These fields are set by the form. Change what they say, and whether an email address is required.",
            "contact": "Name, email and message are always on the form. Phone and subject can be removed, and fields you add arrive with the message.",
        }[key]
    else:
        fs["fb_mode"] = None
    # Menu links that open this form in its pop-up.
    links = []
    for ni in FrontendNavItem.query.filter_by(form_trigger=key).all():
        links.append({"label": ni.label or ni.line1 or "Menu item", "where": "header menu",
                      "href": url_for("main.frontend_header") + "#menu"})
    for nl in FrontendNavLink.query.filter_by(form_trigger=key).all():
        links.append({"label": nl.label or "Link", "where": "mega menu",
                      "href": url_for("main.frontend_header", item=nl.column.nav_item_id) + "#menu"})
    fs["links"] = links
    fs["picker"] = _picker_forms(key)
    session["fe_last_form"] = key
    return fs


@bp.route("/frontend/forms/submission", methods=["GET", "POST"])
@admin_required
def frontend_form_submission():
    """Settings page for the public Submission Form. GET renders the
    settings form; POST persists every column on SiteSetting that
    drives the form (toggle, copy, success message, allowed types,
    submit button label, recipients)."""
    s = _get_site_setting()
    if request.method == "POST":
        s.submission_form_enabled = request.form.get("submission_form_enabled") == "1"
        s.submission_to = (request.form.get("submission_to") or "").strip()[:500] or None
        s.submission_form_heading = (request.form.get("submission_form_heading") or "").strip()[:200] or None
        s.submission_form_subheading = (request.form.get("submission_form_subheading") or "").strip()[:500] or None
        s.submission_form_modal_heading = (request.form.get("submission_form_modal_heading") or "").strip()[:200] or None
        s.submission_form_intro = (request.form.get("submission_form_intro") or "").strip() or None
        s.submission_form_success_message = (request.form.get("submission_form_success_message") or "").strip()[:500] or None
        allowed = (request.form.get("submission_form_allowed_types") or "both").strip().lower()
        if allowed not in ("both", "announcements", "events"):
            allowed = "both"
        s.submission_form_allowed_types = allowed
        s.submission_form_submit_label = (request.form.get("submission_form_submit_label") or "").strip()[:100] or None
        s.submission_form_slug = _normalise_module_form_slug(
            request.form.get("submission_form_slug"), exclude_attr="submission_form_slug")
        # Field builder — same shape CustomForm uses. When the
        # admin hasn't touched the builder we leave the column NULL
        # so the public form falls back to its built-in defaults.
        import json as _json
        from .form_specs import normalize_fields
        if "field_order" in request.form:
            s.submission_form_blocks_json = _json.dumps(
                normalize_fields("submission", _parse_form_fields(request.form)))
        db.session.commit()
        flash("Announcements/Events form saved", "success")
        return redirect(url_for("main.frontend_form_submission"))
    return render_template("frontend_form_studio.html", site=s, fs=_form_studio_ctx("submission"))


@bp.route("/frontend/forms/story", methods=["GET", "POST"])
@admin_required
def frontend_form_story():
    """Settings page for the public Story Submission Form. Mirrors
    the Submission Form settings page — toggle, recipient list, copy
    overrides, submit button label."""
    s = _get_site_setting()
    if request.method == "POST":
        s.story_form_enabled = request.form.get("story_form_enabled") == "1"
        s.story_form_to = (request.form.get("story_form_to") or "").strip()[:500] or None
        s.story_form_heading = (request.form.get("story_form_heading") or "").strip()[:200] or None
        s.story_form_subheading = (request.form.get("story_form_subheading") or "").strip()[:500] or None
        s.story_form_intro = (request.form.get("story_form_intro") or "").strip() or None
        s.story_form_success_message = (request.form.get("story_form_success_message") or "").strip()[:500] or None
        s.story_form_submit_label = (request.form.get("story_form_submit_label") or "").strip()[:100] or None
        # The per-field wording lives in the field builder below
        # (story_form_blocks_json). The legacy story_form_*_label /
        # _placeholder / _help / _terms_* columns are read only as
        # fallbacks for installs that never saved the builder, so they
        # are left untouched here rather than blanked.
        s.story_form_slug = _normalise_module_form_slug(
            request.form.get("story_form_slug"), exclude_attr="story_form_slug")
        import json as _json
        from .form_specs import normalize_fields
        if "field_order" in request.form:
            s.story_form_blocks_json = _json.dumps(
                normalize_fields("story", _parse_form_fields(request.form)))
        db.session.commit()
        flash("Story form saved", "success")
        return redirect(url_for("main.frontend_form_story"))
    return render_template("frontend_form_studio.html", site=s, fs=_form_studio_ctx("story"))


@bp.route("/frontend/forms/contact", methods=["GET", "POST"])
@admin_required
def frontend_form_contact():
    """Settings page for the public Contact Form. GET renders the
    settings form; POST persists every column on SiteSetting that
    drives the page (toggle, recipient, copy, success message, field
    behaviour, submit-button label). Submissions themselves live on
    the dedicated Contact Form admin section so this page stays
    purely about configuration."""
    s = _get_site_setting()
    if request.method == "POST":
        s.contact_form_enabled = request.form.get("contact_form_enabled") == "1"
        s.contact_form_to = (request.form.get("contact_form_to") or "").strip()[:500] or None
        s.contact_form_success_message = (request.form.get("contact_form_success_message") or "").strip()[:500] or None
        s.contact_form_submit_label = (request.form.get("contact_form_submit_label") or "").strip()[:100] or None
        s.contact_form_slug = _normalise_module_form_slug(
            request.form.get("contact_form_slug"), exclude_attr="contact_form_slug")
        import json as _json
        from .form_specs import normalize_fields
        if "field_order" in request.form:
            s.contact_form_blocks_json = _json.dumps(
                normalize_fields("contact", _parse_form_fields(request.form)))
        # Page copy and the side panel, moved here from Page templates.
        if "contact_page_copy" in request.form:
            s.contact_form_heading = (request.form.get("contact_form_heading") or "").strip()[:200] or None
            s.contact_form_subheading = (request.form.get("contact_form_subheading") or "").strip()[:500] or None
            s.contact_form_intro = (request.form.get("contact_form_intro") or "").strip() or None
            s.contact_form_show_pic_name = request.form.get("contact_form_show_pic_name") == "1"
            s.contact_form_show_pic_email = request.form.get("contact_form_show_pic_email") == "1"
            s.contact_form_show_pic_phone = request.form.get("contact_form_show_pic_phone") == "1"
        db.session.commit()
        flash("Contact form saved", "success")
        return redirect(url_for("main.frontend_form_contact"))
    return render_template("frontend_form_studio.html", site=s, fs=_form_studio_ctx("contact"))


@bp.route("/frontend/forms/recovery-contacts", methods=["GET", "POST"])
@admin_required
def frontend_form_recovery_contacts():
    """Settings page for the public Recovery Contacts form. GET renders the
    config form; POST persists the form-mechanic recovery_contacts_*
    SiteSetting columns (visibility, admin alerts + recipient, submit-button
    label, and the success message). Page look-and-feel — heading /
    subheading / intro and container width — lives on the Templates page
    (``frontend_recovery_contacts_template_save``) next to every other page
    template, so it's intentionally NOT written here (saving this form must
    not clobber those values). The entries themselves are reviewed/approved
    on the dedicated Recovery Contacts admin section
    (``main.recovery_contacts``) — this page is configuration only."""
    s = _get_site_setting()
    if request.method == "POST":
        s.recovery_contacts_enabled = request.form.get("recovery_contacts_enabled") == "1"
        s.recovery_contacts_email_alerts = request.form.get("recovery_contacts_email_alerts") == "1"
        s.recovery_contacts_removal_alerts = request.form.get("recovery_contacts_removal_alerts") == "1"
        s.recovery_contacts_to = (request.form.get("recovery_contacts_to") or "").strip()[:500] or None
        s.recovery_contacts_submit_label = (request.form.get("recovery_contacts_submit_label") or "").strip()[:100] or None
        s.recovery_contacts_success_message = (request.form.get("recovery_contacts_success_message") or "").strip()[:500] or None
        # Page copy, moved here from Page templates.
        if "rc_page_copy" in request.form:
            s.recovery_contacts_heading = (request.form.get("recovery_contacts_heading") or "").strip()[:200] or None
            s.recovery_contacts_subheading = (request.form.get("recovery_contacts_subheading") or "").strip()[:500] or None
            s.recovery_contacts_intro = (request.form.get("recovery_contacts_intro") or "").strip() or None
        db.session.commit()
        flash("Recovery Contacts form saved", "success")
        return redirect(url_for("main.frontend_form_recovery_contacts"))
    return render_template("frontend_form_studio.html", site=s, fs=_form_studio_ctx("recovery_contacts"))


@bp.route("/frontend/contact-template/save", methods=["POST"])
@admin_required
def frontend_contact_template_save():
    """Persist the page-level configuration for the public /contact
    page: heading / subheading / Markdown intro plus the per-channel
    PIC visibility toggles. The Forms admin handles form-mechanic
    settings (recipient, fields, success message, bot protection);
    this surface is purely about how the page looks and which PIC
    channels appear in the side panel."""
    s = _get_site_setting()
    # The page copy and side panel are edited with the form now (Forms →
    # Contact form); older posts that still carry them are honored.
    if "contact_form_heading" in request.form:
        s.contact_form_heading = (request.form.get("contact_form_heading") or "").strip()[:200] or None
        s.contact_form_subheading = (request.form.get("contact_form_subheading") or "").strip()[:500] or None
        s.contact_form_intro = (request.form.get("contact_form_intro") or "").strip() or None
        s.contact_form_show_pic_name = request.form.get("contact_form_show_pic_name") == "1"
        s.contact_form_show_pic_email = request.form.get("contact_form_show_pic_email") == "1"
        s.contact_form_show_pic_phone = request.form.get("contact_form_show_pic_phone") == "1"
    # Container-width controls — mirror the events/announcements/stories
    # list endpoints. Width mode falls through to the model default on
    # an out-of-range value rather than blanking it; numeric inputs
    # clamp to the schema bounds.
    width = (request.form.get("contact_form_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.contact_form_width_mode = width
    if "contact_form_max_width" in request.form:
        try:
            max_w = int(request.form.get("contact_form_max_width") or 1160)
        except ValueError:
            max_w = 1160
        s.contact_form_max_width = max(640, min(2400, max_w))
    if "contact_form_padding_pct" in request.form:
        try:
            pad = int(request.form.get("contact_form_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.contact_form_padding_pct = max(0, min(20, pad))
    db.session.commit()
    flash("Contact page saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/recovery-contacts-template/save", methods=["POST"])
@admin_required
def frontend_recovery_contacts_template_save():
    """Persist the page-level look-and-feel for the public Recovery
    Contacts page (/contactlist): heading / subheading / Markdown intro
    plus the container-width controls. Mirrors
    ``frontend_contact_template_save`` — the Forms admin keeps the
    form-mechanic settings (visibility, alerts, recipient, submit label,
    success message, bot protection); this surface is purely about how
    the page looks, so it lives next to every other page template."""
    s = _get_site_setting()
    if "recovery_contacts_heading" in request.form:
        s.recovery_contacts_heading = (request.form.get("recovery_contacts_heading") or "").strip()[:200] or None
        s.recovery_contacts_subheading = (request.form.get("recovery_contacts_subheading") or "").strip()[:500] or None
        s.recovery_contacts_intro = (request.form.get("recovery_contacts_intro") or "").strip() or None
    # Container-width controls — same shape/bounds as the contact +
    # list endpoints. Width mode falls through to the model default on
    # an out-of-range value; numeric inputs clamp to the schema bounds.
    width = (request.form.get("recovery_contacts_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.recovery_contacts_width_mode = width
    if "recovery_contacts_max_width" in request.form:
        try:
            max_w = int(request.form.get("recovery_contacts_max_width") or 1160)
        except ValueError:
            max_w = 1160
        s.recovery_contacts_max_width = max(640, min(2400, max_w))
    if "recovery_contacts_padding_pct" in request.form:
        try:
            pad = int(request.form.get("recovery_contacts_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.recovery_contacts_padding_pct = max(0, min(20, pad))
    db.session.commit()
    flash("Recovery Contacts page saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/404")
@admin_required
def frontend_404():
    """Customize the public 404 page (heading, subheading, CTA, illustration).
    Sensible defaults render when fields are blank — see frontend/404.html."""
    s = _get_site_setting()
    return render_template("frontend_404.html", site=s)


@bp.route("/frontend/404/save", methods=["POST"])
@admin_required
def frontend_404_save():
    s = _get_site_setting()
    s.frontend_404_heading = (request.form.get("frontend_404_heading") or "").strip()[:200] or None
    s.frontend_404_subheading = (request.form.get("frontend_404_subheading") or "").strip() or None
    s.frontend_404_cta_label = (request.form.get("frontend_404_cta_label") or "").strip()[:120] or None
    s.frontend_404_cta_url = (request.form.get("frontend_404_cta_url") or "").strip()[:500] or None
    if "frontend_404_switches" in request.form:
        s.frontend_404_show_sub = request.form.get("frontend_404_show_sub") == "1"
        s.frontend_404_show_art = request.form.get("frontend_404_show_art") == "1"
        s.frontend_404_show_home = request.form.get("frontend_404_show_home") == "1"
    if request.form.get("clear_404_image") == "1":
        old = s.frontend_404_image_filename
        s.frontend_404_image_filename = None
        _cleanup_retired_asset(old)
    uploaded = request.files.get("frontend_404_image")
    if uploaded and uploaded.filename:
        old = s.frontend_404_image_filename
        stored, _original = _save_upload(uploaded)
        s.frontend_404_image_filename = stored
        if old and old != stored:
            _cleanup_retired_asset(old)
    db.session.commit()
    flash("404 page saved", "success")
    return redirect(url_for("main.frontend_404"))


@bp.route("/frontend/redirects")
@admin_required
def frontend_redirects():
    """Central redirects control panel. Two sections:

    1. **Manual redirects** (`UrlRedirect`) — admin-curated path → URL
       mappings; the public `_url_redirect_handler` (in `__init__.py`)
       walks this table on every incoming request and 301s on match.
    2. **Auto-logged slug renames** (`EntitySlugHistory`) — appended
       whenever a published post / story / blog / meeting / page slug
       changes. The detail-page routes use `(entity_type, old_slug)`
       to look up the entity and redirect to its current canonical
       URL. Editable + deletable from this panel so admins don't
       have to hop into each entity's edit page just to tweak a
       legacy URL alias.
    """
    s = _get_site_setting()
    rows = UrlRedirect.query.order_by(UrlRedirect.source_path.asc()).all()
    history = (EntitySlugHistory.query
               .order_by(EntitySlugHistory.changed_at.desc(),
                         EntitySlugHistory.id.desc())
               .all())
    # Resolve entity titles + current canonical slugs in batch so the
    # template doesn't trigger N queries inside the loop. For each
    # entity_type we collect the referenced ids, fetch them in one
    # round-trip, and stash a simple {(type, id): {title, slug}} map.
    by_type = {}
    for h in history:
        by_type.setdefault(h.entity_type, set()).add(h.entity_id)
    entity_lookup = {}
    type_models = {
        "meeting": (Meeting, "name"),
        "post":    (Post, "title"),
        "story":   (Story, "title"),
        "blog":    (BlogPost, "title"),
        "page":    (Page, "title"),
    }
    for ent_type, ids in by_type.items():
        model_label = type_models.get(ent_type)
        if not model_label:
            continue
        Model, title_attr = model_label
        rows_q = Model.query.filter(Model.id.in_(ids)).all()
        for r in rows_q:
            slug = getattr(r, "public_slug", None) or getattr(r, "slug", None)
            entity_lookup[(ent_type, r.id)] = {
                "title": getattr(r, title_attr, "") or f"#{r.id}",
                "slug":  slug,
                "url":   _history_entity_url(ent_type, r, slug),
            }
    return render_template("frontend_redirects.html", site=s,
                           redirects=rows,
                           slug_history=history,
                           entity_lookup=entity_lookup)


def _history_entity_url(ent_type, obj, slug):
    """Current public address of a renamed item; its old slug works
    under the same section, so the Redirects page shows both there."""
    if not slug:
        return ""
    if ent_type == "post":
        from .frontend import _post_url
        return _post_url(obj)
    prefix = {"meeting": "/meetings/", "story": "/stories/", "blog": "/blog/"}.get(ent_type, "/")
    return prefix + slug


def _normalize_redirect_pair(src, tgt):
    """Shared validation for both the full Redirects admin page and the
    inline Watchtower 404s modal. Returns ``(src, tgt, error)`` where
    ``error`` is ``None`` on success or a user-facing message on
    failure. Wildcard rules: source may end in ``/*`` (matches any
    path under that prefix and lands them all on the literal target);
    ``*`` is not allowed anywhere else in either field."""
    src = (src or "").strip()
    tgt = (tgt or "").strip()
    if not src or not tgt:
        return src, tgt, "Both source and target are required."
    if not src.startswith("/"):
        src = "/" + src
    src = src[:2000]
    tgt = tgt[:2000]
    # The admin portal, its assets and the public asset paths never
    # redirect: a rule over /tspro could lock every admin out.
    for reserved in ("/tspro", "/static", "/pub"):
        if src == reserved or src.startswith(reserved + "/") or src == reserved + "*":
            return src, tgt, (f"Paths under {reserved}/ can't be redirected: "
                              "they belong to TS Pro admin or its files.")
    # Wildcard validation. The only place `*` is allowed is the very
    # end of the source as `/*`. No wildcards in the target — every
    # match lands on the literal URL.
    if "*" in tgt:
        return src, tgt, "Wildcards (*) aren't allowed in the target."
    is_wild = src.endswith("/*")
    if "*" in src and not is_wild:
        return src, tgt, ("Wildcard must be a trailing /*, e.g. "
                          "/swag/* — * isn't allowed elsewhere.")
    if is_wild:
        prefix = src[:-2]  # strip "/*"
        if not prefix or prefix == "":
            return src, tgt, "Wildcard needs at least one path segment, e.g. /swag/*."
        # A target that falls under the wildcard prefix would create
        # an infinite redirect loop (every retry re-matches).
        if tgt == prefix or tgt.startswith(prefix + "/"):
            return src, tgt, (f"Target falls under the wildcard prefix "
                              f"({prefix}/) — that would loop forever.")
    if src == tgt:
        return src, tgt, "Source and target can't be the same path."
    return src, tgt, None


@bp.route("/frontend/redirects/save", methods=["POST"])
@admin_required
def frontend_redirects_save():
    """Create OR update a redirect. The presence of `redirect_id`
    decides which path: empty → create, set → update by id."""
    rid_raw = (request.form.get("redirect_id") or "").strip()
    src, tgt, err = _normalize_redirect_pair(
        request.form.get("source_path"), request.form.get("target_path"))
    if err:
        flash(err, "danger")
        return redirect(url_for("main.frontend_redirects"))
    if rid_raw:
        try:
            rid = int(rid_raw)
        except ValueError:
            abort(400)
        row = db.session.get(UrlRedirect, rid) or abort(404)
        if row.source_path != src:
            dup = UrlRedirect.query.filter(
                UrlRedirect.source_path == src,
                UrlRedirect.id != rid).first()
            if dup:
                flash(f"Source path “{src}” already redirects elsewhere.", "danger")
                return redirect(url_for("main.frontend_redirects"))
        row.source_path = src
        row.target_path = tgt
        flash(f"Updated redirect for {src}", "success")
    else:
        if UrlRedirect.query.filter_by(source_path=src).first():
            flash(f"Source path “{src}” already redirects elsewhere.", "danger")
            return redirect(url_for("main.frontend_redirects"))
        db.session.add(UrlRedirect(source_path=src, target_path=tgt))
        flash(f"Added redirect: {src} → {tgt}", "success")
    db.session.commit()
    return redirect(url_for("main.frontend_redirects"))


@bp.route("/frontend/redirects/<int:rid>/delete", methods=["POST"])
@admin_required
def frontend_redirects_delete(rid):
    row = db.session.get(UrlRedirect, rid) or abort(404)
    src = row.source_path
    db.session.delete(row)
    db.session.commit()
    flash(f"Deleted redirect for {src}", "success")
    return redirect(url_for("main.frontend_redirects"))


@bp.route("/frontend/redirects/slug-history/<int:hid>/save", methods=["POST"])
@admin_required
def frontend_slug_history_save(hid):
    """Edit an auto-logged slug-rename row. Admins can adjust the
    `old_slug` (the legacy URL pattern that should redirect) and the
    `new_slug` (informational, also used as the redirect display).
    Validation: slugs must be non-empty and slug-shaped (lowercase,
    digits, hyphens). Uniqueness within `(entity_type, old_slug)` is
    enforced — an `old_slug` collision would silently shadow the
    other row's redirect."""
    row = db.session.get(EntitySlugHistory, hid) or abort(404)
    old = (request.form.get("old_slug") or "").strip().lower()
    # The new slug is a record of the rename, shown read-only.
    new = (request.form.get("new_slug") or row.new_slug or "").strip().lower()
    if not old or not new:
        flash("The old address is required.", "danger")
        return redirect(url_for("main.frontend_redirects"))
    norm_old = _normalize_slug(old)
    norm_new = _normalize_slug(new)
    if not norm_old or not norm_new:
        flash("Addresses use lowercase letters, digits and hyphens only.", "danger")
        return redirect(url_for("main.frontend_redirects"))
    if norm_old != row.old_slug:
        # Uniqueness check on (entity_type, old_slug) so the redirect
        # lookup stays deterministic.
        dup = EntitySlugHistory.query.filter(
            EntitySlugHistory.entity_type == row.entity_type,
            EntitySlugHistory.old_slug == norm_old,
            EntitySlugHistory.id != row.id).first()
        if dup:
            flash(f"“{norm_old}” already leads to another item of this kind.", "danger")
            return redirect(url_for("main.frontend_redirects"))
    row.old_slug = norm_old[:255]
    row.new_slug = norm_new[:255]
    db.session.commit()
    flash("Old address updated.", "success")
    return redirect(url_for("main.frontend_redirects"))


@bp.route("/frontend/redirects/slug-history/<int:hid>/delete", methods=["POST"])
@admin_required
def frontend_slug_history_delete(hid):
    """Delete an auto-logged slug-rename row. After deletion, requests
    to the old slug will 404 (or hit a real route if one exists).
    The entity's current canonical slug is unaffected."""
    row = db.session.get(EntitySlugHistory, hid) or abort(404)
    old = row.old_slug
    db.session.delete(row)
    db.session.commit()
    flash(f"The old address {old} no longer redirects.", "success")
    return redirect(url_for("main.frontend_redirects"))


@public_bp.route("/site-branding/frontend-404-image")
def frontend_404_image():
    s = SiteSetting.query.first()
    if not s or not s.frontend_404_image_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], s.frontend_404_image_filename)


@public_bp.route("/preview-404")
def frontend_404_preview():
    """Render the public 404 template directly so admins can preview their
    customizations without having to actually 404 a URL. Returns 200, not
    404, so it's clearly a preview render."""
    from .frontend import _frontend_context
    s = SiteSetting.query.first()
    return render_template("frontend/404.html", **_frontend_context(s))


@bp.route("/frontend/design")
@admin_required
def frontend_design():
    """Site-wide design tokens (colors, spacing, buttons, links, text).
    Theme provides defaults; this page lets the admin override any
    subset. Empty inputs fall through to the theme default."""
    from .design import design_studio_data
    from .frontend import MEGAMENU_TEMPLATES
    s = _get_site_setting()
    # The mega menu style follows the theme; each style reads a different
    # subset of the panel settings, so the Mega menu tab marks the rest.
    mm_key = s.frontend_megamenu_template or "recovery-blue"
    mm = next((t for t in MEGAMENU_TEMPLATES if t["key"] == mm_key), MEGAMENU_TEMPLATES[1])
    mm_kind = mm["partial"].rsplit("/", 1)[-1].removesuffix(".html")
    from .widths import width_usage, site_container_max
    from .frontend import (HEADER_TEMPLATES, THEMES, UTILITY_BAR_COLOR_MODES,
                           FOOTER_SURFACE_THEMES)
    theme_key = s.frontend_theme or "classic"
    theme_name = next((t["name"] for t in THEMES if t["key"] == theme_key), theme_key)
    hdr_key = s.frontend_header_template or "classic"
    hdr_name = next((t["name"] for t in HEADER_TEMPLATES if t["key"] == hdr_key), hdr_key)
    return render_template("frontend_design.html", site=s, ds=design_studio_data(s),
                           mm_name=mm["name"], mm_kind=mm_kind,
                           width_usage=width_usage(s), site_px=site_container_max(s),
                           theme_name=theme_name, hdr_name=hdr_name,
                           ub_modes=UTILITY_BAR_COLOR_MODES.get(theme_key, ()),
                           footer_surface_follows=theme_key in FOOTER_SURFACE_THEMES,
                           all_font_options=_all_fonts_list(),
                           font_overrides=_font_overrides(s),
                           font_theme_defaults=_font_theme_defaults(theme_key))


@bp.route("/frontend/design/save", methods=["POST"])
@admin_required
def frontend_design_save():
    """Persist design overrides as JSON. Each form field is named
    ``design_<token_key>``; invalid or empty inputs are dropped so the
    theme default kicks in for that token."""
    import json as _json
    from .design import parse_design_form
    s = _get_site_setting()
    overrides = parse_design_form(request.form)
    s.frontend_design_json = _json.dumps(overrides) if overrides else None
    if request.form.get("mega_appearance") == "1":
        _save_mega_appearance(s, request.form)
    if request.form.get("header_appearance") == "1":
        _save_header_appearance(s, request.form)
    if request.form.get("footer_appearance") == "1":
        _save_footer_appearance(s, request.form)
    if request.form.get("fonts_present") == "1":
        from .fonts import font_by_key, ROLES
        fonts = {}
        for role in ROLES:
            v = (request.form.get("font_" + role) or "").strip().lower()
            if v and font_by_key(v):
                fonts[role] = v
        s.frontend_fonts_json = json.dumps(fonts) if fonts else None
    db.session.commit()
    flash("Design saved", "success")
    return redirect(url_for("main.frontend_design"))


@bp.route("/frontend/default-theme", methods=["POST"])
@admin_required
def frontend_default_theme_save():
    """Persist the public site's default appearance mode for first-time
    visitors. Validation: only 'light' / 'dark' / 'system' accepted; any
    other value coerces to 'system' (matches the column default). A
    returning visitor's localStorage wins over this server default — see
    the bootstrap script in templates/frontend/base.html."""
    s = _get_site_setting()
    raw = (request.form.get("frontend_default_theme") or "").strip().lower()
    s.frontend_default_theme = raw if raw in ("light", "dark", "system") else "system"
    db.session.commit()
    flash("Default theme saved", "success")
    return redirect(url_for("main.frontend_design"))


@bp.route("/frontend/design/reset", methods=["POST"])
@admin_required
def frontend_design_reset():
    """Clear every override so the active theme's defaults take over."""
    s = _get_site_setting()
    s.frontend_design_json = None
    db.session.commit()
    flash("Design reset to theme defaults", "success")
    return redirect(url_for("main.frontend_design"))


# ── Web Frontend → Caching ────────────────────────────────────────────
# Cache-lifetime presets offered in the panel (label, seconds). Custom
# values from a tampered POST are clamped, not trusted.
_CACHE_TTL_PRESETS = (
    ("1 hour", 3600),
    ("6 hours", 21600),
    ("12 hours", 43200),
    ("1 day", 86400),
    ("7 days", 604800),
    ("30 days", 2592000),
    ("1 year", 31536000),
)
_CACHE_TTL_MIN = 60
_CACHE_TTL_MAX = 31536000


def _coerce_ttl(raw, default):
    """Parse a max-age form value to a sane integer second count."""
    try:
        v = int(str(raw).strip())
    except (TypeError, ValueError):
        return default
    return max(_CACHE_TTL_MIN, min(_CACHE_TTL_MAX, v))


def _fmt_bytes(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


@bp.route("/frontend/caching")
@admin_required
def frontend_caching():
    """Frontend asset caching control panel. See app/imgcache.py."""
    s = _get_site_setting()
    thumb_count, thumb_bytes = imgcache.thumb_stats()
    return render_template(
        "frontend_caching.html", site=s,
        ttl_presets=_CACHE_TTL_PRESETS,
        thumb_count=thumb_count,
        thumb_size=_fmt_bytes(thumb_bytes),
        static_token=imgcache.static_token(),
    )


@bp.route("/frontend/caching/save", methods=["POST"])
@admin_required
def frontend_caching_save():
    """Persist caching toggles/lifetimes. Booleans default off when their
    checkbox is absent from the POST."""
    s = _get_site_setting()
    s.media_cache_enabled = request.form.get("media_cache_enabled") == "1"
    s.media_cache_immutable = request.form.get("media_cache_immutable") == "1"
    s.media_cache_static_assets = request.form.get("media_cache_static_assets") == "1"
    s.media_cache_autobump = request.form.get("media_cache_autobump") == "1"
    s.media_cache_max_age = _coerce_ttl(
        request.form.get("media_cache_max_age"), s.media_cache_max_age or 604800)
    s.media_cache_static_max_age = _coerce_ttl(
        request.form.get("media_cache_static_max_age"), s.media_cache_static_max_age or 2592000)
    db.session.commit()
    imgcache.invalidate()
    flash("Caching settings saved", "success")
    return redirect(url_for("main.frontend_caching"))


@bp.route("/frontend/caching/clear", methods=["POST"])
@admin_required
def frontend_caching_clear():
    """Force every visitor to refetch images now by advancing the bust
    token (a new ?v= on every image URL)."""
    imgcache.clear_cache()
    flash("Every image has a new address. Visitors download them again on their next visit.", "success")
    return redirect(url_for("main.frontend_caching"))


@bp.route("/frontend/caching/thumbnails/clear", methods=["POST"])
@admin_required
def frontend_caching_thumbnails_clear():
    """Delete generated thumbnail files from disk; they regenerate lazily
    on the next request."""
    removed = imgcache.clear_thumbnails()
    flash(f"Deleted {removed} thumbnail{'' if removed == 1 else 's'}. They are made again as pages need them.", "success")
    return redirect(url_for("main.frontend_caching"))


# ── Agent access (built-in MCP server, app/mcp.py) ───────────────────

def _mcp_endpoint_url(s):
    base = (s.site_url or "").strip()
    if not base.startswith(("http://", "https://")):
        base = request.host_url
    return base.rstrip("/") + "/tspro/mcp"


@bp.route("/frontend/mcp")
@admin_required
def frontend_mcp():
    """Agent access: turn the MCP server on, make and revoke tokens, and
    see every change agents made."""
    from .models import ActivityLog, McpToken
    s = _get_site_setting()
    tokens = (McpToken.query
              .order_by(McpToken.revoked_at.isnot(None), McpToken.created_at.desc())
              .all())
    changes = (ActivityLog.query.filter(ActivityLog.action.like("mcp.%"))
               .order_by(ActivityLog.created_at.desc()).limit(50).all())
    return render_template("frontend_mcp.html", site=s, tokens=tokens, changes=changes,
                           access_levels=McpToken.ACCESS_LEVELS,
                           new_token=session.pop("mcp_new_token", None),
                           endpoint=_mcp_endpoint_url(s))


@bp.route("/frontend/mcp/save", methods=["POST"])
@admin_required
def frontend_mcp_save():
    from . import activity
    s = _get_site_setting()
    s.mcp_enabled = request.form.get("mcp_enabled") == "1"
    db.session.commit()
    activity.log("mcp.access", summary="Turned the MCP server " + ("on" if s.mcp_enabled else "off"))
    flash("MCP server turned " + ("on" if s.mcp_enabled else "off"), "success")
    return redirect(url_for("main.frontend_mcp"))


@bp.route("/frontend/mcp/tokens/new", methods=["POST"])
@admin_required
def frontend_mcp_token_new():
    from . import activity
    from .models import McpToken
    name = (request.form.get("name") or "").strip()[:120]
    access = (request.form.get("access") or "write").strip()
    if not name:
        flash("Name the token after the agent that will use it.", "danger")
        return redirect(url_for("main.frontend_mcp"))
    if access not in {k for k, _ in McpToken.ACCESS_LEVELS}:
        access = "write"
    row, raw = McpToken.mint(current_user, name, access)
    db.session.add(row)
    db.session.commit()
    activity.log("mcp.access", summary=f"Made MCP token “{name}” ({access})",
                 entity_type="mcp_token", entity_id=row.id)
    # Shown once, on the next page load, then gone: only its hash is kept.
    session["mcp_new_token"] = {"id": row.id, "name": name, "token": raw}
    return redirect(url_for("main.frontend_mcp"))


@bp.route("/frontend/mcp/tokens/<int:tid>/revoke", methods=["POST"])
@admin_required
def frontend_mcp_token_revoke(tid):
    from . import activity
    from .models import McpToken
    row = db.session.get(McpToken, tid) or abort(404)
    if row.revoked_at is None:
        row.revoked_at = datetime.utcnow()
        db.session.commit()
        activity.log("mcp.access", summary=f"Revoked MCP token “{row.name}”",
                     entity_type="mcp_token", entity_id=row.id)
        flash(f"Token “{row.name}” revoked. Agents using it are signed out at once.", "success")
    return redirect(url_for("main.frontend_mcp"))


# ── Cookie & privacy compliance ───────────────────────────────────────

_COOKIE_MODES = ("notice", "consent", "strict")
_COOKIE_POSITIONS = ("bottom-bar", "bottom-left", "bottom-right", "modal")


@bp.route("/frontend/cookie-compliance")
@admin_required
def frontend_cookie_compliance():
    """Admin page for the cookie banner: on/off, what visitors are asked,
    its wording and position, and the privacy policy it links (a Page or
    an external URL). Region presets fill the form client-side.
    See ``app/cookie_compliance.py`` for region inference + presets +
    starter policy templates."""
    from . import cookie_compliance as cc
    s = _get_site_setting()
    # Only pages the banner can link to (a private page gives no link),
    # plus the linked page itself, which may still be a draft.
    from sqlalchemy import and_ as _and, or_ as _or
    _linked = s.cookie_compliance_policy_page_id or 0
    pages = (Page.query.filter(_or(
                 _and(Page.is_published.is_(True), Page.is_private.is_(False)),
                 Page.id == _linked))
             .order_by(Page.title.asc()).all())
    return render_template(
        "frontend_cookie_compliance.html",
        site=s, pages=pages,
        presets=cc.REGION_PRESETS,
        policy_templates=[{"key": k, "label": v[1]}
                          for k, v in cc.POLICY_TEMPLATES.items()],
        modes=_COOKIE_MODES,
        positions=_COOKIE_POSITIONS,
    )


@bp.route("/frontend/cookie-compliance/save", methods=["POST"])
@admin_required
def frontend_cookie_compliance_save():
    """Persist the cookie-compliance settings. Booleans default off when
    their checkbox is absent from the POST. Enum fields are validated
    against the small whitelists above; anything else falls back to the
    current value so a bad form post can't poison the DB."""
    s = _get_site_setting()
    s.cookie_compliance_enabled = request.form.get("cookie_compliance_enabled") == "1"
    mode = (request.form.get("cookie_compliance_mode") or "").strip()
    if mode in _COOKIE_MODES:
        s.cookie_compliance_mode = mode
    s.cookie_compliance_auto_region = request.form.get("cookie_compliance_auto_region") == "1"
    pos = (request.form.get("cookie_compliance_position") or "").strip()
    if pos in _COOKIE_POSITIONS:
        s.cookie_compliance_position = pos
    s.cookie_compliance_title = (request.form.get("cookie_compliance_title") or "").strip()[:200] or None
    s.cookie_compliance_body = (request.form.get("cookie_compliance_body") or "").strip() or None
    s.cookie_compliance_accept_label = (request.form.get("cookie_compliance_accept_label") or "").strip()[:60] or None
    s.cookie_compliance_reject_label = (request.form.get("cookie_compliance_reject_label") or "").strip()[:60] or None
    s.cookie_compliance_more_label = (request.form.get("cookie_compliance_more_label") or "").strip()[:60] or None
    # Privacy policy linkage: either pick an existing Page or paste an
    # external URL. We allow both stored simultaneously (admin might want
    # to switch back) but the banner prefers the internal Page when both
    # are set — internal links survive site moves better.
    page_id_raw = (request.form.get("cookie_compliance_policy_page_id") or "").strip()
    if page_id_raw:
        try:
            pid = int(page_id_raw)
            if Page.query.get(pid):
                s.cookie_compliance_policy_page_id = pid
        except ValueError:
            pass
    else:
        s.cookie_compliance_policy_page_id = None
    ext = (request.form.get("cookie_compliance_policy_external_url") or "").strip()
    s.cookie_compliance_policy_external_url = ext[:500] or None
    # Remember-days. Clamp to sane range — 0 disables persistence (banner
    # re-prompts every page load, useful for testing); 730 (2 years) is
    # the upper limit most regulators consider acceptable.
    try:
        days = int(request.form.get("cookie_compliance_remember_days") or "365")
    except ValueError:
        days = 365
    s.cookie_compliance_remember_days = max(0, min(730, days))
    db.session.commit()
    flash("Privacy and cookie settings saved.", "success")
    return redirect(url_for("main.frontend_cookie_compliance"))


@bp.route("/frontend/cookie-compliance/generate-policy", methods=["POST"])
@admin_required
def frontend_cookie_compliance_generate_policy():
    """Create a new Page seeded with one of the starter policy templates
    and link it as the site's privacy policy. The admin will want to
    edit the placeholders (organisation name, contact email, retention
    periods) afterwards — the flash message says so."""
    from . import cookie_compliance as cc
    key = (request.form.get("template") or "").strip()
    if key not in cc.POLICY_TEMPLATES:
        flash("Unknown policy template.", "danger")
        return redirect(url_for("main.frontend_cookie_compliance"))
    s = _get_site_setting()
    site_name = (s.frontend_title or "").strip() or None
    title, slug_seed, blocks_json = cc.generate_policy(key, site_name=site_name)
    # Slug uniqueness — bump with -2, -3, ... until no Page owns it.
    base_slug = _normalize_slug(slug_seed) or "privacy-policy"
    slug = base_slug
    n = 2
    while Page.query.filter_by(slug=slug).first():
        slug = f"{base_slug}-{n}"
        n += 1
    page = Page(
        slug=slug,
        title=title,
        blocks_json=blocks_json,
        # A draft: the starter text has placeholders to fill in first.
        # The banner links it once it is published.
        is_published=False,
        is_private=False,
    )
    db.session.add(page)
    db.session.flush()  # get page.id without losing the txn
    s.cookie_compliance_policy_page_id = page.id
    db.session.commit()
    flash(
        f"Created a draft privacy policy page “{title}” (/{slug}) and "
        "linked it to the banner. Fill in the placeholders (organization "
        "name, contact email, retention periods), then publish it; the "
        "banner shows the link once it is published.", "success")
    return redirect(url_for("main.frontend_page_edit", page_id=page.id))


@bp.route("/frontend/fonts-icons/save", methods=["POST"])
@admin_required
def frontend_fonts_icons_save():
    """Font choices moved to Design → Text; an old bookmark lands there."""
    return redirect(url_for("main.frontend_design") + "#text")


@bp.route("/frontend/branding/save", methods=["POST"])
@admin_required
def frontend_branding_save():
    """Save site name + Open Graph metadata (title/description/image) in
    one round trip. The fields written here are the *frontend* OG fields
    (frontend_og_*) — the backend Settings → Branding pane writes the
    parallel og_* fields used on /tspro pages. Image upload + clear are
    handled like the other branding assets via _save_upload /
    _cleanup_retired_asset."""
    s = _get_site_setting()
    s.frontend_title = (request.form.get("frontend_title") or "").strip() or None
    s.frontend_og_enabled = request.form.get("og_enabled") == "1"
    # The public logo (header, footer brand block, printouts). Its size is
    # on Design → Header.
    if request.form.get("clear_frontend_logo") == "1":
        old = s.frontend_logo_filename
        s.frontend_logo_filename = None
        _cleanup_retired_asset(old)
    logo_upload = request.files.get("frontend_logo")
    if logo_upload and logo_upload.filename:
        old = s.frontend_logo_filename
        stored, _original = _save_upload(logo_upload)
        s.frontend_logo_filename = stored
        if old and old != stored:
            _cleanup_retired_asset(old)
    s.frontend_og_title = (request.form.get("og_title") or "").strip()[:200] or None
    s.frontend_og_description = (request.form.get("og_description") or "").strip() or None
    if request.form.get("clear_og_image") == "1":
        old = s.frontend_og_image_filename
        s.frontend_og_image_filename = None
        _cleanup_retired_asset(old)
    uploaded = request.files.get("og_image")
    if uploaded and uploaded.filename:
        old = s.frontend_og_image_filename
        stored, _original = _save_upload(uploaded)
        s.frontend_og_image_filename = stored
        if old and old != stored:
            _cleanup_retired_asset(old)
    # Favicon — independent from the backend favicon. Same upload/clear
    # semantics as the OG image.
    if request.form.get("clear_favicon") == "1":
        old = s.frontend_favicon_filename
        s.frontend_favicon_filename = None
        _cleanup_retired_asset(old)
    favicon_upload = request.files.get("frontend_favicon")
    if favicon_upload and favicon_upload.filename:
        old = s.frontend_favicon_filename
        stored, _original = _save_upload(favicon_upload)
        s.frontend_favicon_filename = stored
        if old and old != stored:
            _cleanup_retired_asset(old)
    # iOS / iPadOS home-screen icon + display name. Independent of the
    # admin /tspro home-screen icon set under Settings → Branding.
    s.frontend_apple_touch_icon_name = (request.form.get("frontend_apple_touch_icon_name") or "").strip()[:100] or None
    if request.form.get("clear_frontend_apple_touch_icon") == "1":
        old = s.frontend_apple_touch_icon_filename
        s.frontend_apple_touch_icon_filename = None
        _cleanup_retired_asset(old)
    ati_upload = request.files.get("frontend_apple_touch_icon")
    if ati_upload and ati_upload.filename:
        old = s.frontend_apple_touch_icon_filename
        stored, _original = _save_upload(ati_upload)
        s.frontend_apple_touch_icon_filename = stored
        if old and old != stored:
            _cleanup_retired_asset(old)
    # In a live preview the file fields never arrive: preview_logo says
    # whether a logo was removed or a new one chosen, so the header is
    # drawn with or without one (the page puts the chosen image in).
    if g.get("staged_preview"):
        if request.form.get("preview_logo") == "none":
            s.frontend_logo_filename = None
        elif request.form.get("preview_logo") == "new" and not s.frontend_logo_filename:
            s.frontend_logo_filename = "preview"
    db.session.commit()
    flash("Branding saved", "success")
    return redirect(url_for("main.frontend_branding"))


@bp.route("/frontend/header")
@admin_required
def frontend_header():
    """The Header page: the menu (top-level items and their mega menus),
    the utility bar and the alert bar, above a live preview of the real
    header. How they look is on Design → Header. ``?item=<id>`` opens that
    item's mega menu editor on the Menu tab."""
    from .forms_registry import all_forms
    s = _get_site_setting()
    nav_items = FrontendNavItem.query.order_by(FrontendNavItem.position,
                                               FrontendNavItem.id).all()
    mm_item = None
    raw = (request.args.get("item") or "").strip()
    if raw.isdigit():
        mm_item = next((n for n in nav_items if n.id == int(raw)), None)
    return render_template("frontend_header.html", site=s,
                           nav_items=nav_items, mm_item=mm_item,
                           form_registry_all=all_forms())


@bp.route("/frontend/navigation")
@admin_required
def frontend_navigation():
    """Navigation now lives on the Header page's Menu tab."""
    return redirect(url_for("main.frontend_header") + "#menu")


def _prebuilt_footer_blocks():
    from .frontend import FOOTER_PREBUILT_BLOCKS
    return FOOTER_PREBUILT_BLOCKS


def _footer_active_block_types(active_key, active_rows):
    """Return the set of block-type strings used by the active footer
    layout. For prebuilt keys we read from the hardcoded mapping above;
    for custom layouts we walk the saved rows + columns."""
    if active_rows:
        types = set()
        for row in active_rows:
            for col in (row.get("columns") or []):
                for b in col:
                    t = b.get("type") if isinstance(b, dict) else None
                    if t:
                        types.add(t)
        return types
    return set(_prebuilt_footer_blocks().get(active_key, []))


def _footer_active_block_order(active_key, active_rows):
    """Return an ordered list of block-type strings (de-duplicated) in
    the order they appear in the active layout — used to render the
    flat pill list for prebuilts AND to drive a stable display order
    when the structure card needs a quick-access "edit any block" row."""
    seen = set()
    order = []
    if active_rows:
        for row in active_rows:
            for col in (row.get("columns") or []):
                for b in col:
                    t = b.get("type") if isinstance(b, dict) else None
                    if t and t not in seen:
                        seen.add(t)
                        order.append(t)
        return order
    for t in _prebuilt_footer_blocks().get(active_key, []):
        if t not in seen:
            seen.add(t); order.append(t)
    return order


@bp.route("/frontend/footer")
@admin_required
def frontend_footer():
    """Render the Footer admin. When the active layout is a custom
    CustomLayout (kind='footer'), the page shows an additional
    "Active layout structure" card visualising rows/columns/blocks so
    the admin sees which slots they're filling. Prebuilt layouts skip
    that card — their structure is fixed in the Jinja file.

    `active_block_types` drives which content-editor cards render: only
    the editors whose block type the active layout actually uses are
    shown. Switching to a layout that doesn't include, say, social
    icons hides the Social icons editor — the data still persists in
    JSON; switching back reveals the editor and its saved values."""
    import json as _json
    from .frontend import (all_footer_layouts, FOOTER_BLOCK_CATALOG, THEMES,
                           FOOTER_SURFACE_THEMES)
    s = _get_site_setting()
    active_key = (s.frontend_footer_template if s else None) or "classic"
    active_layout = CustomLayout.query.filter_by(key=active_key, kind="footer").first()
    active_rows = None
    if active_layout:
        try:
            active_rows = _normalize_footer_blocks(_json.loads(active_layout.blocks_json or "[]"))
        except (ValueError, TypeError):
            active_rows = []
    used_types = _footer_active_block_types(active_key, active_rows)
    # Pre-defined Meeting Locations from Settings, offered as a checklist
    # in the Locations tab. In-person only: online meetings have no
    # address to show.
    all_locations = (Location.query
                     .filter(Location.location_type == "in_person")
                     .order_by(Location.name).all())
    layouts = all_footer_layouts()
    active_name = next((l.name for l in layouts if l.key == active_key), active_key)
    theme_key = s.frontend_theme or "classic"
    return render_template("frontend_footer.html", site=s,
                           footer_layouts=layouts,
                           footer_block_catalog=FOOTER_BLOCK_CATALOG,
                           active_key=active_key, active_name=active_name,
                           is_custom=active_layout is not None,
                           footer_rows=active_rows or [],
                           used_types=used_types,
                           prebuilt_order=_footer_active_block_order(active_key, None) if not active_layout else [],
                           all_locations=all_locations,
                           theme_name=next((t["name"] for t in THEMES if t["key"] == theme_key), theme_key),
                           surface_follows=theme_key in FOOTER_SURFACE_THEMES)


_HOMEPAGE_BLOCK_CATALOG = [
    {"key": "hero",         "name": "Hero",          "icon": "panel-top",   "desc": "Headline, subheading, and call-to-action buttons. Required as the first block on most layouts."},
    {"key": "split",        "name": "Two-panel row", "icon": "columns",     "desc": "Full-width row with two side-by-side drop zones. Drag any other block into either panel."},
    {"key": "quick_links",  "name": "Quick links",   "icon": "layout-grid", "desc": "Four navigation cards for the most-used destinations."},
    {"key": "features",     "name": "Features",      "icon": "star",        "desc": "Three-up feature columns with icons and short copy."},
    {"key": "stats",        "name": "Stats",         "icon": "bar-chart",   "desc": "Number-driven metrics row for credibility cues."},
    {"key": "testimonials", "name": "Testimonials",  "icon": "message-circle", "desc": "Member quotes — adds social proof."},
    {"key": "cta",          "name": "Call to action","icon": "megaphone",   "desc": "Bold full-width banner with primary + ghost buttons."},
    {"key": "inclusion",    "name": "Inclusion",     "icon": "heart-handshake", "desc": "Statement of inclusion — heading, prose, optional welcome chips, and a call-to-action."},
    {"key": "meetings",     "name": "Meetings list", "icon": "calendar",    "desc": "Live meetings preview pulled from the admin database. Filter + animation are configured under the meetings card."},
    {"key": "events",       "name": "Upcoming Events","icon": "calendar",   "desc": "Stacked rows for upcoming events from the Announcements & Events module. Past events drop off automatically."},
    {"key": "about",        "name": "About",         "icon": "info",        "desc": "About-the-fellowship copy with the three numbered pillars."},
    {"key": "faq",          "name": "FAQ",           "icon": "help-circle", "desc": "Accordion list of common newcomer questions."},
    {"key": "contact",      "name": "Contact",       "icon": "phone",       "desc": "Contact-and-help section, optionally including the PIC card."},
]


# ---------------------------------------------------------------------------
# Templates admin — single page that hosts pickers for every reusable
# entity-detail template (Meeting Detail, Event Detail, and any future
# content types). Different from layouts: a layout is a block sequence
# bound to a specific page slug, while a template here applies to every
# page rendered for a content type.
# ---------------------------------------------------------------------------
@bp.route("/frontend/templates")
@admin_required
def frontend_templates():
    """Page templates: an index of every generated public page, grouped
    by the part of the site it belongs to (page_templates.GROUPS), and a
    studio for the one chosen with ``?kind=``: Layout, Appearance and
    Page tabs beside a live preview of the real page."""
    from . import frontend as _fe
    from . import page_templates as PT
    from .fonts import all_fonts
    s = _get_site_setting()
    defaults = {"meeting": "classic", "event": "classic", "meetings_list": "sidebar",
                "events_list": "cards", "announcements_list": "omni", "archive": "year-sidebar",
                "stories_list": "paper-stack", "story": "paper", "blog_list": "magazine",
                "blog_post": "modern", "literature_library": "classic", "site_index": "grouped",
                "fellowships_list": "sidebar", "submission_form": "classic"}

    def catalog(meta):
        cat = getattr(_fe, meta["catalog"]) if meta.get("catalog") else []
        return sorted(cat, key=lambda t: (t.get("name") or "").lower())

    def active_key(k, meta):
        if not meta.get("catalog"):
            return meta.get("fixed_key")
        return getattr(s, meta["field"], None) or defaults.get(k)

    rail = []
    for group, keys in PT.GROUPS:
        items = []
        for k in keys:
            meta = PT.KINDS[k]
            ak = active_key(k, meta)
            name = next((t["name"] for t in catalog(meta) if t["key"] == ak), None)
            off = bool(meta.get("module")) and not getattr(s, meta["module"], False)
            items.append({"key": k, "label": meta["label"], "layout": name, "off": off})
        rail.append((group, items))
    kind = request.args.get("kind")
    if not kind:
        from .content_index import template_groups
        return render_template("frontend_content_index.html", site=s, kind="template",
                               groups=template_groups(rail))
    first = next(it["key"] for _g, its in rail for it in its if not it["off"])
    if kind not in PT.KINDS:
        kind = first
    meta = PT.KINDS[kind]
    cat = catalog(meta)
    ak = active_key(kind, meta)
    layout = next((t for t in cat if t["key"] == ak), None)
    support = PT.appearance_support(kind, layout)
    layout_support = {t["key"]: sorted(PT.appearance_support(kind, t)) for t in cat}
    path = meta.get("path") or PT.sample_path(kind)
    from .widths import site_container_max
    return render_template("frontend_templates.html", site=s, rail=rail, kind=kind, meta=meta,
                           catalog=cat, active_key=ak, layout=layout,
                           settings=_fe.template_settings(s, kind, ak) if ak else {},
                           support=support, layout_support=layout_support,
                           unsupported=[v for k, v in PT.APPEARANCE_LABELS.items() if k not in support],
                           appearance_labels=PT.APPEARANCE_LABELS,
                           preview_path=path, site_px=site_container_max(s),
                           meetings_list_protips=_fe.meetings_list_protips_resolved(s),
                           meetings_list_sidebar_links=_fe.meetings_list_sidebar_links_resolved(s),
                           form_picker_options=_form_picker_options(),
                           font_options=all_fonts(), type_choices=_fe.TPL_TYPE_CHOICES)


def _form_picker_options():
    """Combined list of every form an admin can link to from the public
    site. Used by the stories-list submit-CTA dropdown today; future
    surfaces (events list, etc.) can reuse the same shape."""
    from .forms_registry import all_forms as _all_forms
    out = []
    for f in _all_forms():
        out.append({
            "value": f["key"],
            "label": f["name"],
            "group": "Built-in",
        })
    for cf in CustomForm.query.order_by(CustomForm.title).all():
        out.append({
            "value": f"custom:{cf.id}",
            "label": cf.title + (" (disabled)" if not cf.enabled else ""),
            "group": "Custom",
        })
    return out


# Every kind that frontend_template_settings_save accepts. Each must
# resolve a catalog (or a one-key sentinel like printlist_default) so
# the form's `key` URL segment can be validated. Keeping this in one
# place means adding a future section is a single edit.
_TEMPLATE_KINDS = ("meeting", "event", "story", "blog_post",
                   "meetings_list", "events_list",
                   "announcements_list", "archive",
                   "stories_list", "blog_list",
                   "literature_library", "printlist", "contact",
                   "recovery_contacts",
                   "site_index", "fellowships_list", "submission_form")


@bp.route("/frontend/template-settings/<kind>/<key>", methods=["POST"])
@admin_required
def frontend_template_settings_save(kind, key):
    """Persist per-template appearance overrides (background, font choices,
    size scales) into SiteSetting.frontend_template_settings_json. Empty or
    default values are stripped so the template falls through to the site's
    design tokens."""
    import json as _json
    import re as _re
    from .frontend import (MEETING_TEMPLATES, EVENT_TEMPLATES, STORY_TEMPLATES,
                            BLOG_POST_TEMPLATES, BLOG_LIST_TEMPLATES,
                            MEETINGS_LIST_TEMPLATES, EVENTS_LIST_TEMPLATES,
                            ANNOUNCEMENTS_LIST_TEMPLATES, ARCHIVE_TEMPLATES,
                            STORIES_LIST_TEMPLATES,
                            LITERATURE_LIBRARY_TEMPLATES, SITE_INDEX_TEMPLATES,
                            FELLOWSHIPS_LIST_TEMPLATES, SUBMISSION_FORM_TEMPLATES)
    from .fonts import font_by_key
    if kind not in _TEMPLATE_KINDS:
        abort(404)
    # One-place dispatch: every kind resolves to either a catalog
    # of variants OR a one-key sentinel (printlist / contact have a
    # single rendering, but still get a customize panel for UI
    # uniformity, so they validate against a fixed 'default' or
    # 'split' key).
    catalog_map = {
        "meeting": MEETING_TEMPLATES,
        "event": EVENT_TEMPLATES,
        "story": STORY_TEMPLATES,
        "blog_post": BLOG_POST_TEMPLATES,
        "meetings_list": MEETINGS_LIST_TEMPLATES,
        "events_list": EVENTS_LIST_TEMPLATES,
        "announcements_list": ANNOUNCEMENTS_LIST_TEMPLATES,
        "archive": ARCHIVE_TEMPLATES,
        "stories_list": STORIES_LIST_TEMPLATES,
        "blog_list": BLOG_LIST_TEMPLATES,
        "literature_library": LITERATURE_LIBRARY_TEMPLATES,
        "site_index": SITE_INDEX_TEMPLATES,
        "fellowships_list": FELLOWSHIPS_LIST_TEMPLATES,
        "submission_form": SUBMISSION_FORM_TEMPLATES,
    }
    if kind in catalog_map:
        if key not in {t["key"] for t in catalog_map[kind]}:
            abort(404)
    elif kind == "printlist":
        if key != "default":
            abort(404)
    elif kind == "contact":
        if key != "split":
            abort(404)
    elif kind == "recovery_contacts":
        if key != "default":
            abort(404)
    s = _get_site_setting()
    raw = (s.frontend_template_settings_json or "").strip()
    try:
        data = _json.loads(raw) if raw else {}
        if not isinstance(data, dict):
            data = {}
    except (ValueError, TypeError):
        data = {}
    bucket = data.setdefault(kind, {})
    leaf = {}
    bg = (request.form.get("bg") or "").strip()
    if _re.match(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$", bg) and request.form.get("bg_enabled") == "1":
        leaf["bg"] = bg
        # Dark-mode behaviour for the override. 'same' is the implicit
        # default and is dropped from JSON to keep the leaf lean.
        bg_dm_mode = (request.form.get("bg_dark_mode") or "same").strip()
        if bg_dm_mode in ("auto", "manual"):
            leaf["bg_dark_mode"] = bg_dm_mode
        if bg_dm_mode == "manual":
            bg_dark = (request.form.get("bg_dark") or "").strip()
            if _re.match(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$", bg_dark):
                leaf["bg_dark"] = bg_dark
    # Per-template dynamic-background. Stored alongside the colour
    # override so a template can carry its own backdrop without
    # touching the site-wide hero / page settings. Coerced through
    # the catalog so a tampered POST can only land on a known key.
    from . import dynbg as _dynbg
    dyn_key = _dynbg.normalize(request.form.get("bg_dynamic_key"))
    if dyn_key:
        leaf["bg_dynamic_key"] = dyn_key
    elif kind in ("contact", "recovery_contacts") and "bg_dynamic_key" in request.form:
        # These two pages default to the aurora-blobs backdrop when no key
        # is stored, so "no dynamic background" needs its own value.
        leaf["bg_dynamic_key"] = "none"
    # Overlay + custom-colour config — round-trips through the same
    # encode_config gate the per-surface columns use, so a tampered
    # POST can only land on known overlay keys / valid hex colours /
    # in-range noise knobs.
    # Per-preset knobs arrive as one JSON blob; parse defensively.
    import json as _json
    _knobs_raw = request.form.get("bg_dynbg_config_json__knobs")
    try:
        _knobs = _json.loads(_knobs_raw) if _knobs_raw else None
        if not isinstance(_knobs, dict):
            _knobs = None
    except (ValueError, TypeError):
        _knobs = None
    dynbg_cfg = _dynbg.encode_config(
        modes=request.form.get("bg_dynbg_config_json__modes"),
        randomize_positions=request.form.get("bg_dynbg_config_json__randomize_positions") == "1",
        animate=False if request.form.get("bg_dynbg_config_json__animate_off") == "1" else True,
        knobs=_knobs, preset_key=dyn_key,
    )
    # Per-mode block (colours / randomise / saturation / intensity /
    # texture for light AND dark). The template dict builders pass it
    # straight through to decode_config.
    if dynbg_cfg.get("modes"):
        leaf["bg_dynbg_modes"] = dynbg_cfg["modes"]
        # Legacy "any texture configured?" marker — the list templates
        # gate on `bg_dynamic_key or bg_dynbg_overlay` to decide whether
        # the per-template settings drive the surface, so keep it set
        # when either mode carries an overlay.
        _any_ov = next((m.get("overlay") for m in dynbg_cfg["modes"].values() if m.get("overlay")), None)
        if _any_ov:
            leaf["bg_dynbg_overlay"] = _any_ov
    if dynbg_cfg.get("animate") is False:
        leaf["bg_dynbg_animate"] = False
    if dynbg_cfg.get("knobs"):
        leaf["bg_dynbg_knobs"] = dynbg_cfg["knobs"]
    # Version stamp — the per-template leaves store their dynbg settings
    # as discrete keys rather than one JSON blob, so `encode_config`'s
    # own `v` has to be carried across by hand. Without it this surface
    # would keep resolving to the classic recipe (see dynbg.render_key)
    # even after an admin deliberately picked a current preset.
    if dyn_key:
        leaf["bg_dynbg_v"] = dynbg_cfg.get("v", _dynbg.CONFIG_VERSION)
    # Classic blog detail toggles for the right-side rail. Stored
     # only as explicit `False` so the JSON stays lean — missing keys
     # mean "show the widget" (the default). When the user unchecks
     # the box the form omits the field, so we record the False
     # state; checking it again drops the key back out.
    if kind == "blog_post" and key == "classic":
        if request.form.get("show_related_widget") != "1":
            leaf["show_related_widget"] = False
        if request.form.get("show_categories_widget") != "1":
            leaf["show_categories_widget"] = False
    # Per-card body preview — applies to the announcements list cards
    # (controls `Post.body` display) and the events list cards
    # (controls `Post.body` display, distinct from the always-shown
    # `Post.summary`). Two modes:
    #   • full      — render the entire body via markdown_block.
    #   • truncated — slice the raw body to `card_body_max_chars`
    #                 (clamped 50..2000) before rendering.
    # Both keys only persist when the admin actively chose them so a
    # missing-leaf surface still picks up the template-default render
    # path in the card partial.
    if kind in ("announcements_list", "events_list"):
        body_mode = (request.form.get("card_body_mode") or "").strip().lower()
        if body_mode in ("full", "truncated"):
            leaf["card_body_mode"] = body_mode
            if body_mode == "truncated":
                try:
                    chars = int(request.form.get("card_body_max_chars") or 200)
                except (TypeError, ValueError):
                    chars = 200
                leaf["card_body_max_chars"] = max(50, min(chars, 2000))
    for fkey in ("heading_font", "body_font"):
        v = (request.form.get(fkey) or "").strip()
        if v and font_by_key(v):
            leaf[fkey] = v
    from .frontend import TPL_TYPE_CHOICES
    for tkey, (_var, choices) in TPL_TYPE_CHOICES.items():
        v = (request.form.get(tkey) or "").strip()
        if v in {c[0] for c in choices}:
            leaf[tkey] = v
    for skey in ("heading_size", "body_size"):
        # Each size has an accompanying "<key>_enabled" checkbox: skip when
        # absent so leaving "Use template default" off clears the override.
        if request.form.get(f"{skey}_enabled") != "1":
            continue
        try:
            v = float(request.form.get(skey) or "0")
            if 0.5 <= v <= 4.0:
                leaf[skey] = round(v, 1)
        except ValueError:
            pass
    if leaf:
        bucket[key] = leaf
    else:
        bucket.pop(key, None)
    if not bucket:
        data.pop(kind, None)
    s.frontend_template_settings_json = _json.dumps(data) if data else None
    db.session.commit()
    flash(f"{kind.capitalize()} template settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/meeting-template", methods=["POST"])
@admin_required
def frontend_meeting_template_save():
    from .frontend import MEETING_TEMPLATES
    s = _get_site_setting()
    key = (request.form.get("frontend_meeting_template") or "").strip()
    if key in {t["key"] for t in MEETING_TEMPLATES}:
        s.frontend_meeting_template = key
        db.session.commit()
        flash(f"Meeting template set to {key}", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/events-list-template", methods=["POST"])
@admin_required
def frontend_events_list_template_save():
    """Persist the events-list template + container-width + page heading
    selections from the admin Templates page in one POST. Mirrors the
    meetings-list save endpoint exactly."""
    from .frontend import EVENTS_LIST_TEMPLATES
    s = _get_site_setting()
    key = (request.form.get("frontend_events_list_template") or "").strip()
    if key in {t["key"] for t in EVENTS_LIST_TEMPLATES}:
        s.frontend_events_list_template = key
    width = (request.form.get("frontend_events_list_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.frontend_events_list_width_mode = width
    if "frontend_events_list_max_width" in request.form:
        try:
            max_w = int(request.form.get("frontend_events_list_max_width") or 1160)
        except ValueError:
            max_w = 1160
        s.frontend_events_list_max_width = max(640, min(2400, max_w))
    if "frontend_events_list_padding_pct" in request.form:
        try:
            pad = int(request.form.get("frontend_events_list_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.frontend_events_list_padding_pct = max(0, min(20, pad))
    if "frontend_events_list_heading" in request.form:
        heading = (request.form.get("frontend_events_list_heading") or "").strip()
        s.frontend_events_list_heading = heading[:200] or None
    if "frontend_events_list_subheading" in request.form:
        subheading = (request.form.get("frontend_events_list_subheading") or "").strip()
        s.frontend_events_list_subheading = subheading[:500] or None
    if "frontend_events_list_bg_dynamic_key" in request.form:
        from . import dynbg as _dynbg
        s.frontend_events_list_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_events_list_bg_dynamic_key"))
        s.frontend_events_list_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_events_list_bg_dynbg_config_json")
    db.session.commit()
    flash("Events list settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/announcements-list-template", methods=["POST"])
@admin_required
def frontend_announcements_list_template_save():
    """Persist the announcements-list template + container-width + page
    heading selections from the admin Templates page in one POST. Mirrors
    the events-list save endpoint exactly."""
    from .frontend import ANNOUNCEMENTS_LIST_TEMPLATES
    s = _get_site_setting()
    key = (request.form.get("frontend_announcements_list_template") or "").strip()
    if key in {t["key"] for t in ANNOUNCEMENTS_LIST_TEMPLATES}:
        s.frontend_announcements_list_template = key
    width = (request.form.get("frontend_announcements_list_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.frontend_announcements_list_width_mode = width
    if "frontend_announcements_list_max_width" in request.form:
        try:
            max_w = int(request.form.get("frontend_announcements_list_max_width") or 1160)
        except ValueError:
            max_w = 1160
        s.frontend_announcements_list_max_width = max(640, min(2400, max_w))
    if "frontend_announcements_list_padding_pct" in request.form:
        try:
            pad = int(request.form.get("frontend_announcements_list_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.frontend_announcements_list_padding_pct = max(0, min(20, pad))
    if "frontend_announcements_list_heading" in request.form:
        heading = (request.form.get("frontend_announcements_list_heading") or "").strip()
        s.frontend_announcements_list_heading = heading[:200] or None
    if "frontend_announcements_list_subheading" in request.form:
        subheading = (request.form.get("frontend_announcements_list_subheading") or "").strip()
        s.frontend_announcements_list_subheading = subheading[:500] or None
    if "frontend_announcements_list_submit_url" in request.form:
        submit_url = (request.form.get("frontend_announcements_list_submit_url") or "").strip()
        s.frontend_announcements_list_submit_url = submit_url[:500] or None
    if "frontend_announcements_list_bg_dynamic_key" in request.form:
        from . import dynbg as _dynbg
        s.frontend_announcements_list_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_announcements_list_bg_dynamic_key"))
        s.frontend_announcements_list_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_announcements_list_bg_dynbg_config_json")
    db.session.commit()
    flash("Announcements list settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/archive-template", methods=["POST"])
@admin_required
def frontend_archive_template_save():
    """Persist the /archive layout, pagination strategy, initial page
    size, and per-page dynamic-background selection from the admin
    Templates page. The archive reuses the events-list width/padding
    settings; everything else lives on `frontend_archive_*` columns."""
    from .frontend import ARCHIVE_TEMPLATES
    s = _get_site_setting()
    key = (request.form.get("frontend_archive_template") or "").strip()
    if key in {t["key"] for t in ARCHIVE_TEMPLATES}:
        s.frontend_archive_template = key
    mode = (request.form.get("frontend_archive_pagination_mode") or "").strip()
    if mode in ("infinite", "numbered"):
        s.frontend_archive_pagination_mode = mode
    if "frontend_archive_page_size" in request.form:
        try:
            size = int(request.form.get("frontend_archive_page_size") or 20)
        except ValueError:
            size = 20
        s.frontend_archive_page_size = max(1, min(200, size))
    if "frontend_archive_bg_dynamic_key" in request.form:
        from . import dynbg as _dynbg
        s.frontend_archive_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_archive_bg_dynamic_key"))
        s.frontend_archive_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_archive_bg_dynbg_config_json")
    db.session.commit()
    flash("Archive settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/stories-list-template", methods=["POST"])
@admin_required
def frontend_stories_list_template_save():
    """Persist the stories-list template + container-width + page heading
    selections from the admin Templates page in one POST. Mirrors the
    announcements-list save endpoint."""
    from .frontend import STORIES_LIST_TEMPLATES
    s = _get_site_setting()
    key = (request.form.get("frontend_stories_list_template") or "").strip()
    if key in {t["key"] for t in STORIES_LIST_TEMPLATES}:
        s.frontend_stories_list_template = key
    width = (request.form.get("frontend_stories_list_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.frontend_stories_list_width_mode = width
    if "frontend_stories_list_max_width" in request.form:
        try:
            max_w = int(request.form.get("frontend_stories_list_max_width") or 1160)
        except ValueError:
            max_w = 1160
        s.frontend_stories_list_max_width = max(640, min(2400, max_w))
    if "frontend_stories_list_padding_pct" in request.form:
        try:
            pad = int(request.form.get("frontend_stories_list_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.frontend_stories_list_padding_pct = max(0, min(20, pad))
    if "frontend_stories_list_heading" in request.form:
        heading = (request.form.get("frontend_stories_list_heading") or "").strip()
        s.frontend_stories_list_heading = heading[:200] or None
    if "frontend_stories_list_subheading" in request.form:
        subheading = (request.form.get("frontend_stories_list_subheading") or "").strip()
        s.frontend_stories_list_subheading = subheading[:500] or None
    if "frontend_stories_list_submit_form" in request.form:
        # Identifier validation: registry key OR ``custom:<id>`` where
        # the id matches an existing CustomForm row. Anything else (an
        # operator-edited curl payload, a stale dropdown value pointing
        # at a deleted form) is normalised back to NULL so the renderer
        # hides the button cleanly.
        from .forms_registry import form_by_key as _form_by_key
        raw = (request.form.get("frontend_stories_list_submit_form") or "").strip()
        valid = None
        if raw.startswith("custom:"):
            try:
                cf_id = int(raw.split(":", 1)[1])
                if CustomForm.query.get(cf_id):
                    valid = f"custom:{cf_id}"
            except (ValueError, IndexError):
                valid = None
        elif raw and _form_by_key(raw):
            valid = raw
        s.frontend_stories_list_submit_form = valid
    if "frontend_stories_list_submit_label" in request.form:
        label = (request.form.get("frontend_stories_list_submit_label") or "").strip()
        s.frontend_stories_list_submit_label = label[:100] or None
    if "frontend_stories_list_bg_dynamic_key" in request.form:
        from . import dynbg as _dynbg
        s.frontend_stories_list_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_stories_list_bg_dynamic_key"))
        s.frontend_stories_list_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_stories_list_bg_dynbg_config_json")
    db.session.commit()
    flash("Stories list settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/story-template", methods=["POST"])
@admin_required
def frontend_story_template_save():
    """Persist the per-story detail template selection."""
    from .frontend import STORY_TEMPLATES
    s = _get_site_setting()
    key = (request.form.get("frontend_story_template") or "").strip()
    if key in {t["key"] for t in STORY_TEMPLATES}:
        s.frontend_story_template = key
    if "frontend_story_bg_dynamic_key" in request.form:
        from . import dynbg as _dynbg
        s.frontend_story_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_story_bg_dynamic_key"))
        s.frontend_story_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_story_bg_dynbg_config_json")
    db.session.commit()
    flash("Story template settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/blog-list-template", methods=["POST"])
@admin_required
def frontend_blog_list_template_save():
    """Persist the blog-list template + container width + page heading
    selections from the admin Templates page. Mirrors the announcements-
    list save endpoint."""
    from .frontend import BLOG_LIST_TEMPLATES
    s = _get_site_setting()
    key = (request.form.get("frontend_blog_list_template") or "").strip()
    if key in {t["key"] for t in BLOG_LIST_TEMPLATES}:
        s.frontend_blog_list_template = key
    width = (request.form.get("frontend_blog_list_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.frontend_blog_list_width_mode = width
    if "frontend_blog_list_max_width" in request.form:
        try:
            max_w = int(request.form.get("frontend_blog_list_max_width") or 1160)
        except ValueError:
            max_w = 1160
        s.frontend_blog_list_max_width = max(640, min(2400, max_w))
    if "frontend_blog_list_padding_pct" in request.form:
        try:
            pad = int(request.form.get("frontend_blog_list_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.frontend_blog_list_padding_pct = max(0, min(20, pad))
    if "frontend_blog_list_heading" in request.form:
        heading = (request.form.get("frontend_blog_list_heading") or "").strip()
        s.frontend_blog_list_heading = heading[:200] or None
    if "frontend_blog_list_subheading" in request.form:
        subheading = (request.form.get("frontend_blog_list_subheading") or "").strip()
        s.frontend_blog_list_subheading = subheading[:500] or None
    if "frontend_blog_list_bg_dynamic_key" in request.form:
        from . import dynbg as _dynbg
        s.frontend_blog_list_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_blog_list_bg_dynamic_key"))
        s.frontend_blog_list_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_blog_list_bg_dynbg_config_json")
    db.session.commit()
    flash("Blog list settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/blog-post-template", methods=["POST"])
@admin_required
def frontend_blog_post_template_save():
    """Persist the per-blog-post detail template selection AND its
    container-width controls (same shape as the blog-list save)."""
    from .frontend import BLOG_POST_TEMPLATES
    s = _get_site_setting()
    key = (request.form.get("frontend_blog_post_template") or "").strip()
    if key in {t["key"] for t in BLOG_POST_TEMPLATES}:
        s.frontend_blog_post_template = key
    width = (request.form.get("frontend_blog_post_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.frontend_blog_post_width_mode = width
    if "frontend_blog_post_max_width" in request.form:
        try:
            max_w = int(request.form.get("frontend_blog_post_max_width") or 1160)
        except ValueError:
            max_w = 1160
        s.frontend_blog_post_max_width = max(640, min(2400, max_w))
    if "frontend_blog_post_padding_pct" in request.form:
        try:
            pad = int(request.form.get("frontend_blog_post_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.frontend_blog_post_padding_pct = max(0, min(20, pad))
    if "frontend_blog_post_bg_dynamic_key" in request.form:
        from . import dynbg as _dynbg
        s.frontend_blog_post_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_blog_post_bg_dynamic_key"))
        s.frontend_blog_post_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_blog_post_bg_dynbg_config_json")
    db.session.commit()
    flash("Blog post template settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/meetings-list-template", methods=["POST"])
@admin_required
def frontend_meetings_list_template_save():
    from .frontend import MEETINGS_LIST_TEMPLATES
    s = _get_site_setting()
    key = (request.form.get("frontend_meetings_list_template") or "").strip()
    if key in {t["key"] for t in MEETINGS_LIST_TEMPLATES}:
        s.frontend_meetings_list_template = key
    width = (request.form.get("frontend_meetings_list_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.frontend_meetings_list_width_mode = width
    if "frontend_meetings_list_max_width" in request.form:
        try:
            max_w = int(request.form.get("frontend_meetings_list_max_width") or 1160)
        except ValueError:
            max_w = 1160
        s.frontend_meetings_list_max_width = max(640, min(2400, max_w))
    if "frontend_meetings_list_padding_pct" in request.form:
        try:
            pad = int(request.form.get("frontend_meetings_list_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.frontend_meetings_list_padding_pct = max(0, min(20, pad))
    if "frontend_meetings_list_heading" in request.form:
        heading = (request.form.get("frontend_meetings_list_heading") or "").strip()
        s.frontend_meetings_list_heading = heading[:200] or None
    if "frontend_meetings_list_subheading" in request.form:
        subheading = (request.form.get("frontend_meetings_list_subheading") or "").strip()
        s.frontend_meetings_list_subheading = subheading[:500] or None
    # Pro Tips section — collect form fields into a JSON blob layered
    # over the defaults. Items default to the baked list when the admin
    # hasn't supplied a JSON override; we accept either a structured
    # JSON paste in `protips_items_json` or the form-array shape used
    # by the per-item editor (parsed via parse_faq with a custom
    # prefix). The empty / unparseable case stores NULL so the
    # frontend resolver falls back wholesale to defaults.
    import json as _json_pt
    import re as _re_pt
    _hex_re = _re_pt.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
    def _hex_or_blank(v):
        v = (v or "").strip()
        return v if _hex_re.match(v) else ""
    # The layout grid posts to this route on its own, without the Pro
    # Tips or sidebar-link fields; only rewrite a section when its
    # marker says the post carries it, or a layout switch wipes both.
    if "protips_section" in request.form:
        pt_cfg = {
            "enabled": request.form.get("protips_enabled") == "1",
            "heading": (request.form.get("protips_heading") or "").strip()[:200],
            "subheading": (request.form.get("protips_subheading") or "").strip()[:500],
            "icon": (request.form.get("protips_icon") or "").strip()[:64],
            "icon_color": _hex_or_blank(request.form.get("protips_icon_color")),
        }
        # Per-item form-array editor — same shape as the homepage FAQ
        # parser, but with a `protip_item_*` prefix. Items keyed by the
        # `protip_item_present` markers so submission order = render order.
        pt_items = []
        for raw_idx in request.form.getlist("protip_item_present"):
            try:
                i = int(raw_idx)
            except (TypeError, ValueError):
                continue
            question = (request.form.get(f"protip_item_{i}_question") or "").strip()
            answer = (request.form.get(f"protip_item_{i}_answer") or "").strip()
            ic = (request.form.get(f"protip_item_{i}_icon") or "").strip()
            ic_size = (request.form.get(f"protip_item_{i}_icon_size") or "").strip()
            if not (question or answer):
                continue
            try:
                sz = int(ic_size) if ic_size else 0
            except (TypeError, ValueError):
                sz = 0
            size_out = str(sz) if 12 <= sz <= 200 else ""
            pt_items.append({
                "icon": ic[:64],
                "icon_size": size_out,
                "question": question[:300],
                "answer": answer[:4000],
            })
        # When the editor submits any rows, that's the canonical list.
        # An entirely empty submission (admin removed every row) saves an
        # empty list so the section hides via the items-empty gate. No
        # JSON-textarea fallback path — the GUI is the source of truth.
        if request.form.getlist("protip_item_present"):
            pt_cfg["items"] = pt_items
        s.frontend_meetings_list_protips_json = _json_pt.dumps(pt_cfg)

    if "sidebar_links_section" in request.form:
        # Sidebar custom-links editor — same form-array pattern as protips,
        # keyed off `sidebar_link_present` so admin row order = render
        # order. Empty rows (missing label OR url) are silently dropped;
        # an entirely empty submission saves an empty list so the section
        # auto-hides via the `if list_sidebar_links` gate in the partial.
        sidebar_links = []
        for raw_idx in request.form.getlist("sidebar_link_present"):
            try:
                i = int(raw_idx)
            except (TypeError, ValueError):
                continue
            label = (request.form.get(f"sidebar_link_{i}_label") or "").strip()
            url = (request.form.get(f"sidebar_link_{i}_url") or "").strip()
            if not (label and url):
                continue
            link_type = (request.form.get(f"sidebar_link_{i}_type") or "internal").strip().lower()
            if link_type not in ("internal", "external"):
                link_type = "internal"
            sidebar_links.append({
                "label":           label[:200],
                "url":             url[:600],
                "link_type":       link_type,
                "open_in_new_tab": request.form.get(f"sidebar_link_{i}_new_tab") == "1",
            })
        s.frontend_meetings_list_sidebar_links_json = _json_pt.dumps(sidebar_links)

    if "frontend_meetings_list_bg_dynamic_key" in request.form:
        from . import dynbg as _dynbg
        s.frontend_meetings_list_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_meetings_list_bg_dynamic_key"))
        s.frontend_meetings_list_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_meetings_list_bg_dynbg_config_json")
    db.session.commit()
    flash("Meetings list settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/literature-library-template", methods=["POST"])
@admin_required
def frontend_literature_library_template_save():
    """Persist the Literature Library template selection. Today there's
    a single layout; the catalog gives the picker a place to land if
    a second one's added later. The bigger work — flipping individual
    libraries / items public — happens on each Library's own edit
    modal, not here."""
    from .frontend import LITERATURE_LIBRARY_TEMPLATES
    s = _get_site_setting()
    key = (request.form.get("frontend_literature_library_template") or "").strip()
    if key in {t["key"] for t in LITERATURE_LIBRARY_TEMPLATES}:
        s.frontend_literature_library_template = key
    if "frontend_literature_library_bg_dynamic_key" in request.form:
        from . import dynbg as _dynbg
        s.frontend_literature_library_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_literature_library_bg_dynamic_key"))
        s.frontend_literature_library_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_literature_library_bg_dynbg_config_json")
    db.session.commit()
    flash("Literature Library settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/printlist-template", methods=["POST"])
@admin_required
def frontend_printlist_template_save():
    """Persist the Printlist subheading, website, and page size. The
    Printlist has a single layout today so there's no template radio —
    the form is purely the configuration fields."""
    s = _get_site_setting()
    sub = (request.form.get("frontend_printlist_subheading") or "").strip()
    s.frontend_printlist_subheading = sub[:500] or None
    web = (request.form.get("frontend_printlist_website") or "").strip()
    s.frontend_printlist_website = web[:200] or None
    size = (request.form.get("frontend_printlist_page_size") or "").strip().lower()
    if size in ("letter", "legal"):
        s.frontend_printlist_page_size = size
    if "frontend_printlist_bg_dynamic_key" in request.form:
        from . import dynbg as _dynbg
        s.frontend_printlist_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_printlist_bg_dynamic_key"))
        s.frontend_printlist_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_printlist_bg_dynbg_config_json")
    db.session.commit()
    flash("Printlist settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/site-index-template", methods=["POST"])
@admin_required
def frontend_site_index_template_save():
    """Persist Site Index settings — layout choice, page heading copy,
    sort mode, per-section visibility toggles, and dynbg key. Each
    block uses field-presence checks so the cards-only layout form
    and the broader settings form can both POST to this URL without
    clobbering each other's fields."""
    from .frontend import SITE_INDEX_TEMPLATES
    s = _get_site_setting()
    if "frontend_site_index_template" in request.form:
        key = (request.form.get("frontend_site_index_template") or "").strip()
        if key in {t["key"] for t in SITE_INDEX_TEMPLATES}:
            s.frontend_site_index_template = key
    if "frontend_site_index_enabled_present" in request.form:
        s.frontend_site_index_enabled = request.form.get("frontend_site_index_enabled") == "1"
    if "frontend_site_index_heading" in request.form:
        h = (request.form.get("frontend_site_index_heading") or "").strip()
        s.frontend_site_index_heading = h[:200] or None
    if "frontend_site_index_subheading" in request.form:
        sub = (request.form.get("frontend_site_index_subheading") or "").strip()
        s.frontend_site_index_subheading = sub[:500] or None
    if "frontend_site_index_sort_mode" in request.form:
        sort = (request.form.get("frontend_site_index_sort_mode") or "").strip()
        if sort in ("grouped", "alpha"):
            s.frontend_site_index_sort_mode = sort
    # Per-section toggles. We only update when the form carries the
    # `<field>_present` marker so the cards-only POST doesn't blank
    # them all back to False (an unchecked checkbox just doesn't
    # appear in the form data).
    for col in ("show_pages", "show_meetings", "show_events",
                "show_announcements", "show_stories", "show_library"):
        marker = f"frontend_site_index_{col}_present"
        if marker in request.form:
            on = request.form.get(f"frontend_site_index_{col}") == "1"
            setattr(s, f"frontend_site_index_{col}", on)
    if "frontend_site_index_bg_dynamic_key" in request.form:
        from . import dynbg as _dynbg
        s.frontend_site_index_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_site_index_bg_dynamic_key"))
        s.frontend_site_index_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_site_index_bg_dynbg_config_json")
    db.session.commit()
    flash("Site Index settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/fellowships-list-template", methods=["POST"])
@admin_required
def frontend_fellowships_list_template_save():
    """Persist the /fellowships layout choice, container width, page
    heading copy, default sort mode, enable toggle, and dynbg config
    from the admin Templates page. Field-presence checks let multiple
    forms (cards-only picker vs the broader settings panel) POST here
    without clobbering each other's columns."""
    from .frontend import FELLOWSHIPS_LIST_TEMPLATES
    s = _get_site_setting()
    if "frontend_fellowships_list_template" in request.form:
        key = (request.form.get("frontend_fellowships_list_template") or "").strip()
        if key in {t["key"] for t in FELLOWSHIPS_LIST_TEMPLATES}:
            s.frontend_fellowships_list_template = key
    if "frontend_fellowships_enabled_present" in request.form:
        s.frontend_fellowships_enabled = request.form.get("frontend_fellowships_enabled") == "1"
    width = (request.form.get("frontend_fellowships_list_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.frontend_fellowships_list_width_mode = width
    if "frontend_fellowships_list_max_width" in request.form:
        try:
            max_w = int(request.form.get("frontend_fellowships_list_max_width") or 1160)
        except ValueError:
            max_w = 1160
        s.frontend_fellowships_list_max_width = max(640, min(2400, max_w))
    if "frontend_fellowships_list_padding_pct" in request.form:
        try:
            pad = int(request.form.get("frontend_fellowships_list_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.frontend_fellowships_list_padding_pct = max(0, min(20, pad))
    if "frontend_fellowships_list_heading" in request.form:
        heading = (request.form.get("frontend_fellowships_list_heading") or "").strip()
        s.frontend_fellowships_list_heading = heading[:200] or None
    if "frontend_fellowships_list_subheading" in request.form:
        subheading = (request.form.get("frontend_fellowships_list_subheading") or "").strip()
        s.frontend_fellowships_list_subheading = subheading[:500] or None
    if "frontend_fellowships_list_sort_mode" in request.form:
        sort = (request.form.get("frontend_fellowships_list_sort_mode") or "").strip()
        if sort in ("name-asc", "name-desc", "country-asc", "newest", "oldest"):
            s.frontend_fellowships_list_sort_mode = sort
    if "frontend_fellowships_list_bg_dynamic_key" in request.form:
        from . import dynbg as _dynbg
        s.frontend_fellowships_list_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_fellowships_list_bg_dynamic_key"))
        s.frontend_fellowships_list_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_fellowships_list_bg_dynbg_config_json")
    db.session.commit()
    flash("Fellowships list settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/submission-form-template", methods=["POST"])
@admin_required
def frontend_submission_form_template_save():
    """Persist the /submissionform layout choice, container width,
    and standalone dynbg config from the admin Templates page. Heading,
    subheading, intro copy, and form behaviour (allowed types, success
    message, submit label) are managed on Forms admin, not here — this
    endpoint only owns the appearance dimensions."""
    from .frontend import SUBMISSION_FORM_TEMPLATES
    s = _get_site_setting()
    if "frontend_submission_form_template" in request.form:
        key = (request.form.get("frontend_submission_form_template") or "").strip()
        if key in {t["key"] for t in SUBMISSION_FORM_TEMPLATES}:
            s.frontend_submission_form_template = key
    width = (request.form.get("frontend_submission_form_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.frontend_submission_form_width_mode = width
    if "frontend_submission_form_max_width" in request.form:
        try:
            max_w = int(request.form.get("frontend_submission_form_max_width") or 720)
        except ValueError:
            max_w = 720
        s.frontend_submission_form_max_width = max(480, min(2400, max_w))
    if "frontend_submission_form_padding_pct" in request.form:
        try:
            pad = int(request.form.get("frontend_submission_form_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.frontend_submission_form_padding_pct = max(0, min(20, pad))
    if "frontend_submission_form_bg_dynamic_key" in request.form:
        from . import dynbg as _dynbg
        s.frontend_submission_form_bg_dynamic_key = _dynbg.normalize(
            request.form.get("frontend_submission_form_bg_dynamic_key"))
        s.frontend_submission_form_bg_dynbg_config_json = _dynbg_config_from_form(
            request.form, "frontend_submission_form_bg_dynbg_config_json")
    db.session.commit()
    flash("Submission form layout saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/event-template", methods=["POST"])
@admin_required
def frontend_event_template_save():
    from .frontend import EVENT_TEMPLATES
    s = _get_site_setting()
    key = (request.form.get("frontend_event_template") or "").strip()
    if key in {t["key"] for t in EVENT_TEMPLATES}:
        s.frontend_event_template = key
        db.session.commit()
        flash(f"Event template set to {key}", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


_CUSTOM_LAYOUT_BLOCK_TYPES = {
    "hero", "quick_links", "meetings", "events", "about", "contact",
    "features", "cta", "stats", "testimonials", "faq", "inclusion", "split",
}

# Block types valid inside a Page custom layout. Mirrors the keys of
# `_PAGE_BLOCK_CATALOG` plus `split` (which the page route expands into
# a real two-column container at preset-apply time). Distinct from the
# homepage set since pages compose generic content blocks (paragraphs,
# headings, images, …) rather than the homepage's site-section blocks.
_PAGE_LAYOUT_BLOCK_TYPES = {
    "split", "container", "heading", "paragraph", "image", "button",
    "list", "callout", "video", "code", "separator", "toc_sidebar", "icon",
    # Homepage section blocks made available to content pages too.
    # `hero` embeds the site-wide hero (Settings → Frontend → Hero
    # drives every instance). `meetings` / `events` carry their own
    # per-instance config (same defaults as the homepage's section
    # blocks) and the page route pre-fetches the matching rows.
    # `features` is a self-contained cards block — heading / subheading
    # plus an inline list of {icon, title, body, href, …} items.
    # `faq` is a list of {question, answer, icon, icon_size} accordion
    # items; the public render's section heading is hardcoded (same as
    # the homepage's behaviour).
    "hero", "meetings", "events", "features", "faq",
}

# Block types valid inside a footer custom layout. The footer dispatcher
# (frontend/footers/_custom.html) walks these in order; each renders the
# matching `frontend/footers/blocks/_<type>.html` partial which reads
# from the shared structured content (footer_content(site)).
_FOOTER_BLOCK_TYPES = {
    "brand", "link_columns", "social_row", "secondary_nav", "copyright",
    "divider", "spacer", "meeting_locations", "contact_section",
    "powered_by", "admin_login", "privacy_links",
}


_FOOTER_VALID_COLS = {1, 2, 3, 4}


def _normalize_footer_blocks(raw_list):
    """Validate a footer custom-layout block list. The canonical shape is:
        [{"type": "row", "cols": 1-4,
          "columns": [[{type: <block-type>}, ...], ...]}, ...]
    The auto-migration path: a legacy flat list ([{type: <bt>}, ...]) gets
    wrapped in a single 1-column row so older saves keep rendering after
    the rows+cols upgrade. Block types must be in _FOOTER_BLOCK_TYPES;
    column count clamps to 1-4; columns past `cols` are dropped, missing
    columns are padded with empty arrays."""
    if not raw_list:
        return []
    out = []
    legacy_flat = []  # any top-level non-row entries collected here
    for b in raw_list:
        if not isinstance(b, dict):
            continue
        t = (b.get("type") or "").strip()
        if t == "row":
            try:
                cols = int(b.get("cols") or 1)
            except (TypeError, ValueError):
                cols = 1
            if cols not in _FOOTER_VALID_COLS:
                cols = 1
            raw_columns = b.get("columns") or []
            columns = []
            for col in raw_columns[:cols]:
                if not isinstance(col, list):
                    columns.append([])
                    continue
                clean = []
                for bb in col:
                    if isinstance(bb, dict) and bb.get("type") in _FOOTER_BLOCK_TYPES:
                        clean.append({"type": bb["type"]})
                columns.append(clean)
            while len(columns) < cols:
                columns.append([])
            out.append({"type": "row", "cols": cols, "columns": columns})
        elif t in _FOOTER_BLOCK_TYPES:
            legacy_flat.append({"type": t})
    # Wrap any top-level legacy blocks as one 1-col row so the saved
    # layout still renders.
    if legacy_flat:
        out.insert(0 if not out else len(out),
                   {"type": "row", "cols": 1, "columns": [legacy_flat]})
    return out


_SPLIT_VALID_WIDTHS = {"boxed", "full"}
_SPLIT_VALID_SPACING = {"none", "tight", "default", "loose"}
_SPLIT_HEX_RE = _re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


def _normalize_blocks(raw_list, allowed_types=None):
    """Recursively walk a list of {type,...} dicts from the builder.
    Drops unknown block types. For 'split' blocks, recurses into
    `left` / `right` AND round-trips the split's spacing + appearance
    settings (width, padding, top/bottom gap, inner gap, bg color) so
    editing the layout structure in the builder doesn't blow them away.
    The legacy `margin` field — which used to control top + bottom gap
    together — is migrated into `gap_top` + `gap_bottom` on read so old
    layouts upgrade transparently.

    `allowed_types` defaults to the homepage whitelist; pass
    `_PAGE_LAYOUT_BLOCK_TYPES` for the page admin's builder."""
    if allowed_types is None:
        allowed_types = _CUSTOM_LAYOUT_BLOCK_TYPES
    out = []
    for b in (raw_list or []):
        t = ""
        left = right = None
        if isinstance(b, dict):
            t = (b.get("type") or "").strip()
            left = b.get("left")
            right = b.get("right")
        else:
            t = str(b).strip()
        if t not in allowed_types:
            continue
        if t == "split":
            norm = {
                "type": "split",
                "left":  _normalize_blocks(left or [], allowed_types),
                "right": _normalize_blocks(right or [], allowed_types),
            }
            if isinstance(b, dict):
                w = (b.get("width") or "").strip().lower()
                p = (b.get("padding") or "").strip().lower()
                gt = (b.get("gap_top") or "").strip().lower()
                gb = (b.get("gap_bottom") or "").strip().lower()
                gp = (b.get("gap") or "").strip().lower()
                bg = (b.get("bg_color") or "").strip()
                # Legacy migration: pre-existing layouts stored a single
                # `margin` field; copy it forward into both new fields if
                # the new ones aren't explicitly set.
                legacy_m = (b.get("margin") or "").strip().lower()
                if legacy_m in _SPLIT_VALID_SPACING:
                    if not gt: gt = legacy_m
                    if not gb: gb = legacy_m

                if w in _SPLIT_VALID_WIDTHS:  norm["width"] = w
                if p in _SPLIT_VALID_SPACING: norm["padding"] = p
                if gt in _SPLIT_VALID_SPACING: norm["gap_top"] = gt
                if gb in _SPLIT_VALID_SPACING: norm["gap_bottom"] = gb
                if gp in _SPLIT_VALID_SPACING: norm["gap"] = gp
                for pk in ("pad_left_pct", "pad_right_pct"):
                    try:
                        n = int(b.get(pk) or 0)
                    except (TypeError, ValueError):
                        n = 0
                    n = max(0, min(50, n))
                    if n: norm[pk] = n
                if bg and _SPLIT_HEX_RE.match(bg): norm["bg_color"] = bg
                bg_l = (b.get("bg_color_left") or "").strip()
                bg_r = (b.get("bg_color_right") or "").strip()
                if bg_l and _SPLIT_HEX_RE.match(bg_l): norm["bg_color_left"] = bg_l
                if bg_r and _SPLIT_HEX_RE.match(bg_r): norm["bg_color_right"] = bg_r
                if b.get("bg_dark_mode"): norm["bg_dark_mode"] = True
            out.append(norm)
        elif t == "container":
            # Container blocks recurse into a `blocks` array — same
            # whitelist as the parent, so nested containers are allowed
            # but disallowed types (e.g. split inside container, which
            # the builder UI also blocks) get dropped.
            inner = b.get("blocks") if isinstance(b, dict) else None
            cont = {
                "type": "container",
                "blocks": _normalize_blocks(inner or [], allowed_types),
            }
            # Preserve container-level dynbg state on layout-template
            # saves so a layout that ships a textured container makes
            # it through the normalizer with its picks intact. Each
            # value gates through the dynbg helpers so the layout
            # JSON can never carry an unknown overlay key or invalid
            # hex colour.
            from . import dynbg as _dynbg
            if isinstance(b, dict):
                _bk = _dynbg.normalize(b.get("bg_dynamic_key"))
                if _bk:
                    cont["bg_dynamic_key"] = _bk
                _bo = _dynbg.normalize_overlay(b.get("bg_dynbg_overlay"))
                if _bo:
                    cont["bg_dynbg_overlay"] = _bo
                _bcols = [c for c in _dynbg.normalize_colors(b.get("bg_dynbg_colors") or []) if c]
                if _bcols:
                    cont["bg_dynbg_colors"] = _bcols
                _bsc = _dynbg.normalize_scope(b.get("bg_dynbg_overlay_scope"))
                if _bsc and _bsc != "all":
                    cont["bg_dynbg_overlay_scope"] = _bsc
                _bsz = _dynbg.normalize_float(b.get("bg_dynbg_overlay_size"),
                                                _dynbg.NOISE_SIZE_MIN,
                                                _dynbg.NOISE_SIZE_MAX, None)
                if _bsz is not None and abs(_bsz - _dynbg.NOISE_SIZE_DEFAULT) > 1e-6:
                    cont["bg_dynbg_overlay_size"] = round(_bsz, 3)
                _bin = _dynbg.normalize_float(b.get("bg_dynbg_overlay_intensity"),
                                                _dynbg.NOISE_INTENSITY_MIN,
                                                _dynbg.NOISE_INTENSITY_MAX, None)
                if _bin is not None and abs(_bin - _dynbg.NOISE_INTENSITY_DEFAULT) > 1e-6:
                    cont["bg_dynbg_overlay_intensity"] = round(_bin, 4)
                if b.get("bg_dynbg_randomize"):
                    cont["bg_dynbg_randomize"] = True
            out.append(cont)
        else:
            out.append({"type": t})
    return out


@bp.route("/frontend/custom-layout/save", methods=["POST"])
@admin_required
def frontend_custom_layout_save():
    """Persist a user-created layout from the drag-and-drop builder.
    Returns JSON {ok, key, layout} so the picker can re-render and
    auto-select the new entry. The optional `kind` field on the JSON
    payload lets the same endpoint serve homepage AND footer (and any
    future structural layout). Defaults to 'homepage' for backwards
    compat with existing builder calls."""
    import json as _json
    payload = request.get_json(silent=True) or {}
    kind = (payload.get("kind") or "homepage").strip().lower()
    if kind == "footer":
        blocks = _normalize_footer_blocks(payload.get("blocks") or [])
    elif kind == "homepage":
        blocks = _normalize_blocks(payload.get("blocks") or [])
    elif kind == "page":
        blocks = _normalize_blocks(payload.get("blocks") or [],
                                    allowed_types=_PAGE_LAYOUT_BLOCK_TYPES)
    else:
        return jsonify(ok=False, error=f"Unknown layout kind: {kind}"), 400
    if not blocks:
        return jsonify(ok=False, error="At least one block is required"), 400
    raw_name = (payload.get("name") or "").strip()[:120] or "Custom layout"
    # Generate a unique key from the name + a numeric suffix.
    base = _re.sub(r"[^a-z0-9]+", "-", raw_name.lower()).strip("-") or "custom"
    candidate = base
    i = 1
    while CustomLayout.query.filter_by(key=candidate).first() is not None:
        i += 1
        candidate = f"{base}-{i}"
    row = CustomLayout(
        key=candidate, name=raw_name,
        description=f"Custom layout · {len(blocks)} block{'' if len(blocks)==1 else 's'}",
        blocks_json=_json.dumps(blocks),
        kind=kind, is_prebuilt=False,
    )
    db.session.add(row)
    db.session.commit()
    return jsonify(ok=True, key=row.key, name=row.name)


@bp.route("/frontend/custom-layout/<key>/update", methods=["POST"])
@admin_required
def frontend_custom_layout_update(key):
    """Replace a custom layout's name + blocks. Pre-built layouts seeded
    via _seed_custom_layouts are read-only — admins can clone them by
    using "Custom layout" in the picker but not edit the originals.
    Dispatches to the right block-type validator based on row.kind."""
    import json as _json
    row = CustomLayout.query.filter_by(key=key).first() or abort(404)
    if row.is_prebuilt:
        return jsonify(ok=False, error="Built-in layouts can't be edited"), 400
    payload = request.get_json(silent=True) or {}
    if row.kind == "footer":
        blocks = _normalize_footer_blocks(payload.get("blocks") or [])
    elif row.kind == "page":
        blocks = _normalize_blocks(payload.get("blocks") or [],
                                    allowed_types=_PAGE_LAYOUT_BLOCK_TYPES)
    else:
        blocks = _normalize_blocks(payload.get("blocks") or [])
    if not blocks:
        return jsonify(ok=False, error="At least one block is required"), 400
    raw_name = (payload.get("name") or "").strip()[:120] or row.name
    row.name = raw_name
    row.description = f"Custom layout · {len(blocks)} block{'' if len(blocks)==1 else 's'}"
    row.blocks_json = _json.dumps(blocks)
    db.session.commit()
    return jsonify(ok=True, key=row.key, name=row.name)


@bp.route("/frontend/custom-layout/<key>/delete", methods=["POST"])
@admin_required
def frontend_custom_layout_delete(key):
    """Delete a custom layout. If the deleted layout was active on a
    page that uses it, fall back to the default 'classic' layout for
    that kind so the public site doesn't render against a missing key."""
    row = CustomLayout.query.filter_by(key=key).first() or abort(404)
    if row.is_prebuilt:
        return jsonify(ok=False, error="Built-in layouts can't be deleted"), 400
    s = _get_site_setting()
    if row.kind == "homepage" and s.frontend_homepage_template == row.key:
        s.frontend_homepage_template = "classic"
    if row.kind == "footer" and s.frontend_footer_template == row.key:
        s.frontend_footer_template = "classic"
    db.session.delete(row)
    db.session.commit()
    return jsonify(ok=True)


@bp.route("/frontend/theme-save", methods=["POST"])
@admin_required
def frontend_theme_save():
    """Apply a visual theme, with per-theme state persistence.

    Form fields:
      • ``frontend_theme`` — the theme to apply (defaults to the current one,
        so the modal can also re-apply a mode to the active theme).
      • ``restore_mode`` — ``last`` (default) restores the chosen theme's last
        saved state; ``default`` applies its built-in defaults.

    State model: switching AWAY from a theme snapshots its appearance fields
    so it can be returned to later; the current theme is also snapshotted the
    first time the switcher is ever used, so its look is never unrecoverable.
    Restoring a theme that was never customised falls back to its built-in
    defaults (so one theme's overrides never bleed into another).

    Cascades the chosen key to the header + mega-menu, and to the footer /
    homepage only when the theme ships a matching layout. Non-destructive:
    only appearance fields are touched — page/popup ``blocks_json`` and footer
    content are never changed.
    """
    from .frontend import (THEMES, THEME_DEFAULT_MODE,
                           FOOTER_TEMPLATES, HOMEPAGE_TEMPLATES,
                           load_theme_states, save_theme_states,
                           snapshot_theme_state, apply_theme_state,
                           reset_theme_state)
    from .models import CustomLayout
    s = _get_site_setting()
    cur = s.frontend_theme or "classic"
    key = (request.form.get("frontend_theme") or "").strip()
    if key not in {t["key"] for t in THEMES}:
        key = cur
    restore_mode = (request.form.get("restore_mode") or "last").strip()
    if restore_mode not in ("last", "default"):
        restore_mode = "last"
    states = load_theme_states(s)
    switching = (key != cur)

    # Always remember the theme we're leaving (and capture the very first
    # theme we touch) so a "Return to last saved state" later has something
    # to come back to — and a Reset is always undoable.
    if switching or cur not in states:
        states[cur] = snapshot_theme_state(s)

    if switching:
        s.frontend_theme = key
        s.frontend_header_template = key
        s.frontend_megamenu_template = key
        footer_keys = {t["key"] for t in FOOTER_TEMPLATES} | {
            cl.key for cl in CustomLayout.query.filter_by(kind="footer").all()}
        if key in footer_keys:
            s.frontend_footer_template = key
        homepage_keys = {t["key"] for t in HOMEPAGE_TEMPLATES} | {
            cl.key for cl in CustomLayout.query.filter_by(kind="homepage").all()}
        if key in homepage_keys:
            s.frontend_homepage_template = key
        if key in THEME_DEFAULT_MODE:
            s.frontend_default_theme = THEME_DEFAULT_MODE[key]

    if restore_mode == "default":
        reset_theme_state(s, key)
        flash(f"“{key}” applied with built-in defaults", "success")
    else:  # "last"
        if key in states:
            apply_theme_state(s, states[key])
            flash(f"“{key}” restored to its last saved state", "success")
        else:
            # Never visited → start from defaults so no other theme's
            # overrides bleed in.
            reset_theme_state(s, key)
            flash(f"Theme set to “{key}”", "success")
    save_theme_states(s, states)
    db.session.commit()
    return redirect(_safe_referrer() or url_for("main.frontend_dashboard"))


@bp.route("/frontend/pages")
@admin_required
def frontend_pages():
    """Every page, the homepage first, as cards or a list; each opens the
    page editor, where the selector menu moves between pages."""
    from .content_index import page_groups
    s = _get_site_setting()
    return render_template("frontend_content_index.html", site=s, kind="page",
                           groups=page_groups(s), page_layouts=_page_layouts_for_picker())


# Block catalog for the page-layout drag-and-drop builder. Lists every
# content block type the admin can drop into a custom page layout. Maps
# 1:1 to the JS BlockEditor's BLOCK_TYPES, plus icon strings drawn from
# the same Lucide set the rest of the admin uses.
_PAGE_BLOCK_CATALOG = [
    {"key": "split",     "name": "Two-panel row",
     "icon": "columns",
     "desc": "Side-by-side layout with two drop zones — the page applies it as a real two-column container."},
    {"key": "split3",    "name": "Three-panel row",
     "icon": "layout-grid",
     "desc": "Three-column layout with three drop zones — equal-width grid container with three inner containers ready for content."},
    {"key": "container", "name": "Container",
     "icon": "layout-grid",
     "desc": "Nested layout primitive — flex/grid, padding, gap, background, border, hover. Drop other blocks inside."},
    {"key": "toc_sidebar", "name": "Wiki sidebar",
     "icon": "panel-left",
     "desc": "Sticky 'On this page' table of contents built from the page's heading blocks. Place inside a column to get a wiki-style sidebar."},
    {"key": "heading",   "name": "Heading",
     "icon": "heading",
     "desc": "Section heading (H2-H5)."},
    {"key": "paragraph", "name": "Text",
     "icon": "type",
     "desc": "Markdown paragraph or rich-text block."},
    {"key": "image",     "name": "Image",
     "icon": "image",
     "desc": "Image with alt text + optional caption."},
    {"key": "icon",      "name": "Icon",
     "icon": "star",
     "desc": "Single Lucide / custom icon with size, colour, dark-mode colour, alignment, and optional click-through link."},
    {"key": "button",    "name": "Button",
     "icon": "mouse-pointer-click",
     "desc": "Primary, secondary, or fully-custom CTA button."},
    {"key": "list",      "name": "List",
     "icon": "list",
     "desc": "Bulleted / numbered list — renders as numbered step cards in showcase layouts."},
    {"key": "callout",   "name": "Callout",
     "icon": "alert-triangle",
     "desc": "Info / warn / danger / success callout box."},
    {"key": "video",     "name": "Video",
     "icon": "video",
     "desc": "HTML5 video with optional poster."},
    {"key": "lottie",    "name": "Lottie animation",
     "icon": "sparkles",
     "desc": "Embed a Bodymovin / Lottie JSON animation. Loops, autoplays, and scales to its column."},
    {"key": "intergroup_member", "name": "Intergroup Member",
     "icon": "users",
     "desc": "Render a single officer's contact info (position, name, phone, email). Pulls live from Settings → Global → Intergroup Officers."},
    {"key": "intergroup_member_roster", "name": "Officer Roster",
     "icon": "users",
     "desc": "Loop every Intergroup Officer into a 2- or 3-column card grid. Toggle which fields to show; editing a row in Settings → Global propagates everywhere."},
    {"key": "library",   "name": "Library",
     "icon": "book-open",
     "desc": "Render any Library's items in your chosen style (bulleted list, plain list, or card grid). Pick the whole library or hand-select specific items."},
    {"key": "code",      "name": "Code",
     "icon": "code",
     "desc": "Monospace code block with optional language hint."},
    {"key": "separator", "name": "Divider",
     "icon": "minus",
     "desc": "Horizontal hairline separator."},
    {"key": "hero", "name": "Hero",
     "icon": "image",
     "desc": "Embed the site-wide hero (heading, subheading, CTA buttons, background style). Pulls live from Settings → Frontend → Hero so every page using the block stays in sync."},
    {"key": "meetings", "name": "Meetings list",
     "icon": "calendar-clock",
     "desc": "Live list of meetings filtered by your choice of window (today, next 24h, this week, all). Same configurable card grid the homepage uses."},
    {"key": "events", "name": "Upcoming events",
     "icon": "calendar",
     "desc": "Upcoming-events list pulled from the Posts module. Same configurable list block the homepage uses."},
    {"key": "features", "name": "Features",
     "icon": "layout-grid",
     "desc": "Up to six clickable cards with icon, title, and Markdown body. Same configurable cards grid the homepage 'Features' section uses."},
    {"key": "faq", "name": "FAQ",
     "icon": "help-circle",
     "desc": "Up to twenty accordion items with optional per-question icon. Markdown answers, drag-to-reorder. Same accordion the homepage FAQ section uses."},
]


def _page_layouts_for_picker():
    """Return all page layout rows ordered presets-first-then-custom,
    matching the homepage / footer pickers' sort order."""
    return (CustomLayout.query
            .filter_by(kind="page")
            .order_by(CustomLayout.is_prebuilt.desc(), CustomLayout.created_at)
            .all())


def _page_active_layout(page, layouts):
    """Resolve the page's active layout row. Returns the matching
    CustomLayout, or None when the page is on 'custom' or the saved
    layout was deleted."""
    if not page or not page.layout_key or page.layout_key == "custom":
        return None
    return next((l for l in layouts if l.key == page.layout_key), None)


def _layout_block_shape(b):
    """Return a structural signature for a single block, ignoring
    user-content fields (text, md, src, items, alt, label, url, etc.)
    Used to detect whether a page has been structurally edited away
    from its prebuilt layout's stamped shape — content edits don't
    count as customization, only structural ones (added / removed /
    rearranged blocks, changed container display / grid columns)."""
    if not isinstance(b, dict):
        return None
    t = b.get("type")
    if not t:
        return None
    sig = {"type": t}
    if t == "container":
        d = b.get("data") or {}
        sig["display"] = d.get("display", "flex")
        sig["grid_columns"] = d.get("grid_columns", "")
        sig["blocks"] = [_layout_block_shape(c) for c in (d.get("blocks") or [])]
        sig["blocks"] = [s for s in sig["blocks"] if s is not None]
    return sig


def _layout_section_shape(sections):
    """Walk a sections list and return a hashable signature for the
    structural (non-titled, non-orphan) sections. Skips orphan bins
    and titled sections — only the layout-stamped UNTITLED sections
    contribute, since those are what the layout owns."""
    out = []
    for s in (sections or []):
        if not isinstance(s, dict):
            continue
        if s.get("_orphans"):
            continue
        if (s.get("title") or "").strip():
            continue
        out.append([_layout_block_shape(b) for b in (s.get("blocks") or [])])
    return out


def _page_is_customized(page, active_layout):
    """True when the page's structural shape deviates from what the
    active layout would stamp fresh. Always False for `layout_key=custom`
    (free-form pages don't have a template to deviate from), and for
    pages with no active layout. Orphan-bin content also flags as
    customized — those are blocks the admin lifted out of the layout
    that haven't been re-placed yet."""
    if not active_layout:
        return False
    if not page or not page.layout_key or page.layout_key == "custom":
        return False
    import json as _json
    try:
        page_sections = _json.loads(page.blocks_json or "[]") or []
        preset_entries = _json.loads(active_layout.blocks_json or "[]") or []
    except (ValueError, TypeError):
        return False
    # Anything in the orphan bin = structural drift = customized.
    for s in page_sections:
        if isinstance(s, dict) and s.get("_orphans") and (s.get("blocks") or []):
            return True
    # Compare structural shape: stamp the layout fresh and diff
    # signatures. Identical shape (same number of untitled sections,
    # each with the same block types nested the same way) = not
    # customized.
    expected_sections = []
    for entry in preset_entries:
        b = _instantiate_preset_entry(entry)
        if b:
            expected_sections.append({"title": "", "blocks": [b]})
    return _layout_section_shape(page_sections) != _layout_section_shape(expected_sections)


def _hero_block_modal_proxy(data):
    """Build a SimpleNamespace shim that mirrors `SiteSetting.frontend_hero_*`
    attribute names from a hero block's `data` dict. Lets the page hero
    modal reuse the homepage hero modal's markup verbatim — the markup
    references `site.frontend_hero_<x>` throughout; we hand it this
    proxy instead. Keys mirror the homepage's column names so admins
    edit the same fields in either context."""
    from types import SimpleNamespace
    d = data or {}
    sw_raw = d.get("bg_sinewave_colors") or []
    return SimpleNamespace(
        frontend_hero_heading=d.get("heading", ""),
        frontend_hero_subheading=d.get("subheading", ""),
        frontend_tagline=d.get("eyebrow", ""),
        frontend_tagline_enabled=bool(d.get("tagline_enabled", True)),
        frontend_hero_heading_font=d.get("heading_font", "fraunces"),
        frontend_hero_heading_size=d.get("heading_size_pct", 100),
        frontend_hero_heading_grad_start=d.get("heading_grad_start", "#0f172a"),
        frontend_hero_heading_grad_end=d.get("heading_grad_end", "#374151"),
        # Dark-mode gradient stops. Defaults match the existing dark
        # hero CSS (`#fff → #94a3b8`) so unedited blocks render the
        # same in dark mode as they did before the field existed.
        frontend_hero_heading_grad_start_dark=d.get("heading_grad_start_dark", "#ffffff"),
        frontend_hero_heading_grad_end_dark=d.get("heading_grad_end_dark", "#94a3b8"),
        frontend_hero_subheading_font=d.get("subheading_font", "inter"),
        frontend_hero_subheading_size=d.get("subheading_size_pct", 100),
        frontend_hero_subheading_color=d.get("subheading_color", "#475569"),
        # Same dark-mode default for subheading — `#94a3b8` matches
        # the existing hardcoded dark colour.
        frontend_hero_subheading_color_dark=d.get("subheading_color_dark", "#94a3b8"),
        frontend_hero_text_dynamic=bool(d.get("text_dynamic", False)),
        frontend_hero_height_vh_desktop=d.get("height_vh_desktop", 0),
        frontend_hero_height_vh_mobile=d.get("height_vh_mobile", 0),
        frontend_hero_bg_style=d.get("bg_style", "solid"),
        frontend_hero_bg_color=d.get("bg_color", ""),
        frontend_hero_bg_color_2=d.get("bg_color_2", ""),
        frontend_hero_bg_gradient_angle=d.get("bg_gradient_angle", 180),
        frontend_hero_bg_image_mode=d.get("bg_image_mode", "cover"),
        frontend_hero_bg_image_scale=d.get("bg_image_scale", 100),
        frontend_hero_bg_hue=d.get("bg_hue", 225),
        frontend_hero_bg_hue_2=d.get("bg_hue_2", 170),
        frontend_hero_bg_blur=d.get("bg_blur", 80),
        frontend_hero_bg_opacity=d.get("bg_opacity", 45),
        frontend_hero_bg_randomize=bool(d.get("bg_randomize", False)),
        frontend_hero_sinewave_colors_list=sw_raw if isinstance(sw_raw, list) else [],
        frontend_hero_bg_video_speed=d.get("bg_video_speed", 100),
        frontend_hero_bg_dynamic_key=d.get("bg_dynamic_key", ""),
        frontend_hero_particle_enabled=bool(d.get("particle_enabled", False)),
        frontend_hero_particle_effect=d.get("particle_effect", "stars"),
        frontend_hero_particle_speed=d.get("particle_speed", 100),
        frontend_hero_particle_size=d.get("particle_size", 100),
        # Opacity + per-mode ink. Blocks saved before these existed have
        # no keys, and the defaults (opaque white) are exactly what the
        # canvas painted when the colour was hard-coded.
        frontend_hero_particle_opacity=d.get("particle_opacity", 100),
        # Dark-mode opacity falls back to the light value, so a block
        # that set one opacity before the split keeps rendering at that
        # strength in both themes until the admin splits them.
        frontend_hero_particle_opacity_dark=d.get(
            "particle_opacity_dark", d.get("particle_opacity", 100)),
        frontend_hero_particle_color=d.get("particle_color", ""),
        frontend_hero_particle_color_dark=d.get("particle_color_dark", ""),
    )


def _meetings_block_modal_proxy(data):
    """Build a dict shim that mirrors the homepage macro's
    `block_content._meetings` shape from a per-page meetings block's
    `data` dict. The page meetings modal partial reuses the homepage's
    `editor_meetings()` macro markup verbatim — the markup references
    `_ms.<key>` throughout (where `_ms = block_content._meetings`); we
    just pass our block's data through `MEETINGS_DEFAULTS` so missing
    keys fall back to the same defaults the public renderer uses."""
    from .blocks import MEETINGS_DEFAULTS
    d = data or {}
    return {**MEETINGS_DEFAULTS, **d}


def _events_block_modal_proxy(data):
    """Same shim pattern as `_meetings_block_modal_proxy` for the
    per-page upcoming-events block. The modal partial reuses the
    homepage's `editor_events()` macro markup verbatim; the macro
    reads `_es.<key>` (where `_es = block_content._events`) so we
    merge with `EVENTS_DEFAULTS` and hand the dict in as `vals`."""
    from .blocks import EVENTS_DEFAULTS
    d = data or {}
    return {**EVENTS_DEFAULTS, **d}


def _features_block_modal_proxy(data):
    """Per-page features block proxy. Mirrors the homepage's
    `block_content.features` shape so the page modal can reuse the
    homepage's `editor_features()` macro markup. The cards list is
    rendered empty server-side and populated by `page_features_modal.js`
    on pill click — so the initial proxy needs heading / subheading
    keys but an empty `items` list, regardless of what defaults
    `DEFAULTS["features"]` carries (otherwise the placeholder cards
    would flash before JS overwrites them)."""
    d = data or {}
    return {
        "heading": d.get("heading") or "",
        "subheading": d.get("subheading") or "",
        "items": [],
    }


def _faq_block_modal_proxy(data):
    """Per-page FAQ block proxy. Same flash-prevention pattern as
    features: the modal renders an empty `items` list server-side
    and `page_faq_modal.js` clones the `<template>` once per saved
    item on pill click. Heading + subheading are exposed for per-page
    overrides — the public partial falls back to the homepage's
    hardcoded strings when these are empty, so cleared values still
    produce a valid section-head."""
    d = data or {}
    return {
        "heading": d.get("heading") or "",
        "subheading": d.get("subheading") or "",
        "items": [],
    }


@bp.route("/frontend/pages/new")
@admin_required
def frontend_page_new():
    # Legacy URL — the New-page flow now lives in a modal on the
    # pages list. Anyone reaching this URL directly (bookmark or
    # stale link) is bounced back so they hit the modal.
    return redirect(url_for("main.frontend_pages"))


@bp.route("/frontend/pages/create", methods=["POST"])
@admin_required
def frontend_page_create():
    """Create a new page from the New-page modal: just a title +
    layout choice. Stamps the chosen layout's blocks (so the admin
    drops into a ready-shaped editor) and routes straight into the
    edit screen for the freshly-created row. The full block / page-
    settings editor lives there — this endpoint deliberately accepts
    only the minimum fields needed to mint the row."""
    import json as _json
    from .models import Page
    title = (request.form.get("title") or "").strip()
    if not title:
        flash("Page title required", "danger")
        return redirect(url_for("main.frontend_pages"))
    raw_key = (request.form.get("layout_key") or "custom").strip() or "custom"
    layouts = _page_layouts_for_picker()
    valid_keys = {l.key for l in layouts} | {"custom"}
    if raw_key not in valid_keys:
        raw_key = "custom"

    # Stamp the chosen preset's blocks into untitled shell sections.
    # Mirrors `frontend_page_layout_save` (no preserved/orphan logic
    # since this is a fresh page). 'custom' starts blank so the admin
    # can drag freely in the editor.
    blocks_payload = "[]"
    if raw_key != "custom":
        chosen = next((l for l in layouts if l.key == raw_key), None)
        if chosen:
            try:
                preset = _json.loads(chosen.blocks_json or "[]") or []
            except (ValueError, TypeError):
                preset = []
            shell_sections = []
            for entry in preset:
                b = _instantiate_preset_entry(entry)
                if b:
                    shell_sections.append({
                        "id": _uuid_short(), "title": "", "blocks": [b],
                    })
            blocks_payload = _json.dumps(shell_sections or [])

    # Slug uniqueness — shared with the save + rename routes, so the
    # modal can't create a row that would later conflict with a public
    # frontend route.
    slug = _unique_page_slug(_slugify_page(title))

    # Initial publish state: the modal posts a `status` of draft / published
    # / private. Default to draft so the admin lands on the editor with the
    # page hidden until they explicitly publish.
    raw_status = (request.form.get("status") or "draft").strip().lower()
    if raw_status not in ("draft", "published", "private"):
        raw_status = "draft"
    is_published = raw_status in ("published", "private")
    is_private = raw_status == "private"
    page = Page(title=title, slug=slug, layout_key=raw_key,
                blocks_json=blocks_payload, template="standard",
                is_published=is_published, is_private=is_private)
    db.session.add(page)
    db.session.commit()
    # A new page opens in the builder, where its blocks are made.
    return redirect(url_for("main.frontend_page_edit", page_id=page.id) + "#builder")


@bp.route("/frontend/pages/<int:page_id>/edit")
@admin_required
def frontend_page_edit(page_id):
    import json as _json
    from .models import Page
    s = _get_site_setting()
    page = Page.query.get_or_404(page_id)
    layouts = _page_layouts_for_picker()
    # Pending-draft overlay — when the page has a stashed `draft_json`,
    # the edit screen loads from it instead of the published columns so
    # the admin picks up their in-progress changes. The page object is
    # detached from the session before applying overrides so autoflushes
    # during the rest of this view (e.g. layout lookups) can't
    # accidentally persist the draft values to the live row.
    draft_active = False
    draft_saved_at = None
    if page.draft_json and page.is_published:
        try:
            draft_data = _json.loads(page.draft_json)
        except (ValueError, TypeError):
            draft_data = None
        if isinstance(draft_data, dict):
            draft_saved_at = page.draft_saved_at
            db.session.expunge(page)
            for key, val in draft_data.items():
                if hasattr(page, key):
                    try: setattr(page, key, val)
                    except Exception: pass
            draft_active = True
    active_layout = _page_active_layout(page, layouts)
    # Hero-modal proxy — the dedicated `#page-hero-edit-modal` (a verbatim
    # copy of the homepage hero modal markup) reads its values off a
    # `site`-shaped object so the existing markup just works. Default
    # proxy = empty block data; JS repopulates the form when the admin
    # opens a specific hero block.
    hero_modal_vals = _hero_block_modal_proxy({})
    # Same pattern for the per-page meetings modal — verbatim reuse of
    # the homepage's `editor_meetings()` macro markup, fed a dict shim
    # that mirrors the homepage's `block_content._meetings` shape.
    meetings_modal_vals = _meetings_block_modal_proxy({})
    # And again for the per-page upcoming-events modal.
    events_modal_vals = _events_block_modal_proxy({})
    # Per-page features modal — heading + subheading rendered empty
    # server-side, cards list populated by JS on pill click.
    features_modal_vals = _features_block_modal_proxy({})
    # Per-page FAQ modal — same flash-prevention pattern (empty items
    # list server-side, JS clones template on pill click).
    faq_modal_vals = _faq_block_modal_proxy({})
    if page and page.id != s.homepage_page_id:
        session["fe_last_page"] = page.id
    return render_template("frontend_page_edit.html", site=s, page=page,
                           picker_groups=_picker_pages(page.id if page else None),
                           blocks_json=page.blocks_json or "[]",
                           page_layouts=layouts,
                           active_layout=active_layout,
                           active_layout_key=(page.layout_key or "custom"),
                           active_layout_customized=_page_is_customized(page, active_layout),
                           page_block_catalog=_PAGE_BLOCK_CATALOG,
                           hero_modal_vals=hero_modal_vals,
                           hero_modal_buttons=[],
                           hero_modal_bg_image_url='',
                           hero_modal_bg_video_url='',
                           meetings_modal_vals=meetings_modal_vals,
                           events_modal_vals=events_modal_vals,
                           features_modal_vals=features_modal_vals,
                           faq_modal_vals=faq_modal_vals,
                           draft_active=draft_active,
                           draft_saved_at=draft_saved_at,
                           site_px=_site_px(s))


def _site_px(s):
    from .widths import site_container_max
    return site_container_max(s)


@bp.route("/frontend/pages/<int:page_id>/layout", methods=["POST"])
@admin_required
def frontend_page_layout_save(page_id):
    """Apply a layout preset (or the 'custom' sentinel) to a page.
    Selecting a preset overwrites the page's blocks_json with fresh
    blank instances of the layout's block types, dropping the admin
    into a pre-shaped editor; selecting 'custom' just records the key
    without touching content."""
    import json as _json
    from .models import Page
    page = Page.query.get_or_404(page_id)
    raw_key = (request.form.get("layout_key") or "").strip()
    if not raw_key:
        flash("Layout key required", "danger")
        return redirect(url_for("main.frontend_page_edit", page_id=page.id))
    layouts = _page_layouts_for_picker()
    valid_keys = {l.key for l in layouts} | {"custom"}
    if raw_key not in valid_keys:
        flash(f"Unknown page layout '{raw_key}'", "danger")
        return redirect(url_for("main.frontend_page_edit", page_id=page.id))
    page.layout_key = raw_key
    if raw_key != "custom":
        # Apply preset, idempotently AND non-destructively:
        #   • Each top-level layout entry stamps as its OWN untitled
        #     section in the page (so a layout `[split, container]`
        #     produces two sections — a 2-column hero and a single-
        #     column block area). `split` entries expand into a real
        #     2-column container at stamp time.
        #   • TITLED sections are always preserved verbatim (admin's
        #     own content like "Chat Conduct Policy").
        #   • UNTITLED sections (structural shells) get replaced —
        #     but blocks they contained are NOT lost. Existing leaf
        #     blocks (anything that isn't a container itself, plus
        #     containers that already hold meaningful content) get
        #     swept into an "orphan bin" section (`_orphans=true`,
        #     unrendered on the public side) so the admin can drag
        #     them back into the new layout from the editor's
        #     Unplaced-blocks card. Re-applying the same layout is
        #     still idempotent because untitled-shell stamping yields
        #     the same shape, and orphan content is the admin's
        #     prior edits — those stay in the bin until placed.
        chosen = next((l for l in layouts if l.key == raw_key), None)
        if chosen:
            try:
                preset = _json.loads(chosen.blocks_json or "[]") or []
            except (ValueError, TypeError):
                preset = []
            shell_sections = []
            for entry in preset:
                b = _instantiate_preset_entry(entry)
                if b:
                    shell_sections.append({
                        "id": _uuid_short(), "title": "", "blocks": [b],
                    })
            # A published page's draft (when it has one) is what the
            # editor shows, so the layout is applied to that.
            _draft = None
            if page.draft_json:
                try:
                    _draft = _json.loads(page.draft_json)
                except (ValueError, TypeError):
                    _draft = None
            _base = (_draft or {}).get("blocks_json") or page.blocks_json or "[]"
            try:
                existing_sections = _json.loads(_base) or []
            except (ValueError, TypeError):
                existing_sections = []
            existing_sections = [s for s in existing_sections if isinstance(s, dict)]
            preserved_titled = [
                s for s in existing_sections
                if (s.get("title") or "").strip() and not s.get("_orphans")
            ]
            # Existing orphan bin survives across layout switches — its
            # blocks get merged into the new bin alongside whatever the
            # CURRENT untitled-shell sections held that's worth saving.
            existing_orphans = []
            for s in existing_sections:
                if s.get("_orphans"):
                    existing_orphans.extend(s.get("blocks") or [])
            displaced = []
            for s in existing_sections:
                if s.get("_orphans"):
                    continue
                if (s.get("title") or "").strip():
                    continue
                # This was an untitled (structural) section — collect
                # its leaf blocks for the orphan bin. Containers that
                # are essentially-empty placeholders (no children, no
                # text content) are dropped silently; everything else
                # comes along.
                for b in (s.get("blocks") or []):
                    if _block_has_content(b):
                        displaced.append(b)
            orphan_blocks = existing_orphans + displaced
            new_sections = list(shell_sections) + preserved_titled
            if orphan_blocks:
                new_sections.append({
                    "id": _uuid_short(),
                    "title": "Unplaced blocks",
                    "_orphans": True,
                    "blocks": orphan_blocks,
                })
            if not new_sections:
                new_sections = [{"id": _uuid_short(), "title": "", "blocks": []}]
            if page.is_published:
                # Staged, like any other edit to a published page: the
                # live page changes when the draft is published.
                from datetime import datetime as _dt_now
                _draft = _draft or {}
                _draft["blocks_json"] = _json.dumps(new_sections)
                page.draft_json = _json.dumps(_draft)
                page.draft_saved_at = _dt_now.utcnow()
                _record_page_revision(page, "draft", _draft)
                db.session.commit()
                flash(f"Layout “{raw_key}” applied to the draft. The live page changes when you publish.", "success")
                return redirect(url_for("main.frontend_page_edit", page_id=page.id))
            page.blocks_json = _json.dumps(new_sections)
    db.session.commit()
    flash(f"Layout “{raw_key}” applied", "success")
    return redirect(url_for("main.frontend_page_edit", page_id=page.id))


def _block_has_content(b):
    """Return True if a block is worth preserving on a layout switch.
    Empty placeholders (a container with no children, a heading with
    no text, a paragraph with no markdown) get dropped silently so the
    orphan bin doesn't collect noise. Anything else — including
    half-edited blocks — gets preserved so the admin can drag them
    back into the new layout."""
    if not isinstance(b, dict):
        return False
    t = b.get("type")
    d = b.get("data") or {}
    if t == "container":
        kids = d.get("blocks") or []
        # A container is meaningful if it carries children OR explicit
        # styling overrides (admin tweaked padding/bg/etc.).
        if any(_block_has_content(c) for c in kids):
            return True
        return False
    if t == "paragraph":
        return bool((d.get("md") or "").strip())
    if t == "heading":
        return bool((d.get("text") or "").strip())
    if t == "image":
        return bool((d.get("src") or "").strip())
    if t == "video":
        return bool((d.get("src") or "").strip())
    if t == "code":
        return bool((d.get("code") or "").strip())
    if t == "callout":
        return bool((d.get("md") or "").strip()
                    or (d.get("title") or "").strip())
    if t == "list":
        items = [i for i in (d.get("items") or []) if (i or "").strip()]
        return bool(items)
    if t == "button":
        return bool((d.get("url") or "").strip()
                    or (d.get("label") or "").strip() != "Click here")
    if t == "toc_sidebar":
        # Sidebar is structural — useful enough to preserve.
        return True
    if t == "separator":
        # Dividers are throwaway; not worth orphan-binning.
        return False
    return True


def _instantiate_preset_entry(entry):
    """Convert a single layout-template entry into a real page block.

    Layout-template entries can carry a `data` field — its keys are
    merged on top of the type's blank defaults so prebuilt layouts can
    ship real styling (background colour, shadow preset, padding,
    border radius, etc.) that the page picks up on stamp. The user
    then edits these via the block's settings panel exactly like any
    other field, so the layout's visual choices become a starting
    point rather than a hard-coded constant.

    Splits expand into a 2-column container holding two inner
    containers (one per panel). Containers honour their nested
    `blocks` array (so a layout authored with a Container holding
    e.g. a Heading + Paragraph stamps that exact tree onto the page).
    Every other type maps to `_blank_page_block(t)` with the entry's
    `data` overrides merged in."""
    if not isinstance(entry, dict):
        return None
    t = entry.get("type")
    if not t:
        return None
    overrides = entry.get("data") if isinstance(entry.get("data"), dict) else {}
    # Pull blocks-list-shape overrides out of `overrides` so they
    # don't fight the recursion logic below for container-style entries.
    overrides = {k: v for k, v in overrides.items() if k != "blocks"}
    if t == "split":
        def _panel(items, panel_overrides=None):
            inner = _blank_page_block("container")
            inner["data"]["padding"] = "0"
            inner["data"]["gap"] = "1.25rem"
            inner["data"]["max_width"] = 0
            inner["data"]["width_mode"] = "full"
            if isinstance(panel_overrides, dict):
                inner["data"].update({k: v for k, v in panel_overrides.items()
                                       if k != "blocks"})
            inner["data"]["blocks"] = [
                ib for ib in (_instantiate_preset_entry(c) for c in (items or []))
                if ib
            ]
            return inner
        outer = _blank_page_block("container")
        outer["data"]["display"] = "grid"
        outer["data"]["grid_columns"] = "1fr 1fr"
        outer["data"]["gap"] = "2.5rem"
        outer["data"]["padding"] = "0"
        outer["data"]["align"] = "center"
        # Outer container's data overrides come from the split's
        # `data`. Per-panel overrides come from `data_left` / `data_right`
        # on the entry — that way a layout can style each panel
        # independently (e.g. tinted left, white right) without
        # having to expand the split into raw containers manually.
        outer["data"].update(overrides)
        outer["data"]["blocks"] = [
            _panel(entry.get("left"), entry.get("data_left")),
            _panel(entry.get("right"), entry.get("data_right")),
        ]
        return outer
    if t == "container":
        block = _blank_page_block("container")
        block["data"].update(overrides)
        children = entry.get("blocks") if isinstance(entry, dict) else None
        block["data"]["blocks"] = [
            ib for ib in (_instantiate_preset_entry(c) for c in (children or []))
            if ib
        ]
        return block
    # Leaf type — merge overrides on top of the blank defaults so
    # things like a heading's font / size / colour land pre-styled.
    block = _blank_page_block(t)
    if isinstance(block.get("data"), dict):
        block["data"].update(overrides)
    return block


def _uuid_short():
    from uuid import uuid4
    return uuid4().hex[:8]


def _blank_page_block(t):
    """Server-side mirror of BlockEditor.js `blankBlock(type)`. Used
    when applying a layout preset — populates a fresh content block of
    the requested type with the SAME minimal defaults the JS editor
    would set on a `+ <type>` click.

    Defaults are deliberately UNSTYLED. Containers ship transparent
    (no bg / border / shadow / radius), with no padding, gap, or
    max-width constraint — width_mode='full' so they fill their
    parent without imposing any chrome. Images ship with no alignment
    override and full natural width capped at the parent (max_width_pct=100).
    Layout primitives (display/direction/justify/align) keep their
    CSS-default values so a freshly-dropped container behaves like a
    plain `<div>` until the admin styles it.

    Unknown types fall through to an empty paragraph so a corrupted
    preset doesn't 500 the route."""
    # Typography colour fields carry a `_dark` (dark-mode hex) and
    # `_dark_mode` ('same' | 'auto' | 'manual') alongside the light
    # value, so a single picker UI can drive both modes. The renderer
    # emits `_dark` as a CSS custom property when non-empty; a global
    # rule under `html[data-theme="dark"]` swaps it in. Default mode
    # is 'same' (no dark override) so existing pages render unchanged.
    TYPO_DARK = {"color_dark": "", "color_dark_mode": "same"}
    DEFAULTS = {
        "paragraph": {"md": "", **TYPO_DARK},
        "heading":   {"level": 3, "text": "", **TYPO_DARK},
        "image":     {"src": "", "alt": "", "caption": "",
                       "max_width_pct": 100, "align": "",
                       "caption_color": "", "caption_size": ""},
        # Icon block — `name` is an icon ref accepted by the `icon()`
        # Jinja helper (Lucide name like "heart" or `custom:<id>` for
        # admin-uploaded icons). Size is rendered as `font-size` on the
        # wrapper since `.icon` is sized via `1em`. Colour rides the
        # standard `*_dark` / `*_dark_mode` triplet so the same picker
        # as headings/paragraphs drives both modes. Align controls the
        # block's flex alignment within its parent. URL turns the icon
        # into a click-through link.
        "icon":      {"name": "", "size": 32,
                       "color": "", "color_dark": "", "color_dark_mode": "same",
                       "align": "center",
                       "url": "", "new_tab": False},
        "video":     {"src": "", "poster": ""},
        "code":      {"lang": "", "code": ""},
        "callout":   {"variant": "info", "title": "", "md": ""},
        # List block — `display_style` switches presentation (plain
        # ul/ol, numbered cards, checklist, arrows, inline pills).
        # When the admin picks 'cards', the `card_*` fields below
        # carry visual overrides that the renderer applies as inline
        # styles + CSS custom properties on `.fe-pp-steps` / `.fe-pp-
        # step` / `.fe-pp-step-num`. Empty strings = inherit the
        # default look (matches `.fe-meeting-card` chrome).
        "list":      {
            "ordered": False, "items": [""], "bullet_style": "",
            "display_style": "",  # '' | 'cards' | 'checklist' | 'arrows' | 'pills'
            # Card-only overrides (only applied when display_style='cards')
            "card_bg": "", "card_bg_dark": "", "card_bg_dark_mode": "same",
            "card_border_color": "", "card_border_color_dark": "",
            "card_border_color_dark_mode": "same",
            "card_border_radius": "",     # CSS px / '' = default 16px
            "card_padding": "",           # CSS shorthand / '' = default 18px 22px
            "card_gap": "",               # CSS gap value / '' = default 14px
            "card_shadow": "",            # '' | 'none' | 'sm' | 'md' | 'lg' | 'xl'
            "card_hover_lift": True,      # bool toggle for translateY(-2px) + shadow on hover
            "card_num_bg": "", "card_num_bg_dark": "",
            "card_num_bg_dark_mode": "same",
            "card_num_color": "", "card_num_color_dark": "",
            "card_num_color_dark_mode": "same",
            **TYPO_DARK,
        },
        "separator": {},
        "button":    {
            "label": "Click here", "url": "", "align": "left",
            "style": "primary", "new_tab": False,
            "bg": "", "hover_bg": "", "text_color": "", "hover_text": "",
            "border": "", "hover_border": "", "shadow": "",
        },
        "container": {
            # Admin-only label surfaced in the page-edit structure tree
            # (next to "Container" / "N-column row") so admins can tell
            # at a glance what a given container is for. Public render
            # ignores it.
            "label": "",
            "display": "flex", "direction": "column",
            "justify": "flex-start", "align": "stretch", "wrap": False,
            "grid_columns": "repeat(2, 1fr)",
            "gap": "0", "padding": "0",
            "width_mode": "full", "max_width": 0,
            "bg_color": "", "bg_color_dark": "", "bg_color_dark_mode": "same",
            "border_width": 0, "border_style": "solid",
            "border_color": "", "border_color_dark": "", "border_color_dark_mode": "same",
            "border_radius": 0, "shadow": "none",
            "hover_bg_color": "", "hover_border_color": "",
            "hover_shadow": "", "hover_lift": False,
            "blocks": [],
        },
        "toc_sidebar": {
            "title": "On this page",
            "max_level": 3,           # include h2..h<max_level>
            "sticky": True,
            "sticky_offset": 96,      # px from top when sticky
        },
        # Intergroup member block — references one officer row in the
        # IntergroupOfficer table by id. Public renderer looks up the
        # row at request time so changes to officer info propagate
        # without re-saving every page that uses the block. Each
        # `show_*` toggle gates one field; if all four are off, the
        # block renders nothing visible (defensive — lets admins
        # temporarily hide a block without removing it).
        "intergroup_member": {
            "officer_id": 0,
            "show_role": True,
            "show_name": True,
            "show_phone": True,
            "show_email": True,
        },
        # Intergroup officer roster — loops every IntergroupOfficer
        # row into a configurable card grid. `columns` is 2 or 3.
        # `gap` accepts any CSS length. Field toggles match the single-
        # member block so the same fields-shown decision rides through
        # to every card in the grid.
        "intergroup_member_roster": {
            "columns": 3,
            "gap": "1rem",
            "show_role": True,
            "show_name": True,
            "show_phone": True,
            "show_email": True,
        },
        # Library block — renders a Library's items in a chosen style.
        # `mode='all'` shows every item in the library; `mode='granular'`
        # shows only those whose ids are in `item_ids` (admin hand-picks
        # a subset). Style picks the visual treatment: 'bulleted' (UL
        # with markers), 'list' (plain stacked list), 'cards' (grid
        # with optional thumbnails). The block re-fetches items at
        # request time so admin edits to the library propagate without
        # re-saving every page that references it.
        "library": {
            "library_id": 0,
            "mode": "all",          # 'all' | 'granular'
            "item_ids": [],
            "style": "cards",       # 'bulleted' | 'list' | 'cards'
            "columns": 2,           # cards-only: 1 / 2 / 3
            "gap": "1rem",
            "show_description": True,
            "show_thumbnails": True,
            "show_categories": True,
            "title": "",
        },
        # Lottie animation block — `src` points at a Bodymovin/Lottie
        # JSON file (uploaded via the file picker -> /pub/<filename>, or
        # an external URL). The public renderer emits a wrapper div with
        # `data-lottie-*` attributes and pages that contain at least one
        # lottie block load `vendor/lottie/lottie.min.js` plus a small
        # init script that calls `lottie.loadAnimation` against each
        # wrapper. Speed is clamped to [0.25, 3.0]; size mirrors the
        # image block (max_width_pct + align). Background is optional —
        # most Lottie animations are transparent.
        "lottie": {
            "src": "",
            "loop": True,
            "autoplay": True,
            "speed": 1,
            "max_width_pct": 100,
            "align": "center",
            "bg_color": "",
            "renderer": "svg",  # svg | canvas — lottie-web's two main render modes
            # Playback mode. 'auto' respects autoplay/loop directly.
            # 'hover' parks the animation at frame 0, plays forward on
            # mouseenter, and reverses back to frame 0 on mouseleave —
            # the public-side init script wires up the listeners and the
            # frame watcher that pauses on reaching frame 0.
            "playback": "auto",
        },
    }
    data = DEFAULTS.get(t, {"md": ""})
    real_t = t if t in DEFAULTS else "paragraph"
    return {"id": _uuid_short(), "type": real_t, "data": data}


def _slugify_page(value):
    import re as _re
    value = (value or "").strip().lower()
    value = _re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return value or "page"


# Slugs that would collide with existing public frontend routes. The
# catch-all `/<slug>` page route must never shadow these, so every path
# that mints or changes a Page.slug resolves through
# `_unique_page_slug` below.
_RESERVED_PAGE_SLUGS = {
    "meetings", "meeting", "hyperlist", "submissionform",
    "printlist", "library", "events", "archive", "announcements",
    "announcement", "event", "api", "tspro", "static", "uploads",
    "pub", "site-branding", "request-access", "contact", "siteindex",
}


def _unique_page_slug(slug, exclude_id=None):
    """Resolve ``slug`` to one that's free across pages and not reserved,
    suffix-bumping (``-2``, ``-3``…) until it lands. ``exclude_id`` skips
    a page's own row so re-saving an unchanged slug doesn't bump it.

    Autoflush is disabled for the probe: callers may hold a Page in the
    session whose NOT NULL columns aren't populated yet, and a premature
    flush would crash on them.
    """
    from .models import Page
    base = slug
    n = 2
    with db.session.no_autoflush:
        while True:
            clash = Page.query.filter(Page.slug == slug,
                                      Page.id != (exclude_id or -1)).first()
            if not clash and slug not in _RESERVED_PAGE_SLUGS:
                return slug
            slug = f"{base}-{n}"
            n += 1


PAGE_BG_EXTS = {"png", "jpg", "jpeg", "webp", "gif", "svg"}


# Columns captured in a PageRevision snapshot. Listed explicitly so a
# future Page schema change doesn't accidentally start capturing
# server-internal fields (`id`, `created_at`, `updated_at`, the draft
# columns themselves). Restore walks this list and `setattr`s each key
# present in the saved snapshot back onto the page, so adding a column
# here is the only step needed to extend revision coverage to new
# fields.
_PAGE_SNAPSHOT_FIELDS = (
    "title", "slug", "template",
    "is_published", "is_private",
    "blocks_json",
    "bg_mode", "bg_tile_scale", "bg_dynamic_key",
    "bg_dynbg_config_json",
    "bg_color", "bg_color_dark", "bg_color_dark_mode",
    "bg_image_filename",
    "width_mode", "max_width", "full_padding_pct",
    "pad_top", "pad_bottom", "pad_x", "section_gap", "block_margin_y",
    "heading_color", "subheading_color",
    "heading_font", "subheading_font", "heading_align",
    "og_title", "og_description", "og_image_filename",
    "layout_key",
)


def _page_snapshot_from_row(page):
    """Build a snapshot dict from a Page row's current column values.
    Used by the publish branch of `frontend_page_save` to record what
    was just written to the live row. Mirrors the shape `draft_json`
    uses so `restore` can deserialise it into the draft slot."""
    return {f: getattr(page, f, None) for f in _PAGE_SNAPSHOT_FIELDS}


def _record_page_revision(page, action, snapshot):
    """Append a PageRevision row for this save and trim history past
    the per-page cap. Called at the bottom of both the draft branch
    and the publish branch of `frontend_page_save`. Trim keeps the
    most recent `_PAGE_REVISION_LIMIT` entries; older rows are deleted
    in the same transaction so history doesn't grow without bound on a
    page edited many times a day."""
    import json as _json
    from .models import PageRevision
    rev = PageRevision(
        page_id=page.id,
        action=action,
        snapshot_json=_json.dumps(snapshot),
        created_by_id=(current_user.id
                       if current_user.is_authenticated else None),
    )
    db.session.add(rev)
    # Trim — drop everything past the cap. Subquery picks the ids to
    # delete in one round-trip so we don't load all rows into memory.
    # The newly-added `rev` hasn't been flushed yet, so it can't be
    # selected here; that's fine because the new row never lands in
    # the "older than cap" bucket on the same insert.
    overflow = (PageRevision.query
                .filter_by(page_id=page.id)
                .order_by(PageRevision.created_at.desc())
                .offset(_PAGE_REVISION_LIMIT)
                .all())
    for r in overflow:
        db.session.delete(r)


_PAGE_REVISION_LIMIT = 50


@bp.route("/frontend/pages/save", methods=["POST"])
@admin_required
def frontend_page_save():
    import json as _json
    import os as _os
    from uuid import uuid4 as _uuid4
    from .models import Page
    page_id = (request.form.get("page_id") or "").strip()
    title = (request.form.get("title") or "").strip()
    if not title:
        flash("Title is required", "danger")
        return redirect(_safe_referrer() or url_for("main.frontend_pages"))
    slug = _slugify_page(request.form.get("slug") or title)
    # Layout style toggle was removed — every page is "standard". Wiki
    # behaviour is now achieved by selecting the wiki layout PRESET,
    # which stamps a 2-column layout with a `toc_sidebar` block in the
    # right column. The `template` column is kept for back-compat but
    # always written as 'standard' from this route.
    tmpl = "standard"
    # Three-way visibility — `status` posts as draft / published / private.
    # Falls back to the legacy single-checkbox `is_published` field when the
    # form doesn't carry the new radio (older flows / API calls).
    raw_status = (request.form.get("status") or "").strip().lower()
    if raw_status in ("draft", "published", "private"):
        is_published = raw_status in ("published", "private")
        is_private = raw_status == "private"
    else:
        is_published = request.form.get("is_published") == "1"
        is_private = request.form.get("is_private") == "1"
    # The homepage renders at / whatever its status, so it is always
    # public; the editor locks the control and this keeps it so.
    if page_id.isdigit() and (_get_site_setting().homepage_page_id or 0) == int(page_id):
        is_published, is_private = True, False
    # Only update blocks_json when the form carries an actual value.
    # An empty/missing value means the editor didn't serialise — usually
    # a JS hiccup or a partial form submit (e.g. uploading a background
    # without touching the editor). Defaulting to "[]" here would wipe
    # the page's content; preserving the existing column is the safe
    # default. Admins can still clear a page by deleting it outright.
    raw_blocks = request.form.get("blocks_json")
    blocks_json_to_save = None
    if raw_blocks is not None and raw_blocks.strip() != "":
        try:
            _json.loads(raw_blocks)
            blocks_json_to_save = raw_blocks
        except (ValueError, TypeError):
            flash("Invalid blocks JSON", "danger")
            return redirect(_safe_referrer() or url_for("main.frontend_pages"))

    bg_mode = (request.form.get("bg_mode") or "cover").strip().lower()
    if bg_mode not in ("cover", "tile"):
        bg_mode = "cover"
    try:
        bg_tile_scale = int(request.form.get("bg_tile_scale") or 100)
    except (TypeError, ValueError):
        bg_tile_scale = 100
    bg_tile_scale = max(25, min(bg_tile_scale, 400))

    # Page-wide width formatting.
    width_mode = (request.form.get("width_mode") or "boxed").strip().lower()
    if width_mode not in _WIDTH_MODES:
        width_mode = "boxed"
    try:
        max_width = int(request.form.get("max_width") or 1160)
    except (TypeError, ValueError):
        max_width = 1160
    max_width = max(640, min(max_width, 1600))
    try:
        full_padding_pct = int(request.form.get("full_padding_pct") or 4)
    except (TypeError, ValueError):
        full_padding_pct = 4
    full_padding_pct = max(0, min(full_padding_pct, 20))

    # Page-shell spacing knobs. All four are px integers with 0 as
    # the minimum (true flush) and a generous upper bound for over-
    # padded layouts. Missing form fields fall back to the legacy
    # defaults so a partial submit (older client / API call) doesn't
    # zero anything out unintentionally.
    def _clamp_px(name, lo, hi, default):
        try:
            v = int(request.form.get(name) or default)
        except (TypeError, ValueError):
            v = default
        return max(lo, min(hi, v))
    pad_top = _clamp_px("pad_top", 0, 400, 80)
    pad_bottom = _clamp_px("pad_bottom", 0, 400, 96)
    pad_x = _clamp_px("pad_x", 0, 200, 16)
    section_gap = _clamp_px("section_gap", 0, 200, 32)
    block_margin_y = _clamp_px("block_margin_y", 0, 80, 12)

    # Typography overrides — color hex (#rgb / #rrggbb), font key,
    # alignment. Blank values clear the override and let the theme
    # take over.
    import re as _re_color
    _hex_re = _re_color.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

    def _norm_color(v):
        v = (v or "").strip()
        if not v:
            return None
        # Accept token:<key> for any color token defined under
        # Settings → Design → Colors. The render path translates these
        # to var(--fe-color-<key>) via the css_color filter, so a
        # token edit propagates everywhere the value is consumed.
        if v.startswith("token:"):
            from .design import DESIGN_FIELDS_BY_KEY as _DFK
            key = v[6:]
            f = _DFK.get(key)
            return ("token:" + key) if (f and f.get("kind") == "color") else None
        return v if _hex_re.match(v) else None

    def _norm_font(v):
        from .fonts import font_by_key
        v = (v or "").strip()
        return v if v and font_by_key(v) else None

    # Typography controls were removed from the page edit UI; per-block
    # styling now lives on the heading / paragraph / container blocks
    # themselves. We only touch these page-level columns when the form
    # explicitly posts the field, so legacy values on existing pages
    # survive a save round-trip from the slimmed-down form.
    has_heading_color    = "heading_color"    in request.form
    has_subheading_color = "subheading_color" in request.form
    has_heading_font     = "heading_font"     in request.form
    has_subheading_font  = "subheading_font"  in request.form
    has_heading_align    = "heading_align"    in request.form
    heading_color    = _norm_color(request.form.get("heading_color"))    if has_heading_color    else None
    subheading_color = _norm_color(request.form.get("subheading_color")) if has_subheading_color else None
    heading_font     = _norm_font(request.form.get("heading_font"))      if has_heading_font     else None
    subheading_font  = _norm_font(request.form.get("subheading_font"))   if has_subheading_font  else None
    heading_align    = (request.form.get("heading_align") or "auto").strip().lower() if has_heading_align else None
    if has_heading_align and heading_align not in ("auto", "left", "center", "right"):
        heading_align = "auto"

    # `save_action` controls whether this submit goes live (writes to
    # the published columns) or stashes a pending draft for an already-
    # published page. Driven by a hidden field the editor's `Save as
    # draft` button flips before submit; defaults to publish so older
    # callers / API submits behave exactly as they did before the
    # feature shipped. Draft saves only make sense for an existing,
    # published page — new pages and unpublished pages always go to
    # the live columns.
    save_action = (request.form.get("save_action") or "publish").strip().lower()
    if save_action not in ("publish", "draft"):
        save_action = "publish"

    if page_id:
        page = Page.query.get_or_404(int(page_id))
    else:
        page = Page()
        save_action = "publish"
    if save_action == "draft" and (not page.is_published or page.id is None):
        # Draft only meaningful for published pages with an id; degrade
        # silently to a normal publish so the admin doesn't lose work.
        save_action = "publish"

    # ── Draft branch ─────────────────────────────────────────────────
    # Build a typed snapshot of every form-derived value and stash it
    # in `page.draft_json`. The live columns are NOT touched, so the
    # public site keeps rendering the published row. Slug uniqueness
    # is skipped here — it gets enforced when the draft is eventually
    # published. File uploads (bg_image / og_image) still land on disk
    # because the file is needed when the draft is published; only
    # the column references are deferred.
    if save_action == "draft":
        from . import dynbg as _dynbg
        # Background image — write to disk if uploaded, capture filename.
        # `bg_image_filename` only enters the snapshot when the admin
        # actually changed it (clear or upload), so a draft that only
        # tweaks text doesn't have to mention bg_image and won't clobber
        # the live bg on publish.
        bg_filename_change = None  # (changed?, value)
        if request.form.get("clear_bg") == "1":
            bg_filename_change = (True, None)
        bg_upload = request.files.get("bg_image")
        if bg_upload and bg_upload.filename:
            ext = (bg_upload.filename.rsplit(".", 1)[-1].lower()
                   if "." in bg_upload.filename else "")
            if ext not in PAGE_BG_EXTS:
                flash(f"Unsupported background type .{ext}. Allowed: "
                      f"{', '.join(sorted(PAGE_BG_EXTS))}.", "danger")
                return redirect(_safe_referrer() or url_for("main.frontend_pages"))
            safe = secure_filename(bg_upload.filename) or f"page-bg.{ext}"
            stored = f"{_uuid4().hex}_{safe}"
            bg_upload.save(_os.path.join(current_app.config["UPLOAD_FOLDER"], stored))
            bg_filename_change = (True, stored)
        # OG image — same pattern.
        og_filename_change = None
        if request.form.get("og_present") == "1":
            if request.form.get("clear_og_image") == "1":
                og_filename_change = (True, None)
            og_upload = request.files.get("og_image")
            if og_upload and og_upload.filename:
                stored_og, _orig = _save_upload(og_upload)
                og_filename_change = (True, stored_og)
            else:
                picked_og = _picked_image_filename("og_image_media_id")
                if picked_og:
                    og_filename_change = (True, picked_og)
        # bg_color trio — only when the present-marker is set.
        bg_color_overrides = None
        if request.form.get("bg_color_present") == "1":
            import re as _bgc_re
            from .design import DESIGN_FIELDS_BY_KEY as _DFK
            _hex = _bgc_re.compile(r"^#[0-9a-fA-F]{3}([0-9a-fA-F]{3})?$")
            _tok = _bgc_re.compile(r"^token:([a-z0-9_]+)$", _bgc_re.IGNORECASE)
            def _coerce_bg(v):
                v = (v or "").strip()
                if not v: return None
                m = _tok.match(v)
                if m:
                    key = m.group(1); f = _DFK.get(key)
                    if f and f.get("kind") == "color": return "token:" + key
                    return None
                return v if _hex.match(v) else None
            dm = (request.form.get("bg_color_dark_mode") or "same").strip().lower()
            if dm not in ("same", "auto", "manual"): dm = "same"
            bg_color_overrides = {
                "bg_color": _coerce_bg(request.form.get("bg_color")),
                "bg_color_dark": _coerce_bg(request.form.get("bg_color_dark")),
                "bg_color_dark_mode": dm,
            }
        # Assemble the snapshot. Only fields the admin explicitly
        # interacted with land in the dict — the load path uses
        # `dict.get(key, page.<column>)` so absent keys fall through to
        # the published value.
        snapshot = {
            "title": title, "slug": slug, "template": tmpl,
            "is_published": is_published, "is_private": bool(is_private),
            "bg_mode": bg_mode, "bg_tile_scale": bg_tile_scale,
            "bg_dynamic_key": _dynbg.normalize(request.form.get("bg_dynamic_key")),
            "bg_dynbg_config_json": _dynbg_config_from_form(
                request.form, "bg_dynbg_config_json"),
            "width_mode": width_mode, "max_width": max_width,
            "full_padding_pct": full_padding_pct,
            "pad_top": pad_top, "pad_bottom": pad_bottom, "pad_x": pad_x,
            "section_gap": section_gap, "block_margin_y": block_margin_y,
        }
        if blocks_json_to_save is not None:
            snapshot["blocks_json"] = blocks_json_to_save
        if bg_filename_change is not None:
            snapshot["bg_image_filename"] = bg_filename_change[1]
        if bg_color_overrides is not None:
            snapshot.update(bg_color_overrides)
        if has_heading_color:    snapshot["heading_color"]    = heading_color
        if has_subheading_color: snapshot["subheading_color"] = subheading_color
        if has_heading_font:     snapshot["heading_font"]     = heading_font
        if has_subheading_font:  snapshot["subheading_font"]  = subheading_font
        if has_heading_align:    snapshot["heading_align"]    = heading_align
        if request.form.get("og_present") == "1":
            snapshot["og_title"] = (
                (request.form.get("og_title") or "").strip()[:200] or None)
            snapshot["og_description"] = (
                (request.form.get("og_description") or "").strip() or None)
            if og_filename_change is not None:
                snapshot["og_image_filename"] = og_filename_change[1]
        from datetime import datetime as _dt_now
        page.draft_json = _json.dumps(snapshot)
        page.draft_saved_at = _dt_now.utcnow()
        # The draft snapshot IS the saved state — record it on the
        # revision log so the admin can restore this exact draft later
        # even after Publishing or overwriting it with a newer draft.
        _record_page_revision(page, "draft", snapshot)
        db.session.commit()
        flash(f"Draft saved for “{page.title}”", "success")
        return redirect(url_for("main.frontend_page_edit", page_id=page.id))

    # ── Publish branch (the existing live-write flow) ─────────────────
    # Set the NOT NULL columns up front. Once the Page is added to
    # the session below, ANY subsequent query that triggers
    # SQLAlchemy's autoflush would try to insert the row with all the
    # NULL columns the model has marked nullable=False (slug, title,
    # template, blocks_json default, etc.) and crash with an
    # IntegrityError. Setting them here means the autoflush a few
    # lines down (the slug-uniqueness query) can write a valid row.
    page.title = title
    page.template = tmpl
    page.is_published = is_published
    page.is_private = bool(is_private)
    if blocks_json_to_save is not None:
        page.blocks_json = blocks_json_to_save
    elif page.id is None:
        # Brand-new page — initialise to an empty list so the column
        # isn't NULL when the row is inserted.
        page.blocks_json = "[]"

    # Resolve the slug BEFORE adding the new row to the session: the
    # uniqueness probe inside the helper would otherwise autoflush a
    # half-populated Page and crash on its NOT NULL columns.
    slug = _unique_page_slug(slug, exclude_id=page.id)
    _old_slug = page.slug if page.id else None
    page.slug = slug
    # A new address for a page that was already public: send the old
    # address to it (as Rename does), and drop a redirect that would hide
    # the new one. The homepage lives at / and needs neither.
    if (_old_slug and _old_slug != slug and page.is_published
            and (_get_site_setting().homepage_page_id or 0) != page.id):
        for _row in UrlRedirect.query.filter(
                UrlRedirect.source_path.in_([f"/{slug}", f"/{slug}/"])).all():
            db.session.delete(_row)
        _old_path = f"/{_old_slug}"
        _existing = UrlRedirect.query.filter(UrlRedirect.source_path == _old_path).first()
        if _existing:
            _existing.target_path = f"/{slug}"
        else:
            db.session.add(UrlRedirect(source_path=_old_path, target_path=f"/{slug}"))

    if not page_id:
        db.session.add(page)

    # Background upload + remove handling. Removal wins over upload so an
    # admin can clear the image and pick a new one in the same submit.
    if request.form.get("clear_bg") == "1":
        page.bg_image_filename = None
    bg_upload = request.files.get("bg_image")
    if bg_upload and bg_upload.filename:
        ext = bg_upload.filename.rsplit(".", 1)[-1].lower() if "." in bg_upload.filename else ""
        if ext not in PAGE_BG_EXTS:
            flash(f"Unsupported background type .{ext}. Allowed: {', '.join(sorted(PAGE_BG_EXTS))}.",
                  "danger")
            return redirect(_safe_referrer() or url_for("main.frontend_pages"))
        safe = secure_filename(bg_upload.filename) or f"page-bg.{ext}"
        stored = f"{_uuid4().hex}_{safe}"
        bg_upload.save(_os.path.join(current_app.config["UPLOAD_FOLDER"], stored))
        page.bg_image_filename = stored
        imgcache.note_image_change()  # bust cached page-bg URL
    page.bg_mode = bg_mode
    page.bg_tile_scale = bg_tile_scale
    # Dynamic-background catalog key (None = no dynbg). Coerced through
    # the catalog so a tampered POST can only land on a known key.
    from . import dynbg as _dynbg
    page.bg_dynamic_key = _dynbg.normalize(request.form.get("bg_dynamic_key"))
    page.bg_dynbg_config_json = _dynbg_config_from_form(request.form, "bg_dynbg_config_json")
    # Background colour — accepts either a hex literal or a design-
    # token reference of the form `token:<key>`. Tokens stay live: at
    # render time the public template emits `var(--fe-color-<key>)`
    # so a token edit in Settings → Design propagates immediately to
    # every page using it. Validation:
    #   • hex   → tight regex (#rgb / #rrggbb)
    #   • token → only accepted if the key matches a DESIGN_FIELDS
    #             entry whose kind == 'color' (rejects bogus keys)
    # Hidden marker `bg_color_present` gates assignment so a partial
    # POST can't wipe a previously-set value.
    if request.form.get("bg_color_present") == "1":
        import re as _bgc_re
        from .design import DESIGN_FIELDS_BY_KEY as _DFK
        _hex = _bgc_re.compile(r"^#[0-9a-fA-F]{3}([0-9a-fA-F]{3})?$")
        _tok = _bgc_re.compile(r"^token:([a-z0-9_]+)$", _bgc_re.IGNORECASE)
        def _coerce_bg(v):
            v = (v or "").strip()
            if not v:
                return None
            m = _tok.match(v)
            if m:
                key = m.group(1)
                f = _DFK.get(key)
                if f and f.get("kind") == "color":
                    return "token:" + key
                return None
            return v if _hex.match(v) else None
        bg_mode = (request.form.get("bg_color_dark_mode") or "same").strip().lower()
        if bg_mode not in ("same", "auto", "manual"):
            bg_mode = "same"
        page.bg_color = _coerce_bg(request.form.get("bg_color"))
        page.bg_color_dark = _coerce_bg(request.form.get("bg_color_dark"))
        page.bg_color_dark_mode = bg_mode
    page.width_mode = width_mode
    page.max_width = max_width
    page.full_padding_pct = full_padding_pct
    page.pad_top = pad_top
    page.pad_bottom = pad_bottom
    page.pad_x = pad_x
    page.section_gap = section_gap
    page.block_margin_y = block_margin_y
    if has_heading_color:    page.heading_color    = heading_color
    if has_subheading_color: page.subheading_color = subheading_color
    if has_heading_font:     page.heading_font     = heading_font
    if has_subheading_font:  page.subheading_font  = subheading_font
    if has_heading_align:    page.heading_align    = heading_align

    # Per-page Open Graph overrides. Blank values clear the column so
    # the public render falls back to the site-wide frontend_og_*
    # defaults set on Web Frontend → Branding. Hidden marker
    # `og_present` gates assignment so a partial POST (e.g. the
    # background-only sub-form) can't wipe previously-set OG values.
    if request.form.get("og_present") == "1":
        page.og_title = (request.form.get("og_title") or "").strip()[:200] or None
        page.og_description = (request.form.get("og_description") or "").strip() or None
        if request.form.get("clear_og_image") == "1":
            old_og = page.og_image_filename
            page.og_image_filename = None
            _cleanup_retired_asset(old_og)
        og_upload = request.files.get("og_image")
        stored_og = None
        if og_upload and og_upload.filename:
            stored_og, _orig = _save_upload(og_upload)
        else:
            stored_og = _picked_image_filename("og_image_media_id")
        if stored_og:
            old_og = page.og_image_filename
            page.og_image_filename = stored_og
            if old_og and old_og != stored_og:
                _cleanup_retired_asset(old_og)

    # Publish supersedes any stashed draft — clear the snapshot + its
    # timestamp so the editor opens against the freshly-published live
    # values on the next load. The orphaned upload (if the admin had
    # uploaded a draft bg / og image and is now publishing different
    # content) sits on disk; the daily cleanup pass picks it up via
    # the orphan scan, same as any other un-referenced upload.
    page.draft_json = None
    page.draft_saved_at = None
    # Record this publish state on the revision log so the admin can
    # roll back later. Captured from the page row's column values
    # after the writes above so the snapshot matches what was actually
    # persisted (including any sanitisation / clamping the route did
    # on the way in). Skipped for brand-new pages whose `page.id` is
    # None until the upcoming commit assigns it — we record the first
    # revision on the NEXT save instead.
    if page.id is not None:
        _record_page_revision(page, "publish", _page_snapshot_from_row(page))
    db.session.commit()
    flash(f"Page “{title}” saved", "success")
    return redirect(url_for("main.frontend_page_edit", page_id=page.id))


@bp.route("/frontend/pages/<int:page_id>/revisions", methods=["GET"])
@admin_required
def frontend_page_revisions(page_id):
    """Return the page's revision history as JSON for the editor's
    History modal. Newest-first, capped at `_PAGE_REVISION_LIMIT`.
    Each entry carries the id, action, ISO timestamp, and author
    username so the modal can render a scannable list without doing
    extra round-trips."""
    from .models import Page, PageRevision
    page = Page.query.get_or_404(page_id)
    revs = (PageRevision.query
            .filter_by(page_id=page.id)
            .order_by(PageRevision.created_at.desc())
            .limit(_PAGE_REVISION_LIMIT)
            .all())
    out = []
    for r in revs:
        out.append({
            "id": r.id,
            "action": r.action,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "created_by": (r.user.username if r.user else None),
        })
    return jsonify({"revisions": out, "current_draft_active": bool(page.draft_json)})


@bp.route("/frontend/pages/<int:page_id>/revisions/<int:rev_id>/restore",
           methods=["POST"])
@admin_required
def frontend_page_revision_restore(page_id, rev_id):
    """Restore a past revision INTO the page's draft slot for review.
    Non-destructive — the live row is untouched until the admin clicks
    Publish on the editor. The restore itself counts as a save and is
    logged as its own revision (action='draft') so the move is part of
    the history trail too — admins can see exactly when and from which
    older revision a rollback was kicked off."""
    import json as _json
    from datetime import datetime as _dt_now
    from .models import Page, PageRevision
    page = Page.query.get_or_404(page_id)
    rev = PageRevision.query.get_or_404(rev_id)
    if rev.page_id != page.id:
        abort(404)
    try:
        snapshot = _json.loads(rev.snapshot_json)
    except (ValueError, TypeError):
        flash("That revision's snapshot is unreadable — cannot restore.", "danger")
        return redirect(url_for("main.frontend_page_edit", page_id=page.id))
    if not isinstance(snapshot, dict):
        flash("That revision is malformed — cannot restore.", "danger")
        return redirect(url_for("main.frontend_page_edit", page_id=page.id))
    page.draft_json = rev.snapshot_json
    page.draft_saved_at = _dt_now.utcnow()
    _record_page_revision(page, "draft", snapshot)
    db.session.commit()
    flash(f"Restored revision from "
          f"{rev.created_at.strftime('%b %d, %Y %I:%M %p')} UTC as a draft. "
          f"Review and Publish to apply.", "success")
    return redirect(url_for("main.frontend_page_edit", page_id=page.id))


@bp.route("/frontend/pages/<int:page_id>/discard-draft", methods=["POST"])
@admin_required
def frontend_page_discard_draft(page_id):
    """Drop any pending draft on a published page, reverting the editor
    to the live values. The live row is untouched; this just clears the
    `draft_json` / `draft_saved_at` columns so the next edit-screen load
    populates from the published columns. Uploaded draft assets (bg /
    og images that only ever existed in the snapshot) are left on disk —
    the daily orphan-cleanup pass collects them."""
    from .models import Page
    page = Page.query.get_or_404(page_id)
    had_draft = page.draft_json is not None
    page.draft_json = None
    page.draft_saved_at = None
    db.session.commit()
    if had_draft:
        flash(f"Draft discarded for “{page.title}”", "success")
    return redirect(url_for("main.frontend_page_edit", page_id=page.id))


@bp.route("/frontend/pages/<int:page_id>/delete", methods=["POST"])
@admin_required
def frontend_page_delete(page_id):
    from .models import Page
    page = Page.query.get_or_404(page_id)
    s = _get_site_setting()
    if s.homepage_page_id == page.id:
        flash("The homepage can't be deleted. Make another page the homepage first.", "danger")
        return redirect(url_for("main.frontend_pages"))
    title = page.title
    if s.cookie_compliance_policy_page_id == page.id:
        s.cookie_compliance_policy_page_id = None
    db.session.delete(page)
    db.session.commit()
    flash(f"Page “{title}” deleted", "success")
    return redirect(url_for("main.frontend_pages"))


def _apply_page_status(page, status):
    """Resolve a 'draft' / 'published' / 'private' status string onto a
    Page row's ``is_published`` + ``is_private`` flags. Returns True when
    the status was recognised and applied; False for unknown values."""
    if status == "draft":
        page.is_published = False
        page.is_private = False
    elif status == "published":
        page.is_published = True
        page.is_private = False
    elif status == "private":
        page.is_published = True
        page.is_private = True
    else:
        return False
    return True


@bp.route("/frontend/pages/<int:page_id>/status", methods=["POST"])
@admin_required
def frontend_page_status(page_id):
    """Quick-action endpoint that flips a single page's visibility from
    the edit screen's status pills (Draft / Publish / Private) without
    requiring a full form round-trip through ``frontend_page_save``."""
    from .models import Page
    page = Page.query.get_or_404(page_id)
    status = (request.form.get("status") or "").strip().lower()
    if _get_site_setting().homepage_page_id == page.id and status != "published":
        flash("The homepage is always public.", "danger")
        return redirect(_safe_referrer() or url_for("main.frontend_page_edit", page_id=page.id))
    if not _apply_page_status(page, status):
        flash("Unknown status", "danger")
        return redirect(url_for("main.frontend_page_edit", page_id=page.id))
    db.session.commit()
    flash(f"Page “{page.title}” marked {status}", "success")
    return redirect(_safe_referrer()
                    or url_for("main.frontend_page_edit", page_id=page.id))


@bp.route("/frontend/pages/<int:page_id>/set-homepage", methods=["POST"])
@admin_required
def frontend_page_set_homepage(page_id):
    """Designate `page_id` as the Page that renders at the public `/`
    root (`SiteSetting.homepage_page_id`). Pages can be promoted /
    demoted freely — the public route reads the current value on every
    request, so there's no cache to invalidate. The previous homepage
    (if any) is left in place as a regular content page; nothing about
    its row changes other than no longer being the homepage."""
    from .models import Page
    page = Page.query.get_or_404(page_id)
    if not page.is_published:
        # Make the page publishable in one step — admins shouldn't have
        # to flip status separately just to designate a homepage. This
        # mirrors the "publish + make homepage" intent of the button.
        page.is_published = True
        page.is_private = False
    s = _get_site_setting()
    s.homepage_page_id = page.id
    db.session.commit()
    flash(f"“{page.title}” is now the homepage", "success")
    return redirect(_safe_referrer()
                    or url_for("main.frontend_page_edit", page_id=page.id))


# ── Popups ──────────────────────────────────────────────────────────
# Site-wide modal popups, authored with the same page-builder block
# editor and triggered from ``#name`` anchor selectors on the public
# frontend. See models.Popup + templates/frontend/_popups.html.
POPUP_SHADOWS = ("none", "sm", "md", "lg", "xl")
POPUP_POSITIONS = ("center", "top", "bottom")
POPUP_HEIGHT_MODES = ("auto", "fixed")

# Block types the popup editor exposes in its palette. Restricted to the
# page-builder blocks that have a fully inline editor in block_editor.js
# — the homepage-section blocks (hero / meetings / events / features /
# faq) are configured through the page editor's dedicated modals, which
# the popup editor deliberately doesn't host.
_POPUP_ALLOWED_BLOCK_TYPES = [
    "paragraph", "heading", "image", "button", "container",
    "list", "callout", "code", "separator", "icon", "video",
]

# Palette tiles offered in the popup builder's floating "Add block" FAB.
# Same drag-and-drop palette the page builder uses (`structure_block_palette`)
# — includes the layout helpers (`split` / `split3` two- and three-panel
# rows, which page_navigator.js expands into containers) on top of the
# inline-editable content blocks above. Excludes the homepage-section
# blocks (hero / meetings / events / features / faq), wiki TOC, lottie,
# and the data-bound officer / library / blog blocks.
_POPUP_PALETTE_KEYS = [
    "split", "split3", "container", "heading", "paragraph",
    "image", "icon", "button", "list", "callout", "video", "code", "separator",
]

# Reserved popup handles that would collide with the trigger JS / hash
# conventions, kept clear so a popup name can't shadow them.
_POPUP_RESERVED_NAMES = {"popup", "open", "close"}


def _popup_unique_name(name, exclude_id=None):
    """Resolve ``name`` to a slug that's unique across popups (and not in
    the reserved set), suffix-bumping (``-2``, ``-3``…) on collision."""
    from .models import Popup
    base = _slugify_page(name)
    candidate = base
    n = 2
    with db.session.no_autoflush:
        while True:
            clash = (Popup.query
                     .filter(Popup.name == candidate,
                             Popup.id != (exclude_id or -1))
                     .first())
            if not clash and candidate not in _POPUP_RESERVED_NAMES:
                return candidate
            candidate = f"{base}-{n}"
            n += 1


@bp.route("/frontend/popups")
@admin_required
def frontend_popups():
    """Every popup as cards or a list; each opens the popup editor, where
    the selector menu moves between popups."""
    from .content_index import popup_groups
    s = _get_site_setting()
    return render_template("frontend_content_index.html", site=s, kind="popup",
                           groups=popup_groups(s))


@bp.route("/frontend/popups/create", methods=["POST"])
@admin_required
def frontend_popup_create():
    """Mint a new popup from the New-popup modal (name + optional handle
    + initial status) and drop straight into its editor. The full block
    + chrome editor lives on the edit screen."""
    import json as _json
    from .models import Popup
    title = (request.form.get("title") or "").strip()
    if not title:
        flash("Popup name required", "danger")
        return redirect(url_for("main.frontend_popups"))
    # Handle defaults to a slug of the title when the admin leaves it blank.
    name = _popup_unique_name(request.form.get("name") or title)
    raw_status = (request.form.get("status") or "enabled").strip().lower()
    is_enabled = raw_status != "disabled"
    # Seed one empty-titled section so the inline editor opens clean (no
    # stray "New Section" heading) and ready for the admin to drop blocks.
    seed = _json.dumps([{"id": _uuid_short(), "title": "", "blocks": []}])
    popup = Popup(title=title, name=name, blocks_json=seed, is_enabled=is_enabled)
    db.session.add(popup)
    db.session.commit()
    return redirect(url_for("main.frontend_popup_edit", popup_id=popup.id))


@bp.route("/frontend/popups/<int:popup_id>/edit")
@admin_required
def frontend_popup_edit(popup_id):
    from .models import Popup
    s = _get_site_setting()
    popup = Popup.query.get_or_404(popup_id)
    popup_catalog = [c for c in _PAGE_BLOCK_CATALOG if c["key"] in _POPUP_PALETTE_KEYS]
    session["fe_last_popup"] = popup.id
    return render_template("frontend_popup_edit.html", site=s, popup=popup,
                           picker_groups=_picker_popups(popup.id),
                           blocks_json=popup.blocks_json or "[]",
                           popup_allowed_block_types=_POPUP_ALLOWED_BLOCK_TYPES,
                           popup_block_catalog=popup_catalog)


@bp.route("/frontend/popups/save", methods=["POST"])
@admin_required
def frontend_popup_save():
    """Persist a popup's block content + chrome settings. Mirrors
    ``frontend_page_save``: blocks_json is only overwritten when the
    editor serialised a value, and every clamp keeps tampered POSTs in
    range."""
    import json as _json
    import re as _re
    from .models import Popup
    popup_id = (request.form.get("popup_id") or "").strip()
    title = (request.form.get("title") or "").strip()
    if not title:
        flash("Popup name is required", "danger")
        return redirect(_safe_referrer() or url_for("main.frontend_popups"))

    raw_blocks = request.form.get("blocks_json")
    blocks_to_save = None
    if raw_blocks is not None and raw_blocks.strip() != "":
        try:
            _json.loads(raw_blocks)
            blocks_to_save = raw_blocks
        except (ValueError, TypeError):
            flash("Invalid blocks JSON", "danger")
            return redirect(_safe_referrer() or url_for("main.frontend_popups"))

    def _clamp(field, default, lo, hi):
        try:
            v = int(request.form.get(field) or default)
        except (TypeError, ValueError):
            v = default
        return max(lo, min(hi, v))

    width = _clamp("width", 480, 200, 1200)
    max_width_pct = _clamp("max_width_pct", 92, 30, 100)
    height = _clamp("height", 420, 120, 2000)
    padding = _clamp("padding", 32, 0, 160)
    border_radius = _clamp("border_radius", 16, 0, 80)
    overlay_opacity = _clamp("overlay_opacity", 60, 0, 100)
    auto_open_delay = _clamp("auto_open_delay", 0, 0, 60000)

    height_mode = (request.form.get("height_mode") or "auto").strip().lower()
    if height_mode not in POPUP_HEIGHT_MODES:
        height_mode = "auto"
    shadow = (request.form.get("shadow") or "xl").strip().lower()
    if shadow not in POPUP_SHADOWS:
        shadow = "xl"
    position = (request.form.get("position") or "center").strip().lower()
    if position not in POPUP_POSITIONS:
        position = "center"

    _hex = _re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

    def _color(value, default):
        value = (value or "").strip()
        return value if _hex.match(value) else default

    bg_color = _color(request.form.get("bg_color"), "#ffffff")
    raw_dark = (request.form.get("bg_color_dark") or "").strip()
    bg_color_dark = raw_dark if _hex.match(raw_dark) else None
    overlay_color = _color(request.form.get("overlay_color"), "#0f172a")

    if popup_id:
        popup = Popup.query.get_or_404(int(popup_id))
    else:
        popup = Popup()
        db.session.add(popup)

    popup.title = title
    popup.name = _popup_unique_name(request.form.get("name") or title,
                                    exclude_id=popup.id)
    if blocks_to_save is not None:
        popup.blocks_json = blocks_to_save
    elif popup.blocks_json is None:
        popup.blocks_json = "[]"

    raw_status = (request.form.get("status") or "").strip().lower()
    if raw_status in ("enabled", "disabled"):
        popup.is_enabled = raw_status == "enabled"
    else:
        popup.is_enabled = request.form.get("is_enabled") == "1"

    popup.width = width
    popup.max_width_pct = max_width_pct
    popup.height_mode = height_mode
    popup.height = height
    popup.padding = padding
    popup.bg_color = bg_color
    popup.bg_color_dark = bg_color_dark
    popup.border_radius = border_radius
    popup.shadow = shadow
    popup.overlay_enabled = request.form.get("overlay_enabled") == "1"
    popup.overlay_color = overlay_color
    popup.overlay_opacity = overlay_opacity
    popup.position = position
    popup.show_desktop = request.form.get("show_desktop") == "1"
    popup.show_mobile = request.form.get("show_mobile") == "1"
    popup.mobile_full_width = request.form.get("mobile_full_width") == "1"
    popup.close_on_overlay = request.form.get("close_on_overlay") == "1"
    popup.show_close_button = request.form.get("show_close_button") == "1"
    popup.auto_open = request.form.get("auto_open") == "1"
    popup.auto_open_delay = auto_open_delay

    db.session.commit()
    flash(f"Popup “{title}” saved", "success")
    return redirect(url_for("main.frontend_popup_edit", popup_id=popup.id))


@bp.route("/frontend/popups/<int:popup_id>/delete", methods=["POST"])
@admin_required
def frontend_popup_delete(popup_id):
    from .models import Popup
    popup = Popup.query.get_or_404(popup_id)
    title = popup.title
    db.session.delete(popup)
    db.session.commit()
    flash(f"Popup “{title}” deleted", "success")
    return redirect(url_for("main.frontend_popups"))


@bp.route("/frontend/footer-save", methods=["POST"])
@admin_required
def frontend_footer_save():
    """Save the footer's content (the tabs on the Footer page), the chosen
    layout and, for a custom layout, its rows. How the footer looks
    (background, width, height, text size) is saved from Design → Footer."""
    s = _get_site_setting()
    _apply_footer_form(s, request.form, request.files)
    db.session.commit()
    flash("Footer saved", "success")
    return redirect(url_for("main.frontend_footer"))


@bp.route("/frontend/footer/customize", methods=["POST"])
@admin_required
def frontend_footer_customize():
    """Save the posted footer form, then turn the active prebuilt layout
    into an editable custom copy and switch to it. The prebuilt stays in
    the list, unchanged."""
    import json as _json
    from .frontend import FOOTER_PREBUILT_ROWS, FOOTER_TEMPLATES
    s = _get_site_setting()
    _apply_footer_form(s, request.form, request.files)
    src = s.frontend_footer_template or "classic"
    if src in FOOTER_PREBUILT_ROWS:
        name = next((t["name"] for t in FOOTER_TEMPLATES if t["key"] == src), src)
        n = 1
        key = f"footer-custom-{src}"
        while CustomLayout.query.filter_by(key=key, kind="footer").first():
            n += 1
            key = f"footer-custom-{src}-{n}"
        db.session.add(CustomLayout(key=key, kind="footer", is_prebuilt=False,
                                    name=f"{name}, customized" + (f" {n}" if n > 1 else ""),
                                    blocks_json=_json.dumps(FOOTER_PREBUILT_ROWS[src])))
        s.frontend_footer_template = key
        flash(f"Made an editable copy of the {name} footer. Arrange its blocks below.", "success")
    db.session.commit()
    return redirect(url_for("main.frontend_footer") + "#layout")


def _apply_footer_form(s, form, files):
    """Apply the Footer page's form to ``s``: layout choice, content, and
    the rows of a custom layout. The caller commits."""
    import json as _json
    from .blocks import parse_footer, footer_content
    from .frontend import FOOTER_TEMPLATES
    # Layout choice: a prebuilt key or a footer CustomLayout.
    key = (form.get("frontend_footer_template") or "").strip()
    if key and (key in {t["key"] for t in FOOTER_TEMPLATES}
                or CustomLayout.query.filter_by(key=key, kind="footer").first()):
        s.frontend_footer_template = key
    # Older posts (and the Design page before it moved) carried the
    # footer's size settings; they are only written when present.
    if "frontend_footer_width_mode" in form:
        _save_footer_size(s, form)
    # Brand block's own logo. `clear_brand_logo` forgets the file name;
    # the file itself is left for cleanup.
    if "footer_brand_present" in form:
        if form.get("clear_brand_logo") == "1":
            s.frontend_brand_logo_filename = None
        upload = files.get("frontend_brand_logo") if files else None
        if upload and upload.filename:
            from werkzeug.utils import secure_filename
            from uuid import uuid4
            import os
            safe = secure_filename(upload.filename) or "brand-logo"
            stored = f"{uuid4().hex}_{safe}"
            upload.save(os.path.join(current_app.config["UPLOAD_FOLDER"], stored))
            s.frontend_brand_logo_filename = stored
            imgcache.note_image_change()  # bust cached brand-logo URL
    # Content: parse_footer keeps each section whose editor didn't post.
    if "footer_blocks_present" in form:
        content = parse_footer(form, existing=footer_content(s))
        s.frontend_footer_blocks_json = _json.dumps(content)
    # Rows are only posted by the custom-layout builder, and only change
    # the active custom layout; a prebuilt is never rewritten here.
    raw_layout = form.get("footer_layout_json")
    if raw_layout:
        try:
            rows = _json.loads(raw_layout)
        except (ValueError, TypeError):
            rows = None
        cl = CustomLayout.query.filter_by(key=s.frontend_footer_template or "", kind="footer").first()
        if isinstance(rows, list) and cl is not None:
            cl.blocks_json = _json.dumps(_normalize_footer_blocks(rows))


def _save_footer_size(s, form):
    """Footer width, minimum height and text size (Design → Footer)."""
    from .widths import normalize_width_mode

    def _int(name, lo, hi, default):
        try:
            v = int(form.get(name) or default)
        except (TypeError, ValueError):
            v = default
        return max(lo, min(v, hi))

    s.frontend_footer_width_mode = normalize_width_mode(
        form.get("frontend_footer_width_mode"), s.frontend_footer_width_mode or "boxed")
    s.frontend_footer_max_width = _int("frontend_footer_max_width", 600, 2400, 1160)
    s.frontend_footer_padding_pct = _int("frontend_footer_padding_pct", 0, 20, 5)
    s.frontend_footer_min_height_vh = _int("frontend_footer_min_height_vh", 0, 100, 0)
    s.frontend_footer_font_scale = _int("frontend_footer_font_scale", 50, 200, 100)


def _save_footer_appearance(s, form):
    """Design → Footer: size, the always-dark or follow-page mode, and the
    background (style, its settings, particles). The caller commits."""
    import json as _json
    from .blocks import parse_footer_bg, footer_content
    _save_footer_size(s, form)
    mode = (form.get("frontend_footer_bg_mode") or "").strip().lower()
    if mode in ("light", "dark"):
        s.frontend_footer_bg_mode = mode
    bg = parse_footer_bg(form)
    if bg is not None:
        # The Dynamic style's picker posts the shared dynbg fields, which
        # only this module knows how to bundle.
        from . import dynbg as _dynbg
        bg["dynamic_key"] = _dynbg.normalize(form.get("footer_bg_dynamic_key"))
        bg["dynbg_config"] = _dynbg_config_from_form(form, "footer_bg_dynbg_config_json")
        content = footer_content(s)
        content["bg"] = bg
        s.frontend_footer_blocks_json = _json.dumps(content)


@public_bp.route("/site-branding/frontend-logo")
def site_frontend_logo():
    s = SiteSetting.query.first()
    if not s or not s.frontend_logo_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], s.frontend_logo_filename)


@public_bp.route("/site-branding/frontend-logo.png")
def site_frontend_logo_png():
    """Raster (PNG) version of the header logo (Web Frontend → Branding) for
    HTML emails — email clients don't render SVG. Serves the original when
    it's already a raster, otherwise a same-stem ``.png`` twin. The twin is
    auto-generated on upload (see ``_save_upload``); we also rasterize it
    on demand here so logos uploaded before that twin existed still work."""
    s = SiteSetting.query.first()
    fn = s.frontend_logo_filename if s else None
    if not fn:
        abort(404)
    folder = current_app.config["UPLOAD_FOLDER"]
    ext = fn.rsplit(".", 1)[-1].lower() if "." in fn else ""
    if ext in ("png", "jpg", "jpeg", "gif", "webp"):
        return send_from_directory(folder, fn)
    stem = fn.rsplit(".", 1)[0] if "." in fn else fn
    png = stem + ".png"
    png_path = os.path.join(folder, png)
    if not os.path.isfile(png_path) and ext == "svg":
        # Best-effort one-time rasterization for older SVG uploads with no
        # twin on disk; a missing rasterizer just leaves no PNG → 404.
        from .svg_raster import svg_file_to_png
        svg_file_to_png(os.path.join(folder, fn), png_path, output_width=640)
    if os.path.isfile(png_path):
        return send_from_directory(folder, png)
    abort(404)


@public_bp.route("/site-branding/frontend-brand-logo")
def site_frontend_brand_logo():
    """Custom logo for the public footer's Brand block. Distinct from
    `frontend-logo` (the header logo) so admins can show one mark up
    top and a different mark down below if they want."""
    s = SiteSetting.query.first()
    if not s or not s.frontend_brand_logo_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], s.frontend_brand_logo_filename)


@public_bp.route("/site-branding/og-image")
def site_og_image():
    s = _get_site_setting()
    if not s.og_image_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], s.og_image_filename)


@public_bp.route("/site-branding/frontend-og-image")
def site_frontend_og_image():
    """Serves the frontend-specific OG image (set on the Web Frontend's
    Branding page). Distinct from /site-branding/og-image which
    serves the backend OG image used on /tspro pages."""
    s = _get_site_setting()
    if not s.frontend_og_image_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], s.frontend_og_image_filename)


@public_bp.route("/site-branding/favicon")
def site_favicon():
    """Serves the TS Pro admin favicon when one was uploaded. Public so
    the sign-in screen and the browser's anonymous fetch can reach it;
    templates fall back to the bundled static favicon.png otherwise."""
    s = _get_site_setting()
    if not s.favicon_filename:
        abort(404)
    response = send_from_directory(current_app.config["UPLOAD_FOLDER"], s.favicon_filename)
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


@public_bp.route("/site-branding/frontend-favicon")
def site_frontend_favicon():
    """Serves the frontend-specific favicon if one was uploaded. The
    template falls back to the bundled static favicon.png when this
    column is empty."""
    s = _get_site_setting()
    if not s.frontend_favicon_filename:
        abort(404)
    response = send_from_directory(current_app.config["UPLOAD_FOLDER"], s.frontend_favicon_filename)
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


@public_bp.route("/site-branding/apple-touch-icon")
def site_apple_touch_icon():
    """Serves the admin /tspro home-screen icon when one was uploaded.
    The template falls back to the bundled static asset otherwise. Kept
    on the public blueprint so iOS — which fetches the icon anonymously
    when a visitor taps "Add to Home Screen" — can reach it without an
    auth bounce."""
    s = _get_site_setting()
    if not s.apple_touch_icon_filename:
        abort(404)
    response = send_from_directory(current_app.config["UPLOAD_FOLDER"], s.apple_touch_icon_filename)
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


@public_bp.route("/site-branding/frontend-apple-touch-icon")
def site_frontend_apple_touch_icon():
    """Serves the public web frontend home-screen icon when one was
    uploaded. Falls back to the bundled static asset otherwise."""
    s = _get_site_setting()
    if not s.frontend_apple_touch_icon_filename:
        abort(404)
    response = send_from_directory(current_app.config["UPLOAD_FOLDER"], s.frontend_apple_touch_icon_filename)
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


@bp.route("/settings/favicon-save", methods=["POST"])
@admin_required
def favicon_save():
    """Uploads or removes the TS Pro admin favicon. Removing it restores
    the bundled default."""
    s = _get_site_setting()
    if request.form.get("clear_favicon") == "1":
        old = s.favicon_filename
        s.favicon_filename = None
        _cleanup_retired_asset(old)
    uploaded = request.files.get("favicon")
    if uploaded and uploaded.filename:
        old = s.favicon_filename
        stored, _original = _save_upload(uploaded)
        s.favicon_filename = stored
        if old and old != stored:
            _cleanup_retired_asset(old)
    db.session.commit()
    flash("Favicon updated", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/apple-touch-icon-save", methods=["POST"])
@admin_required
def apple_touch_icon_save():
    """Persists the admin /tspro home-screen icon (apple-touch-icon)
    and the display name shown under it on iOS / iPadOS home screens.
    Upload / clear semantics mirror the favicon and OG image handlers."""
    s = _get_site_setting()
    s.apple_touch_icon_name = (request.form.get("apple_touch_icon_name") or "").strip()[:100] or None
    if request.form.get("clear_apple_touch_icon") == "1":
        old = s.apple_touch_icon_filename
        s.apple_touch_icon_filename = None
        _cleanup_retired_asset(old)
    uploaded = request.files.get("apple_touch_icon")
    if uploaded and uploaded.filename:
        old = s.apple_touch_icon_filename
        stored, _original = _save_upload(uploaded)
        s.apple_touch_icon_filename = stored
        if old and old != stored:
            _cleanup_retired_asset(old)
    db.session.commit()
    flash("Home Screen icon updated", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/og-save", methods=["POST"])
@admin_required
def og_save():
    s = _get_site_setting()
    s.og_enabled = request.form.get("og_enabled") == "1"
    s.og_title = (request.form.get("og_title") or "").strip()[:200] or None
    s.og_description = (request.form.get("og_description") or "").strip() or None
    if request.form.get("clear_og_image") == "1":
        old = s.og_image_filename
        s.og_image_filename = None
        _cleanup_retired_asset(old)
    uploaded = request.files.get("og_image")
    if uploaded and uploaded.filename:
        old = s.og_image_filename
        stored, _original = _save_upload(uploaded)
        s.og_image_filename = stored
        if old and old != stored:
            _cleanup_retired_asset(old)
    db.session.commit()
    flash("Open Graph settings updated", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


# --- Files ---

@bp.route("/meetings/<slug>/files/new", methods=["GET", "POST"])
@editor_required
def file_new(slug):
    m = _resolve_meeting_by_slug(slug) or abort(404)
    category = request.values.get("category", "documents")
    if category not in FILE_CATEGORIES:
        category = "documents"
    if request.method == "POST":
        # public_visible is gated to admins + frontend editors. For other
        # users we ignore whatever the form says and force False on create.
        _public = (request.form.get("public_visible") == "1"
                   and current_user.can_edit_frontend())
        f = MeetingFile(
            meeting_id=m.id,
            category=category,
            title=request.form["title"].strip(),
            description=request.form.get("description", "").strip(),
            public_visible=_public,
        )
        if category in ("external_links", "videos"):
            f.url = request.form.get("url", "").strip()
        elif category in ("readings", "scripts"):
            f.body = request.form.get("body", "").strip()
            link = request.form.get("url", "").strip()
            if link:
                f.url = link
            _apply_file_upload(f, request.files.get("file"), request.form.get("media_id"))
        else:
            _apply_file_upload(f, request.files.get("file"), request.form.get("media_id"))
            link = request.form.get("url", "").strip()
            if link:
                f.url = link
        db.session.add(f)
        db.session.commit()
        flash("File added", "success")
        return redirect(_meeting_file_return(m, category))
    return render_template("file_form.html", meeting=m, category=category, file=None)


@bp.route("/files/<int:fid>/edit", methods=["GET", "POST"])
@editor_required
def file_edit(fid):
    f = db.session.get(MeetingFile, fid) or abort(404)
    if request.method == "POST":
        f.title = request.form["title"].strip()
        f.description = request.form.get("description", "").strip()
        f.url = request.form.get("url", "").strip() or None
        # Only admins + frontend editors may flip the public_visible flag —
        # other users' toggle in the UI is disabled, but we also enforce
        # server-side so a hand-crafted POST can't sneak through.
        if current_user.can_edit_frontend():
            f.public_visible = (request.form.get("public_visible") == "1")
        if f.category in ("readings", "scripts"):
            f.body = request.form.get("body", "").strip()
        _apply_file_upload(f, request.files.get("file"), request.form.get("media_id"))
        db.session.commit()
        flash("File updated", "success")
        return redirect(_meeting_file_return(f.meeting, f.category))
    return render_template("file_form.html", meeting=f.meeting, category=f.category, file=f)


@bp.route("/files/<int:fid>/public-toggle", methods=["POST"])
@editor_required
def file_public_toggle(fid):
    """Inline toggle for ``MeetingFile.public_visible`` from the meeting
    edit modal's file list. Reads ``public_visible=1|0`` from form data
    and returns JSON so the row can flip without closing the modal.

    Public visibility is gated to admins + frontend editors. Regular
    editors can land on this endpoint (the file list is shown to them)
    but can't actually flip the flag — return 403 instead of silently
    succeeding so the UI rolls back."""
    if not current_user.can_edit_frontend():
        abort(403)
    f = db.session.get(MeetingFile, fid) or abort(404)
    f.public_visible = (request.form.get("public_visible") == "1")
    db.session.commit()
    return jsonify({"ok": True, "public_visible": f.public_visible})


@bp.route("/meetings/<slug>/files/reorder", methods=["POST"])
@editor_required
def meeting_files_reorder(slug):
    m = _resolve_meeting_by_slug(slug) or abort(404)
    data = request.get_json(silent=True) or {}
    category = (data.get("category") or "").strip()
    ids = data.get("order") or []
    if not category or not isinstance(ids, list):
        return jsonify({"error": "invalid"}), 400
    items = {f.id: f for f in m.files.filter_by(category=category).all()}
    for pos, fid in enumerate(ids):
        try:
            fid = int(fid)
        except (TypeError, ValueError):
            continue
        f = items.get(fid)
        if f is not None:
            f.position = pos
    db.session.commit()
    return jsonify({"ok": True})


@bp.route("/files/<int:fid>/delete", methods=["POST"])
@editor_required
def file_delete(fid):
    f = db.session.get(MeetingFile, fid) or abort(404)
    parent_slug = f.meeting.public_slug
    cat = f.category
    title = f.title
    from . import trash, activity
    trash.soft_delete_meeting_file(f, current_user.id)
    activity.log("file.delete", entity_type="meeting_file", entity_id=fid,
                 summary=f"Deleted meeting attachment “{title}” (recoverable for {trash.RETENTION_DAYS} days)")
    flash("File moved to the Delete Log — restorable for 30 days.", "success")
    if request.form.get("return_to") == "editor":
        return redirect(url_for("main.meeting_edit", slug=parent_slug) + "#files")
    return redirect(url_for("main.meeting_detail", slug=parent_slug) + f"#{cat}")


@bp.route("/files/<int:fid>/view")
@login_required
def file_view(fid):
    f = db.session.get(MeetingFile, fid) or abort(404)
    if f.category in ("readings", "scripts") and f.body:
        return render_template("reading_view.html", title=f.title, body=f.body,
                               back_url=url_for("main.meeting_detail", slug=f.meeting.public_slug))
    if f.url:
        # External-link rows redirect by design, but only to URL schemes
        # a link may legitimately carry — a stored javascript:/data: URI
        # must not become a live redirect.
        from .safeurl import sanitize_url
        dest = sanitize_url(f.url)
        if not dest or dest.startswith("#"):
            abort(404)
        return redirect(dest)
    if f.stored_filename:
        return redirect(url_for("main.file_download", fid=fid))
    abort(404)


@bp.route("/files/<int:fid>/download")
@login_required
def file_download(fid):
    f = db.session.get(MeetingFile, fid) or abort(404)
    if not f.stored_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"],
                               f.stored_filename,
                               as_attachment=False,
                               download_name=f.original_filename or f.stored_filename)


# --- Libraries ---

@bp.route("/libraries")
@login_required
def libraries():
    # As on Meetings: sort, direction and view stick (cookies); search
    # and filters don't. "cards" / "table" are older cookies' names.
    view = request.args.get("view") or request.cookies.get("view-libraries") or "list"
    view = "grid" if view in ("grid", "cards") else "list"
    sort = request.args.get("sort") or request.cookies.get("view-libraries-sort") or "name"
    if sort not in ("name", "files", "meetings"):
        sort = "name"
    direction = request.args.get("dir") or request.cookies.get("view-libraries-dir") or "asc"
    if direction not in ("asc", "desc"):
        direction = "asc"
    # Intergroup Documents and Intergroup Minutes are surfaced via the
    # Intergroup subsection in the sidebar (Email Accounts + Minutes +
    # Documents). They're managed through their dedicated entry points
    # rather than the generic libraries list, so we exclude them here
    # to keep the list focused on regular meeting / fellowship content.
    # Direct deep-link access (/libraries/<id>) still works for editors.
    # `show` is not persisted on purpose: Archived is somewhere you visit
    # deliberately, and a sticky one would strand an admin on an empty
    # list after they restore the last archived library.
    show = "archived" if (request.args.get("show") or "").lower() == "archived" else "active"
    public = request.args.get("public") or ""
    if public not in ("shown", "hidden"):
        public = ""
    q = (request.args.get("q") or "").strip()
    base = Library.query.filter(Library.is_intergroup == False)  # noqa: E712
    active_count = base.filter(Library.archived_at.is_(None)).count()
    archived_count = base.filter(Library.archived_at.isnot(None)).count()
    pool = base.filter(
        Library.archived_at.isnot(None) if show == "archived" else Library.archived_at.is_(None)).all()
    if q:
        needle = q.lower()
        pool = [l for l in pool if needle in l.name.lower() or needle in (l.description or "").lower()]
    public_counts = {"": len(pool),
                     "shown": sum(1 for l in pool if l.public_visible),
                     "hidden": sum(1 for l in pool if not l.public_visible)}
    items = [l for l in pool if not public or l.public_visible == (public == "shown")]
    file_counts = {lid: n for lid, n in db.session.query(LibraryItem.library_id, db.func.count(LibraryItem.id))
                   .group_by(LibraryItem.library_id).all()}
    meeting_counts = {lid: n for lid, n in db.session.query(MeetingLibrary.library_id, db.func.count(MeetingLibrary.meeting_id))
                      .group_by(MeetingLibrary.library_id).all()}
    name_key = lambda l: l.name.lower()
    if sort == "files":
        items.sort(key=lambda l: (file_counts.get(l.id, 0), name_key(l)))
    elif sort == "meetings":
        items.sort(key=lambda l: (meeting_counts.get(l.id, 0), name_key(l)))
    else:
        items.sort(key=name_key)
    if direction == "desc":
        items.reverse()
    resp = current_app.make_response(
        render_template("libraries.html", libraries=items, view=view,
                        sort=sort, direction=direction, show=show, public=public, q=q,
                        active_count=active_count, archived_count=archived_count,
                        public_counts=public_counts, file_counts=file_counts,
                        meeting_counts=meeting_counts))
    resp.set_cookie("view-libraries", view, max_age=60*60*24*365, samesite="Lax")
    resp.set_cookie("view-libraries-sort", sort, max_age=60*60*24*365, samesite="Lax")
    resp.set_cookie("view-libraries-dir", direction, max_age=60*60*24*365, samesite="Lax")
    return resp


@bp.route("/libraries/new", methods=["GET", "POST"])
@library_admin_required
def library_new():
    """Regular library creation — never produces an Intergroup library.
    Promotion into the Intergroup subsection happens through the
    dedicated admin-only ``intergroup_library_new`` route below, or by
    flipping the ``is_intergroup`` toggle in the library-edit modal."""
    if request.method == "POST":
        lib = Library(
            name=request.form["name"].strip(),
            description=request.form.get("description", "").strip(),
            alert_message=request.form.get("alert_message", "").strip() or None,
        )
        db.session.add(lib)
        db.session.commit()
        from . import activity
        activity.log("library.create", entity_type="library", entity_id=lib.id,
                     summary=f"Created library “{lib.name}”")
        flash("Library created", "success")
        return redirect(url_for("main.library_detail", slug=lib.public_slug))
    return render_template("library_form.html", library=None)


@bp.route("/intergroup/libraries/new", methods=["GET", "POST"])
@admin_required
def intergroup_library_new():
    """Admin-only entry point for creating an Intergroup library. The
    new row is force-flagged ``is_intergroup=True`` so it lands in the
    restricted Intergroup sidebar subsection straight away. Surfaced
    via the "+ Add Library" link under the Intergroup section."""
    if request.method == "POST":
        lib = Library(
            name=request.form["name"].strip(),
            description=request.form.get("description", "").strip(),
            alert_message=request.form.get("alert_message", "").strip() or None,
            is_intergroup=True,
        )
        db.session.add(lib)
        db.session.commit()
        from . import activity
        activity.log("library.create", entity_type="library", entity_id=lib.id,
                     summary=f"Created intergroup library “{lib.name}”")
        flash("Intergroup library created", "success")
        return redirect(url_for("main.library_detail", slug=lib.public_slug))
    return render_template("library_form.html", library=None, intergroup_create=True)


def _resolve_library_by_slug(slug):
    """Return the Library whose ``slugify(name)`` matches ``slug``,
    or ``None``. Case-insensitive on the URL side; the first match
    wins on the rare collision (admin can rename to disambiguate)."""
    from .colors import slugify
    target = (slug or "").lower()
    if not target:
        return None
    libs = Library.query.all()
    return next((l for l in libs if slugify(l.name) == target), None)


@bp.route("/libraries/<slug>")
@login_required
def library_detail(slug):
    """Slug-based library detail. Intergroup libraries continue to
    redirect to their dedicated /tspro/intergroup/<slug> URL so the
    address bar reflects which sidebar section the library lives in."""
    lib = _resolve_library_by_slug(slug) or abort(404)
    if lib.is_intergroup:
        return redirect(url_for("main.intergroup_library_detail",
                                slug=lib.public_slug, **request.args), code=301)
    return _library_page(lib)


# A library item's kind, for the Kind filter: what the file type key
# (the ``file_type`` filter) groups under.
_LIB_KINDS = [("doc", "Documents", "file-text"), ("img", "Images", "image"),
              ("vid", "Video", "video"), ("aud", "Audio", "music"),
              ("link", "Links", "link"), ("text", "Text", "type")]


def _library_item_kind(r):
    if not r.stored_filename and not r.url and r.body:
        return "text"
    ft = current_app.jinja_env.filters["file_type"](r)
    if ft in ("img", "vid", "aud", "link"):
        return ft
    return "doc"


def _library_page(lib):
    """A library's files in the File Browser layout: search (title, file
    name, summary, link and categories, live), Category, Kind and Public
    filters with counts, sort (custom order, name, added, kind), List or
    Grid, and bulk actions. Custom order can be dragged when nothing is
    filtered, so the saved order is always the whole library's. Shared by
    regular and Intergroup libraries."""
    q_text = (request.args.get("q") or "").strip()
    cat = request.args.get("cat") or ""
    kinds = {k for k, _, _ in _LIB_KINDS}
    kind = request.args.get("kind") if request.args.get("kind") in kinds else ""
    public = request.args.get("public") if request.args.get("public") in ("shown", "hidden") else ""
    default_sort = "name_asc" if lib.is_intergroup else "custom_asc"
    sort = (request.args.get("sort") or default_sort).strip()
    if sort not in ("custom_asc", "name_asc", "name_desc", "added_desc", "added_asc", "kind_asc", "kind_desc"):
        sort = default_sort
    view = request.args.get("view") or request.cookies.get("view-library") or "list"
    view = "grid" if view == "grid" else "list"
    cat_ids = {c.id for c in lib.categories}
    cat_id = int(cat) if cat.isdigit() and int(cat) in cat_ids else None

    items = lib.items.all()  # custom order (position)
    item_kind = {r.id: _library_item_kind(r) for r in items}
    if q_text:
        needle = q_text.lower()
        def hit(r):
            hay = " ".join(filter(None, [r.title, r.original_filename, r.summary, r.url]
                                  + [c.name for c in r.categories])).lower()
            return needle in hay
        items = [r for r in items if hit(r)]

    def f_cat(r, c): return c is None or any(x.id == c for x in r.categories)
    def f_kind(r, k): return not k or item_kind[r.id] == k
    def f_pub(r, p): return not p or (p == "shown") == bool(r.public_visible)
    cat_counts = {"": sum(1 for r in items if f_kind(r, kind) and f_pub(r, public))}
    for c in lib.categories:
        cat_counts[c.id] = sum(1 for r in items if f_cat(r, c.id) and f_kind(r, kind) and f_pub(r, public))
    kind_counts = {k: sum(1 for r in items if f_cat(r, cat_id) and f_kind(r, k) and f_pub(r, public))
                   for k in [""] + [k for k, _, _ in _LIB_KINDS]}
    public_counts = {p: sum(1 for r in items if f_cat(r, cat_id) and f_kind(r, kind) and f_pub(r, p))
                     for p in ("", "shown", "hidden")}
    items = [r for r in items if f_cat(r, cat_id) and f_kind(r, kind) and f_pub(r, public)]

    key, direction = sort.rsplit("_", 1)
    if key == "name":
        items.sort(key=lambda r: (r.title or "").lower(), reverse=direction == "desc")
    elif key == "added":
        items.sort(key=lambda r: (r.created_at or datetime.min, r.id), reverse=direction == "desc")
    elif key == "kind":
        items.sort(key=lambda r: (item_kind[r.id], (r.title or "").lower()), reverse=direction == "desc")
    filtered = bool(q_text or cat_id or kind or public)
    can_reorder = (current_user.can_edit_library(lib) and key == "custom" and not filtered)
    resp = current_app.make_response(render_template(
        "library_detail.html", library=lib, items=items, item_kind=item_kind,
        kinds=_LIB_KINDS, q=q_text, cat=cat_id, kind=kind, public=public, sort=sort,
        default_sort=default_sort, view=view, cat_counts=cat_counts,
        kind_counts=kind_counts, public_counts=public_counts,
        can_reorder=can_reorder, total=lib.items.count()))
    resp.set_cookie("view-library", view, max_age=60*60*24*365, samesite="Lax")
    return resp


@bp.route("/libraries/<int:lid>")
@login_required
def library_detail_legacy(lid):
    """Legacy id-based URL — 301 to the slug equivalent so external
    bookmarks survive the rename."""
    lib = db.session.get(Library, lid) or abort(404)
    if lib.is_intergroup:
        return redirect(url_for("main.intergroup_library_detail",
                                slug=lib.public_slug), code=301)
    return redirect(url_for("main.library_detail", slug=lib.public_slug), code=301)


@bp.route("/intergroup/<slug>")
@login_required
def intergroup_library_detail(slug):
    """Slug-based detail URL for Intergroup libraries — the slug is
    derived live from ``Library.name`` so renaming a library
    automatically moves its canonical URL. Non-Intergroup libraries
    keep the id-based URL; only ``is_intergroup=True`` rows resolve
    here. Stale slugs after a rename 404 (no slug-history table for
    libraries today)."""
    from .colors import slugify
    target = (slug or "").lower()
    libs = Library.query.filter(Library.is_intergroup == True).all()  # noqa: E712
    lib = next((l for l in libs if slugify(l.name) == target), None)
    if lib is None:
        abort(404)
    return _library_page(lib)


@bp.route("/libraries/<slug>/edit", methods=["GET", "POST"])
@login_required
def library_edit(slug):
    lib = _resolve_library_by_slug(slug) or abort(404)
    deny = _require_can_edit_library(lib)
    if deny is not None:
        return deny
    # Library metadata changes (name, description, alert message,
    # Intergroup flag, category list) are gated to admins + Intergroup
    # Members. Editors retain their authority to
    # add / edit / delete files inside the library (via the per-row
    # gates) but can't rewrite the library's identity.
    if not current_user.can_manage_libraries():
        flash("Only admins and Intergroup Members can edit library settings", "danger")
        return redirect(_library_browse_url(lib))
    if request.method == "POST":
        # Renaming an Intergroup library is admin-only — non-admins
        # could otherwise rename the row to escape the gate it sits
        # behind. The is_intergroup flag itself is admin-only too.
        new_name = request.form["name"].strip()
        if (lib.is_intergroup
                and new_name != lib.name
                and not current_user.is_admin()):
            flash("Only admins can rename Intergroup libraries", "danger")
            if _post_save_wants_json():
                return _editor_save_failed()
            return redirect(url_for("main.library_edit", slug=lib.public_slug))
        if not new_name:
            flash("A library needs a name.", "danger")
            if _post_save_wants_json():
                return _editor_save_failed()
            return redirect(url_for("main.library_edit", slug=lib.public_slug))
        old_slug = lib.public_slug
        # New categories get their ids on the reload the save bar does
        # (below); saving their rows again without ids would duplicate.
        adds_categories = any(n.strip() and not i for i, n in
                              zip(request.form.getlist("category_id"), request.form.getlist("category_name")))
        lib.name = new_name
        lib.description = request.form.get("description", "").strip()
        lib.alert_message = request.form.get("alert_message", "").strip() or None
        # Admin-only: respect the checkbox when the form rendered it
        # (signalled by ``is_intergroup_present``). The hidden marker
        # lets us distinguish "admin unchecked the box" from "non-admin
        # form didn't render the field at all".
        if current_user.is_admin() and request.form.get("is_intergroup_present") == "1":
            lib.is_intergroup = request.form.get("is_intergroup") == "1"
        # Whole-library public-visibility toggle for the /library page.
        # Same hidden-marker pattern as is_intergroup so unchecking the
        # box is distinguishable from the form not rendering it. Admin-
        # only — non-admins can't surface a library to the public.
        if current_user.is_admin() and request.form.get("public_visible_present") == "1":
            lib.public_visible = request.form.get("public_visible") == "1"
        # Categories management is admin-only on every library — the
        # form renders the editor for admins, the re-check here keeps
        # a tampered POST from sneaking categories onto a library if
        # the role check happens to be bypassable client-side.
        if (current_user.is_admin()
                and request.form.get("category_picker") == "1"):
            _apply_library_categories(lib, request.form)
            lib.categories_required = (
                request.form.get("categories_required") == "1")
        db.session.commit()
        from . import activity
        activity.log("library.update", entity_type="library", entity_id=lib.id,
                     summary=f"Updated library “{lib.name}”")
        flash("Library updated", "success")
        if _post_save_wants_json():
            payload = _editor_save_payload(None, None)
            # A rename moves the page; new categories need their ids.
            if lib.public_slug != old_slug or adds_categories:
                payload["redirect"] = url_for("main.library_edit", slug=lib.public_slug)
            return jsonify(payload)
        return redirect(url_for("main.library_edit", slug=lib.public_slug))
    return render_template("library_form.html", library=lib)


def _apply_library_categories(lib, form):
    """Replace ``lib``'s category list from index-aligned arrays in
    ``form``:

      ``category_id[]``   — existing row id, or empty for a new row
      ``category_name[]`` — display name; empty rows are dropped

    Order of submission becomes the new ``position``. Removed
    categories (existing ids absent from the submitted list) are
    deleted; the cascade unbinds their ``reading_categories`` rows so
    affected readings keep existing but lose that tag. Caller commits."""
    raw_ids = form.getlist("category_id")
    raw_names = form.getlist("category_name")
    existing = {c.id: c for c in lib.categories}
    submitted_ids = set()
    seen_names = set()
    for pos, (rid, raw_name) in enumerate(zip(raw_ids, raw_names)):
        name = (raw_name or "").strip()[:120]
        if not name:
            continue
        # De-duplicate within the submission itself; case-insensitive
        # compare so "General" and "general" don't both land.
        key = name.lower()
        if key in seen_names:
            continue
        seen_names.add(key)
        try:
            cat_id = int(rid) if rid else None
        except ValueError:
            cat_id = None
        cat = existing.get(cat_id) if cat_id is not None else None
        if cat is None:
            db.session.add(LibraryCategory(library_id=lib.id, name=name, position=pos))
        else:
            cat.name = name
            cat.position = pos
            submitted_ids.add(cat_id)
    for cat_id, cat in existing.items():
        if cat_id not in submitted_ids:
            db.session.delete(cat)


@bp.route("/libraries/<slug>/archive", methods=["POST"])
@admin_required
def library_archive(slug):
    """Archive a library — hides it from the main list and the public
    Literature Library page without touching its items or its meeting
    associations. Mirrors ``meeting_archive``."""
    from datetime import datetime as _dt
    lib = _resolve_library_by_slug(slug) or abort(404)
    lib.archived_at = _dt.utcnow()
    from . import activity
    activity.log("library.archive", entity_type="library", entity_id=lib.id,
                 summary=f"Archived library \u201c{lib.name}\u201d")
    db.session.commit()
    flash(f"Archived \u201c{lib.name}\u201d", "success")
    return redirect(_safe_referrer() or url_for("main.libraries"))


@bp.route("/libraries/<slug>/unarchive", methods=["POST"])
@admin_required
def library_unarchive(slug):
    lib = _resolve_library_by_slug(slug) or abort(404)
    lib.archived_at = None
    from . import activity
    activity.log("library.unarchive", entity_type="library", entity_id=lib.id,
                 summary=f"Restored library \u201c{lib.name}\u201d")
    db.session.commit()
    flash(f"Restored \u201c{lib.name}\u201d", "success")
    return redirect(_safe_referrer() or url_for("main.libraries"))


@bp.route("/libraries/<slug>/delete", methods=["POST"])
@admin_required
def library_delete(slug):
    lib = _resolve_library_by_slug(slug) or abort(404)
    from . import activity
    activity.log("library.delete", entity_type="library", entity_id=lib.id,
                 summary=f"Deleted library “{lib.name}”")
    db.session.delete(lib)
    db.session.commit()
    flash("Library deleted", "success")
    return redirect(url_for("main.libraries"))


def _resolve_reading_categories(library, form):
    """Read ``category_ids`` from the form and return the matching
    ``LibraryCategory`` rows scoped to ``library``. Silently drops any
    id that doesn't belong to this library so a tampered POST can't
    cross-link a reading to another library's tags."""
    raw_ids = form.getlist("category_ids", type=int)
    if not raw_ids:
        return []
    return LibraryCategory.query.filter(
        LibraryCategory.library_id == library.id,
        LibraryCategory.id.in_(raw_ids),
    ).all()


def _apply_reading_form(r, form, files):
    r.title = form["title"].strip()
    r.summary = (form.get("summary") or "").strip() or None
    mode = (form.get("content_mode") or "").strip()
    # Three-mode authoring: each mode owns exactly one content field.
    # Empty / legacy submissions (no `content_mode` flag) fall through
    # to the old permissive shape so older form posts still work.
    if mode == "paste":
        r.body = form.get("body", "").strip()
        r.url = None
    elif mode == "link":
        r.url = (form.get("url") or "").strip() or None
        r.body = ""
    elif mode == "upload":
        r.body = ""
        r.url = None
    else:
        r.body = form.get("body", "").strip()
        r.url = (form.get("url") or "").strip() or None
    # File / media-picker write-back. Only honoured for `upload` mode
    # AND legacy submissions (no mode). Switching to paste or link
    # explicitly clears any prior file at the bottom of the block.
    uploaded = files.get("file")
    media_id = (form.get("media_id") or "").strip()
    if mode in ("upload", ""):
        if uploaded and uploaded.filename:
            r.stored_filename, r.original_filename = _save_upload(uploaded)
        elif media_id:
            m = db.session.get(MediaItem, int(media_id)) if media_id.isdigit() else None
            if m:
                r.stored_filename, r.original_filename = m.stored_filename, m.original_filename
    if form.get("remove_file") == "1" and r.stored_filename:
        r.stored_filename = None
        r.original_filename = None
    # Switching to paste or link mode implicitly clears any existing
    # file so a single library item never carries two competing
    # content sources simultaneously.
    if mode in ("paste", "link") and r.stored_filename:
        r.stored_filename = None
        r.original_filename = None
    thumb = files.get("thumbnail")
    if thumb and thumb.filename:
        r.thumbnail_filename, _ = _save_upload(thumb)
    if form.get("remove_thumbnail") == "1" and r.thumbnail_filename:
        r.thumbnail_filename = None


@bp.route("/libraries/<slug>/readings/new", methods=["GET", "POST"])
@login_required
def reading_new(slug):
    lib = _resolve_library_by_slug(slug) or abort(404)
    deny = _require_can_edit_library(lib)
    if deny is not None:
        return deny
    if request.method == "POST":
        cats = _resolve_reading_categories(lib, request.form)
        picker_present = request.form.get("category_picker") == "1"
        # Intergroup libraries with the categories-required toggle on
        # must have at least one category per upload so the filter UI on
        # the detail page always has something to group on. When the
        # toggle is off, categories are still selectable but optional.
        if lib.is_intergroup and lib.categories_required and not cats:
            if not lib.categories:
                flash("Add at least one category to this Intergroup library before uploading.", "danger")
            else:
                flash("Pick at least one category for this upload.", "danger")
            return redirect(url_for("main.reading_new", slug=lib.public_slug))
        r = LibraryItem(library_id=lib.id, title=request.form["title"].strip(),
                    created_by=current_user.id)
        _apply_reading_form(r, request.form, request.files)
        if picker_present:
            r.categories = cats
        db.session.add(r)
        db.session.commit()
        from . import activity
        activity.log("reading.create", entity_type="reading", entity_id=r.id,
                     summary=f"Added reading “{r.title}” to library “{lib.name}”")
        flash("Item added to library", "success")
        return redirect(_library_browse_url(lib))
    return render_template("reading_form.html", library=lib, reading=None)


def _derive_title_from_filename(filename):
    """Convert an uploaded filename into a readable default title.
    Mirrors the JS-side derivation in the import wizard so a row whose
    title input was left blank still ends up with the same value the
    user previewed."""
    import re
    name = os.path.splitext(os.path.basename(filename or ""))[0]
    name = re.sub(r"[_\-\.]+", " ", name)
    name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name)
    name = re.sub(r"\s+", " ", name).strip()
    if not name:
        return "Untitled"
    return name.title()


@bp.route("/libraries/<slug>/readings/import", methods=["POST"])
@login_required
def library_import(slug):
    """Bulk-import endpoint backing the library-import wizard. Accepts
    a parallel ``files``/``titles`` pair plus an optional set of
    ``category_ids`` applied to every created item. Each file becomes
    its own ``LibraryItem``; dedup is handled by ``_save_upload`` so
    re-uploading an identical file simply reuses the existing
    ``MediaItem`` row. The category-required gate is re-checked here
    so a tampered POST can't bypass it."""
    lib = _resolve_library_by_slug(slug) or abort(404)
    deny = _require_can_edit_library(lib)
    if deny is not None:
        return deny
    files = request.files.getlist("files")
    titles = request.form.getlist("titles")
    pairs = []
    for i, f in enumerate(files):
        if not f or not f.filename:
            continue
        title = (titles[i] if i < len(titles) else "").strip()
        if not title:
            title = _derive_title_from_filename(f.filename)
        pairs.append((f, title))
    if not pairs:
        flash("Pick at least one file to import.", "danger")
        return redirect(url_for("main.library_detail", slug=lib.public_slug))
    cats = _resolve_reading_categories(lib, request.form)
    if lib.is_intergroup and lib.categories_required and not cats:
        if not lib.categories:
            flash("Add at least one category to this Intergroup library before importing.", "danger")
        else:
            flash("Pick at least one category for this import.", "danger")
        return redirect(url_for("main.library_detail", slug=lib.public_slug))
    created = 0
    for uploaded, title in pairs:
        stored, original = _save_upload(uploaded)
        r = LibraryItem(library_id=lib.id, title=title,
                        stored_filename=stored, original_filename=original,
                        created_by=current_user.id)
        if cats:
            r.categories = list(cats)
        db.session.add(r)
        created += 1
    db.session.commit()
    from . import activity
    activity.log("library.import", entity_type="library", entity_id=lib.id,
                 summary=f"Imported {created} file(s) into library “{lib.name}”")
    flash(f"Imported {created} file(s) into the library.", "success")
    return redirect(url_for("main.library_detail", slug=lib.public_slug))


@bp.route("/readings/<int:rid>")
@login_required
def reading_view(rid):
    r = db.session.get(LibraryItem, rid) or abort(404)
    if r.body:
        return render_template("reading_view.html", reading=r,
                               back_url=url_for("main.library_detail", slug=r.library.public_slug))
    if r.url:
        # Same scheme guard as file_view — see comment there.
        from .safeurl import sanitize_url
        dest = sanitize_url(r.url)
        if not dest or dest.startswith("#"):
            abort(404)
        return redirect(dest)
    if r.stored_filename:
        return redirect(url_for("main.reading_download", rid=rid))
    return render_template("reading_view.html", reading=r,
                           back_url=url_for("main.library_detail", slug=r.library.public_slug))


@bp.route("/readings/<int:rid>/download")
@login_required
def reading_download(rid):
    r = db.session.get(LibraryItem, rid) or abort(404)
    if not r.stored_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"],
                               r.stored_filename, as_attachment=False,
                               download_name=r.original_filename or r.stored_filename)


@bp.route("/readings/<int:rid>/content")
@login_required
def reading_content(rid):
    """Return the reading's body rendered to HTML (bleached)."""
    r = db.session.get(LibraryItem, rid) or abort(404)
    if not r.body:
        abort(404)
    from flask import render_template_string
    html = render_template_string(
        "{{ body|markdown }}", body=r.body
    )
    return jsonify(title=r.title, html=str(html))


@bp.route("/readings/<int:rid>/pdf")
@login_required
def reading_pdf(rid):
    """Generate a PDF from the reading's body on the fly."""
    r = db.session.get(LibraryItem, rid) or abort(404)
    if not r.body:
        abort(404)
    from weasyprint import HTML
    from flask import render_template_string
    from io import BytesIO
    from werkzeug.wsgi import wrap_file
    body_html = str(render_template_string("{{ body|markdown }}", body=r.body))
    page_html = _pdf_page_html(r.title, body_html)
    # base_url lets relative /pub/... image srcs resolve; the fetcher
    # then refuses everything that isn't a data: URI or one of our own
    # uploaded files, so a stored <img src> can't make WeasyPrint reach
    # out to internal or external hosts during rendering.
    from .pdf_fetch import PdfUrlFetcher
    pdf_bytes = HTML(string=page_html, base_url=request.url_root,
                     url_fetcher=PdfUrlFetcher()).write_pdf()
    safe_title = "".join(c if c.isalnum() or c in (" ", "-", "_") else "_"
                         for c in r.title).strip() or f"reading-{r.id}"
    resp = current_app.make_response(pdf_bytes)
    resp.headers["Content-Type"] = "application/pdf"
    resp.headers["Content-Disposition"] = (
        f'attachment; filename="{safe_title}.pdf"')
    return resp


def _pdf_page_html(title, body_html):
    """Wrap rendered body HTML in a minimal letter-style PDF template.
    ``body_html`` has been through the markdown/bleach filter; the title
    is raw user text and gets escaped here."""
    from markupsafe import escape
    title = escape(title or "")
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>{title}</title>
<style>
@page {{ size: Letter; margin: 0.9in 0.9in; }}
body {{ font-family: Georgia, 'Times New Roman', serif; color: #111; line-height: 1.55; font-size: 11pt; }}
h1.pdf-title {{ font-size: 20pt; font-weight: 700; margin: 0 0 .6em; text-align: center; }}
h1 {{ font-size: 17pt; margin: 1.4em 0 .4em; }}
h2 {{ font-size: 14pt; margin: 1.2em 0 .35em; }}
h3 {{ font-size: 12pt; margin: 1em 0 .25em; }}
p {{ margin: 0 0 .6em; }}
ul, ol {{ margin: 0 0 .6em 1.2em; padding: 0; }}
li {{ margin: .1em 0; }}
blockquote {{ margin: .5em 1em; padding: .3em .9em; border-left: 3px solid #999; color: #444; font-style: italic; }}
code {{ font-family: Consolas, monospace; background: #f0f0f0; padding: 0 .25em; border-radius: 3px; font-size: .95em; }}
pre {{ background: #f6f6f6; padding: .6em .8em; border-radius: 4px; overflow-wrap: break-word; font-size: .95em; }}
a {{ color: #0b5cff; text-decoration: underline; }}
hr {{ border: 0; border-top: 1px solid #bbb; margin: 1em 0; }}
table {{ border-collapse: collapse; margin: .4em 0; }}
th, td {{ border: 1px solid #bbb; padding: .3em .6em; }}
</style></head>
<body>
<h1 class="pdf-title">{title}</h1>
{body_html}
</body></html>"""


@bp.route("/markdown-preview", methods=["POST"])
@login_required
def markdown_preview():
    """Render a markdown snippet to bleached HTML for the editor preview.
    `mode=block` opts into the no-`nl2br` filter so lists render under a
    bare paragraph (matches what `markdown_block` does on the public site).
    Default mode keeps the legacy `markdown` filter behaviour so the
    library reading editor renders identically to its persisted output."""
    if not current_user.can_use_editor_tools():
        return jsonify(error="forbidden"), 403
    from flask import render_template_string
    body = request.form.get("body")
    mode = (request.form.get("mode") or "").strip().lower()
    if body is None:
        payload = request.get_json(silent=True, force=False) or {}
        if isinstance(payload, dict):
            body = payload.get("body", "")
            mode = mode or (payload.get("mode") or "").strip().lower()
    body = body or ""
    # Announcement / event bodies carry {event_*} tags; resolve them
    # against the editor's current Starts / Ends so the preview reads
    # like the public page rather than showing raw tags.
    if request.form.get("event_tokens") == "1":
        from .event_tokens import expand

        def _dt(raw):
            raw = (raw or "").strip()
            for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"):
                try:
                    return datetime.strptime(raw, fmt)
                except ValueError:
                    continue
            return None

        body = expand(body, _dt(request.form.get("event_start")),
                      _dt(request.form.get("event_end")))
    if mode == "doc":
        # The Zoom Tech page: block Markdown plus video players.
        from .zoom_tech_doc import render as _render_doc
        return jsonify(html=str(_render_doc(body)[0]))
    filter_name = {"block": "markdown_block", "inline": "markdown_inline"}.get(mode, "markdown")
    html = str(render_template_string("{{ body|" + filter_name + " }}", body=body))
    return jsonify(html=html)


@bp.route("/readings/<int:rid>/thumbnail")
def reading_thumbnail(rid):
    r = db.session.get(LibraryItem, rid) or abort(404)
    if not r.thumbnail_filename:
        abort(404)
    # Public visitors get the thumbnail only when the library + item are
    # both flagged public — matches the gate used by the Literature
    # Library page (frontend.literature_library) and public page blocks
    # that reference these thumbs. Authenticated portal users see every
    # thumb regardless of visibility.
    if not current_user.is_authenticated:
        if not (r.public_visible and r.library and r.library.public_visible):
            abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], r.thumbnail_filename)


@bp.route("/readings/<int:rid>/edit", methods=["GET", "POST"])
@login_required
def reading_edit(rid):
    r = db.session.get(LibraryItem, rid) or abort(404)
    deny = _require_can_edit_library(r.library)
    if deny is not None:
        return deny
    if not current_user.can_edit_library_item(r):
        # Editor-tier per-row gate: editors can only modify readings
        # they (or another editor-tier user) uploaded. Admin-uploaded
        # and legacy (creator-unknown) rows are protected.
        flash("You can only edit files uploaded by you or another editor-tier user.", "danger")
        return redirect(_library_browse_url(r.library))
    if request.method == "POST":
        cats = _resolve_reading_categories(r.library, request.form)
        # Forms that render the category picker emit a hidden
        # ``category_picker=1`` marker so we can tell "user submitted
        # zero selected" (an error on Intergroup libraries) apart from
        # "form didn't include the picker at all" (legacy / partial
        # save paths — leave existing categories alone).
        picker_present = request.form.get("category_picker") == "1"
        if (r.library.is_intergroup and r.library.categories_required
                and picker_present and not cats):
            flash("Pick at least one category for this upload.", "danger")
            if _post_save_wants_json():
                return _editor_save_failed()
            return redirect(url_for("main.reading_edit", rid=r.id))
        before = (r.stored_filename, r.thumbnail_filename, r.url, bool(r.body))
        _apply_reading_form(r, request.form, request.files)
        if picker_present:
            r.categories = cats
        db.session.commit()
        flash("Item updated", "success")
        if _post_save_wants_json():
            payload = _editor_save_payload(None, None)
            # A new or removed file or thumbnail, or a switch of what it
            # opens, changes what the page shows: reload it.
            if (r.stored_filename, r.thumbnail_filename, r.url, bool(r.body)) != before:
                payload["redirect"] = url_for("main.reading_edit", rid=r.id)
            return jsonify(payload)
        return redirect(url_for("main.reading_edit", rid=r.id))
    return render_template("reading_form.html", library=r.library, reading=r)


def _library_browse_url(lib):
    """Canonical detail URL for a library — slug-based for Intergroup
    rows so the redirect lands at the human-readable URL, id-based for
    everything else. Used by routes that flash + redirect after a
    write operation."""
    if lib.is_intergroup:
        from .colors import slugify
        return url_for("main.intergroup_library_detail", slug=slugify(lib.name))
    return url_for("main.library_detail", slug=lib.public_slug)


@bp.route("/libraries/<slug>/readings/reorder", methods=["POST"])
@login_required
def library_readings_reorder(slug):
    lib = _resolve_library_by_slug(slug) or abort(404)
    if not current_user.can_edit_library(lib):
        return jsonify({"error": "forbidden"}), 403
    data = request.get_json(silent=True) or {}
    ids = data.get("order") or []
    if not isinstance(ids, list):
        return jsonify({"error": "invalid"}), 400
    readings = {r.id: r for r in lib.items.all()}
    for pos, rid in enumerate(ids):
        try:
            rid = int(rid)
        except (TypeError, ValueError):
            continue
        r = readings.get(rid)
        if r is not None:
            r.position = pos
    db.session.commit()
    return jsonify({"ok": True})


@bp.route("/libraries/<slug>/readings/bulk", methods=["POST"])
@login_required
def library_readings_bulk(slug):
    """The library list's bulk bar: add, remove or replace a category,
    show or hide on the public Literature Library, or delete. Each row
    keeps its own gate (``can_bulk_edit_categories`` for categories and
    visibility, ``can_delete_library_item`` for deleting); rows the user
    can't change are skipped and counted."""
    lib = _resolve_library_by_slug(slug) or abort(404)
    deny = _require_can_edit_library(lib)
    if deny is not None:
        return deny
    action = request.form.get("action") or ""
    ids = [int(i) for i in request.form.getlist("ids") if str(i).isdigit()]
    rows = LibraryItem.query.filter(LibraryItem.library_id == lib.id, LibraryItem.id.in_(ids)).all() if ids else []
    cat = None
    if action in ("add_category", "remove_category", "replace_categories"):
        cid = request.form.get("cat") or ""
        cat = next((c for c in lib.categories if str(c.id) == cid), None)
        if cat is None:
            flash("Pick a category first.", "danger")
            return redirect(_safe_referrer() or _library_browse_url(lib))
    done = skipped = 0
    for r in rows:
        if action == "delete":
            if not current_user.can_delete_library_item(r):
                skipped += 1
                continue
            # Into the Delete Log, like a single delete: restorable.
            from . import trash, activity
            activity.log("reading.delete", entity_type="reading", entity_id=r.id,
                         summary=f"Deleted reading “{r.title}” (recoverable for {trash.RETENTION_DAYS} days)")
            trash.soft_delete_library_item(r, current_user.id)
        else:
            if not current_user.can_bulk_edit_categories(r):
                skipped += 1
                continue
            if action == "add_category" and cat not in r.categories:
                r.categories.append(cat)
            elif action == "remove_category":
                if (lib.is_intergroup and lib.categories_required
                        and [c for c in r.categories if c.id != cat.id] == []):
                    skipped += 1
                    continue
                r.categories = [c for c in r.categories if c.id != cat.id]
            elif action == "replace_categories":
                r.categories = [cat]
            elif action in ("show", "hide"):
                r.public_visible = action == "show"
            else:
                continue
        done += 1
    db.session.commit()
    verb = {"delete": "Moved to the Delete Log:", "add_category": "Added the category to",
            "remove_category": "Removed the category from", "replace_categories": "Set the category on",
            "show": "Showing", "hide": "Hid"}.get(action, "Changed")
    if done:
        msg = f"{verb} {done} file{'' if done == 1 else 's'}."
        if skipped:
            msg += f" {skipped} skipped: not yours to change{', or it would leave a file with no category' if action == 'remove_category' else ''}."
        flash(msg, "success")
    elif skipped:
        flash(f"None of the {skipped} selected files are yours to change.", "warning")
    return redirect(_safe_referrer() or _library_browse_url(lib))


@bp.route("/readings/<int:rid>/public-visible", methods=["POST"])
@login_required
def library_item_public_toggle(rid):
    """Per-item public-visibility toggle for the Literature Library page.

    JSON-in, JSON-out so the per-row toggle in library_detail.html can
    fire-and-forget on every change without a page reload. Authority
    follows the same gate as editing the parent library — anyone who
    can edit the library can flip individual items.

    The flag is only meaningful when ``Library.public_visible`` is
    True; the public /library route consults both. We don't
    short-circuit the save here even when the parent is private — that
    way an admin can pre-stage which items will surface before flipping
    the parent on.
    """
    r = db.session.get(LibraryItem, rid) or abort(404)
    if not current_user.can_edit_library(r.library):
        return jsonify(error="forbidden"), 403
    payload = request.get_json(silent=True) or {}
    visible = bool(payload.get("public_visible"))
    r.public_visible = visible
    db.session.commit()
    return jsonify(public_visible=r.public_visible)


@bp.route("/readings/<int:rid>/delete", methods=["POST"])
@login_required
def reading_delete(rid):
    r = db.session.get(LibraryItem, rid) or abort(404)
    if not current_user.can_delete_library_item(r):
        flash("You don't have permission to delete this file", "danger")
        return redirect(_safe_referrer()
                        or url_for("main.library_detail", slug=r.library.public_slug))
    parent_slug = r.library.public_slug
    title = r.title
    from . import trash, activity
    activity.log("reading.delete", entity_type="reading", entity_id=r.id,
                 summary=f"Deleted reading “{title}” (recoverable for {trash.RETENTION_DAYS} days)")
    lib = r.library
    trash.soft_delete_library_item(r, current_user.id)
    flash("Item moved to the Delete Log — restorable for 30 days.", "success")
    # Back to the list it came from (its search and filters), not to the
    # deleted item's own page.
    ref = _safe_referrer()
    if ref and not re.search(r"/readings/%d(?:[/?#]|$)" % rid, ref):
        return redirect(ref)
    return redirect(_library_browse_url(lib) if lib else url_for("main.library_detail", slug=parent_slug))


# --- helpers ---

BLOCKED_UPLOAD_EXTENSIONS = {
    # Executables / scripts that could be served back and run if the
    # upload dir ever leaks into an executable path.
    ".exe", ".msi", ".bat", ".cmd", ".com", ".scr",
    ".sh", ".bash", ".zsh", ".ps1",
    ".php", ".phtml", ".php3", ".php4", ".php5", ".phps",
    ".py", ".pyc", ".pyo", ".pl", ".cgi", ".rb",
    ".jsp", ".asp", ".aspx", ".ashx",
    ".jar", ".war",
    # HTML/XML can carry XSS if served inline; bleach output is only applied
    # at template time. Block raw HTML uploads to be safe.
    ".html", ".htm", ".xhtml", ".xml",
}
# SVG is allowed only for admins. It can contain inline <script> that
# executes when the file is opened directly, but admins already control
# site branding and can upload arbitrary content, so the risk is accepted
# in exchange for letting them upload vector logos.
ADMIN_ONLY_UPLOAD_EXTENSIONS = {".svg"}


def _to_webp_upload(uploaded):
    """Transcode an uploaded raster image to WebP, returning a fresh
    FileStorage the caller can hand straight to ``_save_upload``.

    Honours EXIF orientation and preserves alpha (RGBA/LA/palette).
    Anything that isn't a Pillow-decodable raster — SVG, an already-WebP
    file, or a decode failure — is returned UNCHANGED with its stream
    rewound, so the caller's save path proceeds with the original."""
    from io import BytesIO
    from werkzeug.datastructures import FileStorage
    ext = os.path.splitext(secure_filename(uploaded.filename or ""))[1].lower()
    if ext in (".webp", ".svg"):
        return uploaded
    try:
        from PIL import Image, ImageOps
        raw = uploaded.read()
        im = ImageOps.exif_transpose(Image.open(BytesIO(raw)))
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
        elif im.mode != "RGB":
            im = im.convert("RGB")
        out = BytesIO()
        # quality 82 matches thumbnails.py; method 6 = best compression
        # (a one-time cost on upload that shrinks every later download).
        im.save(out, format="WEBP", quality=82, method=6)
        out.seek(0)
        base = os.path.splitext(uploaded.filename or "image")[0]
        return FileStorage(stream=out, filename=base + ".webp",
                           content_type="image/webp")
    except Exception:
        # Not a convertible image (or Pillow choked) — fall back to the
        # original bytes. Rewind so _save_upload's read() sees the file.
        try:
            uploaded.stream.seek(0)
        except Exception:
            pass
        return uploaded


def _save_upload(uploaded):
    """Save a Werkzeug FileStorage to uploads; also create/reuse a MediaItem. Returns (stored, original).

    Streams to disk in 1 MiB chunks — uploads run to multiple GB (full
    restore bundles ride the same MAX_CONTENT_LENGTH), so the payload
    must never sit fully in RAM. SVGs are the exception: the sanitizer
    and dimension normaliser need the whole (small) document in memory."""
    original = secure_filename(uploaded.filename) or "upload"
    ext = os.path.splitext(original)[1].lower()
    if ext in BLOCKED_UPLOAD_EXTENSIONS:
        abort(400, description=f"File type '{ext}' is not allowed.")
    if ext in ADMIN_ONLY_UPLOAD_EXTENSIONS:
        if not getattr(current_user, "is_authenticated", False) or not current_user.is_admin():
            abort(400, description=f"File type '{ext}' is only allowed for admins.")
    # Advance the frontend image cache-bust token so returning visitors
    # pick up the new/replaced image immediately (committed with the
    # caller's transaction). No-op for non-images and when autobump is off.
    if ext in imgcache.IMAGE_EXTENSIONS:
        imgcache.note_image_change()
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    if ext == ".svg":
        # Strip <script>, on*= handlers, and javascript: hrefs BEFORE the
        # dimension normaliser touches the file. SVG uploads are
        # admin-only (see ADMIN_ONLY_UPLOAD_EXTENSIONS) but an admin
        # uploading a vector logo from a designer's hand-off shouldn't
        # be a vector for XSS against other admins / visitors who later
        # navigate to the file directly — browsers execute inline
        # <script> in standalone SVGs. Same _sanitize_svg() that the
        # Custom Icons upload path uses.
        data = _sanitize_svg(uploaded.read())
        data = _normalize_svg_dimensions(data)
        h = hashlib.sha256(data).hexdigest()
        existing = MediaItem.query.filter_by(content_hash=h).first()
        if existing:
            return existing.stored_filename, existing.original_filename
        stored = f"{uuid.uuid4().hex}{ext}"
        path = os.path.join(upload_dir, stored)
        with open(path, "wb") as f:
            f.write(data)
        size = len(data)
        # Auto-generate a same-stem PNG twin for raster contexts that
        # can't show SVG — notably the branded form-submission emails
        # (see public.site_footer_logo_png). Best-effort; a missing
        # rasterizer just leaves no PNG and callers fall back.
        from .svg_raster import svg_bytes_to_png
        svg_bytes_to_png(data, os.path.splitext(path)[0] + ".png", output_width=640)
    else:
        # Hash while streaming to a temp file in the destination dir, then
        # rename into place (same filesystem, so the move is atomic).
        # Dedupe costs a throwaway temp file instead of a full buffer.
        hasher = hashlib.sha256()
        size = 0
        tmp_path = os.path.join(upload_dir, f".tmp-{uuid.uuid4().hex}")
        try:
            with open(tmp_path, "wb") as f:
                while True:
                    chunk = uploaded.stream.read(1024 * 1024)
                    if not chunk:
                        break
                    hasher.update(chunk)
                    size += len(chunk)
                    f.write(chunk)
            h = hasher.hexdigest()
            existing = MediaItem.query.filter_by(content_hash=h).first()
            if existing:
                os.unlink(tmp_path)
                return existing.stored_filename, existing.original_filename
            stored = f"{uuid.uuid4().hex}{ext}"
            os.replace(tmp_path, os.path.join(upload_dir, stored))
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise
    m = MediaItem(stored_filename=stored, original_filename=original,
                  content_hash=h, size_bytes=size,
                  mime_type=getattr(uploaded, "mimetype", None),
                  uploaded_by=getattr(current_user, "id", None))
    db.session.add(m)
    db.session.flush()
    return stored, original


def _media_json(m):
    return {"id": m.id, "stored_filename": m.stored_filename,
            "original_filename": m.original_filename,
            "size_bytes": m.size_bytes, "mime_type": m.mime_type,
            "type": _media_type(m.original_filename)}


def _apply_file_upload(obj, uploaded, media_id):
    """Set stored_filename/original_filename on a row from either an upload or a media id."""
    if uploaded and uploaded.filename:
        obj.stored_filename, obj.original_filename = _save_upload(uploaded)
        return
    mid = (media_id or "").strip()
    if mid.isdigit():
        m = db.session.get(MediaItem, int(mid))
        if m:
            obj.stored_filename, obj.original_filename = m.stored_filename, m.original_filename


# The File Browser's kind filter: each kind and the ``_media_type``
# buckets it covers ("zzz" is the SQL bucket for any other extension).
MEDIA_KINDS = {
    "img": ("img",),
    "doc": ("pdf", "doc", "xls", "ppt"),
    "vid": ("vid",),
    "aud": ("aud",),
    "lottie": ("lottie",),
    "other": ("zzz",),
}


def _media_type(name):
    if not name: return "file"
    ext = name.rsplit(".",1)[-1].lower() if "." in name else ""
    if ext == "pdf": return "pdf"
    if ext in ("doc","docx","rtf","odt","txt","md"): return "doc"
    if ext in ("xls","xlsx","csv","ods"): return "xls"
    if ext in ("ppt","pptx","odp"): return "ppt"
    if ext in ("jpg","jpeg","png","gif","webp","svg","bmp","avif"): return "img"
    if ext in ("mp4","mov","avi","mkv","webm"): return "vid"
    if ext in ("mp3","wav","m4a","ogg","flac"): return "aud"
    return "file"


def _delete_upload(stored):
    if not stored:
        return
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], stored)
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def _interface_stored_filenames():
    """Stored filenames currently used by site-wide interface assets
    (branding logo, frontend logo, Open Graph image). These are hidden
    from the File Browser so administrative uploads don't clutter the
    content library."""
    s = SiteSetting.query.first()
    if not s:
        return set()
    names = set()
    if s.footer_logo_filename:
        names.add(s.footer_logo_filename)
    if s.frontend_logo_filename:
        names.add(s.frontend_logo_filename)
    if s.og_image_filename:
        names.add(s.og_image_filename)
    if s.frontend_og_image_filename:
        names.add(s.frontend_og_image_filename)
    if s.favicon_filename:
        names.add(s.favicon_filename)
    if s.frontend_favicon_filename:
        names.add(s.frontend_favicon_filename)
    if s.frontend_404_image_filename:
        names.add(s.frontend_404_image_filename)
    return names


_PUB_URL_RE = re.compile(r'/pub/([^\s"\'<>?#]+)')


def _extract_body_pub_originals(html):
    """Return the set of ``original_filename`` values referenced as
    ``/pub/<filename>`` inside an HTML body chunk. Empty / None HTML
    returns an empty set. The /pub Flask route resolves each token
    back to a ``MediaItem`` via ``original_filename`` — callers can
    look the row up and pull its ``stored_filename`` for cleanup."""
    if not html:
        return set()
    return set(_PUB_URL_RE.findall(html))


def _collect_body_inline_stored(html):
    """Resolve every ``/pub/<original_filename>`` inside a body HTML
    chunk to its current ``stored_filename`` via the MediaItem catalog.
    Returns a list (de-duplicated) of stored filenames that the inline
    images on this body reference — caller pipes each through
    ``_cleanup_retired_asset`` after the parent row is deleted so the
    reference-count scan inside the helper doesn't see the dying row."""
    originals = _extract_body_pub_originals(html)
    if not originals:
        return []
    rows = (MediaItem.query
            .filter(MediaItem.original_filename.in_(originals))
            .all())
    seen = set()
    out = []
    for m in rows:
        if m.stored_filename and m.stored_filename not in seen:
            seen.add(m.stored_filename)
            out.append(m.stored_filename)
    return out


def _picked_image_filename(field):
    """The stored filename of the image a File Browser pick posted in
    ``field`` (a MediaItem id), or None when it is missing, unknown or
    not an image."""
    raw = (request.form.get(field) or "").strip()
    if not raw.isdigit():
        return None
    m = db.session.get(MediaItem, int(raw))
    if not m or not m.stored_filename:
        return None
    ext = os.path.splitext(m.stored_filename)[1].lower()
    return m.stored_filename if ext in imgcache.IMAGE_EXTENSIONS else None


def _cleanup_retired_asset(stored):
    """Delete a file from disk and its MediaItem row, but only if nothing
    else in the system still references it. References checked:

      - SiteSetting branding columns (logos, OG, favicon, 404)
      - MeetingFile.stored_filename
      - LibraryItem.stored_filename + thumbnail_filename
      - Meeting.logo_filename
      - Post / Story.featured_image_filename
      - Page.og_image_filename, live or in a draft
      - INLINE references inside Post / Story / BlogPost / Page body
        HTML (``/pub/<original_filename>`` tokens). The body scan
        protects inline screenshots a WP import (or block editor)
        pasted into one post that another post still embeds.

    Safe to call with None or a filename that's already gone."""
    if not stored:
        return
    s = SiteSetting.query.first()
    if s and stored in (s.footer_logo_filename, s.frontend_logo_filename,
                        s.og_image_filename, s.frontend_og_image_filename,
                        s.favicon_filename, s.frontend_favicon_filename,
                        s.frontend_404_image_filename):
        return  # still referenced by another interface asset
    refs = (MeetingFile.query.filter_by(stored_filename=stored).count()
            + LibraryItem.query.filter_by(stored_filename=stored).count()
            + LibraryItem.query.filter_by(thumbnail_filename=stored).count()
            + Meeting.query.filter_by(logo_filename=stored).count()
            + Post.query.filter_by(featured_image_filename=stored).count()
            + Story.query.filter_by(featured_image_filename=stored).count()
            # Page preview images, live or in a saved draft.
            + Page.query.filter_by(og_image_filename=stored).count()
            + Page.query.filter(Page.draft_json.contains('"' + stored + '"')).count())
    if refs > 0:
        return
    # Post gallery references — the column stores a JSON list of
    # stored filenames so a straight equality query doesn't work.
    # LIKE-scan against the JSON blob; this is rare enough (only
    # triggered on retire) that the table-scan cost doesn't show
    # up in latency budgets. Wrap the needle in quotes so a longer
    # filename that *contains* the stored name as a substring
    # doesn't generate a false positive.
    gallery_token = '"' + stored.replace('"', '\\"') + '"'
    gallery_refs = Post.query.filter(
        Post.gallery_json.contains(gallery_token)).count()
    if gallery_refs > 0:
        return
    # Inline body image survival — if any post / story / blog body
    # still embeds /pub/<original_filename> pointing at this stored
    # file, keep it alive. Resolve stored -> original through the
    # MediaItem catalog so the body LIKE-scan matches the URL shape
    # the public /pub route resolves on render.
    m_item = MediaItem.query.filter_by(stored_filename=stored).first()
    if m_item and m_item.original_filename:
        token = "/pub/" + m_item.original_filename
        body_refs = (Post.query.filter(Post.body.contains(token)).count()
                     + Story.query.filter(Story.body.contains(token)).count()
                     + BlogPost.query.filter(BlogPost.body.contains(token)).count()
                     # Block-builder posts, and the block version kept
                     # when a post is converted to Markdown.
                     + BlogPost.query.filter(BlogPost.body_blocks_json.contains(token)).count()
                     + BlogPost.query.filter(BlogPost.body_blocks_backup_json.contains(token)).count())
        if body_refs > 0:
            return
    # Drop any cached thumbnails generated from this source so they
    # don't linger as orphans in the uploads dir.
    try:
        from . import thumbnails
        thumbnails.cleanup_for(stored)
    except Exception:  # noqa: BLE001 — cleanup is best-effort
        pass
    _delete_upload(stored)
    # Drop the auto-generated PNG twin of a retired SVG (see _save_upload).
    # _delete_upload no-ops when the sibling doesn't exist, so this is safe
    # for SVGs uploaded before the twin existed.
    if stored.lower().endswith(".svg"):
        _delete_upload(os.path.splitext(stored)[0] + ".png")
    MediaItem.query.filter_by(stored_filename=stored).delete()
    db.session.flush()


# --- Media browser ---

MEDIA_PER_PAGE = 100


def _media_browse(args):
    """The File Browser's files as the query string asks for them:
    searched, filtered by kind and uploader, and sorted. Shared by the
    list and a file's own view, whose Previous and Next step through
    the same files in the same order. Returns the ordered query and the
    settings it was built from."""
    from sqlalchemy import case, func, or_
    q = (args.get("q") or "").strip().lower()
    sort = args.get("sort") or request.cookies.get("view-media-sort") or "uploaded"
    direction = args.get("dir") or request.cookies.get("view-media-dir") or "desc"

    query = _media_visible_query()
    if q:
        query = query.filter(func.lower(MediaItem.original_filename).contains(q))
    # Who uploaded it: anyone, or only the signed-in user.
    mine = args.get("mine") == "1"
    if mine:
        query = query.filter(MediaItem.uploaded_by == current_user.id)

    # Each file's type, bucketed by extension as ``_media_type`` does,
    # in SQL so it can sort and filter. Files of any other extension
    # are "zzz", which sorts them last.
    name_col = func.lower(MediaItem.original_filename)

    def _ext_in(*exts):
        return or_(*[name_col.like("%." + e) for e in exts])
    type_case = case(
        (name_col.like("%.pdf"), "pdf"),
        (_ext_in("doc", "docx", "rtf", "odt", "txt", "md"), "doc"),
        (_ext_in("xls", "xlsx", "csv", "ods"), "xls"),
        (_ext_in("ppt", "pptx", "odp"), "ppt"),
        (_ext_in("jpg", "jpeg", "png", "gif", "webp", "svg", "bmp", "avif"), "img"),
        (_ext_in("mp4", "mov", "avi", "mkv", "webm"), "vid"),
        (_ext_in("mp3", "wav", "m4a", "ogg", "flac"), "aud"),
        # Lottie animations (the Lottie block's File Browser pick).
        (_ext_in("json", "lottie"), "lottie"),
        else_="zzz",
    )
    # The kind filter (the picker's sidebar): how many files of each
    # kind match the search, then just the chosen kind.
    kind = args.get("kind") or ""
    if kind not in MEDIA_KINDS:
        kind = ""
    kind_counts = {k: 0 for k in MEDIA_KINDS}
    for bucket, n in query.with_entities(type_case, func.count()).group_by(type_case).all():
        for k, buckets in MEDIA_KINDS.items():
            if bucket in buckets:
                kind_counts[k] += n
    kind_counts[""] = sum(kind_counts.values())
    if kind:
        query = query.filter(type_case.in_(MEDIA_KINDS[kind]))

    if sort == "name":
        order_cols = [name_col, MediaItem.id]
    elif sort == "size":
        order_cols = [MediaItem.size_bytes, MediaItem.id]
    elif sort == "type":
        order_cols = [type_case, name_col, MediaItem.id]
    elif sort == "by":
        # Who uploaded it; files with no recorded uploader go last
        # whichever way the list runs.
        query = query.outerjoin(User, MediaItem.uploaded_by == User.id)
        order_cols = [func.lower(User.username), name_col, MediaItem.id]
    else:  # uploaded (created_at)
        sort = "uploaded"
        order_cols = [MediaItem.created_at, MediaItem.id]

    if direction != "asc":
        direction = "desc"
        order_cols = [c.desc() for c in order_cols]
    if sort == "by":
        order_cols = [case((User.username.is_(None), 1), else_=0)] + order_cols
    return {"query": query.order_by(*order_cols), "q": q, "sort": sort,
            "direction": direction, "kind": kind, "kind_counts": kind_counts,
            "mine": mine}


def _media_visible_query():
    """The files the signed-in user may see in the File Browser."""
    query = MediaItem.query
    # Site-interface uploads (branding logos, OG images, favicon, etc.)
    # are hidden from the File Browser so administrative uploads don't
    # clutter the content library.
    hidden = _interface_stored_filenames()
    if hidden:
        query = query.filter(MediaItem.stored_filename.notin_(hidden))

    # Public-submission uploads are hidden from non-admin users while
    # the parent post is still in the holding tank — admins see them
    # so they can review before approving, but editors / viewers
    # shouldn't have a curated review surface polluted with raw
    # visitor uploads. Once the admin approves the submission, the
    # parent post leaves pending state and the file appears normally.
    if not current_user.is_admin():
        pending_uploads = {p.featured_image_filename for p in
                           Post.query.filter(Post.is_pending_review.is_(True),
                                             Post.featured_image_filename.isnot(None)).all()
                           if p.featured_image_filename}
        if pending_uploads:
            query = query.filter(MediaItem.stored_filename.notin_(pending_uploads))
    return query


def _media_view_args():
    """The list settings a File Browser link carries: the view, sort,
    search, filters and picker mode."""
    a = request.args
    out = {k: a.get(k) for k in ("view", "sort", "dir", "q", "kind")}
    out["mine"] = "1" if a.get("mine") == "1" else None
    if a.get("picker") == "1":
        out["picker"] = "1"
        out["embed"] = "1"
        out["multi"] = "1" if a.get("multi") == "1" else None
    elif a.get("embed") == "1":
        out["embed"] = "1"
    return {k: v for k, v in out.items() if v}


@bp.route("/files")
@login_required
def media_list():
    picker = request.args.get("picker") == "1"
    # Multi-select picker mode — surfaces a checkbox on every item +
    # a fixed bottom bar with the running count and a "Done — add N"
    # button that posts a batch ``media-selected-batch`` message back
    # to the parent. Only meaningful when ``picker=1``.
    picker_multi = picker and request.args.get("multi") == "1"
    view = request.args.get("view") or request.cookies.get("view-media") or "list"
    if view not in ("list", "grid"): view = "list"  # legacy "table" → "list"
    try:
        page = max(1, int(request.args.get("page") or 1))
    except (TypeError, ValueError):
        page = 1

    b = _media_browse(request.args)
    query = b["query"]

    # Server-side paginate so the route always returns at most
    # MEDIA_PER_PAGE rows, regardless of how many files exist.
    total = query.count()
    pages = max(1, (total + MEDIA_PER_PAGE - 1) // MEDIA_PER_PAGE)
    if page > pages:
        page = pages
    items = (query.offset((page - 1) * MEDIA_PER_PAGE)
                  .limit(MEDIA_PER_PAGE).all())
    pagination = {
        "page": page, "pages": pages, "per_page": MEDIA_PER_PAGE,
        "total": total,
        "start": 0 if total == 0 else (page - 1) * MEDIA_PER_PAGE + 1,
        "end": min(page * MEDIA_PER_PAGE, total),
        "has_prev": page > 1, "has_next": page < pages,
    }

    resp = current_app.make_response(
        render_template("media.html", items=items, q=b["q"], picker=picker,
                        picker_multi=picker_multi, view=view,
                        sort=b["sort"], direction=b["direction"], media_type=_media_type,
                        pagination=pagination, kind=b["kind"], kind_counts=b["kind_counts"],
                        mine=b["mine"]))
    if not picker:
        resp.set_cookie("view-media", view, max_age=60*60*24*365, samesite="Lax")
        resp.set_cookie("view-media-sort", b["sort"], max_age=60*60*24*365, samesite="Lax")
        resp.set_cookie("view-media-dir", b["direction"], max_age=60*60*24*365, samesite="Lax")
    return resp


# What each ``_media_type`` bucket is called on a file's own view.
MEDIA_TYPE_LABELS = {"pdf": "PDF document", "doc": "Document", "xls": "Spreadsheet",
                     "ppt": "Presentation", "img": "Image", "vid": "Video",
                     "aud": "Audio", "file": "File"}


def _media_image_facts(path):
    """An image's size in pixels and, from its EXIF, when it was taken
    and on what camera. Read from the file's header only; anything
    unreadable is left out."""
    facts = {}
    try:
        from PIL import Image
        with Image.open(path) as im:
            facts["dimensions"] = im.size
            exif = im.getexif()
            if exif:
                # 0x8769 is the Exif sub-IFD, which holds DateTimeOriginal
                # (0x9003); Make (0x010F) and Model (0x0110) sit in IFD0.
                taken = exif.get_ifd(0x8769).get(0x9003) or exif.get(0x0132)
                if taken:
                    try:
                        facts["taken"] = datetime.strptime(str(taken).strip("\x00 "), "%Y:%m:%d %H:%M:%S")
                    except ValueError:
                        pass
                make = str(exif.get(0x010F) or "").strip("\x00 ")
                model = str(exif.get(0x0110) or "").strip("\x00 ")
                if model and make and not model.lower().startswith(make.lower().split()[0]):
                    model = make + " " + model
                if model or make:
                    facts["camera"] = model or make
    except Exception:  # noqa: BLE001 — a file Pillow can't read just has no facts
        pass
    return facts


def _media_usages(m):
    """Where a file is used: meeting files and logos, library items and
    their covers, and the posts, stories, blog posts and pages that show
    it. Each is (kind, title, url or None); a link is given only where
    the signed-in user can open it."""
    stored, can_edit = m.stored_filename, current_user.can_edit()
    out = []
    for f in MeetingFile.query.filter_by(stored_filename=stored).all():
        if f.meeting:
            out.append(("Meeting file", f"{f.meeting.name}: {f.title}",
                        url_for("main.meeting_detail", slug=f.meeting.public_slug)))
    for mt in Meeting.query.filter_by(logo_filename=stored).all():
        out.append(("Meeting logo", mt.name, url_for("main.meeting_detail", slug=mt.public_slug)))
    for r in LibraryItem.query.filter(db.or_(LibraryItem.stored_filename == stored,
                                          LibraryItem.thumbnail_filename == stored)).all():
        kind = "Library item" if r.stored_filename == stored else "Library cover"
        lib = r.library
        out.append((kind, f"{lib.name}: {r.title}" if lib else r.title,
                    url_for("main.library_detail_legacy", lid=lib.id) if lib else None))
    token = '"' + stored.replace('"', '\\"') + '"'
    body = "/pub/" + m.original_filename if m.original_filename else None
    posts = Post.query.filter(db.or_(Post.featured_image_filename == stored,
                                  Post.gallery_json.contains(token),
                                  *([Post.body.contains(body)] if body else []))).all()
    for p in posts:
        out.append(("Post", p.title, url_for("main.post_edit", pid=p.id) if can_edit else None))
    for st in Story.query.filter(db.or_(Story.featured_image_filename == stored,
                                     *([Story.body.contains(body)] if body else []))).all():
        out.append(("Story", st.title, url_for("main.story_edit", sid=st.id) if can_edit else None))
    blog_conds = [BlogPost.featured_image_filename == stored]
    if body:
        blog_conds += [BlogPost.body.contains(body), BlogPost.body_blocks_json.contains(body)]
    for bp_ in BlogPost.query.filter(db.or_(*blog_conds)).all():
        out.append(("Blog post", bp_.title, url_for("main.blog_edit", bid=bp_.id) if can_edit else None))
    page_conds = [Page.bg_image_filename == stored, Page.blocks_json.contains(token)]
    if body:
        page_conds.append(Page.blocks_json.contains(body))
    for pg in Page.query.filter(db.or_(*page_conds)).all():
        out.append(("Page", pg.title, url_for("main.frontend_page_edit", page_id=pg.id)
                    if current_user.can_edit_frontend() else None))
    return out


@bp.route("/files/media/<int:mid>")
@login_required
def media_file(mid):
    """A file's own view: the file itself beside its details, its path
    and where it's used. Previous and Next step through the File
    Browser's files as the list was searched, filtered and sorted."""
    import mimetypes
    m = (_media_visible_query().filter(MediaItem.id == mid).first()
         or abort(404))
    picker = request.args.get("picker") == "1"
    args = _media_view_args()

    ids = [i for (i,) in _media_browse(request.args)["query"]
           .with_entities(MediaItem.id).all()]
    pos = ids.index(m.id) if m.id in ids else -1
    prev_id = ids[pos - 1] if pos > 0 else None
    next_id = ids[pos + 1] if 0 <= pos < len(ids) - 1 else None
    # Back lands on the list's page that holds this file.
    back_page = pos // MEDIA_PER_PAGE + 1 if pos >= 0 else None

    path = os.path.join(current_app.config["UPLOAD_FOLDER"], m.stored_filename)
    on_disk = os.path.isfile(path)
    t = _media_type(m.original_filename)
    facts = _media_image_facts(path) if on_disk and t == "img" else {}
    ext = (m.original_filename.rsplit(".", 1)[-1].lower()
           if m.original_filename and "." in m.original_filename else "")
    return render_template(
        "media_file.html", m=m, t=t, ext=ext, picker=picker,
        picker_multi=picker and request.args.get("multi") == "1",
        args=args, prev_id=prev_id, next_id=next_id,
        position=pos + 1 if pos >= 0 else None, count=len(ids),
        back_url=url_for("main.media_list", **args,
                         **({"page": back_page} if back_page and back_page > 1 else {})),
        type_label=MEDIA_TYPE_LABELS.get(t, "File"),
        mime=m.mime_type or mimetypes.guess_type(m.original_filename or "")[0],
        on_disk=on_disk, facts=facts, usages=_media_usages(m))


@bp.route("/files/upload", methods=["POST"])
@editor_required
def media_upload():
    uploaded = request.files.get("file")
    if not uploaded or not uploaded.filename:
        return jsonify({"error": "no file"}), 400
    # Single-source every upload guard: BLOCKED_UPLOAD_EXTENSIONS (no
    # .html/.xml/etc.), SVG restricted to admins and sanitized BEFORE
    # storage. Files saved here are retrievable by unauthenticated
    # visitors via /pub/<original_filename>, so an editor uploading
    # active content served inline would be a stored-XSS vector against
    # staff. Previously this route read the bytes straight to disk with
    # none of _save_upload's checks.
    from io import BytesIO
    from werkzeug.datastructures import FileStorage
    from werkzeug.exceptions import HTTPException
    raw = uploaded.read()
    h = hashlib.sha256(raw).hexdigest()
    existing = MediaItem.query.filter_by(content_hash=h).first()
    if existing:
        return jsonify({"item": _media_json(existing), "deduped": True})
    fs = FileStorage(stream=BytesIO(raw), filename=uploaded.filename,
                     content_type=uploaded.mimetype)
    try:
        stored, original = _save_upload(fs)
    except HTTPException as e:
        return jsonify({"error": e.description}), e.code
    db.session.commit()
    m = MediaItem.query.filter_by(stored_filename=stored).first()
    if not m:
        return jsonify({"error": "upload failed"}), 500
    return jsonify({"item": _media_json(m), "deduped": False})


@bp.route("/files/<int:mid>/rename", methods=["POST"])
@editor_required
def media_rename(mid):
    m = db.session.get(MediaItem, mid) or abort(404)
    if not current_user.can_rename_media(m):
        # Editor-tier per-row gate: editors and frontend editors can
        # only rename files they (or another editor-tier user)
        # uploaded. Admin-uploaded and legacy (uploader-unknown) files
        # are protected.
        return jsonify({"ok": False,
                        "error": "You can only rename files uploaded by you or another editor-tier user."}), 403
    new_name = (request.form.get("name") or "").strip()
    if new_name:
        # The public /pub/<filename> route serves by original_filename
        # INLINE with a guessed mimetype — a rename to ".html"/".xml"
        # (or to ".svg" by a non-admin, bypassing ADMIN_ONLY_UPLOAD_EXTENSIONS)
        # would turn any benign upload into same-origin stored XSS. Apply
        # the same filename/extension policy _save_upload enforces.
        safe_name = secure_filename(new_name)
        if not safe_name:
            return jsonify({"ok": False, "error": "Invalid filename."}), 400
        ext = os.path.splitext(safe_name)[1].lower()
        if ext in BLOCKED_UPLOAD_EXTENSIONS:
            return jsonify({"ok": False,
                            "error": f"File type '{ext}' is not allowed."}), 400
        if ext in ADMIN_ONLY_UPLOAD_EXTENSIONS and not current_user.is_admin():
            return jsonify({"ok": False,
                            "error": f"File type '{ext}' is only allowed for admins."}), 400
        m.original_filename = safe_name[:500]
        db.session.commit()
    return jsonify({"ok": True, "original_filename": m.original_filename})


# NOTE: distinct path segment ("media") — this rule previously collided
# with file_delete's identical "/files/<int>/delete", which registered
# first and shadowed this endpoint entirely. A File Browser delete would
# 404 (or hit the MeetingFile with the same numeric id).
@bp.route("/files/media/<int:mid>/delete", methods=["POST"])
@admin_required
def media_delete(mid):
    m = db.session.get(MediaItem, mid) or abort(404)
    refs = (MeetingFile.query.filter_by(stored_filename=m.stored_filename).count()
            + LibraryItem.query.filter_by(stored_filename=m.stored_filename).count()
            + LibraryItem.query.filter_by(thumbnail_filename=m.stored_filename).count())
    if refs > 0:
        flash(f"Cannot delete — file is used by {refs} item(s)", "warning")
    else:
        from . import trash, activity
        name = m.original_filename
        activity.log("file.delete", entity_type="media_item", entity_id=m.id,
                     summary=f"Deleted file “{name}” from File Browser (recoverable for {trash.RETENTION_DAYS} days)")
        trash.soft_delete_media(m, current_user.id)
        flash("File moved to the Delete Log — restorable for 30 days.", "success")
    # A file's own view sends the list it came from (search, filters,
    # sort), so the delete lands back there; anything else is ignored.
    back = request.form.get("back") or ""
    if back.startswith(url_for("main.media_list") + "?") and "//" not in back:
        return redirect(back)
    return redirect(url_for("main.media_list"))


# Under "media" for the same reason as media_delete: "/files/<int>/download"
# is file_download's (a meeting file), which registered first and
# answered for this one, serving the meeting file with the same number.
@bp.route("/files/media/<int:mid>/download")
@login_required
def media_download(mid):
    m = db.session.get(MediaItem, mid) or abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"],
                               m.stored_filename, as_attachment=True,
                               download_name=m.original_filename)


@bp.route("/files/<int:mid>.json")
@login_required
def media_info(mid):
    m = db.session.get(MediaItem, mid) or abort(404)
    return jsonify(_media_json(m))


@bp.route("/dynbg/patterns.json")
@login_required
def dynbg_patterns_json():
    """The Pattern-tile motif catalogue (vendored from Pattern Monster,
    MIT) for the picker's live preview. ~1MB, so it's fetched lazily
    the first time the preset is selected rather than stamped into
    every admin page alongside the preset caps."""
    from . import dynbg as _dynbg
    from flask import jsonify
    resp = jsonify({"source": _dynbg.PATTERNS_SOURCE,
                    "mode_attrs": _dynbg.PATTERN_MODE_ATTRS,
                    "patterns": _dynbg.PATTERNS})
    resp.headers["Cache-Control"] = "private, max-age=3600"
    return resp


@bp.route("/files/images.json")
@login_required
def media_images_json():
    """List image-typed MediaItems for the block-editor's image picker.
    Paged with `limit` (default 200) + optional `q` substring filter
    against original filename. Filters by extension since not every
    upload populates `mime_type` reliably."""
    from sqlalchemy import or_
    q = (request.args.get("q") or "").strip().lower()
    try:
        limit = max(1, min(int(request.args.get("limit") or 200), 500))
    except (TypeError, ValueError):
        limit = 200
    EXT_PATTERNS = ("%.png", "%.jpg", "%.jpeg", "%.webp",
                    "%.gif", "%.svg", "%.avif", "%.bmp")
    query = MediaItem.query.filter(
        or_(*[MediaItem.original_filename.ilike(p) for p in EXT_PATTERNS])
    )
    if q:
        query = query.filter(MediaItem.original_filename.ilike(f"%{q}%"))
    items = (query.order_by(MediaItem.created_at.desc())
                  .limit(limit).all())
    return jsonify({"items": [
        {**_media_json(m), "url": url_for("public.public_file",
                                          filename=m.original_filename)}
        for m in items
    ]})


# --- Login appearance ---

@bp.route("/settings/login-appearance-save", methods=["POST"])
@admin_required
def login_appearance_save():
    """Settings > Login Screen. Every background type keeps
    its own settings, so all of them are saved whichever is chosen."""
    import json as _json
    from . import dynbg as _dynbg
    from . import login_bg as lb
    s = _get_site_setting()
    f = request.form
    mode = f.get("login_bg_mode")
    s.login_bg_mode = mode if mode in lb.MODES else "wave"
    s.login_bg_colors = _json.dumps(lb.clean_colors(f.getlist("login_wave_color"), lb.DEFAULT_WAVE))
    s.login_bg_color = lb.hex_or_none(f.get("login_bg_color")) or s.login_bg_color
    s.login_bg_gradient_json = _json.dumps(lb.normalize_gradient({
        "type": f.get("login_grad_type"),
        "angle": f.get("login_grad_angle"),
        "pos": f.get("login_grad_pos"),
        "shape": f.get("login_grad_shape"),
        "repeat": f.get("login_grad_repeat") == "1",
        "band": f.get("login_grad_band"),
        "colors": f.getlist("login_grad_color"),
    }))
    s.login_bg_dynamic_key = _dynbg.normalize(f.get("login_bg_dynamic_key")) or None
    s.login_bg_dynbg_config_json = _dynbg_config_from_form(f, "login_bg_dynbg_config_json")
    eff = f.get("login_particle_effect")
    s.login_particle_effect = eff if eff in lb.EFFECTS else "stars"
    s.login_particle_color = lb.hex_or_none(f.get("login_particle_color"))
    s.login_particle_opacity = lb.clamp_int(f.get("login_particle_opacity"), 0, 100, 100)
    s.login_particle_speed = lb.clamp_int(f.get("login_particle_speed"), 10, 300, 85)
    s.login_particle_size = lb.clamp_int(f.get("login_particle_size"), 25, 400, 185)
    adapt = f.get("login_logo_adapt")
    s.login_logo_adapt = adapt if adapt in lb.LOGO_ADAPT else "off"
    s.login_transition_enabled = f.get("login_transition_enabled") == "1"
    db.session.commit()
    flash("Login appearance updated", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


# --- Turnstile (login bot protection) ---

@bp.route("/settings/turnstile-save", methods=["POST"])
@admin_required
def turnstile_save():
    s = _get_site_setting()
    s.turnstile_site_key = (request.form.get("turnstile_site_key") or "").strip() or None
    new_secret = request.form.get("turnstile_secret_key") or ""
    if request.form.get("turnstile_secret_clear") == "1":
        s.turnstile_secret_key_enc = None
    elif new_secret.strip():
        s.turnstile_secret_key_enc = encrypt(new_secret.strip())
    wants_enabled = request.form.get("turnstile_enabled") == "1"
    if wants_enabled and (not s.turnstile_site_key or not s.turnstile_secret_key_enc):
        s.turnstile_enabled = False
        db.session.commit()
        flash("Turnstile not enabled: site key and secret key are both required", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    s.turnstile_enabled = wants_enabled
    db.session.commit()
    flash("Login bot protection saved", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


# --- Multi-factor authentication (TOTP) -------------------------------------
# Self-enrolment for the signed-in admin. Three steps:
#   begin  → mint a provisional secret (held in the session, not the DB) and
#            return the QR + manual key for the authenticator app.
#   enable → confirm the app is producing valid codes, then persist the
#            encrypted secret + freshly minted recovery codes.
#   disable / regen-recovery → re-authenticate with the account password
#            before mutating an already-active second factor.
# All four are admin-only and operate strictly on current_user — an admin
# can never read or change another account's MFA here.

def _mfa_issuer():
    s = SiteSetting.query.first()
    name = ((s.smtp_from_name if s else None) or "Trusted Servants Pro").strip()
    return name or "Trusted Servants Pro"


@bp.route("/settings/mfa/begin", methods=["POST"])
@login_required
def mfa_begin():
    """Mint a provisional TOTP secret for enrolment and return its QR +
    manual key. The secret lives in the session only until /mfa/enable
    confirms it — abandoning setup never touches the stored credential."""
    from . import totp
    secret = totp.generate_secret()
    session["mfa_setup_secret"] = secret
    uri = totp.provisioning_uri(secret, current_user.username, _mfa_issuer())
    return jsonify(ok=True, secret=secret, otpauth_uri=uri,
                   qr=totp.qr_data_uri(uri))


@bp.route("/settings/mfa/enable", methods=["POST"])
@login_required
def mfa_enable():
    """Confirm the provisional secret with a live code, then turn MFA on
    and hand back one-time recovery codes (shown to the admin exactly
    once — only their hashes are stored)."""
    from . import totp
    if current_user.mfa_enabled:
        return jsonify(ok=False, error="Two-factor authentication is already enabled."), 400
    secret = session.get("mfa_setup_secret")
    if not secret:
        return jsonify(ok=False, error="Setup expired — start again."), 400
    code = (request.form.get("code") or "").strip()
    if not totp.verify(secret, code):
        return jsonify(ok=False, error="That code didn't match. Check the app and try again."), 400
    user = db.session.get(User, current_user.id)
    recovery = user.enroll_mfa(secret)
    db.session.commit()
    session.pop("mfa_setup_secret", None)
    from . import activity
    activity.log("mfa.enable", user=user,
                 summary="Enabled two-factor authentication")
    return jsonify(ok=True, recovery_codes=recovery)


@bp.route("/settings/mfa/disable", methods=["POST"])
@login_required
def mfa_disable():
    """Turn MFA off. Re-authenticates with the account password first so a
    walked-up-to, already-unlocked session can't silently strip the second
    factor — and so it works even if the authenticator device is lost."""
    from werkzeug.security import check_password_hash
    user = db.session.get(User, current_user.id)
    if user.is_admin():
        return jsonify(ok=False, error="Two-factor authentication is required "
                                       "for admin accounts and can't be turned off."), 400
    if not (user.mfa_required or user.mfa_enabled):
        return jsonify(ok=False, error="Two-factor authentication isn't enabled."), 400
    password = request.form.get("password") or ""
    if not check_password_hash(user.password_hash, password):
        return jsonify(ok=False, error="Password incorrect."), 400
    user.clear_mfa()
    db.session.commit()
    from . import activity
    activity.log("mfa.disable", user=user,
                 summary="Disabled two-factor authentication")
    return jsonify(ok=True)


@bp.route("/settings/mfa/regenerate-recovery", methods=["POST"])
@login_required
def mfa_regenerate_recovery():
    """Issue a fresh set of recovery codes (invalidating the old set).
    Password-gated, mirroring disable."""
    from werkzeug.security import check_password_hash
    from . import totp
    user = db.session.get(User, current_user.id)
    if not user.mfa_enabled:
        return jsonify(ok=False, error="Two-factor authentication isn't enabled."), 400
    password = request.form.get("password") or ""
    if not check_password_hash(user.password_hash, password):
        return jsonify(ok=False, error="Password incorrect."), 400
    recovery = totp.generate_recovery_codes()
    user.mfa_recovery_codes_json = json.dumps(totp.hash_recovery_codes(recovery))
    db.session.commit()
    from . import activity
    activity.log("mfa.recovery.regenerate", user=user,
                 summary="Regenerated MFA recovery codes")
    return jsonify(ok=True, recovery_codes=recovery)


# --- Email / SMTP settings ---

@bp.route("/settings/email-save", methods=["POST"])
@admin_required
def email_save():
    s = _get_site_setting()
    s.smtp_host = (request.form.get("smtp_host") or "").strip() or None
    raw_port = (request.form.get("smtp_port") or "").strip()
    try:
        s.smtp_port = int(raw_port) if raw_port else None
    except ValueError:
        flash("SMTP port must be a number", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    s.smtp_username = (request.form.get("smtp_username") or "").strip() or None
    new_pw = request.form.get("smtp_password") or ""
    if request.form.get("smtp_password_clear") == "1":
        s.smtp_password_enc = None
    elif new_pw:
        s.smtp_password_enc = encrypt(new_pw)
    s.smtp_from_email = (request.form.get("smtp_from_email") or "").strip() or None
    s.smtp_from_name = (request.form.get("smtp_from_name") or "").strip() or None
    sec = (request.form.get("smtp_security") or "starttls").strip()
    s.smtp_security = sec if sec in ("none", "starttls", "ssl") else "starttls"
    # Transport selection + API-relay credentials.
    transport = (request.form.get("mail_transport") or "smtp").strip()
    s.mail_transport = transport if transport in ("smtp", "relay") else "smtp"
    old_relay_url = s.relay_url
    s.relay_url = (request.form.get("relay_url") or "").strip() or None
    new_key = request.form.get("relay_api_key") or ""
    relay_creds_changed = (s.relay_url != old_relay_url)
    if request.form.get("relay_api_key_clear") == "1":
        s.relay_api_key_enc = None
        relay_creds_changed = True
    elif new_key:
        s.relay_api_key_enc = encrypt(new_key)
        relay_creds_changed = True
    # A saved URL/key change invalidates the last connection-test result
    # — the pill shouldn't keep claiming "Connected" against credentials
    # that no longer apply. The Email tab re-probes on open to refill it.
    if relay_creds_changed:
        s.relay_status = None
        s.relay_status_detail = None
        s.relay_checked_at = None
    s.access_request_to = (request.form.get("access_request_to") or "").strip() or None
    db.session.commit()
    flash("Email settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/reply-signature", methods=["POST"])
@admin_required
def reply_signature_save():
    """The signed-in admin's signature for replies to contact messages."""
    sig = (request.form.get("reply_signature") or "").replace("\r\n", "\n").strip()[:2000]
    current_user.reply_signature = sig or None
    db.session.commit()
    flash("Reply signature saved", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/timezone-save", methods=["POST"])
@admin_required
def timezone_save():
    try:
        from zoneinfo import available_timezones
    except ImportError:
        flash("Timezone support requires Python 3.9+", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    raw = (request.form.get("timezone") or "").strip()
    if not raw or raw not in available_timezones():
        flash("Pick a valid timezone", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    s = _get_site_setting()
    s.timezone = raw
    db.session.commit()
    flash("Timezone saved", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/alert-save", methods=["POST"])
@admin_required
def alert_save():
    """Settings > Alert bar. The version goes up when the message or the
    details change or the bar is turned on again, so people who closed
    the old one see the new one."""
    s = _get_site_setting()
    f = request.form
    enabled = f.get("alert_enabled") == "1"
    message = (f.get("alert_message") or "").strip()[:2000] or None
    details = (f.get("alert_details") or "").strip()[:20000] or None
    if ((message or "") != (s.alert_message or "") or (details or "") != (s.alert_details or "")
            or (enabled and not s.alert_enabled)):
        s.alert_version = (s.alert_version or 0) + 1
    # Posted: what the admin typed, if they changed it; otherwise now, when
    # the message changes or the bar is turned on (or it was never set).
    posted_raw = (f.get("alert_posted_at") or "").strip()
    before = s.alert_posted_at.strftime("%Y-%m-%dT%H:%M") if s.alert_posted_at else ""
    if posted_raw and posted_raw != before:
        try:
            s.alert_posted_at = datetime.strptime(posted_raw, "%Y-%m-%dT%H:%M")
        except ValueError:
            pass
    elif ((message or "") != (s.alert_message or "") or (enabled and not s.alert_enabled)
            or not s.alert_posted_at):
        from .timezone import now_local_naive
        s.alert_posted_at = now_local_naive(s).replace(second=0, microsecond=0) if message else s.alert_posted_at
    s.alert_show_posted = f.get("alert_show_posted") == "1"
    s.alert_details = details
    s.alert_details_enabled = f.get("alert_details_enabled") == "1"
    s.alert_title = (f.get("alert_title") or "").strip()[:200] or None
    s.alert_enabled = enabled
    s.alert_message = message
    tone = f.get("alert_tone") or "info"
    s.alert_tone = tone if tone in dict((k, 1) for k, _l, _i in ALERT_TONES) else "info"
    keys = [k for k, _l, _h in ALERT_PLACES]
    s.alert_places = ",".join(k for k in keys if k in f.getlist("alert_places"))
    s.alert_dismissible = f.get("alert_dismissible") == "1"
    until = (f.get("alert_until") or "").strip()
    try:
        s.alert_until = datetime.strptime(until, "%Y-%m-%dT%H:%M") if until else None
    except ValueError:
        s.alert_until = None
    db.session.commit()
    if enabled and not message:
        flash("Alert bar saved; it shows once it has a message", "warning")
    elif enabled and not s.alert_places:
        flash("Alert bar saved; pick where it shows", "warning")
    else:
        flash("Alert bar saved", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/email-test", methods=["POST"])
@admin_required
def email_test():
    """Send a test email using the persisted SMTP settings. Returns
    JSON when called via XHR (X-Requested-With) so the settings modal
    can surface the actual SMTP outcome — success, recipient address,
    or the underlying SMTP error — instead of the modal's generic
    'Saved' toast that hides whether the message actually went out.

    Falls back to the legacy flash + redirect flow for non-XHR
    callers (e.g. a no-JS submit) so the page always communicates
    the outcome somehow."""
    from .mail import send_mail, _recipients
    s = _get_site_setting()
    wants_json = (request.headers.get("X-Requested-With", "").lower()
                  in ("fetch", "xmlhttprequest"))
    to_raw = (request.form.get("to") or "").strip() or s.access_request_to or s.smtp_from_email
    recipients = _recipients(to_raw)
    if not recipients:
        if wants_json:
            return jsonify(ok=False, message="Provide a test recipient"), 200
        flash("Provide a test recipient", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    relay_mode = (s.mail_transport or "smtp") == "relay"
    if not s.mail_ready():
        if relay_mode:
            msg = ("API relay isn't configured yet. Enter the relay URL, "
                   "API key, and From-email above, click Save, then run the test.")
        else:
            msg = ("SMTP isn't configured yet. Enter SMTP host, port, security, "
                   "and From-email above, click Save, then run the test.")
        if wants_json:
            return jsonify(ok=False, message=msg), 200
        flash(msg, "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    transport_label = "the API relay" if relay_mode else "SMTP"
    ok, err = send_mail(s, recipients,
                        "Trusted Servants Pro test email",
                        f"This is a test message from Trusted Servants Pro. "
                        f"Outgoing email via {transport_label} is configured correctly.")
    if ok:
        msg = f"Test email sent to {', '.join(recipients)}"
        if wants_json:
            return jsonify(ok=True, message=msg), 200
        flash(msg, "success")
    else:
        msg = f"Send failed: {err}"
        if wants_json:
            return jsonify(ok=False, message=msg), 200
        flash(msg, "danger")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/relay-test", methods=["POST"])
@admin_required
def relay_test():
    """Probe the email relay (Bearer-auth GET /api/health) to confirm
    its URL is reachable and the API key is valid — without sending any
    mail. Always returns JSON ``{ok, message, configured}``.

    Tests the URL/key typed into the form when present, so an admin can
    check the connection *before* committing the settings; an empty API
    key field (its on-load state, since the key is write-only) falls
    back to the stored key, so an unchanged relay can be re-tested too.
    The outcome is persisted on SiteSetting so the Email tab can render
    the status pill on its next open."""
    from .mail import relay_health
    from .crypto import decrypt
    s = _get_site_setting()
    url = (request.form.get("relay_url") or "").strip() or (s.relay_url or "")
    typed_key = request.form.get("relay_api_key") or ""
    key = typed_key or (decrypt(s.relay_api_key_enc) if s.relay_api_key_enc else "")
    ok, detail, configured = relay_health(url, key)
    s.relay_status = "ok" if ok else "fail"
    s.relay_status_detail = (detail or "")[:500]
    s.relay_checked_at = datetime.utcnow()
    db.session.commit()
    return jsonify(ok=ok, message=detail, configured=configured,
                   checked_at=s.relay_checked_at.isoformat()), 200


# --- Access requests ---

ACCESS_ROLE_OPTIONS = [
    "Intergroup Member", "Zoom Tech", "Meeting GSR",
    "Meeting Secretary", "Meeting Chair", "Other",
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
    from .mail import send_mail

    name = (request.form.get("name") or "").strip()[:200]
    phone = (request.form.get("phone") or "").strip()[:64]
    email = (request.form.get("email") or "").strip()[:255]
    roles = [r for r in request.form.getlist("roles") if r in ACCESS_ROLE_OPTIONS]
    meeting_name = (request.form.get("meeting_name") or "").strip()[:200] or None
    message = (request.form.get("message") or "").strip()[:2000] or None

    wants_json = request.headers.get("X-Requested-With") == "fetch" \
                 or request.accept_mimetypes.best == "application/json"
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
        from .auth import _verify_turnstile
        ok, err = _verify_turnstile(s, request.form.get("cf-turnstile-response", ""), request.remote_addr)
        if not ok:
            return _refuse(err or "The security check failed. Please try again.")

    from .frontend import _client_ip
    from sqlalchemy import func as _func
    ip = (_client_ip() or "")[:64] or None
    # An email that already has an account: the request is still saved (they
    # may want more access) and tagged with the account, and the account's
    # inbox gets its username, a sign-in link and a reset link. The visitor
    # sees the same reply either way.
    # A second post of the same request (a double click, a resend after a
    # slow reply) saves and emails nothing more.
    if (AccessRequest.query
            .filter(_func.lower(AccessRequest.email) == email.lower(),
                    AccessRequest.roles_json == json.dumps(roles),
                    AccessRequest.meeting_name.is_(meeting_name) if meeting_name is None
                    else AccessRequest.meeting_name == meeting_name,
                    AccessRequest.message.is_(message) if message is None
                    else AccessRequest.message == message,
                    AccessRequest.created_at >= datetime.utcnow() - timedelta(minutes=10))
            .first()):
        if wants_json:
            return _jsonify(ok=True, emailed=True, error=None)
        flash(thanks, "success")
        return redirect(url_for("auth.login"))

    existing = User.query.filter(_func.lower(User.email) == email.lower()).first()
    if existing:
        from .auth import ROLE_LABELS
        existing_desc = f"{existing.username} ({ROLE_LABELS.get(existing.role, existing.role)})"
    req = AccessRequest(name=name, phone=phone, email=email,
                        roles_json=json.dumps(roles), meeting_name=meeting_name, message=message,
                        ip_address=ip, existing_user_id=existing.id if existing else None)
    db.session.add(req)
    db.session.commit()

    if existing:
        from .auth import send_existing_account_help
        try:
            ok, err = send_existing_account_help(existing, ip)
        except Exception as e:  # noqa: BLE001 — never surface to the visitor
            db.session.rollback()
            ok, err = False, str(e)
        if not ok:
            current_app.logger.warning(
                "Existing-account help email not sent for user_id=%s: %s", existing.id, err)

    mail_error = None
    if s.mail_ready() and s.access_request_to:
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
            lines += ["", f"This email already belongs to the account {existing_desc}. "
                          "They've been emailed their username and a sign-in link."]
        # Branded HTML twin — same style as every other form email.
        from .frontend import _render_branded_email, _branded_field
        try:
            review_url = url_for("main.watchtower_request", rid=req.id, _external=True)
        except Exception:  # noqa: BLE001
            review_url = None
        lines += ["", f"Review: {review_url}" if review_url
                  else "Review pending requests in TS Pro admin under Access Requests."]
        body_html = _render_branded_email(
            s, title=f"Access request from {name}",
            intro=(f"This email already belongs to the account {existing_desc}. They've "
                   "been emailed their username and a sign-in link, so you only need to "
                   "act if they're asking for different access."
                   if existing else "It's awaiting your review and isn't active yet."),
            fields=[
                _branded_field("Existing account", existing_desc if existing else None),
                _branded_field("Name", name),
                _branded_field("Phone", phone, "phone"),
                _branded_field("Email", email, "email"),
                _branded_field("Roles", ", ".join(roles)),
                _branded_field("Meeting", meeting_name),
                _branded_field("Message", message),
            ],
            cta_url=review_url, cta_label="Review this request",
        )
        ok, err = send_mail(s, s.access_request_to,
                            f"Access request: {name}",
                            "\n".join(lines), body_html=body_html)
        if not ok:
            mail_error = err

    if wants_json:
        return _jsonify(ok=True, emailed=mail_error is None, error=mail_error)
    flash(thanks, "success")
    return redirect(url_for("auth.login"))


USER_LOG_PAGE_SIZE = 100


def _user_log_event_dict(ev, label_for):
    label, icon_name = label_for(ev.action)
    return {
        "id": ev.id,
        "action": ev.action,
        "label": label,
        "icon": icon_name,
        "summary": ev.summary or "",
        "ip": ev.ip or "",
        "entity_type": ev.entity_type or "",
        "entity_id": ev.entity_id,
        "created_at": ev.created_at,
        "user_id": ev.user_id,
        "username": (ev.user.username if ev.user else None),
    }


# ---- Watchtower: unified admin security + observability console ----------
#
# Five-tab dashboard that consolidates User Log, Delete Log, Access
# Requests, and Visitor Metrics into one admin-only surface and layers
# new security tools (anomaly detection, IP blocklist, failed-login
# leaderboard) on top. The legacy routes below still resolve so old
# bookmarks and inbound links don't 404; the sidebar surfaces only
# Watchtower.

@bp.route("/watchtower")
@admin_required
def watchtower():
    """Overview tab — KPI tiles, system metrics, anomaly callouts, the
    last 30 days of visitor traffic, the last 24 hours of failed-login
    attempts, top suspicious IPs, and recent admin activity. Polls
    nothing — every panel renders from a fresh DB read so a refresh
    always shows current state."""
    from . import watchtower as wt, charts
    from .timezone import site_tz_label
    site = SiteSetting.query.first()
    daily = wt.daily_visits(days=30)
    hourly_fail = wt.hourly_failed_logins(hours=24, site=site)

    # Hits is the filled headline series; uniques rides as a dashed line
    # on the SAME axis — never a second y-scale, which would let the two
    # series be scaled into any relationship you like.
    visits_chart = charts.time_chart(
        daily,
        [{"key": "views", "name": "Hits", "color": "rgb(59,130,246)", "fill": True},
         {"key": "uniques", "name": "Unique visitors", "color": "rgb(16,185,129)",
          "dashed": True}],
        label_key="day", label_fmt=_chart_day_label, width=900, height=240)

    # Severity colouring lives with the chart, not the template: grey is
    # ordinary noise, amber a cluster, red a run worth acting on.
    def _fail_color(v):
        if v > 10:
            return "rgb(220,38,38)"
        if v > 3:
            return "rgb(245,158,11)"
        return "rgb(148,163,184)"

    fail_chart = charts.bar_chart(
        hourly_fail, value_key="count", label_key="hour",
        label_fmt=lambda h: (str(h)[-2:] + ":00") if h else "",
        color_fn=_fail_color, series_name="Attempts",
        width=900, height=200)

    return render_template(
        "watchtower/overview.html",
        active_tab="overview",
        kpis=wt.overview_kpis(),
        daily=daily,
        visits_chart=visits_chart,
        visits_peak=max([d["views"] for d in daily], default=0),
        fail_chart=fail_chart,
        total_fail_24h=sum(h["count"] for h in hourly_fail),
        tz_label=site_tz_label(site),
        hourly_fail=hourly_fail,
        anomalies=wt.anomaly_signals(),
        top_ips=wt.top_failed_login_ips(days=7, limit=10),
        recent=wt.recent_admin_activity(limit=12),
        active_sess=wt.active_sessions(minutes=60),
        system=wt.system_snapshot(),
        blocked=wt.blocked_ips(active_only=True),
        rc_abuse=wt.recovery_contact_abuse(active_only=True, limit=50),
    )


@bp.route("/watchtower/visitors")
@admin_required
def watchtower_visitors():
    """Frontend visitor analytics tab. Same data as the standalone
    /visitor-metrics page but rendered inside the Watchtower shell."""
    from . import visitor_metrics as vm
    try:
        window = max(7, min(365, int(request.args.get("window", 30))))
    except (TypeError, ValueError):
        window = 30
    # We pre-compute both views + uniques sets so the client-side
    # metric toggle (Unique visitors ⇄ Hits) can flip instantly
    # without a round-trip. Rendering both sides server-side is cheap
    # — these are small lists. Browser + OS breakdowns were folded in
    # when /tspro/frontend/metrics was retired and its donuts moved
    # here.
    hourly_days = min(30, window)
    from .timezone import site_tz_label
    site = SiteSetting.query.first()
    return render_template(
        "watchtower/visitors.html",
        active_tab="visitors",
        window=window,
        hr_days=hourly_days,
        tz_label=site_tz_label(site),
        windows=(7, 14, 30, 60, 90, 180, 365),
        summary=vm.summary(days=window),
        daily=vm.daily_series(days=window),
        hourly_views=vm.hourly_distribution(days=hourly_days, metric="views", site=site),
        hourly_uniques=vm.hourly_distribution(days=hourly_days, metric="uniques", site=site),
        # Big enough pool that the client-side "Show 30 more" expand
        # rarely runs out without paying for another round-trip.
        top_paths_views=vm.top_paths(days=window, limit=300, metric="views"),
        top_paths_uniques=vm.top_paths(days=window, limit=300, metric="uniques"),
        top_referrers_views=vm.top_referrers(days=window, limit=300, metric="views"),
        top_referrers_uniques=vm.top_referrers(days=window, limit=300, metric="uniques"),
        devices_views=vm.device_breakdown(days=window, metric="views"),
        devices_uniques=vm.device_breakdown(days=window, metric="uniques"),
        browsers_views=vm.browser_breakdown(days=window, metric="views"),
        browsers_uniques=vm.browser_breakdown(days=window, metric="uniques"),
        os_views=vm.os_breakdown(days=window, metric="views"),
        os_uniques=vm.os_breakdown(days=window, metric="uniques"),
    )


@bp.route("/watchtower/visitors.csv")
@admin_required
def watchtower_visitors_csv():
    """Comprehensive visitor-metrics export. Returns a single CSV
    grouped into labelled sections (Summary / Daily series / Hour of
    day / Top paths / Top referrers / Devices / Browsers / Operating
    systems) so an admin can drop it into Excel or Sheets and have
    every chart's underlying data without screen-scraping.

    Each breakdown carries BOTH `views` and `unique_visitors` columns
    so the spreadsheet user can sort/filter on whichever metric they
    prefer. Rows are unioned across the two rankings — a path that
    only appears in the hits-by-views top list still gets a row with
    its (smaller) unique-visitor count and vice versa.

    Window honors the standard `?window=N` param the visitors page
    uses; pool size for the top lists is capped at 300 to match the
    inline expandable lists' depth."""
    from . import visitor_metrics as vm
    from flask import make_response
    import csv as _csv
    from io import StringIO

    try:
        window = max(7, min(365, int(request.args.get("window", 30))))
    except (TypeError, ValueError):
        window = 30
    hr_days = min(30, window)

    from .timezone import site_tz_label
    site = SiteSetting.query.first()
    tz_label = site_tz_label(site)
    s = vm.summary(days=window)
    daily = vm.daily_series(days=window)
    hourly_v = vm.hourly_distribution(days=hr_days, metric="views", site=site)
    hourly_u = vm.hourly_distribution(days=hr_days, metric="uniques", site=site)

    def _merge(views_rows, uniques_rows):
        """Union two ranked breakdowns into one label -> {views, uniques}
        mapping, sorted by views desc with uniques as the tiebreaker.
        Preserves every label that appeared in either ranking."""
        m = {}
        for r in views_rows:
            m.setdefault(r["label"], {"views": 0, "uniques": 0})["views"] = r["count"]
        for r in uniques_rows:
            m.setdefault(r["label"], {"views": 0, "uniques": 0})["uniques"] = r["count"]
        return sorted(m.items(),
                      key=lambda kv: (-kv[1]["views"], -kv[1]["uniques"], kv[0]))

    paths     = _merge(vm.top_paths(days=window, limit=300, metric="views"),
                       vm.top_paths(days=window, limit=300, metric="uniques"))
    referrers = _merge(vm.top_referrers(days=window, limit=300, metric="views"),
                       vm.top_referrers(days=window, limit=300, metric="uniques"))
    devices   = _merge(vm.device_breakdown(days=window, metric="views"),
                       vm.device_breakdown(days=window, metric="uniques"))
    browsers  = _merge(vm.browser_breakdown(days=window, metric="views"),
                       vm.browser_breakdown(days=window, metric="uniques"))
    oses      = _merge(vm.os_breakdown(days=window, metric="views"),
                       vm.os_breakdown(days=window, metric="uniques"))

    buf = StringIO()
    w = _csv.writer(buf)
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")

    # File-level preamble. Comment-style first row keeps the file
    # human-readable; spreadsheet importers treat it as a single cell
    # in column A which is fine for context.
    w.writerow([f"# Visitor metrics — last {window} days — exported {now_str}"])
    w.writerow([])

    # ── Summary ────────────────────────────────────────────────────
    w.writerow(["## Summary"])
    w.writerow(["metric", "value"])
    for key, label in (
            ("views_today",     "Views today"),
            ("views_yesterday", "Views yesterday"),
            ("views_7d",        "Views (last 7d)"),
            ("views_30d",       "Views (last 30d)"),
            ("views_window",    f"Views (last {window}d)"),
            ("uniques_today",   "Unique visitors today"),
            ("uniques_7d",      "Unique visitors (last 7d)"),
            ("uniques_30d",     "Unique visitors (last 30d)"),
            ("uniques_window",  f"Unique visitors (last {window}d)"),
            ("total_views",     "Total views (lifetime)")):
        w.writerow([label, s.get(key, 0)])
    if s.get("first_seen_at"):
        w.writerow(["First seen at", s["first_seen_at"].strftime("%Y-%m-%d %H:%M UTC")])
    w.writerow([])

    # ── Daily series ───────────────────────────────────────────────
    w.writerow(["## Daily series"])
    w.writerow(["day", "views", "unique_visitors"])
    for d in daily:
        w.writerow([d["day"], d["views"], d["uniques"]])
    w.writerow([])

    # ── Hour of day ────────────────────────────────────────────────
    w.writerow([f"## Hour of day ({tz_label}, last {hr_days}d)"])
    w.writerow(["hour", "views", "unique_visitors"])
    uniques_by_hour = {r["hour"]: r["count"] for r in hourly_u}
    for r in hourly_v:
        w.writerow([f"{r['hour']:02d}", r["count"], uniques_by_hour.get(r["hour"], 0)])
    w.writerow([])

    def _write_breakdown(section_label, label_col, rows):
        w.writerow([section_label])
        w.writerow([label_col, "views", "unique_visitors"])
        for label, counts in rows:
            # Labels here are visitor-controlled (request paths, Referer
            # headers, UA strings) — formula-neutralise them.
            w.writerow([_csv_cell(label), counts["views"], counts["uniques"]])
        w.writerow([])

    _write_breakdown("## Top paths",     "path",     paths)
    _write_breakdown("## Top referrers", "referrer", referrers)
    _write_breakdown("## Devices",       "device",   devices)
    _write_breakdown("## Browsers",      "browser",  browsers)
    _write_breakdown("## Operating systems", "os",   oses)

    filename = f"visitor-metrics-{window}d-{datetime.utcnow().strftime('%Y%m%d')}.csv"
    resp = make_response(buf.getvalue())
    resp.headers["Content-Type"] = "text/csv; charset=utf-8"
    resp.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    # Don't cache — the underlying data changes every page view.
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.route("/watchtower/not-found")
@admin_required
def watchtower_not_found():
    """404 tracker tab — the public-site URLs visitors hit that resolved
    to nothing (unmatched routes + handlers that aborted 404). Surfaces
    broken inbound links and dead pages so an admin can redirect or fix
    them. Admin (/tspro) 404s are never logged here."""
    from . import watchtower as wt
    try:
        window = max(7, min(365, int(request.args.get("window", 30))))
    except (TypeError, ValueError):
        window = 30
    # Resolve which of the 404'd paths shown on this page are *already*
    # covered by an existing redirect (exact OR wildcard) so the row
    # can render an "already redirected" chip instead of the create
    # button. Same priority as the runtime handler: exact wins, then
    # longest-prefix wildcard.
    all_redirects = UrlRedirect.query.with_entities(
        UrlRedirect.source_path, UrlRedirect.target_path).all()
    exact_map = {r.source_path: r.target_path
                 for r in all_redirects if not r.source_path.endswith("/*")}
    wild_rules = sorted(
        [(r.source_path[:-1], r.target_path)  # keep trailing "/"
         for r in all_redirects if r.source_path.endswith("/*")],
        key=lambda x: -len(x[0]))

    def _resolve(path):
        if path in exact_map:
            return exact_map[path]
        for prefix, target in wild_rules:
            if path == prefix[:-1] or path.startswith(prefix):
                return target
        return None

    # Fetch a generous pool so the admin can keep clicking "Show 30
    # more" client-side without paying another round-trip. 300 covers
    # any realistic 404 backlog while staying cheap to render.
    top_paths = wt.top_missing_paths(days=window, limit=300)
    recent = wt.recent_404s(limit=100)
    paths_on_page = (
        {r["label"] for r in top_paths} | {e.path for e in recent}
    )
    existing_redirects = {p: _resolve(p) for p in paths_on_page if _resolve(p)}

    # Active block set for the IPs that appear in `recent`, so the
    # table can render "Blocked" instead of a Block button for already-
    # banned IPs. One indexed query against IPBlock per page load.
    recent_ips = {e.ip for e in recent if e.ip}
    blocked_ips = set()
    trusted_ips = {}
    if recent_ips:
        from .models import IPBlock as _IPBlock
        now_ = datetime.utcnow()
        blocked_ips = {b.ip for b in _IPBlock.query
                       .filter(_IPBlock.ip.in_(recent_ips))
                       .filter((_IPBlock.expires_at.is_(None)) |
                               (_IPBlock.expires_at > now_)).all()}
        # IPs a real user signed in from within the last 30 days, mapped
        # to the username — the table greys out their Block button.
        trusted_ips = wt.recent_login_user_ips(recent_ips)

    # Chart geometry is built server-side (app/charts.py) so the template
    # renders numbers rather than doing arithmetic, and every Watchtower
    # chart lands on the same axis + hover behaviour.
    from . import charts
    daily = wt.not_found_daily(days=window)
    nf_chart = charts.time_chart(
        daily,
        [{"key": "count", "name": "404s", "color": "rgb(245,158,11)", "fill": True}],
        label_key="day", label_fmt=_chart_day_label,
        width=900, height=260)

    return render_template(
        "watchtower/not_found.html",
        active_tab="not-found",
        window=window,
        windows=(7, 14, 30, 60, 90, 180, 365),
        summary=wt.not_found_summary(days=window),
        daily=daily,
        nf_chart=nf_chart,
        chart_peak=max([d["count"] for d in daily], default=0),
        top_paths=top_paths,
        top_referrers=wt.top_404_referrers(days=window, limit=300),
        top_ips=wt.top_404_ips(days=window, limit=300),
        recent=recent,
        existing_redirects=existing_redirects,
        blocked_ips=blocked_ips,
        trusted_ips=trusted_ips,
        # Lets the lists flag the admin's own address before they click,
        # and feeds the self-block confirmation modal.
        self_ip=_requester_ip(),
    )


@bp.route("/watchtower/not-found/clear", methods=["POST"])
@admin_required
def watchtower_not_found_clear():
    """Wipe the entire 404 log."""
    from . import watchtower as wt
    n = wt.clear_404s()
    flash(f"Cleared {n} logged 404{'' if n == 1 else 's'}.", "success")
    return redirect(url_for("main.watchtower_not_found"))


@bp.route("/watchtower/not-found/redirect", methods=["POST"])
@admin_required
def watchtower_not_found_create_redirect():
    """Inline create-redirect endpoint for the 404s tab. Accepts JSON
    `{source_path, target_path}` and returns JSON so the modal can save
    without taking the admin off the page. Mirrors the validation in
    `frontend_redirects_save` (normalize leading slash, length cap,
    loop check, uniqueness)."""
    payload = request.get_json(silent=True) or request.form
    src, tgt, err = _normalize_redirect_pair(
        payload.get("source_path"), payload.get("target_path"))
    if err:
        return jsonify(ok=False, error=err), 400
    existing = UrlRedirect.query.filter_by(source_path=src).first()
    if existing:
        return jsonify(ok=False,
                       error=f"A redirect already exists for {src} → {existing.target_path}.",
                       existing_target=existing.target_path), 409
    row = UrlRedirect(source_path=src, target_path=tgt)
    db.session.add(row)
    db.session.commit()
    return jsonify(ok=True, id=row.id, source_path=src, target_path=tgt,
                   is_wildcard=src.endswith("/*"))


@bp.route("/watchtower/not-found/path-ips")
@admin_required
def watchtower_not_found_path_ips():
    """Return an HTML fragment listing the distinct source IPs hitting
    a given 404 path in the current window, with per-IP hit counts +
    last-seen + a Block / Blocked button. The Watchtower 404s template
    fetches this fragment when the admin clicks an expand chevron on a
    Top missing URL row, and injects the response inline.

    Fragment (not full page) so it can drop straight into the parent
    `<li>` without iframes or JSON-to-DOM glue. CSRF protection isn't
    needed — this is a GET that reads only."""
    from . import watchtower as wt
    path = (request.args.get("path") or "").strip()
    if not path:
        return ("", 400)
    try:
        window = max(7, min(365, int(request.args.get("window", 30))))
    except (TypeError, ValueError):
        window = 30
    ips = wt.not_found_ips_for_path(path, days=window, limit=25)
    return render_template("watchtower/_not_found_ips.html",
                           path=path, ips=ips, window=window,
                           self_ip=_requester_ip())


@bp.route("/watchtower/access")
@admin_required
def watchtower_access():
    """Admin activity log + login sessions + IP blocklist + suspicious
    IPs. The activity feed reuses the same per-user filter the legacy
    /user-log page supports (``?user_id=<id>|all``) so deep links from
    the old surface keep working."""
    from . import activity, watchtower as wt
    users = User.query.order_by(User.username).all()
    raw_uid = request.args.get("user_id")
    show_all = raw_uid is None or (raw_uid or "").lower() == "all"
    selected = None
    if not show_all and raw_uid:
        try:
            selected = db.session.get(User, int(raw_uid))
        except (TypeError, ValueError):
            selected = None
    if not show_all and selected is None:
        show_all = True
    scope_uid = None if show_all else selected.id
    try:
        days = max(1, min(365, int(request.args.get("days", 30))))
    except (TypeError, ValueError):
        days = 30
    try:
        sdays = max(1, min(365, int(request.args.get("sdays", 7))))
    except (TypeError, ValueError):
        sdays = 7
    sessions = activity.recent_sessions(scope_uid, since_days=sdays)
    raw_events = activity.recent_activity(scope_uid, since_days=days,
                                          limit=USER_LOG_PAGE_SIZE, offset=0)
    total_events = activity.recent_activity_count(scope_uid, since_days=days)
    events = [_user_log_event_dict(ev, activity.label_for) for ev in raw_events]
    return render_template(
        "watchtower/access.html",
        active_tab="access",
        users=users, selected=selected, show_all=show_all,
        sessions=sessions, events=events,
        days=days, sdays=sdays,
        total_events=total_events,
        page_size=USER_LOG_PAGE_SIZE,
        top_ips=wt.top_failed_login_ips(days=7, limit=20),
        blocked=wt.blocked_ips(active_only=True),
    )


@bp.route("/watchtower/deletes")
@admin_required
def watchtower_deletes():
    """Recycle bin tab — same data and same restore/purge action URLs
    as the legacy /delete-log page so nothing in the form actions has
    to move."""
    from . import trash
    from .models import DeletedFile
    try:
        trash.expire_old()
    except Exception:
        db.session.rollback()
    rows = (DeletedFile.query
            .order_by(DeletedFile.deleted_at.desc())
            .limit(500).all())
    items = []
    now = datetime.utcnow()
    for row in rows:
        seconds_left = max(0, (row.expires_at - now).total_seconds())
        days_left = int((seconds_left + 86399) // 86400) if seconds_left > 0 else 0
        parent_link = None
        if row.parent_type == "library" and row.parent_id:
            lib = db.session.get(Library, row.parent_id)
            if lib:
                parent_link = url_for("main.library_detail", slug=lib.public_slug)
        elif row.parent_type == "meeting" and row.parent_id:
            mt = db.session.get(Meeting, row.parent_id)
            if mt:
                parent_link = url_for("main.meeting_detail", slug=mt.public_slug)
        crumbs = []
        if row.source_type == "reading":
            crumbs.append(("Library", row.parent_label or "(deleted library)", parent_link))
            crumbs.append(("Item", row.title or "(untitled)", None))
        elif row.source_type == "meeting_file":
            import json as _json
            try:
                snap = _json.loads(row.snapshot_json or "{}")
            except (ValueError, TypeError):
                snap = {}
            crumbs.append(("Meeting", row.parent_label or "(deleted meeting)", parent_link))
            cat = snap.get("category") or "documents"
            crumbs.append(("Category", cat.replace("_", " ").title(), None))
            crumbs.append(("File", row.title or "(untitled)", None))
        else:
            crumbs.append(("File browser", row.original_filename or "(unknown file)", None))
        deleter = db.session.get(User, row.deleted_by) if row.deleted_by else None
        items.append({
            "id": row.id,
            "source_type": row.source_type,
            "stored_filename": row.stored_filename,
            "original_filename": row.original_filename,
            "title": row.title,
            "deleted_at": row.deleted_at,
            "deleter": deleter.username if deleter else "(unknown)",
            "expires_at": row.expires_at,
            "days_left": days_left,
            "crumbs": crumbs,
        })
    return render_template("watchtower/deletes.html",
                           active_tab="deletes",
                           items=items, retention_days=trash.RETENTION_DAYS)


@bp.route("/watchtower/requests")
@admin_required
def watchtower_requests():
    """Access-request inbox + active password resets. Action URLs
    (mark handled, archive, delete) still post to the legacy
    /access-requests/<id>/* endpoints so back-compat is automatic."""
    view = (request.args.get("view") or "active").strip().lower()
    if view not in ("active", "archived"):
        view = "active"
    q = AccessRequest.query
    if view == "archived":
        q = q.filter(AccessRequest.is_archived.is_(True))
        items = q.order_by(AccessRequest.archived_at.desc().nullslast(),
                           AccessRequest.created_at.desc()).all()
    else:
        q = q.filter(AccessRequest.is_archived.is_(False))
        items = q.order_by(AccessRequest.status.asc(),
                           AccessRequest.created_at.desc()).all()
    archived_count = AccessRequest.query.filter_by(is_archived=True).count()
    active_count = AccessRequest.query.filter_by(is_archived=False).count()
    pending_resets = []
    recent_resets = []
    if view == "active":
        now = datetime.utcnow()
        live_tokens = (PasswordResetToken.query
                       .filter(PasswordResetToken.used_at.is_(None),
                               PasswordResetToken.expires_at > now)
                       .order_by(PasswordResetToken.created_at.desc()).all())
        seen = {}
        for tok in live_tokens:
            if tok.user_id not in seen:
                seen[tok.user_id] = tok
        for tok in seen.values():
            u = db.session.get(User, tok.user_id)
            if u:
                mins = max(0, int((tok.expires_at - now).total_seconds() // 60))
                pending_resets.append((u, tok, mins))
        cutoff = now - timedelta(days=30)
        all_tokens = (PasswordResetToken.query
                      .filter(PasswordResetToken.created_at >= cutoff)
                      .order_by(PasswordResetToken.created_at.desc()).all())
        for tok in all_tokens:
            u = db.session.get(User, tok.user_id)
            if not u:
                continue
            if tok.used_at is not None:
                status = "used"; effective_at = tok.used_at
            elif tok.expires_at <= now:
                status = "expired"; effective_at = tok.expires_at
            else:
                status = "pending"; effective_at = tok.created_at
            recent_resets.append({
                "kind": "self_service", "username": u.username,
                "email": u.email or "", "status": status,
                "requested_at": tok.created_at,
                "effective_at": effective_at, "actor": u.username,
            })
        from .models import ActivityLog
        admin_resets = (ActivityLog.query
                        .filter(ActivityLog.action == "password.reset.admin",
                                ActivityLog.created_at >= cutoff)
                        .order_by(ActivityLog.created_at.desc())
                        .limit(200).all())
        for ev in admin_resets:
            target = db.session.get(User, ev.entity_id) if ev.entity_id else None
            actor = db.session.get(User, ev.user_id) if ev.user_id else None
            recent_resets.append({
                "kind": "admin",
                "username": target.username if target else f"user #{ev.entity_id}",
                "email": (target.email if target else "") or "",
                "status": "admin_reset",
                "requested_at": ev.created_at,
                "effective_at": ev.created_at,
                "actor": actor.username if actor else "(deleted user)",
                "summary": ev.summary or "",
            })
        recent_resets.sort(key=lambda r: r["requested_at"], reverse=True)
        recent_resets = recent_resets[:100]
    # Which of the displayed requests' IPs are currently blocked? Map
    # ip -> IPBlock row so each row can render Block vs Unblock.
    from .models import IPBlock
    req_ips = {r.ip_address for r in items if r.ip_address}
    blocked_ips = {}
    if req_ips:
        now2 = datetime.utcnow()
        for b in (IPBlock.query.filter(IPBlock.ip.in_(req_ips))
                  .filter(IPBlock.expires_at.is_(None)
                          | (IPBlock.expires_at > now2)).all()):
            blocked_ips[b.ip] = b
    # Accounts whose email matched a request's when it came in.
    from .auth import ROLE_LABELS
    _uids = {r.existing_user_id for r in items if r.existing_user_id}
    existing_users = ({u.id: u for u in User.query.filter(User.id.in_(_uids)).all()}
                      if _uids else {})
    return render_template("watchtower/requests.html",
                           active_tab="requests",
                           items=items, view=view,
                           existing_users=existing_users,
                           role_labels=ROLE_LABELS,
                           archived_count=archived_count,
                           active_count=active_count,
                           pending_resets=pending_resets,
                           recent_resets=recent_resets,
                           blocked_ips=blocked_ips)


def _chart_day_label(day):
    """'2026-09-16' -> 'Sep 16' for a chart's x-axis. Falls back to the
    raw value for anything that isn't an ISO day bucket."""
    try:
        return datetime.strptime(day, "%Y-%m-%d").strftime("%b %d")
    except (TypeError, ValueError):
        return str(day or "")


def _requester_ip():
    """The IP the current request came from, normalised the same way the
    block gate in ``create_app()`` reads it — ProxyFix has already
    rewritten ``remote_addr`` from X-Forwarded-For where trusted. Used to
    recognise an admin's own address so they can't ban themselves by
    accident."""
    return (request.remote_addr or "").strip()


@bp.route("/watchtower/ban-ip", methods=["POST"])
@admin_required
def watchtower_ban_ip():
    """Add (or refresh) an IP block. ``ttl_hours=0`` is permanent.

    When the caller asks for JSON (``Accept: application/json`` — the 404s
    tab's inline Block buttons do), the result comes back as JSON so the
    admin can keep blocking down the IP list without a page reload.
    Otherwise it redirects back as before for the no-JS form path."""
    from . import watchtower as wt, activity
    wants_json = "application/json" in request.headers.get("Accept", "")
    ip = (request.form.get("ip") or "").strip()
    reason = request.form.get("reason") or ""
    try:
        ttl_hours = int(request.form.get("ttl_hours") or 0)
    except (TypeError, ValueError):
        ttl_hours = 0
    if not ip:
        if wants_json:
            return jsonify(ok=False, error="Provide an IP to block."), 400
        flash("Provide an IP to block.", "danger")
        return redirect(url_for("main.watchtower_access"))
    # Guard the admin's own IP. The block gate in create_app() is
    # unconditional — it 403s every inbound request from a blocked IP
    # ahead of routing, with no exemption for signed-in admins — so
    # banning the address you're currently browsing from locks you out
    # of the entire portal with no in-app way back. Every Block surface
    # posts here, so this is the one place that can guarantee the
    # confirmation happened. ``confirm_self`` is what the self-block
    # modal sends once the admin has acknowledged the lockout.
    if ip == _requester_ip() and not request.form.get("confirm_self"):
        msg = (f"Didn't block {ip} — that's the IP you're browsing from "
               "right now. Blocking it would lock you out of TS Pro "
               "entirely. Confirm from the warning dialog if you really "
               "mean to.")
        if wants_json:
            return jsonify(ok=False, error=msg, self_ip=True), 409
        flash(msg, "warning")
        return redirect(_safe_return_url(request.form.get("return_url"),
                                         "main.watchtower_access"))
    # Guard real users: the 404s-tab Block buttons send ``protect_known_users``
    # so we refuse to block an IP a signed-in user was active from in the last
    # 30 days (the button is also greyed there, this is belt-and-suspenders).
    # The Access / overview block forms don't send it, so an admin can still
    # deliberately block such an IP from those surfaces.
    #
    # Exception: the admin's own address, once they've confirmed the
    # self-block warning. That guard exists to stop an admin locking out a
    # real user by accident — but here the admin *is* the recent user on
    # that IP, and they've just acknowledged a dialog that spells out the
    # lockout in full. Leaving it armed would make the confirmation
    # unreachable: your own IP is almost always a recent-login IP.
    _self_confirmed = (ip == _requester_ip() and request.form.get("confirm_self"))
    if request.form.get("protect_known_users") and not _self_confirmed:
        known_user = wt.recent_login_user_for_ip(ip)
        if known_user:
            msg = (f"Didn't block {ip} — {known_user} signed in from this IP "
                   "in the last 30 days, so blocking it could lock out a real "
                   "user. Block it from Watchtower → Access if you're sure.")
            if wants_json:
                return jsonify(ok=False, error=msg, protected=True), 409
            flash(msg, "warning")
            return redirect(_safe_return_url(request.form.get("return_url"),
                                             "main.watchtower_not_found"))
    row = wt.ban_ip(ip, reason, current_user.id,
                    ttl_hours=ttl_hours if ttl_hours > 0 else None)
    if row:
        activity.log("watchtower.ban_ip", entity_type="ip_block",
                     entity_id=row.id,
                     summary=f"Banned {ip}" + (f" ({reason})" if reason else ""))
        if wants_json:
            return jsonify(ok=True, ip=ip)
        flash(f"Blocked {ip}.", "success")
    else:
        if wants_json:
            return jsonify(ok=False, error="Couldn't block — invalid input."), 400
        flash("Couldn't block — invalid input.", "danger")
    return redirect(_safe_return_url(request.form.get("return_url"), "main.watchtower_access"))


@bp.route("/watchtower/rc-abuse/<int:aid>/resolve", methods=["POST"])
@admin_required
def watchtower_rc_abuse_resolve(aid):
    """Mark a flagged Recovery Contacts update/removal request handled so it
    drops off the overview panel and the attention chip."""
    from . import watchtower as wt, activity
    ok = wt.resolve_rc_abuse(aid, current_user.id)
    if ok:
        activity.log("watchtower.rc_abuse_resolve",
                     entity_type="recovery_contact_abuse", entity_id=aid,
                     summary="Resolved a flagged Recovery Contacts request")
        flash("Marked the flagged request as handled.", "success")
    else:
        flash("That flag was already cleared.", "info")
    return redirect(_safe_return_url(request.form.get("return_url"), "main.watchtower"))


@bp.route("/watchtower/unban-ip/<int:bid>", methods=["POST"])
@admin_required
def watchtower_unban_ip(bid):
    from . import watchtower as wt, activity
    from .models import IPBlock
    row = db.session.get(IPBlock, bid)
    ip = row.ip if row else f"#{bid}"
    ok = wt.unban_ip(bid)
    if ok:
        activity.log("watchtower.unban_ip", entity_type="ip_block",
                     entity_id=bid, summary=f"Unblocked {ip}")
        flash(f"Unblocked {ip}.", "success")
    else:
        flash("Block not found.", "danger")
    return redirect(_safe_return_url(request.form.get("return_url"), "main.watchtower_access"))


@bp.route("/watchtower/end-session/<int:sid>", methods=["POST"])
@admin_required
def watchtower_end_session(sid):
    from . import watchtower as wt, activity
    from .models import LoginSession
    s = db.session.get(LoginSession, sid)
    label = (s.user.username if s and s.user else f"session #{sid}")
    ok = wt.end_session(sid, reason="forced")
    if ok:
        activity.log("watchtower.end_session", entity_type="login_session",
                     entity_id=sid,
                     summary=f"Force-ended session for {label}")
        flash(f"Ended session for {label}.", "success")
    else:
        flash("Session not open or not found.", "danger")
    return redirect(_safe_return_url(request.form.get("return_url"), "main.watchtower_access"))


@bp.route("/watchtower/clear-failures", methods=["POST"])
@admin_required
def watchtower_clear_failures():
    from . import watchtower as wt, activity
    ip = (request.form.get("ip") or "").strip()
    n = wt.clear_login_failures(ip)
    if n > 0:
        activity.log("watchtower.clear_failures", entity_type="ip",
                     summary=f"Cleared {n} failed-login records for {ip}")
        flash(f"Cleared {n} failed-login record(s) for {ip}.", "success")
    else:
        flash("No matching records.", "info")
    return redirect(_safe_return_url(request.form.get("return_url"), "main.watchtower_access"))


@bp.route("/api/user-log-events")
@admin_required
def api_user_log_events():
    """Paginated activity-feed slice for the User Log's infinite
    scroll. Returns rendered HTML <li> rows so the markup matches the
    initial server render exactly (shared partial: _ulog_event.html).
    Accepts the same scope params as the page: ``user_id`` (int or
    ``all``), ``days`` (1–365), and ``offset`` (number of rows
    already on screen)."""
    from . import activity
    raw_uid = request.args.get("user_id")
    show_all = raw_uid is None or (raw_uid or "").lower() == "all"
    scope_uid = None
    if not show_all:
        try:
            scope_uid = int(raw_uid)
        except (TypeError, ValueError):
            show_all = True
            scope_uid = None
    try:
        days = max(1, min(365, int(request.args.get("days", 30))))
    except (TypeError, ValueError):
        days = 30
    try:
        offset = max(0, int(request.args.get("offset", 0)))
    except (TypeError, ValueError):
        offset = 0
    raw_events = activity.recent_activity(scope_uid, since_days=days,
                                          limit=USER_LOG_PAGE_SIZE, offset=offset)
    events = [_user_log_event_dict(ev, activity.label_for) for ev in raw_events]
    html_chunks = [render_template("_ulog_event.html", ev=ev, show_all=show_all)
                   for ev in events]
    return jsonify(
        html="".join(html_chunks),
        count=len(events),
        next_offset=offset + len(events),
        has_more=len(events) == USER_LOG_PAGE_SIZE,
    )


# ---- Watchtower Deletes tab actions (restore / purge) -----------------------

@bp.route("/watchtower/deletes/<int:rid>/restore", methods=["POST"])
@admin_required
def watchtower_delete_restore(rid):
    from . import trash, activity
    from .models import DeletedFile
    row = db.session.get(DeletedFile, rid) or abort(404)
    label = row.original_filename or row.title or f"#{row.id}"
    ok, msg = trash.restore(rid)
    if ok:
        activity.log("file.restore", entity_type="deleted_file", entity_id=rid,
                     summary=f"Restored “{label}” — {msg}")
        flash(f"Restored “{label}”. {msg}.", "success")
    else:
        flash(f"Couldn't restore “{label}”: {msg}", "danger")
    return redirect(url_for("main.watchtower_deletes"))


@bp.route("/watchtower/deletes/<int:rid>/purge", methods=["POST"])
@admin_required
def watchtower_delete_purge(rid):
    from . import trash, activity
    from .models import DeletedFile
    row = db.session.get(DeletedFile, rid) or abort(404)
    label = row.original_filename or row.title or f"#{row.id}"
    activity.log("file.purge", entity_type="deleted_file", entity_id=rid,
                 summary=f"Permanently purged “{label}”")
    trash.purge(rid)
    flash(f"Permanently deleted “{label}”.", "success")
    return redirect(url_for("main.watchtower_deletes"))


@bp.route("/watchtower/requests/<int:rid>")
@admin_required
def watchtower_request(rid):
    """One access request on its own page, laid out like a Contact Form
    message, so a long note can be read in full."""
    from .auth import ROLE_LABELS
    from .models import IPBlock
    r = db.session.get(AccessRequest, rid) or abort(404)
    xu = db.session.get(User, r.existing_user_id) if r.existing_user_id else None
    blk = None
    if r.ip_address:
        blk = (IPBlock.query.filter(IPBlock.ip == r.ip_address)
               .filter(IPBlock.expires_at.is_(None)
                       | (IPBlock.expires_at > datetime.utcnow())).first())
    return render_template("watchtower/request.html", active_tab="requests",
                           r=r, xu=xu, blk=blk, role_labels=ROLE_LABELS,
                           view="archived" if r.is_archived else "active")


@bp.route("/watchtower/requests/<int:rid>/handled", methods=["POST"])
@admin_required
def watchtower_request_handled(rid):
    from datetime import datetime
    r = db.session.get(AccessRequest, rid) or abort(404)
    r.status = "handled" if r.status == "pending" else "pending"
    r.handled_at = datetime.utcnow() if r.status == "handled" else None
    db.session.commit()
    from . import activity
    activity.log("access_request.handle", entity_type="access_request", entity_id=r.id,
                 summary=f"Marked request from {r.name} <{r.email}> as {r.status}")
    return redirect(_safe_return_url(request.form.get("return_url"),
                                     "main.watchtower_requests",
                                     view=request.form.get("view") or "active"))


@bp.route("/watchtower/requests/<int:rid>/archive", methods=["POST"])
@admin_required
def watchtower_request_archive(rid):
    """Move a handled request into the archive view. Pending requests
    are auto-flipped to handled at the same time so the archived row
    has a coherent status. Reversible via ``watchtower_request_unarchive``.
    """
    from datetime import datetime
    r = db.session.get(AccessRequest, rid) or abort(404)
    if r.status == "pending":
        r.status = "handled"
        r.handled_at = datetime.utcnow()
    r.is_archived = True
    r.archived_at = datetime.utcnow()
    db.session.commit()
    from . import activity
    activity.log("access_request.archive", entity_type="access_request", entity_id=r.id,
                 summary=f"Archived request from {r.name} <{r.email}>")
    flash("Request archived", "success")
    return redirect(_safe_return_url(request.form.get("return_url"),
                                     "main.watchtower_requests",
                                     view=request.form.get("view") or "active"))


@bp.route("/watchtower/requests/<int:rid>/unarchive", methods=["POST"])
@admin_required
def watchtower_request_unarchive(rid):
    r = db.session.get(AccessRequest, rid) or abort(404)
    r.is_archived = False
    r.archived_at = None
    db.session.commit()
    flash("Request restored from archive", "success")
    return redirect(_safe_return_url(request.form.get("return_url"),
                                     "main.watchtower_requests",
                                     view=request.form.get("view") or "archived"))


@bp.route("/watchtower/requests/<int:rid>/delete", methods=["POST"])
@admin_required
def watchtower_request_delete(rid):
    r = db.session.get(AccessRequest, rid) or abort(404)
    from . import activity
    activity.log("access_request.delete", entity_type="access_request", entity_id=r.id,
                 summary=f"Deleted request from {r.name} <{r.email}>")
    db.session.delete(r)
    db.session.commit()
    flash("Request deleted", "success")
    return redirect(url_for("main.watchtower_requests",
                            view=request.form.get("view") or "active"))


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
    view = request.args.get("view") if request.args.get("view") in ("list", "grid") else (request.cookies.get("view-contact") or "list")
    view = "grid" if view == "grid" else "list"
    q_text = (request.args.get("q") or "").strip()

    base = C.query
    if q_text:
        like = f"%{q_text}%"
        base = base.filter(db.or_(C.name.ilike(like), C.email.ilike(like), C.phone.ilike(like),
                                  C.subject.ilike(like), C.message.ilike(like)))
    show_counts = {k: _contact_delivery_filter(_contact_show_filter(base, k), delivery).count()
                   for k in ("inbox", "unread", "archived")}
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
    resp = current_app.make_response(render_template(
        "contact_form.html", site=s, items=items, show=show, delivery=delivery,
        sort=sort, view=view, q=q_text, show_counts=show_counts,
        delivery_counts=delivery_counts))
    resp.set_cookie("view-contact", view, max_age=60*60*24*365, samesite="Lax")
    resp.set_cookie("view-contact-sort", sort, max_age=60*60*24*365, samesite="Lax")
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
        "contact_message.html", c=sub, mail_ready=bool(s and s.mail_ready()),
        reply_to=_contact_reply_to(s),
        reply_subject=_contact_reply_subject(s, sub),
        reply_greeting=_contact_reply_greeting(sub),
        reply_body=_contact_reply_start(sub))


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
    from .mail import _recipients
    for raw in (getattr(s, "contact_form_to", None), getattr(s, "pic_email", None),
                getattr(s, "access_request_to", None)):
        rcpts = _recipients(raw)
        if rcpts:
            return rcpts[0]
    return current_user.email


def _contact_reply_subject(s, sub):
    if sub.subject:
        return sub.subject if sub.subject.lower().startswith("re:") else f"Re: {sub.subject}"
    site_label = (getattr(s, "frontend_title", None) or "Trusted Servants")
    return f"Re: Your message to {site_label}"


def _send_contact_reply(s, reply):
    """Email ``reply`` to the visitor, quoting their message below it,
    and record the outcome on the row."""
    from .mail import send_mail
    sub = reply.submission
    when = current_app.jinja_env.filters["fmt_site_local"](
        sub.created_at, "%b %-d, %Y at %-I:%M %p %Z")
    quoted = "\n".join("> " + line if line else ">" for line in sub.message.splitlines())
    body = f"{reply.body.rstrip()}\n\nOn {when}, {sub.name} wrote:\n{quoted}\n"
    ok, err = send_mail(s, sub.email, reply.subject, body,
                        reply_to=_contact_reply_to(s),
                        reply_to_name=(getattr(s, "frontend_title", None) or None))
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
    from . import activity
    sub = db.session.get(ContactSubmission, cid) or abort(404)
    s = _get_site_setting()
    back = redirect(url_for("main.contact_message", cid=cid) + "#reply")
    if not (s and s.mail_ready()):
        flash("Email is not set up, so replies can't be sent.", "danger")
        return back
    subject = (request.form.get("subject") or "").strip()[:255] or _contact_reply_subject(s, sub)
    body = (request.form.get("body") or "").replace("\r\n", "\n").strip()[:20000]
    if not body or body in (_contact_reply_greeting(sub).strip(),
                            _contact_reply_start(sub).strip()):
        flash("Write a reply before sending.", "danger")
        return back
    reply = ContactReply(submission_id=sub.id, user_id=current_user.id,
                         sender_name=current_user.name or current_user.username,
                         subject=subject, body=body)
    db.session.add(reply)
    db.session.flush()
    ok = _send_contact_reply(s, reply)
    activity.log("contact_submission.reply",
                 entity_type="contact_submission", entity_id=sub.id,
                 summary=f"Replied to the contact message from {sub.name} <{sub.email}>"
                         + ("" if ok else " (not sent)"))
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
    from . import activity
    activity.log("contact_submission.delete",
                 entity_type="contact_submission", entity_id=sub.id,
                 summary=f"Deleted contact message from {sub.name} <{sub.email}>")
    db.session.delete(sub)
    db.session.commit()
    flash("Message deleted", "success")
    return _contact_back(cid, leave=True)


@bp.route("/contact-form/bulk", methods=["POST"])
@admin_required
def contact_submissions_bulk():
    """Mark read or unread, archive, restore or delete the ticked
    messages."""
    from . import activity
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
            activity.log("contact_submission.delete",
                         entity_type="contact_submission", entity_id=c.id,
                         summary=f"Deleted contact message from {c.name} <{c.email}>")
            db.session.delete(c)
    db.session.commit()
    verb = {"read": "Marked read", "unread": "Marked unread", "archive": "Archived",
            "unarchive": "Restored", "delete": "Deleted"}.get(action)
    if verb and rows:
        flash(f"{verb}: {len(rows)} message{'' if len(rows) == 1 else 's'}.", "success")
    return redirect(_safe_referrer() or url_for("main.contact_form"))


# --- First-run setup wizard ---

WIZARD_STEPS = [
    {"n": 1, "key": "password", "title": "Set a strong admin password",
     "desc": "Before anything else, replace the seeded admin password. This is the only required step."},
    {"n": 2, "key": "pic", "title": "Public Information Chair",
     "desc": "Shown to members in the Need Help popup. Leave blank if your group doesn't have one yet."},
    {"n": 3, "key": "smtp", "title": "Email (SMTP)",
     "desc": "Used for sending access-request notifications and test emails."},
    {"n": 4, "key": "theme", "title": "Light or dark",
     "desc": "How TS Pro admin looks for your account. Follow system matches your device. You can change it later in Settings → Appearance."},
    {"n": 5, "key": "branding", "title": "Branding",
     "desc": "Optional sidebar footer logo shown throughout TS Pro admin."},
    {"n": 6, "key": "turnstile", "title": "Login bot protection",
     "desc": "Optional Cloudflare Turnstile challenge on the login screen."},
]
WIZARD_TOTAL = len(WIZARD_STEPS)


def _validate_password_strength(pw, user):
    from werkzeug.security import check_password_hash
    if len(pw) < 12:
        return "Password must be at least 12 characters long."
    categories = sum([
        any(c.islower() for c in pw),
        any(c.isupper() for c in pw),
        any(c.isdigit() for c in pw),
        any((not c.isalnum()) and (not c.isspace()) for c in pw),
    ])
    if categories < 3:
        return "Include at least 3 of: lowercase letters, uppercase letters, numbers, symbols."
    if pw.lower() in {"admin", "password", "administrator", "changeme", "welcome", "trustedservants"}:
        return "That password is too common — please choose something harder to guess."
    if user and user.password_hash and check_password_hash(user.password_hash, pw):
        return "Please choose a password different from your current one."
    return None


def _wizard_guard():
    """Return a redirect response if the caller cannot enter the wizard, else None."""
    if not current_user.is_authenticated:
        return redirect(url_for("auth.login"))
    if not current_user.is_admin():
        return redirect(url_for("main.index"))
    return None


def _wizard_advance(step):
    if step >= WIZARD_TOTAL:
        site = _get_site_setting()
        site.setup_complete = True
        db.session.commit()
        flash("Setup complete — welcome to Trusted Servants Pro!", "success")
        return redirect(url_for("main.index"))
    return redirect(url_for("main.setup_step", step=step + 1))


@bp.route("/setup")
@login_required
def setup():
    guard = _wizard_guard()
    if guard:
        return guard
    site = _get_site_setting()
    if site.setup_complete:
        return redirect(url_for("main.index"))
    return redirect(url_for("main.setup_step", step=1))


@bp.route("/setup/<int:step>", methods=["GET", "POST"])
@login_required
def setup_step(step):
    guard = _wizard_guard()
    if guard:
        return guard
    site = _get_site_setting()
    if site.setup_complete:
        return redirect(url_for("main.index"))
    if step < 1 or step > WIZARD_TOTAL:
        return redirect(url_for("main.setup_step", step=1))

    error = None
    if request.method == "POST":
        skipped = request.form.get("skip") == "1"
        if step == 1:
            # Password is required; skip is not allowed.
            pw = request.form.get("password", "")
            confirm = request.form.get("password_confirm", "")
            err = _validate_password_strength(pw, current_user)
            if not err and pw != confirm:
                err = "Passwords do not match."
            if err:
                error = err
            else:
                from werkzeug.security import generate_password_hash
                current_user.password_hash = generate_password_hash(pw)
                db.session.commit()
                return _wizard_advance(step)
        elif skipped:
            return _wizard_advance(step)
        elif step == 2:
            site.pic_name = (request.form.get("pic_name") or "").strip() or None
            site.pic_email = (request.form.get("pic_email") or "").strip() or None
            site.pic_phone = (request.form.get("pic_phone") or "").strip() or None
            db.session.commit()
            return _wizard_advance(step)
        elif step == 3:
            site.smtp_host = (request.form.get("smtp_host") or "").strip() or None
            raw_port = (request.form.get("smtp_port") or "").strip()
            try:
                site.smtp_port = int(raw_port) if raw_port else None
            except ValueError:
                error = "SMTP port must be a number."
            if not error:
                site.smtp_username = (request.form.get("smtp_username") or "").strip() or None
                new_pw = (request.form.get("smtp_password") or "").strip()
                if new_pw:
                    site.smtp_password_enc = encrypt(new_pw)
                site.smtp_from_email = (request.form.get("smtp_from_email") or "").strip() or None
                site.smtp_from_name = (request.form.get("smtp_from_name") or "").strip() or None
                sec = (request.form.get("smtp_security") or "starttls").strip()
                site.smtp_security = sec if sec in ("none", "starttls", "ssl") else "starttls"
                db.session.commit()
                return _wizard_advance(step)
        elif step == 4:
            # Theme lives in per-user localStorage; the step 4 client-side JS
            # has already written it. Nothing to persist server-side.
            return _wizard_advance(step)
        elif step == 5:
            uploaded = request.files.get("footer_logo")
            if uploaded and uploaded.filename:
                old = site.footer_logo_filename
                stored, _ = _save_upload(uploaded)
                site.footer_logo_filename = stored
                if old and old != stored:
                    _delete_upload(old)
            w = (request.form.get("footer_logo_width") or "").strip()
            if w.isdigit() and 16 <= int(w) <= 150:
                site.footer_logo_width = int(w)
            link = (request.form.get("footer_logo_url") or "").strip()
            site.footer_logo_url = link or None
            db.session.commit()
            return _wizard_advance(step)
        elif step == 6:
            site.turnstile_site_key = (request.form.get("turnstile_site_key") or "").strip() or None
            new_secret = (request.form.get("turnstile_secret_key") or "").strip()
            if new_secret:
                site.turnstile_secret_key_enc = encrypt(new_secret)
            wants_enabled = request.form.get("turnstile_enabled") == "1"
            site.turnstile_enabled = bool(
                wants_enabled and site.turnstile_site_key and site.turnstile_secret_key_enc
            )
            db.session.commit()
            return _wizard_advance(step)

    meta = WIZARD_STEPS[step - 1]
    return render_template(
        "setup.html",
        step=step, total=WIZARD_TOTAL, steps=WIZARD_STEPS,
        step_title=meta["title"], step_desc=meta["desc"], step_key=meta["key"],
        error=error,
    )


# ============================================================================
# Posts (announcements + events)
# ============================================================================

def _parse_post_dt(value):
    """Parse the HTML5 ``datetime-local`` format the form submits.
    Returns None on empty / invalid input."""
    if not value:
        return None
    s = (value or "").strip()
    if not s:
        return None
    # datetime-local omits seconds: 2026-04-25T18:30
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _fmt_post_dt(dt):
    """Format a stored DateTime back into the value attribute the
    HTML5 ``datetime-local`` input expects."""
    if dt is None:
        return ""
    return dt.strftime("%Y-%m-%dT%H:%M")


def _post_save_wants_json():
    """The post editor's yellow save bar submits through fetch so the
    admin keeps their scroll position and their place in a long form.
    Anything else — a no-JS form post, the top-of-page Publish / Move to
    Drafts buttons — falls back to the flash + redirect path."""
    return request.headers.get("X-Requested-With") == "fetch"


def _post_save_payload(post):
    """What the save bar needs to reconcile the page with the row we just
    wrote, without reloading it. Everything here is something the server
    can change during a save: the slug gets normalised (and may gain a
    -2 suffix), the featured image may be replaced or cleared, and the
    gallery may gain uploads or lose removed tiles.

    Image URLs carry a ``v`` cache-buster because their paths are keyed
    on the post id alone — without it the browser would keep showing the
    image that was there before the save."""
    stamp = int(time.time())
    featured = None
    if post.featured_image_filename:
        featured = url_for("public.post_featured_image", pid=post.id, v=stamp)
    gallery = [
        {"name": fname,
         "url": url_for("public.post_gallery_image", pid=post.id, idx=i,
                        thumb=240, v=stamp)}
        for i, fname in enumerate(post.gallery_filenames or [])
    ]
    return {
        "ok": True,
        "post_id": post.id,
        # ``slug`` is the effective public URL segment; ``slug_field`` is
        # what belongs back in the input (blank when it's title-derived,
        # which is how the form signals "keep deriving").
        "slug": post.public_slug,
        "slug_field": post.slug or "",
        "featured_image": featured,
        "gallery": gallery,
        "flashes": [{"category": c, "message": m}
                    for c, m in get_flashed_messages(with_categories=True)],
    }


def _editor_save_payload(slug, slug_field, image_endpoint=None, **image_args):
    """The story and blog editors' save bar answer: the same keys as
    ``_post_save_payload`` minus the gallery. The featured image URL (from
    ``image_endpoint``, or None when there is no image) carries a ``v``
    cache-buster, since its path is keyed on the row id alone."""
    featured = None
    if image_endpoint:
        featured = url_for(image_endpoint, v=int(time.time()), **image_args)
    return {
        "ok": True,
        "slug": slug,
        "slug_field": slug_field or "",
        "featured_image": featured,
        "flashes": [{"category": c, "message": m}
                    for c, m in get_flashed_messages(with_categories=True)],
    }


def _editor_save_failed():
    """The save bar's answer to a refused save: the flashes, no row."""
    return jsonify({
        "ok": False,
        "flashes": [{"category": c, "message": m}
                    for c, m in get_flashed_messages(with_categories=True)],
    }), 400


def _apply_featured_image(row):
    """Featured image fields shared by the story and blog editors (the
    announcement / event editor does the same inline): remove, then a
    fresh upload (optionally converted to WebP), else a File Browser
    pick. A picked file is shared with the File Browser, so only the
    image it replaces is retired."""
    if request.form.get("clear_featured_image") == "1":
        old = row.featured_image_filename
        row.featured_image_filename = None
        _cleanup_retired_asset(old)
    uploaded = request.files.get("featured_image")
    if uploaded and uploaded.filename:
        if request.form.get("convert_featured_to_webp") == "1":
            uploaded = _to_webp_upload(uploaded)
        old = row.featured_image_filename
        stored, _original = _save_upload(uploaded)
        row.featured_image_filename = stored
        if old and old != stored:
            _cleanup_retired_asset(old)
        return
    picked_raw = (request.form.get("featured_image_media_id") or "").strip()
    if picked_raw.isdigit():
        m = db.session.get(MediaItem, int(picked_raw))
        if m and m.stored_filename:
            old = row.featured_image_filename
            row.featured_image_filename = m.stored_filename
            if old and old != m.stored_filename:
                _cleanup_retired_asset(old)


def _auto_archive_events():
    """Archive any active event whose end (or start, if no end) is
    before today AND any active announcement whose admin-set
    ``announcement_auto_archive_at`` has passed. Drafts are skipped —
    admins can sit on a draft indefinitely without it disappearing
    into the archive. Idempotent — safe to call on every list view.

    Both cutoffs are computed in the site's configured timezone so
    "today" and "now" mean what the admin sees on their wall clock,
    not what the server happens to read in UTC. ``event_ends_at`` and
    ``announcement_auto_archive_at`` are both parsed naive from the
    HTML5 ``datetime-local`` input the admin types into, i.e. stored
    as naive-site-local; comparing them against a naive-site-local
    cutoff keeps the wall-clock semantics intact.

    Two separate cutoffs:
      • Events compare to *midnight today site-local* — events
        ending yesterday-or-earlier (in the fellowship's tz)
        disappear at the start of today.
      • Announcements compare to *now site-local* — admins set the
        auto-archive deadline as a wall-clock time, so the value
        goes live the moment that wall-clock arrives in the
        fellowship's timezone.
    """
    from .timezone import now_local_naive
    site = _get_site_setting()
    now_local = now_local_naive(site)
    event_cutoff = datetime.combine(now_local.date(), datetime.min.time())
    announce_cutoff = now_local
    q = Post.query.filter(
        Post.is_archived.is_(False), Post.is_draft.is_(False),
    )
    changed = False
    for p in q.all():
        # Event arm — keep the legacy behaviour: an event whose end
        # was before midnight today (i.e. ended yesterday or earlier)
        # auto-archives. An event with no end falls back to start.
        if p.is_event:
            ref = p.event_ends_at or p.event_starts_at
            if ref and ref < event_cutoff:
                p.is_archived = True
                changed = True
                continue
        # Announcement arm — only applies when the admin opted in by
        # setting ``announcement_auto_archive_at``. Compared against
        # the site-local wall clock so the cutoff matches what the
        # admin typed into the form input.
        if p.is_announcement and p.announcement_auto_archive_at:
            if p.announcement_auto_archive_at <= announce_cutoff:
                p.is_archived = True
                changed = True
    if changed:
        db.session.commit()


def _post_status_filter(q, show):
    """Narrow a Post query to one of the list's status sections."""
    if show == "archived":
        return q.filter(Post.is_archived.is_(True), Post.is_pending_review.is_(False))
    if show == "drafts":
        return q.filter(Post.is_draft.is_(True), Post.is_archived.is_(False),
                        Post.is_pending_review.is_(False))
    if show == "pending":
        # Holding tank for visitor submissions awaiting admin review.
        return q.filter(Post.is_pending_review.is_(True), Post.is_archived.is_(False))
    return q.filter(Post.is_archived.is_(False), Post.is_draft.is_(False),
                    Post.is_pending_review.is_(False))


def _post_kind_filter(q, kind):
    if kind == "events":
        return q.filter(Post.is_event.is_(True))
    if kind == "announcements":
        return q.filter(Post.is_announcement.is_(True))
    return q


@bp.route("/announcementsevents")
@login_required
def posts():
    _require_posts_enabled()
    _auto_archive_events()
    show = (request.args.get("show") or "active").strip()
    if show not in ("active", "drafts", "pending", "archived"):
        show = "active"
    kind = (request.args.get("kind") or "all").strip()
    if kind not in ("all", "announcements", "events"):
        kind = "all"
    q_text = (request.args.get("q") or "").strip()
    view = request.args.get("view") or request.cookies.get("view-posts") or "list"
    view = "grid" if view == "grid" else "list"
    # Sort resolution order: explicit ?sort= wins, then the user's
    # remembered cookie, then the per-tab default: newest posted first,
    # or on the pending tab the freshest submission. A sort the route
    # doesn't recognise drops to the default.
    sort = (request.args.get("sort")
            or (None if show == "pending" else request.cookies.get("view-posts-sort"))
            or "").strip()
    try:
        page = max(1, int(request.args.get("page") or 1))
    except (TypeError, ValueError):
        page = 1
    per_page = 100

    def searched(q):
        if not q_text:
            return q
        like = f"%{q_text}%"
        return q.filter(db.or_(Post.title.ilike(like), Post.summary.ilike(like),
                               Post.location_name.ilike(like)))
    # Each filter's counts take the other filters as they stand.
    status_counts = {s: searched(_post_kind_filter(_post_status_filter(Post.query, s), kind)).count()
                     for s in ("active", "drafts", "pending", "archived")}
    kind_counts = {k: searched(_post_kind_filter(_post_status_filter(Post.query, show), k)).count()
                   for k in ("all", "announcements", "events")}
    q = searched(_post_kind_filter(_post_status_filter(Post.query, show), kind))

    default_sort = "submitted_desc" if show == "pending" else "posted_desc"
    if sort not in ("event_asc", "event_desc",
                    "title_asc", "title_desc",
                    "updated_asc", "updated_desc",
                    "submitted_asc", "submitted_desc",
                    "posted_asc", "posted_desc",
                    "type_asc", "type_desc"):
        sort = default_sort
    if sort.startswith("submitted") and show != "pending":
        sort = default_sort
    if sort == "event_asc":
        q = q.order_by(Post.event_starts_at.asc().nulls_last(),
                       Post.updated_at.desc())
    elif sort == "event_desc":
        q = q.order_by(Post.event_starts_at.desc().nulls_last(),
                       Post.updated_at.desc())
    elif sort == "title_asc":
        q = q.order_by(Post.title.asc())
    elif sort == "title_desc":
        q = q.order_by(Post.title.desc())
    elif sort == "updated_asc":
        q = q.order_by(Post.updated_at.asc())
    elif sort == "updated_desc":
        q = q.order_by(Post.updated_at.desc())
    elif sort == "submitted_asc":
        q = q.order_by(Post.submitted_at.asc().nulls_last(),
                       Post.updated_at.asc())
    elif sort == "submitted_desc":
        q = q.order_by(Post.submitted_at.desc().nulls_last(),
                       Post.updated_at.desc())
    elif sort == "posted_asc":
        # `published_at` falls back to `created_at` for legacy rows
        # via COALESCE so the order is sensible when most rows have
        # NULL in the new column.
        q = q.order_by(db.func.coalesce(Post.published_at, Post.created_at).asc())
    elif sort == "posted_desc":
        q = q.order_by(db.func.coalesce(Post.published_at, Post.created_at).desc())
    elif sort == "type_asc":
        q = q.order_by(Post.is_event.asc(), Post.is_announcement.asc(),
                       Post.event_starts_at.desc().nulls_last())
    elif sort == "type_desc":
        q = q.order_by(Post.is_event.desc(), Post.is_announcement.desc(),
                       Post.event_starts_at.desc().nulls_last())
    total = status_counts[show] if kind == "all" else kind_counts[kind]
    total_pages = max(1, (total + per_page - 1) // per_page)
    if page > total_pages:
        page = total_pages
    items = q.offset((page - 1) * per_page).limit(per_page).all()
    from .timezone import now_local_naive as _now_local
    resp = current_app.make_response(
        render_template("posts.html", posts=items, show=show, kind=kind,
                        sort=sort, default_sort=default_sort, page=page, per_page=per_page,
                        total=total, total_pages=total_pages, q=q_text, view=view,
                        status_counts=status_counts, kind_counts=kind_counts,
                        now_local=_now_local(_get_site_setting())))
    resp.set_cookie("view-posts", view, max_age=60*60*24*365, samesite="Lax")
    # Remember the user's chosen sort so the next visit lands on
    # the same order. Skip persistence on the pending tab — its
    # ``submitted_desc`` default is contextual to that view and
    # shouldn't bleed onto the regular tabs.
    if show != "pending":
        resp.set_cookie("view-posts-sort", sort,
                        max_age=60*60*24*365, samesite="Lax")
    return resp


@bp.route("/announcementsevents/new")
@login_required
def post_new():
    _require_posts_enabled()
    from .event_tokens import catalog
    return render_template("post_edit.html", post=None, event_tag_groups=catalog())


@bp.route("/announcementsevents/<int:pid>")
@login_required
def post_edit(pid):
    _require_posts_enabled()
    from .event_tokens import catalog
    post = db.session.get(Post, pid) or abort(404)
    # Visitor-submitted posts arrive with published_at NULL, so the
    # "Posted on" input would fall back to display_posted → created_at,
    # which is stamped UTC and reads hours in the future in site-local
    # terms. Saving that value back schedules the post into the future
    # and it silently stays hidden from the public site. Prefill the
    # field with site-local "now" (the moment the admin opened the
    # editor) instead, so approving + posting goes live immediately.
    # Drafts get the same: a duplicate has no published_at either, and
    # an older draft's stamp would publish it back-dated. A date the
    # admin set by hand is kept, as is a future one (a schedule set
    # before the manual flag existed).
    posted_prefill = None
    if post.is_pending_review or post.is_draft:
        from .timezone import now_local_naive
        _now = now_local_naive(_get_site_setting())
        if not (post.published_at
                and (post.published_at_manual or post.published_at > _now)):
            posted_prefill = _now
    # A duplicated draft warns before it's saved / published with an
    # event date that's already passed (see the past-event modal in
    # post_edit.html). The page needs the source's title for the copy
    # and site-local "now" to compare against — the browser clock may
    # sit in a different timezone than the stored naive datetimes.
    duplicate_source = None
    site_now_local = None
    if post.is_draft and post.duplicated_from_id:
        from .timezone import now_local_naive
        duplicate_source = db.session.get(Post, post.duplicated_from_id)
        site_now_local = now_local_naive(_get_site_setting())
    # Palette examples resolve against this post's own event window
    # when it has one, so the admin previews their real dates.
    return render_template("post_edit.html", post=post,
                           posted_prefill=posted_prefill,
                           duplicate_source=duplicate_source,
                           site_now_local=site_now_local,
                           event_tag_groups=catalog(post.event_starts_at,
                                                    post.event_ends_at))


@bp.route("/announcementsevents/tag-preview")
@login_required
def post_event_tag_preview():
    """Live examples for the editor's event-tag palette.

    Takes the Starts / Ends values the admin currently has typed
    (``datetime-local`` strings) and returns the same catalog the page
    was rendered with, re-resolved. Keeps the formatting rules in
    ``app/event_tokens.py`` rather than duplicating them in JS."""
    _require_posts_enabled()
    from .event_tokens import catalog

    def _parse(raw):
        raw = (raw or "").strip()
        if not raw:
            return None
        for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"):
            try:
                return datetime.strptime(raw, fmt)
            except ValueError:
                continue
        return None

    start = _parse(request.args.get("start"))
    end = _parse(request.args.get("end"))
    examples = {t["tag"]: t["example"]
                for g in catalog(start, end) for t in g["tags"]}
    return jsonify({"ok": True, "sample": start is None, "examples": examples})


@bp.route("/announcementsevents/save", methods=["POST"])
@login_required
def post_save():
    _require_posts_enabled()
    """Create or update a post. The ``post_id`` hidden field decides
    which path: empty/absent → create, set → update. The same form
    template renders both paths."""
    pid_raw = (request.form.get("post_id") or "").strip()
    if pid_raw:
        post = db.session.get(Post, int(pid_raw)) or abort(404)
        creating = False
    else:
        post = Post(created_by=getattr(current_user, "id", None))
        creating = True

    # Capture the previous public slug + title + public-status before
    # mutating any of them. The previous slug is needed to log a
    # redirect when it changes; the previous title gates whether we
    # re-derive the slug from scratch on this save (see comment
    # below); the previous public status gates whether we log a
    # redirect at all — drafts and pending submissions never had a
    # publicly-known URL, so renaming their slug shouldn't pollute the
    # `EntitySlugHistory` table.
    _prev_public_slug = post.public_slug if not creating else None
    _prev_title = post.title if not creating else None
    _was_public = (not creating) and (not post.is_draft) and (not post.is_pending_review)

    title = (request.form.get("title") or "").strip()[:255]
    if not title:
        flash("Title is required", "danger")
        if _post_save_wants_json():
            return jsonify({
                "ok": False,
                "flashes": [{"category": c, "message": m}
                            for c, m in get_flashed_messages(with_categories=True)],
            }), 400
        return redirect(_safe_referrer() or url_for("main.post_new"))
    from .phone import is_phone, PHONE_HINT
    if not is_phone(request.form.get("contact_phone")):
        flash("Contact phone: " + PHONE_HINT, "danger")
        if _post_save_wants_json():
            return jsonify({
                "ok": False,
                "flashes": [{"category": c, "message": m}
                            for c, m in get_flashed_messages(with_categories=True)],
            }), 400
        return redirect(_safe_referrer() or url_for("main.post_new"))
    post.title = title

    # Slug edits are gated to admins + frontend editors; all other users'
    # slug field is silently ignored.
    explicit_slug = None
    if current_user.is_authenticated and current_user.can_edit_frontend():
        explicit_slug = _normalize_slug(request.form.get("slug"))

    # Slug resolution:
    #   • Editor gave an explicit slug AND the post has no public URL yet
    #     (draft, pending-review, or being created) — honor it verbatim
    #     (uniqueness-swept). The admin is crafting the final URL before it
    #     goes live, so it publishes with exactly that URL and never needs
    #     an after-the-fact rename/redirect. Also honored when the title
    #     didn't change on a public post (a deliberate URL rename).
    #   • Title CHANGED on an already-public post (no honored slug) — re-
    #     derive from the new title so the public URL tracks it (the input
    #     is pre-populated from the DB, so without this the stale slug would
    #     win). Renaming a live post logs a redirect further down.
    #   • Otherwise fall back to the title-derived slug.
    title_slug = _normalize_slug(post.title)
    title_changed = creating or (_prev_title != title)
    if explicit_slug and (not _was_public or not title_changed):
        unique = _unique_post_slug(explicit_slug,
                                   exclude_id=post.id if not creating else None)
        post.slug = unique
        if explicit_slug != unique:
            flash(f"URL already taken — saved as “{unique}”.", "info")
    elif title_changed:
        unique = _unique_post_slug(title_slug,
                                   exclude_id=post.id if not creating else None)
        post.slug = None if unique == title_slug else unique
        # Surface the suffix when the auto-derive had to disambiguate
        # so the editor isn't surprised the public URL gained a `-2`.
        if unique and unique != title_slug:
            flash(f"URL auto-derived to “{unique}” to avoid collision with another post.", "info")
    else:
        unique = _unique_post_slug(title_slug,
                                   exclude_id=post.id if not creating else None)
        post.slug = None if unique == title_slug else unique
    post.summary = (request.form.get("summary") or "").strip() or None
    post.body = (request.form.get("body") or "").strip() or None

    post.is_announcement = request.form.get("is_announcement") == "1"
    post.is_event = request.form.get("is_event") == "1"

    post.event_starts_at = _parse_post_dt(request.form.get("event_starts_at"))
    post.event_ends_at = _parse_post_dt(request.form.get("event_ends_at"))
    # Announcement-only auto-archive deadline. Only honored when the
    # post is tagged as an announcement AND the admin enabled the
    # toggle. Otherwise the column is wiped so a post that loses its
    # announcement tag doesn't keep ticking toward a stale deadline.
    if (post.is_announcement
            and request.form.get("announcement_auto_archive_enabled") == "1"):
        post.announcement_auto_archive_at = _parse_post_dt(
            request.form.get("announcement_auto_archive_at"))
    else:
        post.announcement_auto_archive_at = None
    # Posted-on timestamp — admin-controllable so a post can be back-
    # or forward-dated. Only overwrite when the form submitted a value;
    # blank input keeps whatever's already on the row (or NULL on a
    # fresh post, which the post-create branch defaults to "now").
    if "published_at" in request.form:
        parsed_pub = _parse_post_dt(request.form.get("published_at"))
        post.published_at = parsed_pub
        # The editor sends "1" when the admin set the date by hand and
        # "0" after Today; nothing else leaves the flag as it was.
        _pub_set = request.form.get("published_at_set")
        if _pub_set == "1":
            post.published_at_manual = parsed_pub is not None
        elif _pub_set == "0":
            post.published_at_manual = False
    # Public-visibility override — its own axis, independent of the
    # draft / archived lifecycle (see Post.public_visibility). Only
    # written when the form actually carried the field, so the flows
    # that POST a partial form (public submissions) leave it alone.
    if "public_visibility" in request.form:
        _vis = (request.form.get("public_visibility") or "").strip().lower()
        valid = {key for key, _label in Post.VISIBILITY_CHOICES}
        post.public_visibility = _vis if _vis in valid else "auto"

    post.is_online = request.form.get("is_online") == "1"
    post.location_name = (request.form.get("location_name") or "").strip()[:255] or None
    post.location_address = (request.form.get("location_address") or "").strip() or None
    from .safeurl import sanitize_url
    post.google_maps_url = sanitize_url(request.form.get("google_maps_url"))

    # Multi-row Links section. Each row submits as parallel
    # ``link_url[]``, ``link_label[]``, plus an indexed
    # ``link_new_tab_<idx>`` checkbox (HTML checkboxes that aren't
    # ticked simply don't post — using indices lets the server keep
    # row-to-checkbox alignment even when some checkboxes are off).
    # Empty URL rows are dropped so a removed/blank entry doesn't
    # produce an orphan link.
    import json as _json
    _urls = request.form.getlist("link_url")
    _labels = request.form.getlist("link_label")
    _styles = request.form.getlist("link_style")
    _links = []
    for i, raw_url in enumerate(_urls):
        # Links render as raw href on the public event page — drop unsafe
        # schemes (javascript:/data:) rather than storing them.
        url = sanitize_url(raw_url)
        if not url:
            continue
        label = (_labels[i] if i < len(_labels) else "").strip()[:120] or None
        new_tab = (request.form.get(f"link_new_tab_{i}") == "1")
        # Button style — defaults to primary so links typed without
        # touching the dropdown still render as a solid CTA.
        style = (_styles[i] if i < len(_styles) else "").strip().lower()
        if style not in ("primary", "secondary"):
            style = "primary"
        _links.append({"url": url, "label": label,
                       "new_tab": new_tab, "style": style})
    post.links_json = _json.dumps(_links) if _links else None
    # Keep the legacy single-pair columns in sync with the first
    # link so import scripts + older code paths still surface
    # *something* sensible. Set to NULL when there are no links so
    # the legacy fallback inside ``event_links`` doesn't resurrect a
    # stale single link after the admin clears the list.
    if _links:
        post.website_url = _links[0]["url"]
        post.website_label = _links[0]["label"]
    else:
        post.website_url = None
        post.website_label = None

    post.zoom_meeting_id = (request.form.get("zoom_meeting_id") or "").strip()[:64] or None
    post.zoom_passcode = (request.form.get("zoom_passcode") or "").strip()[:128] or None
    post.zoom_url = sanitize_url(request.form.get("zoom_url"))

    post.contact_name = (request.form.get("contact_name") or "").strip()[:120] or None
    post.contact_phone = (request.form.get("contact_phone") or "").strip()[:64] or None
    post.contact_email = (request.form.get("contact_email") or "").strip()[:255] or None

    # Featured image — same upload/clear semantics as the OG image,
    # plus a File-Browser pick that resolves a posted ``MediaItem.id``
    # back to its stored filename. Priority order:
    #   1. Explicit "Remove current image" checkbox wins (clear intent).
    #   2. New upload — admin attached a fresh file.
    #   3. File Browser pick — admin selected an existing media row.
    if request.form.get("clear_featured_image") == "1":
        old = post.featured_image_filename
        post.featured_image_filename = None
        _cleanup_retired_asset(old)
    uploaded = request.files.get("featured_image")
    if uploaded and uploaded.filename:
        # Optional "Auto convert to WebP" — transcode the upload before
        # storing so the featured image lands as .webp regardless of the
        # source format. No-op for SVG / already-webp / decode failures.
        if request.form.get("convert_featured_to_webp") == "1":
            uploaded = _to_webp_upload(uploaded)
        old = post.featured_image_filename
        stored, _original = _save_upload(uploaded)
        post.featured_image_filename = stored
        if old and old != stored:
            _cleanup_retired_asset(old)
    else:
        picked_raw = (request.form.get("featured_image_media_id") or "").strip()
        if picked_raw.isdigit():
            m = db.session.get(MediaItem, int(picked_raw))
            if m and m.stored_filename:
                old = post.featured_image_filename
                post.featured_image_filename = m.stored_filename
                # The picked file lives in MediaItem and is shared with
                # other rows — never clean it up here. Only retire the
                # *previous* asset if it isn't the freshly-picked one.
                if old and old != m.stored_filename:
                    _cleanup_retired_asset(old)

    # Gallery — up to 6 images. The editor submits three parallel
    # streams:
    #   gallery_existing[] — stored filenames to keep, in the
    #                        admin's chosen order (drag-reordered).
    #   gallery_upload[]   — new file uploads to append.
    #   gallery_media_id[] — MediaItem ids picked from the File
    #                        Browser modal to append.
    # We rebuild the gallery list from scratch every save: the
    # admin's "existing" list represents the kept-after-edits state,
    # so anything removed from it goes through ``_cleanup_retired_
    # asset`` to retire orphaned files. Hard cap at 10 enforced both
    # server-side here and by the client UI.
    import json as _gjson
    prev_gallery = set(post.gallery_filenames)
    kept_existing = []
    for raw in request.form.getlist("gallery_existing"):
        name = (raw or "").strip()
        if not name:
            continue
        if name in prev_gallery and name not in kept_existing:
            kept_existing.append(name)
    new_files = []
    for upload in request.files.getlist("gallery_upload"):
        if not upload or not upload.filename:
            continue
        if len(kept_existing) + len(new_files) >= 6:
            break
        try:
            stored, _orig = _save_upload(upload)
        except Exception:  # noqa: BLE001
            continue
        new_files.append(stored)
    picked_files = []
    for raw in request.form.getlist("gallery_media_id"):
        token = (raw or "").strip()
        if not token.isdigit():
            continue
        if len(kept_existing) + len(new_files) + len(picked_files) >= 6:
            break
        m = db.session.get(MediaItem, int(token))
        if m and m.stored_filename:
            picked_files.append(m.stored_filename)
    new_gallery = kept_existing + new_files + picked_files
    new_gallery = new_gallery[:6]
    # Retire removed images — anything that was in the prior list
    # but isn't in the new list. ``_cleanup_retired_asset`` is
    # reference-counted so shared images survive automatically.
    for stale in prev_gallery - set(new_gallery):
        _cleanup_retired_asset(stale)
    post.gallery_json = _gjson.dumps(new_gallery) if new_gallery else None

    # Draft/publish state — submit-button name="action" carries the
    # admin's intent. Values: "draft" (force is_draft=True), "publish"
    # (force is_draft=False), or absent (preserve current state for
    # edits; default to active for new posts).
    _was_draft = (not creating) and post.is_draft
    action = (request.form.get("action") or "").strip()
    # Approve buttons on a pending submission save the edited fields
    # above and take the post out of review in the same request.
    approved = (action in ("approve-draft", "approve-publish")
                and not creating and post.is_pending_review)
    if approved:
        post.is_pending_review = False
        _was_draft = True
        action = "publish" if action == "approve-publish" else "draft"
    if action == "draft":
        post.is_draft = True
    elif action == "publish":
        post.is_draft = False
    elif creating:
        post.is_draft = False  # default: new posts are active

    # Draft → publish transition stamps `published_at` with the current
    # site-local datetime (naive — matches how form-entered values are
    # parsed by `_parse_post_dt` and how the display layer reads the
    # column), overriding whatever the admin had keyed into the form.
    # Matches the dedicated `post_publish` route's behaviour so the
    # "Published on …" line resets to "now" whether the admin clicked
    # the inline Publish button or the form's Publish submit. Stays
    # no-op when the post was already published or when the admin
    # saved without flipping draft status.
    from .timezone import now_local_naive as _now_local
    _site = _get_site_setting()
    if _was_draft and action == "publish":
        # Normally publishing a draft resets "Published on" to now. But if the
        # admin set a *future* date they're scheduling the post — keep their
        # chosen moment; the public frontend hides it until then (see
        # frontend._post_live_clause), and it appears automatically. A past
        # date set by hand is a back-date and is kept too.
        _nowl = _now_local(_site)
        if post.published_at is None or (post.published_at <= _nowl
                                         and not post.published_at_manual):
            post.published_at = _nowl

    # Default published_at on first save when the admin didn't set
    # one — keeps every row sortable by posted date without forcing
    # the form to require it. Uses the same site-local-naive
    # convention so the auto-stamped value displays at the right
    # wall-clock time without a tz conversion at the display layer.
    if creating and post.published_at is None:
        post.published_at = _now_local(_site)

    if creating:
        db.session.add(post)
    else:
        # Log a redirect row whenever the public slug changed AND the
        # post was already publicly addressable on the way in. Drafts
        # and pending-review submissions have no public URL, so slug
        # edits inside those states don't need a redirect entry — the
        # admin can rename freely without polluting EntitySlugHistory.
        if (_was_public
                and _prev_public_slug
                and _prev_public_slug != post.public_slug):
            _record_slug_change("post", post.id, _prev_public_slug, post.public_slug)
    db.session.commit()
    # Date tags with nothing to resolve against render as blank text on
    # the public site, which reads as a typo rather than a missing
    # date. Warn instead of failing the save — the admin may be
    # drafting the copy before the date is settled.
    from .event_tokens import has_tokens
    if (not post.event_starts_at
            and (has_tokens(post.summary_raw) or has_tokens(post.body_raw))):
        flash("This post uses event date tags but has no event start date yet — "
              "they'll render as blank until you set Starts.", "warning")
    from . import activity
    activity.log("post.create" if creating else "post.update",
                 entity_type="post", entity_id=post.id,
                 summary=(f"Created post “{post.title}”" if creating
                          else f"Updated post “{post.title}”"))
    if creating:
        flash(("Draft saved: " + post.title) if post.is_draft else ("Published: " + post.title), "success")
        target = url_for("main.posts", show=("drafts" if post.is_draft else "active"))
        if _post_save_wants_json():
            # The save bar only renders on existing posts, so this path is
            # defensive — hand the caller the redirect rather than leaving
            # a brand-new post stranded on a stale "new post" form.
            payload = _post_save_payload(post)
            payload["redirect"] = target
            return jsonify(payload)
        return redirect(target)
    if approved:
        flash("Submission approved and published" if not post.is_draft
              else "Submission moved to drafts for further editing", "success")
    else:
        flash("Post saved", "success")
    if _post_save_wants_json():
        return jsonify(_post_save_payload(post))
    return redirect(url_for("main.post_edit", pid=post.id))


@bp.route("/announcementsevents/<int:pid>/publish", methods=["POST"])
@login_required
def post_publish(pid):
    """Transition a draft to active. Stamps `published_at` with the
    current site-local datetime whenever the post was actually a draft
    on the way in — that's when "Published on …" should reset to "now",
    unless the admin set the date by hand in the editor (a back-date or
    a schedule), which is kept. No-op (no timestamp bump) if the post
    was already published."""
    _require_posts_enabled()
    post = db.session.get(Post, pid) or abort(404)
    if post.is_draft and not (post.published_at and post.published_at_manual):
        from .timezone import now_local_naive as _now_local
        post.published_at = _now_local(_get_site_setting())
    post.is_draft = False
    db.session.commit()
    flash("Published", "success")
    return redirect(_safe_referrer() or url_for("main.posts"))


@bp.route("/announcementsevents/<int:pid>/unpublish", methods=["POST"])
@login_required
def post_unpublish(pid):
    """Move a published post back to drafts. No-op if already a draft."""
    _require_posts_enabled()
    post = db.session.get(Post, pid) or abort(404)
    post.is_draft = True
    db.session.commit()
    flash("Moved to drafts", "success")
    return redirect(_safe_referrer() or url_for("main.posts", show="drafts"))


@bp.route("/announcementsevents/<int:pid>/archive", methods=["POST"])
@login_required
def post_archive(pid):
    _require_posts_enabled()
    post = db.session.get(Post, pid) or abort(404)
    post.is_archived = True
    db.session.commit()
    flash("Archived", "success")
    return redirect(_safe_referrer() or url_for("main.posts"))


@bp.route("/announcementsevents/<int:pid>/unarchive", methods=["POST"])
@login_required
def post_unarchive(pid):
    _require_posts_enabled()
    post = db.session.get(Post, pid) or abort(404)
    post.is_archived = False
    db.session.commit()
    flash("Restored", "success")
    return redirect(_safe_referrer() or url_for("main.posts"))


@bp.route("/announcementsevents/<int:pid>/delete", methods=["POST"])
@login_required
def post_delete(pid):
    _require_posts_enabled()
    post = db.session.get(Post, pid) or abort(404)
    from . import activity
    activity.log("post.delete", entity_type="post", entity_id=post.id,
                 summary=f"Deleted post “{post.title}”")
    # Clear the featured-image reference BEFORE the cleanup check so the
    # post being deleted doesn't count itself as a referrer. If another
    # post (e.g. one created by Duplicate) still points at the same
    # stored filename, the helper sees it and keeps the file.
    old_image = post.featured_image_filename
    old_gallery = list(post.gallery_filenames)
    # Snapshot inline /pub/ image stored filenames BEFORE the delete so
    # we still have the body text to scan. The cleanup helper runs
    # AFTER commit so its reference-count scan doesn't still see this
    # row's body holding the same /pub/<filename>.
    body_inline_stored = _collect_body_inline_stored(post.body)
    post.featured_image_filename = None
    post.gallery_json = None
    if old_image:
        _cleanup_retired_asset(old_image)
    db.session.delete(post)
    db.session.commit()
    for s in body_inline_stored:
        _cleanup_retired_asset(s)
    # Retire each gallery image. Reference-counted so shared
    # images still in another post's gallery survive automatically.
    for g in old_gallery:
        _cleanup_retired_asset(g)
    flash("Post deleted", "success")
    return redirect(url_for("main.posts"))


@bp.route("/announcementsevents/bulk", methods=["POST"])
@login_required
def post_bulk():
    """Apply a single state change to many posts at once. Form fields:

      action  — one of archive | unarchive | draft | publish | delete
      ids     — repeated ``ids`` field, one per checked row

    Posts whose ids don't resolve are silently skipped so a stale form
    (e.g. someone deleted a post in another tab) doesn't error out the
    whole batch. Image cleanup runs once for delete actions, after the
    rows are removed, so a duplicate sharing the same stored file
    keeps the asset alive."""
    _require_posts_enabled()
    action = (request.form.get("action") or "").strip().lower()
    if action not in ("archive", "unarchive", "draft", "publish", "delete"):
        flash("Unknown bulk action", "danger")
        return redirect(_safe_referrer() or url_for("main.posts"))

    raw_ids = request.form.getlist("ids")
    pids = []
    for v in raw_ids:
        try:
            pids.append(int(v))
        except (TypeError, ValueError):
            continue
    if not pids:
        flash("No posts selected", "warning")
        return redirect(_safe_referrer() or url_for("main.posts"))

    rows = Post.query.filter(Post.id.in_(pids)).all()
    if not rows:
        flash("No posts matched the selection", "warning")
        return redirect(_safe_referrer() or url_for("main.posts"))

    from . import activity
    n = len(rows)
    label = {"archive": "archived", "unarchive": "restored",
             "draft": "moved to drafts", "publish": "published",
             "delete": "deleted"}[action]

    if action == "delete":
        # Delete: clear image refs first so the cleanup helper sees the
        # post is no longer pointing at the stored file before it
        # checks for residual referrers. Cleanup runs after commit so
        # one delete doesn't strand the asset on the filesystem when a
        # sibling row in the same batch shares the file.
        retired_assets = []
        retired_inline = []
        for p in rows:
            if p.featured_image_filename:
                retired_assets.append(p.featured_image_filename)
                p.featured_image_filename = None
            # Inline /pub/ images in the post body. Snapshot before
            # delete so the post-commit cleanup pass sees the same
            # files; per-batch dedupe happens inside the helper via
            # the body LIKE-scan on sibling rows still in flight.
            retired_inline.extend(_collect_body_inline_stored(p.body))
        for p in rows:
            db.session.delete(p)
        db.session.commit()
        for asset in retired_assets:
            _cleanup_retired_asset(asset)
        for asset in retired_inline:
            _cleanup_retired_asset(asset)
    else:
        for p in rows:
            if action == "archive":
                p.is_archived = True
            elif action == "unarchive":
                p.is_archived = False
            elif action == "draft":
                p.is_draft = True
            elif action == "publish":
                p.is_draft = False
                p.is_archived = False
                p.is_pending_review = False
        db.session.commit()

    activity.log(f"post.bulk_{action}", entity_type="post",
                 summary=f"Bulk {label} {n} post{'s' if n != 1 else ''}")
    flash(f"{n} post{'s' if n != 1 else ''} {label}", "success")
    return redirect(_safe_referrer() or url_for("main.posts"))


@bp.route("/announcementsevents/<int:pid>/duplicate", methods=["POST"])
@login_required
def post_duplicate(pid):
    """Clone a post into a Draft. Title gets a "(copy)" suffix; the
    duplicate is always un-archived AND a draft so the admin can re-
    tune dates and click Publish when ready, without the copy showing
    up on the public site or in the active list. The featured-image
    filename is shared (uploads are content-addressed, so two rows
    pointing at the same stored file is fine and the cleanup helper
    sees the reference)."""
    _require_posts_enabled()
    src = db.session.get(Post, pid) or abort(404)
    copy = Post(
        title=(src.title or "Untitled")[:240] + " (copy)",
        # Raw text so any {event_date} tags stay live on the copy
        # instead of freezing at the source post's dates.
        summary=src.summary_raw,
        body=src.body_raw,
        featured_image_filename=src.featured_image_filename,
        is_announcement=src.is_announcement,
        is_event=src.is_event,
        event_starts_at=src.event_starts_at,
        event_ends_at=src.event_ends_at,
        is_online=src.is_online,
        location_name=src.location_name,
        location_address=src.location_address,
        google_maps_url=src.google_maps_url,
        website_url=src.website_url,
        website_label=src.website_label,
        zoom_meeting_id=src.zoom_meeting_id,
        zoom_passcode=src.zoom_passcode,
        zoom_url=src.zoom_url,
        contact_name=src.contact_name,
        contact_phone=src.contact_phone,
        contact_email=src.contact_email,
        is_draft=True,
        is_archived=False,
        # Deliberately NOT copied: a source post forced public would
        # otherwise drag its copy onto the public site the moment it's
        # created, defeating the "duplicate lands in Drafts" contract.
        public_visibility="auto",
        created_by=getattr(current_user, "id", None),
        duplicated_from_id=src.id,
    )
    db.session.add(copy)
    db.session.commit()
    flash(f"Draft created: {copy.title}", "success")
    return redirect(url_for("main.posts", show="drafts"))


# Back-compat redirects: existing bookmarks / external links to
# /tspro/posts and /tspro/posts/<rest> 301 to the new
# /tspro/announcementsevents location. Query string is preserved.
@bp.route("/posts", defaults={"rest": ""})
@bp.route("/posts/<path:rest>")
def posts_legacy_redirect(rest):
    qs = ("?" + request.query_string.decode("utf-8")) if request.query_string else ""
    target = url_for("main.posts") + (("/" + rest) if rest else "") + qs
    return redirect(target, code=301)


def _public_image_visible(obj):
    """Anonymous visitors may only fetch images belonging to content
    that is actually live on the public site — draft, pending-review,
    and archived items would otherwise be enumerable by walking the
    integer ids of these image routes. Signed-in portal users bypass
    (admins/editors preview pending items in the review UIs).

    Rows that publish their own ``is_publicly_visible`` rule (Post) are
    asked directly, so the answer always matches what the public site
    actually renders. That matters for posts specifically: archiving a
    post moves it to the public /archive rather than hiding it, so the
    blanket is_archived test below used to 404 the featured image of
    every archived post — a broken image on a page the public can read.
    Stories / blog posts have no public archive, so they keep the
    is_archived rule."""
    if getattr(current_user, "is_authenticated", False):
        return True
    own_rule = getattr(obj, "is_publicly_visible", None)
    if own_rule is not None:
        return bool(own_rule)
    return not (getattr(obj, "is_draft", False)
                or getattr(obj, "is_archived", False)
                or getattr(obj, "is_pending_review", False))


@public_bp.route("/post-image/<int:pid>")
def post_featured_image(pid):
    """Serve a post's featured image. Public so the public web frontend
    can render link previews even before a visitor signs in."""
    p = db.session.get(Post, pid)
    if not p or not p.featured_image_filename or not _public_image_visible(p):
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], p.featured_image_filename)


@public_bp.route("/post-gallery-image/<int:pid>/<int:idx>")
def post_gallery_image(pid, idx):
    """Serve the ``idx``-th image of a post's gallery. Public so the
    frontend renders gallery thumbnails / lightbox full-size images
    without authentication.

    Supports ``?thumb=<size>`` for postage-stamp tiles — same
    contract the featured-image / story-image routes use. Without
    the param, the full-resolution source is returned. The ``idx``
    is the position in the gallery list (0-based) so renames /
    deletions inside the array shift indices, but the public URL
    shape stays simple."""
    p = db.session.get(Post, pid)
    if not p or not _public_image_visible(p):
        abort(404)
    filenames = p.gallery_filenames
    if idx < 0 or idx >= len(filenames):
        abort(404)
    stored = filenames[idx]
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    thumb_arg = (request.args.get("thumb") or "").strip()
    if thumb_arg:
        from . import thumbnails
        try:
            size = int(thumb_arg)
        except ValueError:
            size = None
        if size and size in thumbnails.ALLOWED_SIZES:
            thumb_name = thumbnails.ensure_thumb(stored, size, upload_dir=upload_dir)
            if thumb_name:
                resp = send_from_directory(upload_dir, thumb_name)
                resp.headers["Cache-Control"] = "public, max-age=86400"
                return resp
    return send_from_directory(upload_dir, stored)


# ---------------------------------------------------------------------------
# Stories — recovery story long-form posts.
# ---------------------------------------------------------------------------
def _story_status_filter(q, show):
    """Narrow a Story query to one of the list's status sections."""
    if show == "archived":
        return q.filter(Story.is_archived.is_(True), Story.is_pending_review.is_(False))
    if show == "drafts":
        return q.filter(Story.is_draft.is_(True), Story.is_archived.is_(False),
                        Story.is_pending_review.is_(False))
    if show == "pending":
        # Holding tank for visitor submissions awaiting admin review.
        return q.filter(Story.is_pending_review.is_(True), Story.is_archived.is_(False))
    return q.filter(Story.is_archived.is_(False), Story.is_draft.is_(False),
                    Story.is_pending_review.is_(False))


@bp.route("/stories")
@login_required
def stories():
    _require_stories_enabled()
    show = (request.args.get("show") or "active").strip()
    if show not in ("active", "drafts", "pending", "archived"):
        show = "active"
    sort = (request.args.get("sort") or request.cookies.get("view-stories-sort") or "posted_desc").strip()
    view = request.args.get("view") or request.cookies.get("view-stories") or "list"
    view = "grid" if view == "grid" else "list"
    q_text = (request.args.get("q") or "").strip()
    featured = request.args.get("featured") == "1"

    def searched(q):
        if not q_text:
            return q
        like = f"%{q_text}%"
        return q.filter(db.or_(Story.title.ilike(like), Story.summary.ilike(like),
                               Story.author_name.ilike(like)))
    def featured_only(q, on):
        return q.filter(Story.is_featured.is_(True)) if on else q
    # Each filter's counts take the other filters as they stand.
    status_counts = {s: featured_only(searched(_story_status_filter(Story.query, s)), featured).count()
                     for s in ("active", "drafts", "pending", "archived")}
    base = searched(_story_status_filter(Story.query, show))
    featured_counts = {"": base.count(), "1": featured_only(base, True).count()}
    q = featured_only(base, featured)
    if sort == "posted_asc":
        q = q.order_by(db.func.coalesce(Story.published_at, Story.created_at).asc())
    elif sort == "title_asc":
        q = q.order_by(Story.title.asc())
    elif sort == "title_desc":
        q = q.order_by(Story.title.desc())
    elif sort == "author_asc":
        q = q.order_by(Story.author_name.asc().nulls_last(), Story.title.asc())
    elif sort == "author_desc":
        q = q.order_by(Story.author_name.desc().nulls_last(), Story.title.asc())
    elif sort == "story_date_asc":
        q = q.order_by(Story.story_date.asc().nulls_last(), Story.updated_at.desc())
    elif sort == "story_date_desc":
        q = q.order_by(Story.story_date.desc().nulls_last(), Story.updated_at.desc())
    elif sort == "updated_desc":
        q = q.order_by(Story.updated_at.desc())
    elif sort == "updated_asc":
        q = q.order_by(Story.updated_at.asc())
    else:
        sort = "posted_desc"
        q = q.order_by(db.func.coalesce(Story.published_at, Story.created_at).desc())
    items = q.all()
    resp = current_app.make_response(
        render_template("stories.html", stories=items, show=show, sort=sort, view=view,
                        q=q_text, featured=featured,
                        status_counts=status_counts, featured_counts=featured_counts))
    resp.set_cookie("view-stories", view, max_age=60*60*24*365, samesite="Lax")
    resp.set_cookie("view-stories-sort", sort, max_age=60*60*24*365, samesite="Lax")
    return resp


@bp.route("/stories/new")
@login_required
def story_new():
    _require_stories_enabled()
    return render_template("story_edit.html", story=None)


@bp.route("/stories/<int:sid>")
@login_required
def story_edit(sid):
    _require_stories_enabled()
    story = db.session.get(Story, sid) or abort(404)
    return render_template("story_edit.html", story=story)


@bp.route("/stories/save", methods=["POST"])
@login_required
def story_save():
    """Create or update a story. Mirrors ``post_save`` shape — empty
    ``story_id`` → create, set → update."""
    _require_stories_enabled()
    sid_raw = (request.form.get("story_id") or "").strip()
    if sid_raw:
        story = db.session.get(Story, int(sid_raw)) or abort(404)
        creating = False
    else:
        story = Story(created_by=getattr(current_user, "id", None))
        creating = True

    _prev_public_slug = story.public_slug if not creating else None

    title = (request.form.get("title") or "").strip()[:255]
    if not title:
        flash("Title is required", "danger")
        if _post_save_wants_json():
            return _editor_save_failed()
        return redirect(_safe_referrer() or url_for("main.story_new"))
    story.title = title

    explicit_slug = None
    if current_user.is_authenticated and current_user.can_edit_frontend():
        explicit_slug = _normalize_slug(request.form.get("slug"))

    title_slug = _normalize_slug(story.title)
    base = explicit_slug or title_slug
    unique = _unique_story_slug(base, exclude_id=story.id if not creating else None)
    if explicit_slug:
        story.slug = unique
        if explicit_slug != unique:
            flash(f"URL already taken — saved as “{unique}”.", "info")
    else:
        story.slug = None if unique == title_slug else unique

    story.summary = (request.form.get("summary") or "").strip() or None
    story.body = (request.form.get("body") or "").strip() or None
    story.author_name = (request.form.get("author_name") or "").strip()[:120] or None
    story.author_bio = (request.form.get("author_bio") or "").strip() or None
    story.sobriety_date = _parse_date_only(request.form.get("sobriety_date"))
    story.story_date = _parse_date_only(request.form.get("story_date"))
    story.is_featured = request.form.get("is_featured") == "1"
    if "published_at" in request.form:
        story.published_at = _parse_post_dt(request.form.get("published_at"))

    _apply_featured_image(story)

    action = (request.form.get("action") or "").strip()
    if action == "draft":
        story.is_draft = True
    elif action == "publish":
        story.is_draft = False
    elif creating:
        story.is_draft = False

    # Saving a pending-review submission always clears that flag —
    # the admin is taking action on it (draft or publish). The
    # ``submission_*`` fields are preserved so the audit trail of who
    # submitted it survives the approval.
    if story.is_pending_review:
        story.is_pending_review = False

    if creating and story.published_at is None:
        # Site-local naive — same convention as Post.published_at and
        # the form's `_parse_post_dt`, so the auto-stamp shows at the
        # right wall-clock time without a tz conversion at display.
        from .timezone import now_local_naive as _now_local
        story.published_at = _now_local(_get_site_setting())

    if creating:
        db.session.add(story)
    else:
        if _prev_public_slug and _prev_public_slug != story.public_slug:
            _record_slug_change("story", story.id, _prev_public_slug, story.public_slug)
    db.session.commit()
    from . import activity
    activity.log("story.create" if creating else "story.update",
                 entity_type="story", entity_id=story.id,
                 summary=(f"Created story “{story.title}”" if creating
                          else f"Updated story “{story.title}”"))
    if creating:
        flash(("Draft saved: " + story.title) if story.is_draft else ("Published: " + story.title), "success")
        return redirect(url_for("main.stories", show=("drafts" if story.is_draft else "active")))
    flash("Story saved", "success")
    if _post_save_wants_json():
        return jsonify(_editor_save_payload(
            story.public_slug, story.slug,
            "public.story_featured_image" if story.featured_image_filename else None, sid=story.id))
    return redirect(url_for("main.story_edit", sid=story.id))


@bp.route("/stories/<int:sid>/publish", methods=["POST"])
@login_required
def story_publish(sid):
    _require_stories_enabled()
    story = db.session.get(Story, sid) or abort(404)
    story.is_draft = False
    db.session.commit()
    flash("Published", "success")
    return redirect(_safe_referrer() or url_for("main.stories"))


@bp.route("/stories/<int:sid>/unpublish", methods=["POST"])
@login_required
def story_unpublish(sid):
    _require_stories_enabled()
    story = db.session.get(Story, sid) or abort(404)
    story.is_draft = True
    db.session.commit()
    flash("Moved to drafts", "success")
    return redirect(_safe_referrer() or url_for("main.stories", show="drafts"))


@bp.route("/stories/<int:sid>/archive", methods=["POST"])
@login_required
def story_archive(sid):
    _require_stories_enabled()
    story = db.session.get(Story, sid) or abort(404)
    story.is_archived = True
    db.session.commit()
    flash("Archived", "success")
    return redirect(_safe_referrer() or url_for("main.stories"))


@bp.route("/stories/<int:sid>/unarchive", methods=["POST"])
@login_required
def story_unarchive(sid):
    _require_stories_enabled()
    story = db.session.get(Story, sid) or abort(404)
    story.is_archived = False
    db.session.commit()
    flash("Restored", "success")
    return redirect(_safe_referrer() or url_for("main.stories"))


@bp.route("/stories/<int:sid>/delete", methods=["POST"])
@login_required
def story_delete(sid):
    _require_stories_enabled()
    story = db.session.get(Story, sid) or abort(404)
    from . import activity
    activity.log("story.delete", entity_type="story", entity_id=story.id,
                 summary=f"Deleted story “{story.title}”")
    old_image = story.featured_image_filename
    old_attachment = story.submission_attachment_filename
    body_inline_stored = _collect_body_inline_stored(story.body)
    story.featured_image_filename = None
    story.submission_attachment_filename = None
    if old_image:
        _cleanup_retired_asset(old_image)
    if old_attachment:
        # Submission attachments are admin-only artifacts — they
        # never get referenced elsewhere, so a straight unlink is
        # enough. _cleanup_retired_asset's reference check would also
        # work, but the path isn't indexed in MediaItem, so we skip
        # the round-trip.
        try:
            import os
            target = os.path.join(current_app.config["UPLOAD_FOLDER"], old_attachment)
            if os.path.isfile(target):
                os.remove(target)
        except OSError:
            pass
    db.session.delete(story)
    db.session.commit()
    for s in body_inline_stored:
        _cleanup_retired_asset(s)
    flash("Story deleted", "success")
    return redirect(url_for("main.stories"))


@bp.route("/stories/<int:sid>/approve-pending", methods=["POST"])
@login_required
def story_approve_pending(sid):
    """Flip a pending-review story into a regular draft so the admin
    can edit it normally. Same pattern Post uses for its own holding
    tank — the submission's ``submitter_*`` fields are preserved on
    the row as the audit trail. The admin lands on the story-edit
    page so they can pick up where the submitter left off."""
    _require_stories_enabled()
    story = db.session.get(Story, sid) or abort(404)
    if not story.is_pending_review:
        return redirect(_safe_referrer() or url_for("main.stories"))
    story.is_pending_review = False
    story.is_draft = True
    db.session.commit()
    from . import activity
    activity.log("story.approve_pending", entity_type="story", entity_id=story.id,
                 summary=f"Approved submission “{story.title}” to draft")
    flash("Submission moved to drafts. Edit the story below before publishing.", "success")
    return redirect(url_for("main.story_edit", sid=story.id))


@bp.route("/stories/<int:sid>/attachment")
@login_required
def story_submission_attachment(sid):
    """Stream the submitter's uploaded attachment back to the admin.
    Lives under the gated ``/stories/...`` namespace so only signed-in
    users with the stories module can pull these files — the public
    ``/pub/...`` route doesn't index them. Filename in the
    Content-Disposition header is the submitter's original filename
    (sanitised on save) so the download arrives with a recognisable
    name even though the on-disk file is UUID-prefixed."""
    _require_stories_enabled()
    story = db.session.get(Story, sid) or abort(404)
    stored = story.submission_attachment_filename
    if not stored:
        abort(404)
    import os
    target = os.path.join(current_app.config["UPLOAD_FOLDER"], stored)
    if not os.path.isfile(target):
        abort(404)
    return send_from_directory(
        current_app.config["UPLOAD_FOLDER"], stored,
        as_attachment=True,
        download_name=story.submission_attachment_original or stored,
    )


@bp.route("/stories/bulk", methods=["POST"])
@login_required
def story_bulk():
    """Apply a single state change to many stories at once. Form fields:

      action  — one of archive | unarchive | draft | publish | delete
      ids     — repeated ``ids`` field, one per checked row

    Stories whose ids don't resolve are silently skipped so a stale
    form (e.g. someone deleted a story in another tab) doesn't error
    out the whole batch. Image cleanup runs once for delete actions,
    after the rows are removed."""
    _require_stories_enabled()
    action = (request.form.get("action") or "").strip().lower()
    if action not in ("archive", "unarchive", "draft", "publish", "delete"):
        flash("Unknown bulk action", "danger")
        return redirect(_safe_referrer() or url_for("main.stories"))

    raw_ids = request.form.getlist("ids")
    sids = []
    for v in raw_ids:
        try:
            sids.append(int(v))
        except (TypeError, ValueError):
            continue
    if not sids:
        flash("No stories selected", "warning")
        return redirect(_safe_referrer() or url_for("main.stories"))

    rows = Story.query.filter(Story.id.in_(sids)).all()
    if not rows:
        flash("No stories matched the selection", "warning")
        return redirect(_safe_referrer() or url_for("main.stories"))

    from . import activity
    n = len(rows)
    label = {"archive": "archived", "unarchive": "restored",
             "draft": "moved to drafts", "publish": "published",
             "delete": "deleted"}[action]

    if action == "delete":
        # Snapshot every asset path BEFORE the rows are removed so the
        # post-commit cleanup pass has the full set to walk. Image
        # references are cleared first so `_cleanup_retired_asset`'s
        # residual-reference check sees the row no longer points at
        # the file.
        retired_assets = []
        retired_inline = []
        for s in rows:
            if s.featured_image_filename:
                retired_assets.append(s.featured_image_filename)
                s.featured_image_filename = None
            retired_inline.extend(_collect_body_inline_stored(s.body))
        for s in rows:
            db.session.delete(s)
        db.session.commit()
        for asset in retired_assets:
            _cleanup_retired_asset(asset)
        for asset in retired_inline:
            _cleanup_retired_asset(asset)
    else:
        for s in rows:
            if action == "archive":
                s.is_archived = True
            elif action == "unarchive":
                s.is_archived = False
            elif action == "draft":
                s.is_draft = True
            elif action == "publish":
                s.is_draft = False
                s.is_archived = False
        db.session.commit()

    activity.log(f"story.bulk_{action}", entity_type="story",
                 summary=f"Bulk {label} {n} stor{'ies' if n != 1 else 'y'}")
    flash(f"{n} stor{'ies' if n != 1 else 'y'} {label}", "success")
    return redirect(_safe_referrer() or url_for("main.stories"))


@public_bp.route("/story-image/<int:sid>")
def story_featured_image(sid):
    """Serve a story's featured image. Public so the public web frontend
    can render the image on /stories and /stories/<slug> without auth.

    Optional ``?thumb=<size>`` query param (sizes in
    ``thumbnails.ALLOWED_SIZES``) returns a fitted-into-<size>x<size>
    thumbnail instead, generated lazily on first request and cached
    next to the source. Lets the admin list + public list templates
    avoid loading multi-MB hero images for postage-stamp tiles."""
    st = db.session.get(Story, sid)
    if not st or not st.featured_image_filename or not _public_image_visible(st):
        abort(404)
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    thumb_arg = (request.args.get("thumb") or "").strip()
    if thumb_arg:
        from . import thumbnails
        try:
            size = int(thumb_arg)
        except ValueError:
            size = None
        if size and size in thumbnails.ALLOWED_SIZES:
            thumb_name = thumbnails.ensure_thumb(st.featured_image_filename, size,
                                                 upload_dir=upload_dir)
            if thumb_name:
                resp = send_from_directory(upload_dir, thumb_name)
                # 1-day public cache — thumbs are content-addressed by
                # the (uuid-prefixed) source filename so a content
                # change rolls the URL anyway.
                resp.headers["Cache-Control"] = "public, max-age=86400"
                return resp
    return send_from_directory(upload_dir, st.featured_image_filename)


@public_bp.route("/meeting-logo/<int:mid>")
def public_meeting_logo(mid):
    """Serve a meeting's uploaded logo to anonymous visitors so the public
    meeting detail page can show it. Mirrors post_featured_image."""
    m = db.session.get(Meeting, mid)
    if not m or not m.logo_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], m.logo_filename)


# ---------------------------------------------------------------------------
# Blog — long-form editorial posts with categories + tags. The same
# data table can serve many distinct frontend "blogs" by filtering
# the page-block on category/tag, which lets a fellowship host one
# blog per committee or group without parallel data tables.
# ---------------------------------------------------------------------------
def _estimate_reading_minutes(text):
    """Rough reading-time estimate. ~225 words per minute is the canonical
    number for English prose; we round up so a one-line post still
    reads as "1 min". Returns None on empty input so the column can
    stay NULL."""
    if not text:
        return None
    word_count = len(re.findall(r"\b\w+\b", text))
    if word_count <= 0:
        return None
    return max(1, (word_count + 224) // 225)


# Block types the visual blog-body editor knows how to render. The
# save handler drops unknown types so a tampered form post can't
# slip an arbitrary block schema into storage. Keep in sync with
# the JS palette in `static/js/post_body_editor.js` AND the public
# render macro in `templates/_blog_blocks.html`.
_BLOG_BLOCK_TYPES = {
    "paragraph", "heading", "image", "button", "list",
    "quote", "callout", "separator", "video", "code",
    "section",
}


def _sanitize_blog_body_blocks(raw):
    """Normalize the JSON payload submitted by the visual block editor.
    Returns a JSON string ready for storage (or NULL when the input
    is empty / malformed). Strips unknown block types, coerces field
    types, caps string lengths, and limits nesting so a malicious
    form post can't smuggle arbitrary HTML or oversized payloads.

    The editor always submits a JSON array; the per-block ``data``
    dict is shaped by ``renderBlock()`` in post_body_editor.js."""
    import json
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
    except (ValueError, TypeError):
        return None
    if not isinstance(parsed, list):
        return None
    out = _sanitize_blog_block_list(parsed, depth=0)
    if not out:
        return None
    return json.dumps(out, ensure_ascii=False)


def _sanitize_blog_block_list(items, depth):
    """Walk a list of `{type, data}` block dicts, drop unknown types,
    coerce each block's data through `_sanitize_blog_block_data`, and
    return the cleaned list. Hard caps:
      * 200 blocks per list
      * 1 level of nesting (the Section block carries its own
        children, but a Section can't contain another Section).
    Both caps protect the JSON column from forged or runaway payloads."""
    if not isinstance(items, list):
        return []
    out = []
    for entry in items[:200]:
        if not isinstance(entry, dict):
            continue
        t = entry.get("type")
        if t not in _BLOG_BLOCK_TYPES:
            continue
        # Disallow nested sections beyond depth 1 — keeps the schema
        # shallow and the editor predictable.
        if t == "section" and depth >= 1:
            continue
        d = entry.get("data") if isinstance(entry.get("data"), dict) else {}
        clean = _sanitize_blog_block_data(t, d, depth=depth)
        out.append({"type": t, "data": clean})
    return out


def _sanitize_blog_block_data(t, d, depth=0):
    """Per-type field coercion for the visual block editor. Each branch
    cherry-picks the fields it cares about so a forged payload can't
    smuggle extra keys into storage. Length caps are generous but
    bounded; rich-text fields (`md`) ride through the existing
    bleach-allowlist markdown filter on the render side, so storing
    raw markdown here is safe.

    ``depth`` lets the Section branch recursively sanitize its
    children with a depth +1 so nested sections are dropped."""
    def s(v, cap=10000):
        if v is None:
            return ""
        return str(v)[:cap]
    def margin_rem(v, default):
        # Margin inputs are numeric rem values. Coerce to float,
        # clamp to a sensible range, and round to 2 dp so we don't
        # persist 3.0000000001 noise from input rounding.
        try:
            n = float(v)
        except (TypeError, ValueError):
            return default
        if n < 0:
            n = 0
        elif n > 20:
            n = 20
        return round(n, 2)
    if t == "paragraph":
        return {"md": s(d.get("md"), 20000)}
    if t == "heading":
        try:
            lvl = int(d.get("level") or 2)
        except (TypeError, ValueError):
            lvl = 2
        lvl = lvl if lvl in (2, 3, 4) else 2
        return {"level": lvl, "text": s(d.get("text"), 400)}
    if t == "image":
        try:
            w = int(d.get("width_pct") or 100)
        except (TypeError, ValueError):
            w = 100
        w = max(20, min(100, w))
        align = (d.get("align") or "center").lower()
        if align not in ("left", "center", "right"):
            align = "center"
        # Box-shadow intensity. Empty string means no shadow; the
        # four named tiers (sm/md/lg/xl) match the recipes already
        # used by the page-builder image block in `_blocks.html`
        # so a writer who knows one knows the other.
        shadow = (d.get("shadow") or "").lower()
        if shadow not in ("", "sm", "md", "lg", "xl"):
            shadow = ""
        return {
            "src": s(d.get("src"), 1000),
            "alt": s(d.get("alt"), 400),
            "caption": s(d.get("caption"), 600),
            "align": align,
            "width_pct": w,
            "shadow": shadow,
            # Per-image vertical spacing — defaults to 1.5rem to
            # preserve the longstanding `.bb-image { margin: 1.5rem
            # auto }` CSS default, so existing posts keep their
            # familiar spacing until the writer dials it. Shares the
            # same `margin_rem` clamp the Section block uses.
            "margin_top": margin_rem(d.get("margin_top"), 1.5),
            "margin_bottom": margin_rem(d.get("margin_bottom"), 1.5),
        }
    if t == "button":
        style = (d.get("style") or "primary").lower()
        if style not in ("primary", "secondary"):
            style = "primary"
        align = (d.get("align") or "left").lower()
        if align not in ("left", "center", "right"):
            align = "left"
        return {
            "label": s(d.get("label"), 200) or "Click here",
            "url": s(d.get("url"), 1000) or "#",
            "style": style,
            "align": align,
            "new_tab": bool(d.get("new_tab")),
        }
    if t == "list":
        items = d.get("items") if isinstance(d.get("items"), list) else []
        clean_items = []
        for item in items[:200]:
            clean_items.append(s(item, 1000))
        return {"ordered": bool(d.get("ordered")), "items": clean_items}
    if t == "quote":
        return {"text": s(d.get("text"), 4000),
                "author": s(d.get("author"), 200)}
    if t == "callout":
        variant = (d.get("variant") or "info").lower()
        if variant not in ("info", "warn", "success", "danger"):
            variant = "info"
        return {"variant": variant,
                "title": s(d.get("title"), 200),
                "md": s(d.get("md"), 8000)}
    if t == "separator":
        return {}
    if t == "video":
        return {"url": s(d.get("url"), 1000),
                "caption": s(d.get("caption"), 400)}
    if t == "code":
        return {"lang": s(d.get("lang"), 40),
                "code": s(d.get("code"), 20000)}
    if t == "section":
        # Container block. Stores top + bottom margin (in rem) and a
        # recursive child block list. Inner sections are stripped by
        # the depth gate in `_sanitize_blog_block_list`.
        return {
            "margin_top": margin_rem(d.get("margin_top"), 3),
            "margin_bottom": margin_rem(d.get("margin_bottom"), 3),
            "blocks": _sanitize_blog_block_list(
                d.get("blocks") if isinstance(d.get("blocks"), list) else [],
                depth=depth + 1),
        }
    return {}


def _blog_blocks_to_plain_text(blocks):
    """Best-effort plain-text projection of the block list. Used as the
    word-count source for the auto reading-time estimate. Skips block
    types that don't carry prose (image / separator / video URL)."""
    if not blocks:
        return ""
    bits = []
    for b in blocks:
        if not isinstance(b, dict):
            continue
        t = b.get("type")
        d = b.get("data") or {}
        if t == "paragraph":
            bits.append(str(d.get("md") or ""))
        elif t == "heading":
            bits.append(str(d.get("text") or ""))
        elif t == "list":
            for it in (d.get("items") or []):
                bits.append(str(it))
        elif t == "quote":
            bits.append(str(d.get("text") or ""))
            bits.append(str(d.get("author") or ""))
        elif t == "callout":
            bits.append(str(d.get("title") or ""))
            bits.append(str(d.get("md") or ""))
        elif t == "code":
            bits.append(str(d.get("code") or ""))
        elif t == "image":
            bits.append(str(d.get("caption") or ""))
            bits.append(str(d.get("alt") or ""))
        elif t == "section":
            # Recurse into the section's children so prose inside a
            # section contributes to the reading-time estimate.
            bits.append(_blog_blocks_to_plain_text(d.get("blocks") or []))
    return " ".join(filter(None, bits))


def _resolve_blog_category_ids(form):
    """Pull selected category ids out of the multi-checkbox form. Filters
    out anything that doesn't resolve to an existing row so a stale
    deleted id doesn't error the save."""
    raw = form.getlist("category_ids") if hasattr(form, "getlist") else []
    out = []
    for v in raw:
        try:
            cid = int(v)
        except (TypeError, ValueError):
            continue
        if BlogCategory.query.get(cid):
            out.append(cid)
    return out


def _resolve_blog_tag_assignments(form):
    """Resolve tag assignments from the form. Supports two inputs:
    a multi-select of existing tag ids (``tag_ids``) AND a free-text
    field of comma-separated names (``tag_names_new``). New names are
    auto-created with a unique slug. Returns a list of BlogTag rows
    (existing + newly-added). Caller still has to commit."""
    raw_ids = form.getlist("tag_ids") if hasattr(form, "getlist") else []
    rows = []
    seen = set()
    for v in raw_ids:
        try:
            tid = int(v)
        except (TypeError, ValueError):
            continue
        t = BlogTag.query.get(tid)
        if t and t.id not in seen:
            seen.add(t.id)
            rows.append(t)
    new_names = (form.get("tag_names_new") or "").strip()
    if new_names:
        for raw_name in new_names.split(","):
            name = raw_name.strip()[:80]
            if not name:
                continue
            existing = BlogTag.query.filter(db.func.lower(BlogTag.name) == name.lower()).first()
            if existing:
                if existing.id not in seen:
                    seen.add(existing.id)
                    rows.append(existing)
                continue
            slug = _unique_blog_taxonomy_slug(BlogTag, _normalize_slug(name) or name.lower())
            tag = BlogTag(name=name, slug=slug)
            db.session.add(tag)
            db.session.flush()
            seen.add(tag.id)
            rows.append(tag)
    return rows


def _blog_status_filter(q, show):
    """Narrow a BlogPost query to one of the list's status sections."""
    if show == "archived":
        return q.filter(BlogPost.is_archived.is_(True))
    if show == "drafts":
        return q.filter(BlogPost.is_draft.is_(True), BlogPost.is_archived.is_(False))
    if show == "featured":
        return q.filter(BlogPost.is_featured.is_(True), BlogPost.is_archived.is_(False),
                        BlogPost.is_draft.is_(False))
    return q.filter(BlogPost.is_archived.is_(False), BlogPost.is_draft.is_(False))


@bp.route("/blog")
@login_required
def blog_index():
    _require_blog_enabled()
    show = (request.args.get("show") or "active").strip()
    if show not in ("active", "featured", "drafts", "archived"):
        show = "active"
    sort = (request.args.get("sort") or request.cookies.get("view-blog-sort") or "published_desc").strip()
    view = request.args.get("view") or request.cookies.get("view-blog") or "list"
    view = "grid" if view == "grid" else "list"
    cat_id = (request.args.get("category") or "").strip()
    cat_id = cat_id if cat_id.isdigit() else ""
    tag_id = (request.args.get("tag") or "").strip()
    tag_id = tag_id if tag_id.isdigit() else ""
    q_text = (request.args.get("q") or "").strip()

    def searched(q):
        # Title / summary / author search: a small dataset, so ILIKE is enough.
        if not q_text:
            return q
        like = f"%{q_text}%"
        return q.filter(db.or_(BlogPost.title.ilike(like), BlogPost.summary.ilike(like),
                               BlogPost.author_name.ilike(like)))
    def in_cat(q, cid):
        return q.filter(BlogPost.categories.any(BlogCategory.id == int(cid))) if cid else q
    def in_tag(q, tid):
        return q.filter(BlogPost.tags.any(BlogTag.id == int(tid))) if tid else q
    categories = BlogCategory.query.order_by(BlogCategory.position, BlogCategory.name).all()
    tags = BlogTag.query.order_by(BlogTag.name).all()
    # Each filter's counts take the other filters as they stand.
    counts = {s: in_tag(in_cat(searched(_blog_status_filter(BlogPost.query, s)), cat_id), tag_id).count()
              for s in ("active", "featured", "drafts", "archived")}
    status_q = searched(_blog_status_filter(BlogPost.query, show))
    cat_counts = {"": in_tag(status_q, tag_id).count()}
    for c in categories:
        cat_counts[str(c.id)] = in_tag(in_cat(status_q, str(c.id)), tag_id).count()
    tag_counts = {"": in_cat(status_q, cat_id).count()}
    for t in tags:
        tag_counts[str(t.id)] = in_tag(in_cat(status_q, cat_id), str(t.id)).count()
    q = in_tag(in_cat(status_q, cat_id), tag_id)
    # Sort modes; pinned posts stay on top in each.
    if sort == "published_asc":
        q = q.order_by(BlogPost.is_pinned.desc(),
                       BlogPost.published_at.asc().nulls_last(),
                       BlogPost.created_at.asc())
    elif sort == "title_asc":
        q = q.order_by(BlogPost.is_pinned.desc(), BlogPost.title.asc())
    elif sort == "title_desc":
        q = q.order_by(BlogPost.is_pinned.desc(), BlogPost.title.desc())
    elif sort == "updated_desc":
        q = q.order_by(BlogPost.is_pinned.desc(), BlogPost.updated_at.desc())
    elif sort == "updated_asc":
        q = q.order_by(BlogPost.is_pinned.desc(), BlogPost.updated_at.asc())
    elif sort == "author_asc":
        q = q.order_by(BlogPost.is_pinned.desc(),
                       BlogPost.author_name.asc().nulls_last(),
                       BlogPost.published_at.desc().nulls_last())
    elif sort == "author_desc":
        q = q.order_by(BlogPost.is_pinned.desc(),
                       BlogPost.author_name.desc().nulls_last(),
                       BlogPost.published_at.desc().nulls_last())
    else:  # published_desc
        sort = "published_desc"
        q = q.order_by(BlogPost.is_pinned.desc(),
                       BlogPost.published_at.desc().nulls_last(),
                       BlogPost.created_at.desc())
    items = q.all()
    resp = current_app.make_response(
        render_template("blog_list.html", posts=items, show=show, sort=sort, view=view,
                        categories=categories, tags=tags,
                        selected_cat=cat_id, selected_tag=tag_id, q=q_text,
                        counts=counts, cat_counts=cat_counts, tag_counts=tag_counts))
    resp.set_cookie("view-blog", view, max_age=60*60*24*365, samesite="Lax")
    resp.set_cookie("view-blog-sort", sort, max_age=60*60*24*365, samesite="Lax")
    return resp


def _blog_author_choices():
    """Intergroup officers — the public-facing roster managed from
    Settings → Global — surfaced as the author picker on the blog
    edit page. We pull `name` (falling back to `role` when the
    officer row hasn't been given a name yet) and ignore empty
    entries so the dropdown doesn't carry blank options.

    The picker stores the resolved name string in `BlogPost.author_name`
    so the public templates keep rendering the byline as text —
    decoupled from the officer row's id, which means renaming the
    officer later won't retroactively change historical posts'
    bylines."""
    seen = set()
    out = []
    rows = (IntergroupOfficer.query
            .order_by(IntergroupOfficer.sort_order, IntergroupOfficer.role)
            .all())
    for o in rows:
        name = (o.name or o.role or "").strip()
        if not name or name in seen:
            continue
        seen.add(name)
        out.append({"name": name, "role": o.role or ""})
    return out


@bp.route("/blog/new")
@login_required
def blog_new():
    _require_blog_enabled()
    categories = BlogCategory.query.order_by(BlogCategory.position, BlogCategory.name).all()
    tags = BlogTag.query.order_by(BlogTag.name).all()
    return render_template("blog_edit.html", post=None,
                           categories=categories, tags=tags,
                           author_choices=_blog_author_choices())


@bp.route("/blog/<int:bid>")
@login_required
def blog_edit(bid):
    _require_blog_enabled()
    post = db.session.get(BlogPost, bid) or abort(404)
    categories = BlogCategory.query.order_by(BlogCategory.position, BlogCategory.name).all()
    tags = BlogTag.query.order_by(BlogTag.name).all()
    return render_template("blog_edit.html", post=post,
                           categories=categories, tags=tags,
                           author_choices=_blog_author_choices())


@bp.route("/blog/save", methods=["POST"])
@login_required
def blog_save():
    """Create or update a blog post. ``post_id`` empty → create, set →
    update. Mirrors ``story_save`` shape."""
    _require_blog_enabled()
    pid_raw = (request.form.get("post_id") or "").strip()
    if pid_raw:
        post = db.session.get(BlogPost, int(pid_raw)) or abort(404)
        creating = False
    else:
        post = BlogPost(created_by=getattr(current_user, "id", None))
        creating = True

    _prev_public_slug = post.public_slug if not creating else None

    title = (request.form.get("title") or "").strip()[:255]
    if not title:
        flash("Title is required", "danger")
        if _post_save_wants_json():
            return _editor_save_failed()
        return redirect(_safe_referrer() or url_for("main.blog_new"))
    post.title = title

    explicit_slug = None
    if current_user.is_authenticated and current_user.can_edit_frontend():
        explicit_slug = _normalize_slug(request.form.get("slug"))

    title_slug = _normalize_slug(post.title)
    base = explicit_slug or title_slug
    unique = _unique_blog_slug(base, exclude_id=post.id if not creating else None)
    if explicit_slug:
        post.slug = unique
        if explicit_slug != unique:
            flash(f"URL already taken — saved as “{unique}”.", "info")
    else:
        post.slug = None if unique == title_slug else unique

    post.summary = (request.form.get("summary") or "").strip() or None
    post.body = (request.form.get("body") or "").strip() or None
    # Drag-and-drop block editor payload — saved verbatim when the form
    # carries a JSON-list value. The JS editor always submits a JSON
    # array (possibly empty); `_sanitize_blog_body_blocks` strips
    # unknown block types, coerces fields, and re-serialises so a
    # malicious form post can't smuggle arbitrary HTML into storage.
    blocks_raw = (request.form.get("body_blocks_json") or "").strip()
    if blocks_raw:
        post.body_blocks_json = _sanitize_blog_body_blocks(blocks_raw)
    else:
        post.body_blocks_json = None
    # "Convert to Markdown" saves the form with this flag: the blocks as
    # they stand become the Markdown body, and are kept so the
    # conversion can be undone.
    converted = False
    if request.form.get("convert_to_markdown") == "1" and post.body_blocks:
        _convert_blog_post_to_markdown(post)
        converted = True
    post.author_name = (request.form.get("author_name") or "").strip()[:120] or None
    # author_bio is no longer surfaced in the editor — legacy values
    # on existing posts are preserved (the column stays on the
    # model) but the form never overwrites them.
    post.published_at = _parse_post_dt(request.form.get("published_at"))
    post.is_featured = request.form.get("is_featured") == "1"
    post.is_pinned = request.form.get("is_pinned") == "1"

    rm_raw = (request.form.get("reading_minutes") or "").strip()
    if rm_raw.isdigit():
        post.reading_minutes = max(1, min(999, int(rm_raw)))
    else:
        # Estimate from blocks first (they're the source of truth for
        # newly-edited posts); fall back to the legacy markdown body
        # for posts that haven't been converted yet.
        est_source = _blog_blocks_to_plain_text(post.body_blocks) or (post.body or "")
        post.reading_minutes = _estimate_reading_minutes(est_source)

    _apply_featured_image(post)

    # Category + tag relations — must flush the post first when creating
    # so the M2M tables have a real id to reference.
    if creating:
        db.session.add(post)
        db.session.flush()
    cat_ids = _resolve_blog_category_ids(request.form)
    post.categories = BlogCategory.query.filter(BlogCategory.id.in_(cat_ids)).all() if cat_ids else []
    post.tags = _resolve_blog_tag_assignments(request.form)

    action = (request.form.get("action") or "").strip()
    if action == "draft":
        post.is_draft = True
    elif action == "publish":
        post.is_draft = False
        if post.published_at is None:
            post.published_at = datetime.utcnow()
    elif creating:
        post.is_draft = False
        if post.published_at is None:
            post.published_at = datetime.utcnow()

    if not creating:
        if _prev_public_slug and _prev_public_slug != post.public_slug:
            _record_slug_change("blog", post.id, _prev_public_slug, post.public_slug)
    db.session.commit()
    from . import activity
    activity.log("blog.create" if creating else "blog.update",
                 entity_type="blog", entity_id=post.id,
                 summary=(f"Created blog post “{post.title}”" if creating
                          else f"Updated blog post “{post.title}”"))
    if creating:
        flash(("Draft saved: " + post.title) if post.is_draft else ("Published: " + post.title), "success")
        return redirect(url_for("main.blog_index", show=("drafts" if post.is_draft else "active")))
    flash("Converted to Markdown" if converted else "Post saved", "success")
    if _post_save_wants_json():
        return jsonify(_editor_save_payload(
            post.public_slug, post.slug,
            "public.blog_post_featured_image" if post.featured_image_filename else None, bid=post.id))
    return redirect(url_for("main.blog_edit", bid=post.id))


def _convert_blog_post_to_markdown(post):
    """Swap a block-builder post's body for Markdown (blog_convert),
    keeping the blocks in ``body_blocks_backup_json``. Returns the note
    counts. The caller commits."""
    from .blog_convert import blocks_to_markdown
    md, counts = blocks_to_markdown(post.body_blocks)
    post.body_blocks_backup_json = post.body_blocks_json
    post.body = md
    post.body_blocks_json = None
    return counts


@bp.route("/blog/convert-preview", methods=["POST"])
@login_required
def blog_convert_preview():
    """What "Convert to Markdown" would make of the blocks in the editor
    right now: the Markdown, how it reads on the public page, and what
    Markdown can't carry over. Changes nothing."""
    _require_blog_enabled()
    from flask import render_template_string
    from .blog_convert import blocks_to_markdown, describe_notes
    raw = (request.form.get("body_blocks_json") or "").strip()
    try:
        blocks = json.loads(_sanitize_blog_body_blocks(raw)) if raw else []
    except (TypeError, ValueError):
        blocks = []
    md, counts = blocks_to_markdown(blocks)
    return jsonify({
        "ok": True,
        "markdown": md,
        "html": render_template_string("{{ md|markdown }}", md=md),
        "notes": describe_notes(counts),
    })


@bp.route("/blog/<int:bid>/restore-blocks", methods=["POST"])
@login_required
def blog_restore_blocks(bid):
    """Undo a conversion: the post goes back to the block version kept
    when it was converted. Markdown edits made since are dropped."""
    _require_blog_enabled()
    post = db.session.get(BlogPost, bid) or abort(404)
    if not post.body_blocks_backup_json:
        flash("This post has no block version to go back to.", "warning")
        return redirect(url_for("main.blog_edit", bid=bid))
    post.body_blocks_json = post.body_blocks_backup_json
    post.body_blocks_backup_json = None
    post.body = None
    db.session.commit()
    from . import activity
    activity.log("blog.restore_blocks", entity_type="blog", entity_id=post.id,
                 summary=f"Restored the block version of “{post.title}”")
    flash("Back to the block version", "success")
    return redirect(url_for("main.blog_edit", bid=bid))


@bp.route("/blog/<int:bid>/publish", methods=["POST"])
@login_required
def blog_publish(bid):
    _require_blog_enabled()
    post = db.session.get(BlogPost, bid) or abort(404)
    post.is_draft = False
    if post.published_at is None:
        post.published_at = datetime.utcnow()
    db.session.commit()
    flash("Published", "success")
    return redirect(_safe_referrer() or url_for("main.blog_index"))


@bp.route("/blog/<int:bid>/unpublish", methods=["POST"])
@login_required
def blog_unpublish(bid):
    _require_blog_enabled()
    post = db.session.get(BlogPost, bid) or abort(404)
    post.is_draft = True
    db.session.commit()
    flash("Moved to drafts", "success")
    return redirect(_safe_referrer() or url_for("main.blog_index", show="drafts"))


@bp.route("/blog/<int:bid>/archive", methods=["POST"])
@login_required
def blog_archive(bid):
    _require_blog_enabled()
    post = db.session.get(BlogPost, bid) or abort(404)
    post.is_archived = True
    db.session.commit()
    flash("Archived", "success")
    return redirect(_safe_referrer() or url_for("main.blog_index"))


@bp.route("/blog/<int:bid>/unarchive", methods=["POST"])
@login_required
def blog_unarchive(bid):
    _require_blog_enabled()
    post = db.session.get(BlogPost, bid) or abort(404)
    post.is_archived = False
    db.session.commit()
    flash("Restored", "success")
    return redirect(_safe_referrer() or url_for("main.blog_index"))


@bp.route("/blog/<int:bid>/duplicate", methods=["POST"])
@login_required
def blog_duplicate(bid):
    """Clone a blog post into a Draft. Title gets a "(copy)" suffix; the
    duplicate is a draft so the admin can re-tune it before publishing.
    Categories + tags carry over."""
    _require_blog_enabled()
    src = db.session.get(BlogPost, bid) or abort(404)
    copy = BlogPost(
        title=(src.title or "Untitled")[:240] + " (copy)",
        summary=src.summary,
        body=src.body,
        featured_image_filename=src.featured_image_filename,
        author_name=src.author_name,
        author_bio=src.author_bio,
        is_featured=False,
        is_pinned=False,
        is_draft=True,
        is_archived=False,
        reading_minutes=src.reading_minutes,
        created_by=getattr(current_user, "id", None),
    )
    db.session.add(copy)
    db.session.flush()
    copy.categories = list(src.categories)
    copy.tags = list(src.tags)
    db.session.commit()
    flash("Duplicated as draft", "success")
    return redirect(url_for("main.blog_edit", bid=copy.id))


@bp.route("/blog/<int:bid>/delete", methods=["POST"])
@login_required
def blog_delete(bid):
    _require_blog_enabled()
    post = db.session.get(BlogPost, bid) or abort(404)
    from . import activity
    activity.log("blog.delete", entity_type="blog", entity_id=post.id,
                 summary=f"Deleted blog post “{post.title}”")
    old_image = post.featured_image_filename
    body_inline_stored = _collect_body_inline_stored(post.body)
    post.featured_image_filename = None
    if old_image:
        _cleanup_retired_asset(old_image)
    db.session.delete(post)
    db.session.commit()
    for s in body_inline_stored:
        _cleanup_retired_asset(s)
    flash("Post deleted", "success")
    return redirect(url_for("main.blog_index"))


@bp.route("/blog/bulk", methods=["POST"])
@login_required
def blog_bulk():
    """Apply a single state change to many blog posts at once. Form
    fields:

      action    — archive | unarchive | draft | publish | delete
                | feature | unfeature | pin | unpin | markdown
                | add_category | remove_category | replace_categories
                | add_tag | remove_tag
      ids       — repeated ``ids`` field, one per checked row
      category_id — int (required for *_category actions)
      tag_id      — int (required for *_tag actions)

    Posts whose ids don't resolve are silently skipped so a stale
    form (e.g. someone deleted a post in another tab) doesn't error
    out the whole batch."""
    _require_blog_enabled()
    action = (request.form.get("action") or "").strip().lower()
    valid = {"archive", "unarchive", "draft", "publish", "delete",
             "feature", "unfeature", "pin", "unpin", "markdown",
             "add_category", "remove_category", "replace_categories",
             "add_tag", "remove_tag"}
    if action not in valid:
        flash("Unknown bulk action", "danger")
        return redirect(_safe_referrer() or url_for("main.blog_index"))

    raw_ids = request.form.getlist("ids")
    pids = []
    for v in raw_ids:
        try:
            pids.append(int(v))
        except (TypeError, ValueError):
            continue
    if not pids:
        flash("No posts selected", "warning")
        return redirect(_safe_referrer() or url_for("main.blog_index"))

    rows = BlogPost.query.filter(BlogPost.id.in_(pids)).all()
    if not rows:
        flash("No posts matched the selection", "warning")
        return redirect(_safe_referrer() or url_for("main.blog_index"))

    n = len(rows)
    label = ""

    if action == "delete":
        retired_assets = []
        retired_inline = []
        for p in rows:
            if p.featured_image_filename:
                retired_assets.append(p.featured_image_filename)
                p.featured_image_filename = None
            retired_inline.extend(_collect_body_inline_stored(p.body))
        for p in rows:
            db.session.delete(p)
        db.session.commit()
        for asset in retired_assets:
            _cleanup_retired_asset(asset)
        for asset in retired_inline:
            _cleanup_retired_asset(asset)
        label = "deleted"
    elif action == "markdown":
        # Posts already in Markdown are left as they are.
        done = 0
        for p in rows:
            if p.body_blocks:
                _convert_blog_post_to_markdown(p)
                done += 1
        db.session.commit()
        skipped = n - done
        n = done
        label = "converted to Markdown" + (
            f" ({skipped} already Markdown)" if skipped else "")
    elif action in ("add_category", "remove_category", "replace_categories"):
        try:
            cid = int(request.form.get("category_id") or 0)
        except (TypeError, ValueError):
            cid = 0
        cat = db.session.get(BlogCategory, cid) if cid else None
        if cat is None:
            flash("Pick a category to apply.", "warning")
            return redirect(_safe_referrer() or url_for("main.blog_index"))
        for p in rows:
            if action == "add_category":
                if cat not in p.categories:
                    p.categories.append(cat)
            elif action == "remove_category":
                if cat in p.categories:
                    p.categories.remove(cat)
            else:  # replace_categories
                p.categories = [cat]
        db.session.commit()
        label = {
            "add_category": f"tagged with “{cat.name}”",
            "remove_category": f"untagged from “{cat.name}”",
            "replace_categories": f"category set to “{cat.name}”",
        }[action]
    elif action in ("add_tag", "remove_tag"):
        try:
            tid = int(request.form.get("tag_id") or 0)
        except (TypeError, ValueError):
            tid = 0
        tag = db.session.get(BlogTag, tid) if tid else None
        if tag is None:
            flash("Pick a tag to apply.", "warning")
            return redirect(_safe_referrer() or url_for("main.blog_index"))
        for p in rows:
            if action == "add_tag":
                if tag not in p.tags:
                    p.tags.append(tag)
            else:
                if tag in p.tags:
                    p.tags.remove(tag)
        db.session.commit()
        label = (f"tagged #{tag.name}" if action == "add_tag"
                 else f"untagged from #{tag.name}")
    else:
        for p in rows:
            if action == "archive":
                p.is_archived = True
            elif action == "unarchive":
                p.is_archived = False
            elif action == "draft":
                p.is_draft = True
            elif action == "publish":
                p.is_draft = False
                p.is_archived = False
                if p.published_at is None:
                    p.published_at = datetime.utcnow()
            elif action == "feature":
                p.is_featured = True
            elif action == "unfeature":
                p.is_featured = False
            elif action == "pin":
                p.is_pinned = True
            elif action == "unpin":
                p.is_pinned = False
        db.session.commit()
        label = {"archive": "archived", "unarchive": "restored",
                 "draft": "moved to drafts", "publish": "published",
                 "feature": "marked featured", "unfeature": "unfeatured",
                 "pin": "pinned", "unpin": "unpinned"}[action]

    from . import activity
    activity.log(f"blog.bulk_{action}", entity_type="blog",
                 summary=f"Bulk {action}: {n} post{'s' if n != 1 else ''} {label}")
    flash(f"{n} post{'s' if n != 1 else ''} {label}", "success")
    return redirect(_safe_referrer() or url_for("main.blog_index"))


# ─── Categories ──────────────────────────────────────────────────────
@bp.route("/blog/categories")
@login_required
def blog_categories():
    _require_blog_enabled()
    categories = BlogCategory.query.order_by(BlogCategory.position, BlogCategory.name).all()
    # Posts-per-category (active + drafts, excluding archived) so the
    # admin can see at a glance which categories are in use.
    counts = {}
    for c in categories:
        counts[c.id] = (BlogPost.query
                        .filter(BlogPost.is_archived.is_(False))
                        .filter(BlogPost.categories.any(BlogCategory.id == c.id))
                        .count())
    return render_template("blog_categories.html", categories=categories, counts=counts)


@bp.route("/blog/categories/save", methods=["POST"])
@login_required
def blog_category_save():
    _require_blog_enabled()
    cid_raw = (request.form.get("category_id") or "").strip()
    if cid_raw:
        cat = db.session.get(BlogCategory, int(cid_raw)) or abort(404)
        creating = False
    else:
        cat = BlogCategory()
        creating = True
    name = (request.form.get("name") or "").strip()[:120]
    if not name:
        flash("Category name is required", "danger")
        return redirect(url_for("main.blog_categories"))
    cat.name = name
    explicit_slug = _normalize_slug(request.form.get("slug"))
    base = explicit_slug or _normalize_slug(name)
    cat.slug = _unique_blog_taxonomy_slug(BlogCategory, base,
                                           exclude_id=cat.id if not creating else None)
    cat.description = (request.form.get("description") or "").strip() or None
    # The color lands in inline style attributes — accept only #rgb/#rrggbb
    # so a crafted value can't smuggle CSS into public pages.
    _color = (request.form.get("color") or "").strip()
    cat.color = _color if re.fullmatch(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?", _color) else None
    pos_raw = (request.form.get("position") or "").strip()
    if pos_raw.lstrip("-").isdigit():
        cat.position = int(pos_raw)
    if creating:
        db.session.add(cat)
    db.session.commit()
    flash("Category saved", "success")
    return redirect(url_for("main.blog_categories"))


@bp.route("/blog/tags/quick-add", methods=["POST"])
@login_required
def blog_tag_quick_add():
    """JSON endpoint that mints a fresh `BlogTag` from a single name
    and returns the new row's id/name/slug. Powers the inline
    "Add new tag" affordance on the blog-post edit sidebar so writers
    can tag a post under a brand-new label without leaving the
    editor. Idempotent by name — calling twice with the same name
    just returns the existing row instead of creating a duplicate."""
    _require_blog_enabled()
    name = (request.form.get("name") or "").strip()[:80]
    if not name:
        return jsonify({"ok": False, "error": "name required"}), 400
    existing = (BlogTag.query
                .filter(db.func.lower(BlogTag.name) == name.lower())
                .first())
    if existing:
        return jsonify({"ok": True, "tag": {
            "id": existing.id, "name": existing.name,
            "slug": existing.slug,
        }, "deduped": True})
    slug = _unique_blog_taxonomy_slug(BlogTag,
                                       _normalize_slug(name) or name.lower())
    tag = BlogTag(name=name, slug=slug)
    db.session.add(tag)
    db.session.commit()
    return jsonify({"ok": True, "tag": {
        "id": tag.id, "name": tag.name, "slug": tag.slug,
    }, "deduped": False})


@bp.route("/blog/categories/quick-add", methods=["POST"])
@login_required
def blog_category_quick_add():
    """JSON endpoint that creates a fresh `BlogCategory` from just a
    name and returns the new row's id/name/slug/color. Powers the
    inline "Add new category" affordance on the blog-post edit
    sidebar so writers can file a post under a brand-new category
    without leaving the editor. Idempotent by name — if a category
    with the same casefold name already exists, we return that
    row instead of creating a duplicate."""
    _require_blog_enabled()
    name = (request.form.get("name") or "").strip()[:120]
    if not name:
        return jsonify({"ok": False, "error": "name required"}), 400
    existing = (BlogCategory.query
                .filter(db.func.lower(BlogCategory.name) == name.lower())
                .first())
    if existing:
        return jsonify({"ok": True, "category": {
            "id": existing.id, "name": existing.name,
            "slug": existing.slug, "color": existing.color or "",
        }, "deduped": True})
    slug = _unique_blog_taxonomy_slug(BlogCategory,
                                       _normalize_slug(name) or name.lower())
    cat = BlogCategory(name=name, slug=slug)
    db.session.add(cat)
    db.session.commit()
    return jsonify({"ok": True, "category": {
        "id": cat.id, "name": cat.name,
        "slug": cat.slug, "color": cat.color or "",
    }, "deduped": False})


@bp.route("/blog/categories/<int:cid>/delete", methods=["POST"])
@login_required
def blog_category_delete(cid):
    _require_blog_enabled()
    cat = db.session.get(BlogCategory, cid) or abort(404)
    db.session.delete(cat)
    db.session.commit()
    flash("Category deleted", "success")
    return redirect(url_for("main.blog_categories"))


# ─── Tags ────────────────────────────────────────────────────────────
@bp.route("/blog/tags")
@login_required
def blog_tags():
    _require_blog_enabled()
    tags = BlogTag.query.order_by(BlogTag.name).all()
    counts = {}
    for t in tags:
        counts[t.id] = (BlogPost.query
                        .filter(BlogPost.is_archived.is_(False))
                        .filter(BlogPost.tags.any(BlogTag.id == t.id))
                        .count())
    return render_template("blog_tags.html", tags=tags, counts=counts)


@bp.route("/blog/tags/save", methods=["POST"])
@login_required
def blog_tag_save():
    _require_blog_enabled()
    tid_raw = (request.form.get("tag_id") or "").strip()
    if tid_raw:
        tag = db.session.get(BlogTag, int(tid_raw)) or abort(404)
        creating = False
    else:
        tag = BlogTag()
        creating = True
    name = (request.form.get("name") or "").strip()[:80]
    if not name:
        flash("Tag name is required", "danger")
        return redirect(url_for("main.blog_tags"))
    tag.name = name
    explicit_slug = _normalize_slug(request.form.get("slug"))
    base = explicit_slug or _normalize_slug(name)
    tag.slug = _unique_blog_taxonomy_slug(BlogTag, base,
                                           exclude_id=tag.id if not creating else None)
    if creating:
        db.session.add(tag)
    db.session.commit()
    flash("Tag saved", "success")
    return redirect(url_for("main.blog_tags"))


@bp.route("/blog/tags/<int:tid>/delete", methods=["POST"])
@login_required
def blog_tag_delete(tid):
    _require_blog_enabled()
    tag = db.session.get(BlogTag, tid) or abort(404)
    db.session.delete(tag)
    db.session.commit()
    flash("Tag deleted", "success")
    return redirect(url_for("main.blog_tags"))


@public_bp.route("/blog-image/<int:bid>")
def blog_post_featured_image(bid):
    """Serve a blog post's featured image. Public so the frontend can
    render the image without auth. Same ``?thumb=<size>`` semantics as
    ``story_featured_image`` for postage-stamp tiles in lists."""
    post = db.session.get(BlogPost, bid)
    if not post or not post.featured_image_filename or not _public_image_visible(post):
        abort(404)
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    thumb_arg = (request.args.get("thumb") or "").strip()
    if thumb_arg:
        from . import thumbnails
        try:
            size = int(thumb_arg)
        except ValueError:
            size = None
        if size and size in thumbnails.ALLOWED_SIZES:
            thumb_name = thumbnails.ensure_thumb(post.featured_image_filename, size,
                                                  upload_dir=upload_dir)
            if thumb_name:
                resp = send_from_directory(upload_dir, thumb_name)
                resp.headers["Cache-Control"] = "public, max-age=86400"
                return resp
    return send_from_directory(upload_dir, post.featured_image_filename)


# ---------------------------------------------------------------------------
# Visitor metrics — admin-only analytics for the public frontend. Logged-in
# users (anyone signed in to the admin portal) are excluded from the
# recorded events upstream, so these queries are purely "real visitors".
# See ``app/visitor_metrics.py`` for the recording hook and aggregators.
# ---------------------------------------------------------------------------

# Allowed window sizes for the metrics page. Anything else falls back to
# the default (30 days) so a hand-crafted query-string can't push the
# window absurdly wide and run an expensive scan.
_METRICS_WINDOWS = (7, 14, 30, 90)


def _resolve_metrics_window(arg):
    try:
        n = int(arg or 30)
    except (ValueError, TypeError):
        return 30
    return n if n in _METRICS_WINDOWS else 30


@bp.route("/frontend/metrics")
@admin_required
def visitor_metrics_page():
    """Legacy redirect — the standalone Web Frontend Visitor Metrics
    page was folded into the Watchtower Visitors tab so all traffic
    insight lives in one place. The query string carries through so
    bookmarked `?window=...` links keep working."""
    qs = request.query_string.decode() if request.query_string else ""
    target = url_for("main.watchtower_visitors")
    if qs:
        target = f"{target}?{qs}"
    return redirect(target, code=301)


@bp.route("/frontend/api/visitor-metrics/summary")
@admin_required
def api_visitor_metrics_summary():
    """JSON endpoint backing the dashboard widget's poll. Returns the
    same summary numbers + a compact sparkline series so the widget
    can refresh without re-rendering the whole admin index. Kept
    lightweight on purpose — heavy aggregations live behind the full
    /tspro/metrics page."""
    from . import visitor_metrics as vm
    return jsonify(
        summary=vm.summary(days=30),
        sparkline=vm.sparkline_views(days=14),
    )



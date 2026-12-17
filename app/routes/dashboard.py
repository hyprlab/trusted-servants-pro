# SPDX-License-Identifier: AGPL-3.0-or-later
"""The admin dashboard and its widgets, the status APIs it polls and the
notification list."""

from datetime import datetime

from flask import abort, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..models import (
    AccessRequest,
    BackupRun,
    BackupTarget,
    ContactSubmission,
    CustomForm,
    FormSubmission,
    Library,
    MediaItem,
    Meeting,
    Post,
    RecoveryContact,
    Story,
    User,
    db,
)
from .core import _get_site_setting, admin_required, bp
from .presence import ONLINE_WINDOW, _online_users
from .search import _endpoint_label

DASHBOARD_WIDGET_KEYS = (
    "server-metrics",
    "visitor-metrics",
    "currently-online",
    "backups",
    "release-notes",
    "meetings",
    "libraries",
    "files",
    "access-requests",
    "forms",
    "deletions",
)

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
FE_DASHBOARD_WIDGET_KEYS = ("fe-visitor-metrics", "fe-pages", "fe-forms", "fe-redirects", "fe-navigation")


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
        pending = Post.query.filter(Post.is_pending_review.is_(True), Post.is_archived.is_(False)).count()
        recent_pending = (
            Post.query.filter(
                Post.is_pending_review.is_(True), Post.is_archived.is_(False), Post.submitted_at.isnot(None)
            )
            .order_by(Post.submitted_at.desc())
            .first()
        )
        last_at = recent_pending.submitted_at if recent_pending else None
        rows.append(
            {
                "key": "submission",
                "name": "Announcements/Events Form",
                "subtitle": "Visitor submissions",
                "icon": "send",
                "url": url_for("main.posts", show="pending"),
                "attention": pending,
                "attention_label": "pending review",
                "total": (
                    Post.query.filter(Post.is_pending_review.isnot(None))
                    .filter(Post.submitted_at.isnot(None))
                    .count()
                ),
                "last_at": last_at,
                "enabled": bool(getattr(s, "submission_form_enabled", True)),
            }
        )
    # Story submission form — recovery story holding tank. Same
    # shape as the events/announcements row above but pointing at
    # the Stories admin's Pending tab. Gated on the stories module
    # being on so the row doesn't dangle a link to a disabled
    # surface.
    if s and getattr(s, "stories_enabled", False):
        pending = Story.query.filter(Story.is_pending_review.is_(True), Story.is_archived.is_(False)).count()
        recent_pending = (
            Story.query.filter(
                Story.is_pending_review.is_(True),
                Story.is_archived.is_(False),
                Story.submitted_at.isnot(None),
            )
            .order_by(Story.submitted_at.desc())
            .first()
        )
        last_at = recent_pending.submitted_at if recent_pending else None
        rows.append(
            {
                "key": "story",
                "name": "Story Submission Form",
                "subtitle": "Recovery stories",
                "icon": "book-open",
                "url": url_for("main.stories", show="pending"),
                "attention": pending,
                "attention_label": "pending review",
                "total": (Story.query.filter(Story.submitted_at.isnot(None)).count()),
                "last_at": last_at,
                "enabled": bool(getattr(s, "story_form_enabled", True)),
            }
        )
    # Contact form — always listed once SiteSetting exists, since the
    # contact page is portal-wide and not module-gated.
    if s is not None:
        unread = ContactSubmission.query.filter_by(is_read=False, is_archived=False).count()
        total = ContactSubmission.query.count()
        last = ContactSubmission.query.order_by(ContactSubmission.created_at.desc()).first()
        rows.append(
            {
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
            }
        )
    # Recovery Contacts — directory entries awaiting approval. Only listed when
    # the module is enabled; attention = entries still pending review.
    if s is not None and getattr(s, "recovery_contacts_enabled", False):
        pending = RecoveryContact.query.filter_by(approved=False).count()
        total = RecoveryContact.query.count()
        last = RecoveryContact.query.order_by(RecoveryContact.created_at.desc()).first()
        rows.append(
            {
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
            }
        )
    # Every CustomForm row. New custom forms surface here automatically;
    # the link routes through the form-submissions index pre-filtered to
    # that form so the operator lands directly on its submissions.
    try:
        custom_forms = CustomForm.query.order_by(CustomForm.title).all()
    except Exception:  # noqa: BLE001
        custom_forms = []
    for cf in custom_forms:
        total = FormSubmission.query.filter_by(form_id=cf.id).count()
        # "Attention" = un-archived, un-seen submissions (the same "new"
        # count the sidebar chip uses). Opening a submission's detail view
        # marks it seen and drops it from this count; archiving also clears
        # it. Lifetime total still shows alongside.
        new_count = FormSubmission.query.filter(
            FormSubmission.form_id == cf.id,
            FormSubmission.is_archived.is_(False),
            FormSubmission.is_seen.is_(False),
        ).count()
        last = (
            FormSubmission.query.filter_by(form_id=cf.id).order_by(FormSubmission.created_at.desc()).first()
        )
        rows.append(
            {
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
            }
        )
    total_attention = sum(r["attention"] for r in rows)
    total_submissions = sum(r["total"] for r in rows)
    # Attention-first sort with most recent activity as the tiebreaker
    # so the widget reads top-down as a to-do list.
    rows.sort(
        key=lambda r: (-r["attention"], -(r["last_at"].timestamp() if r["last_at"] else 0), r["name"].lower())
    )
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
    libraries = (
        Library.query.filter(Library.is_intergroup == False)  # noqa: E712
        .order_by(Library.name)
        .all()
    )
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
        access_requests = (
            AccessRequest.query.filter_by(status="pending", is_archived=False)
            .order_by(AccessRequest.created_at.desc())
            .limit(6)
            .all()
        )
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
        online_users = [
            u
            for u in _online_full
            if u.id != current_user.id
            and u.last_seen_at >= active_cutoff
            and (u.last_path or "").startswith("/tspro")
        ]
        online_count = len(online_users)
        from sqlalchemy import func as _sa_func

        from ..auth import currently_locked_usernames, user_lockout_expires_in

        locked_set = currently_locked_usernames()
        if locked_set:
            for u in User.query.filter(_sa_func.lower(User.username).in_(locked_set)).all():
                locked_accounts.append(
                    {
                        "id": u.id,
                        "username": u.username,
                        "expires_in_minutes": (user_lockout_expires_in(u.username) // 60) + 1,
                    }
                )
        # Most recent deletions across the portal — drives the new
        # admin-only Recent Deletions widget. Capped at 6 so the
        # widget stays compact; the full list lives at /delete-log.
        from ..models import DeletedFile as _DF

        recent_deletions = _DF.query.order_by(_DF.deleted_at.desc()).limit(6).all()
        # Visitor-metrics widget — top-line summary + 14-day sparkline
        # for the public frontend. Defensive: a brand-new install with
        # zero VisitorEvent rows still renders the widget (showing
        # zeros across the board) so the customize toggle's effect is
        # visible from the very first page load.
        try:
            from .. import visitor_metrics as _vm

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
            last_ok_run = (
                BackupRun.query.filter_by(status="ok").order_by(BackupRun.finished_at.desc()).first()
            )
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
            backup_recent_runs = BackupRun.query.order_by(BackupRun.started_at.desc()).limit(4).all()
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
    return render_template(
        "index.html",
        meetings=meetings,
        libraries=libraries,
        recent_files=recent_files,
        access_requests=access_requests,
        online_count=online_count,
        online_users=online_users,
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
        dashboard_order=dashboard_order,
    )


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
    from ..metrics import snapshot

    return jsonify(snapshot(current_app.config.get("DATA_DIR")))


@bp.route("/api/version")
@login_required
def api_version():
    from ..version import __build_id__, __version__

    return jsonify(version=__version__, build_id=__build_id__)


@bp.route("/api/updates")
@admin_required
def api_updates():
    """Settings > About, Check for updates: the newer release, or null."""
    import requests

    from .. import updates
    from ..version import __version__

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
    users = [u for u in users if u.id != current_user.id and (u.last_path or "").startswith("/tspro")]
    active_cutoff = datetime.utcnow() - ONLINE_WINDOW
    count = sum(1 for u in users if u.last_seen_at >= active_cutoff)
    return jsonify(
        count=count,
        users=[
            {
                "id": u.id,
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
                "is_idle": u.last_seen_at < active_cutoff,
            }
            for u in users
        ],
    )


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
            cleaned.append(key)
            seen.add(key)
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
    from .. import notifications as notif

    return render_template("_notifications_list.html", items=notif.active(current_user, prune=True))


@bp.route("/notifications/clear", methods=["POST"])
@login_required
def notifications_clear():
    """Clear one notification by its stable key. Returns the new
    uncleared count so the sidebar chip can update live."""
    from .. import notifications as notif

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
    from .. import notifications as notif

    cleared = notif.dismiss_all(current_user)
    return jsonify(ok=True, cleared=cleared, count=notif.unread_count(current_user))

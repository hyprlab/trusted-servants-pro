# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page people land on, the status APIs the admin polls and the
notification list."""

from datetime import datetime

from flask import abort, current_app, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .core import _get_site_setting, admin_required, bp
from .presence import ONLINE_WINDOW, _online_users
from .search import _endpoint_label

# Website overview tab widget keys. Same shape as the main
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


def _fe_dashboard_order(user):
    """Per-user order of widgets on the website overview tab.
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
    """Where everyone lands after signing in: the marathons. ``?settings=``
    and the like go along."""
    if not current_user.is_admin():
        return render_template("marathon_admin/no_access.html")
    if not _get_site_setting().setup_complete:
        return redirect(url_for("main.setup_step", step=1))
    return redirect(url_for("main.marathon_dashboard", **request.args.to_dict()))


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

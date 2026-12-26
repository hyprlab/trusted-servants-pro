# SPDX-License-Identifier: AGPL-3.0-or-later
"""The website admin hub: its dashboard, preview, thumbnails, on and
off switches, the Branding, Fonts and icons and Forms pages, and visitor
metrics."""

from flask import flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user

from .. import maintenance, website_overview
from ..models import CustomFont, CustomIcon, FrontendNavItem, db
from ..site_kind import overview_endpoint
from .core import _get_site_setting, _safe_referrer, admin_required, bp
from .dashboard import FE_DASHBOARD_WIDGET_KEYS, _fe_dashboard_order


@bp.route("/frontend/preview", methods=["POST"])
@admin_required
def frontend_staged_preview():
    """Render a public page with unsaved settings applied, for the live
    previews on the website pages. JSON body:
    ``{"path": "/meetings", "forms": [{"action": url, "fields": [[k, v]]}]}``.
    Nothing is saved: see ``app/staged_preview.py``."""
    from ..staged_preview import render_staged

    payload = request.get_json(silent=True) or {}
    html = render_staged(
        str(payload.get("path") or "/"),
        payload.get("forms") or [],
        overlays=("popups" if payload.get("overlays") == "popups" else bool(payload.get("overlays"))),
    )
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

    from ..staged_preview import render_staged

    overlays = "popups" if request.args.get("overlays") == "popups" else False
    html = render_staged(request.args.get("path") or "/", [], overlays=overlays)
    html = html.replace(
        "</head>",
        "<style>html,body{overflow:hidden!important;scrollbar-width:none}"
        "::-webkit-scrollbar{display:none}.fe-preview-banner{display:none!important}"
        "</style></head>",
        1,
    )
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
    flash("The website is live" if s.frontend_enabled else "The website is off", "success")
    return redirect(url_for(overview_endpoint(s)))


@bp.route("/frontend/maintenance")
@admin_required
def frontend_maintenance():
    """The page that covers the public site (app/maintenance.py)."""
    s = _get_site_setting()
    return render_template("frontend_maintenance.html", site=s, now=maintenance.get(s), says=maintenance)


@bp.route("/frontend/maintenance/save", methods=["POST"])
@admin_required
def frontend_maintenance_save():
    if maintenance.save(_get_site_setting(), request.form):
        db.session.commit()
        flash("Maintenance page saved", "success")
    else:
        flash("Enter the time as a date and a time", "danger")
    return redirect(url_for("main.frontend_maintenance"))


@bp.route("/frontend/maintenance/toggle", methods=["POST"])
@admin_required
def frontend_maintenance_toggle():
    s = _get_site_setting()
    s.maintenance_on = request.form.get("maintenance_on") == "1"
    db.session.commit()
    flash(
        "Visitors see the maintenance page" if s.maintenance_on else "Visitors see the website again",
        "success",
    )
    return redirect(url_for("main.frontend_maintenance"))


@bp.route("/frontend/autohide-sidebar-save", methods=["POST"])
@admin_required
def frontend_autohide_sidebar_save():
    """Per-user pref — collapse the outer app sidebar to a hamburger
    while the user is inside /frontend/… Saves to User.fe_admin_autohide_sidebar
    (default True). Body.fe-admin-autohide on every website page
    drives the existing mobile-hide CSS at all viewport widths when on."""
    current_user.fe_admin_autohide_sidebar = request.form.get("fe_admin_autohide_sidebar") == "1"
    db.session.commit()
    # The Hide main sidebar switch in the website subnav flips the layout
    # in place and saves in the background: no flash, no redirect.
    if request.headers.get("X-Requested-With") == "fetch":
        return jsonify(ok=True, on=current_user.fe_admin_autohide_sidebar)
    flash(
        "Sidebar auto-hide " + ("enabled" if current_user.fe_admin_autohide_sidebar else "disabled"),
        "success",
    )
    return redirect(_safe_referrer() or url_for("main.frontend_dashboard"))


@bp.route("/frontend/module-toggle", methods=["POST"])
@admin_required
def frontend_module_toggle():
    """Turn the Fellowship or the Marathon website (``kind``) on or off.
    Only one can be on: turning one on turns the other off (app/site_kind.py).
    With both off the sidebar entry is hidden, the admin's routes are blocked
    and the public address leads to the sign-in page."""
    from .. import site_kind

    s = _get_site_setting()
    kind = request.form.get("kind") if request.form.get("kind") in site_kind.LABELS else s.site_kind
    name = site_kind.LABELS[kind]
    if request.form.get("frontend_module_enabled") != "1":
        if s.site_kind == kind:
            s.frontend_module_enabled = False
            db.session.commit()
        flash(f"{name} turned off", "success")
        return redirect(_safe_referrer() or url_for("main.index"))
    site_kind.turn_on(s, kind)
    if s.is_marathon:
        from ..marathons.seed import ensure_site

        ensure_site(s)
    db.session.commit()
    flash(f"{name} turned on", "success")
    return redirect(url_for(site_kind.overview_endpoint(s)))


@bp.route("/frontend/")
@admin_required
def frontend_dashboard():
    """Website overview tab. Same dashboard-widget pattern as the
    home dashboard: a draggable grid of section widgets, each gated by
    a ``fe_dash_show_<slug>`` user pref. Per-user order persisted in
    ``fe_dash_order_json`` and drained back into ``_fe_dashboard_order``.
    The numbers come from ``app/website_overview.py``."""
    from ..forms_overview import form_rows
    from ..frontend import THEMES

    s = _get_site_setting()
    theme_key = s.frontend_theme or "classic"
    theme = next((t for t in THEMES if t["key"] == theme_key), {"name": theme_key})
    return render_template(
        "frontend_dashboard.html",
        site=s,
        fe_dashboard_order=_fe_dashboard_order(current_user),
        theme_name=theme.get("name") or theme_key,
        nav_items=FrontendNavItem.query.order_by(FrontendNavItem.position).all(),
        form_rows=form_rows(s),
        **website_overview.visitors(),
        **website_overview.pages(s),
        **website_overview.redirects(),
    )


@bp.route("/frontend/customize", methods=["POST"])
@admin_required
def fe_dashboard_customize():
    """Save the per-user website widget visibility toggles. Same
    shape as ``dashboard_customize`` — each checkbox value=1 → True,
    missing → False."""
    for slug in FE_DASHBOARD_WIDGET_KEYS:
        col = "fe_dash_show_" + slug.replace("fe-", "").replace("-", "_")
        setattr(current_user, col, request.form.get(col) == "1")
    current_user.fe_admin_autohide_sidebar = request.form.get("fe_admin_autohide_sidebar") == "1"
    db.session.commit()
    flash("Website overview updated", "success")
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
            cleaned.append(key)
            seen.add(key)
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
    return render_template(
        "frontend_fonts_icons.html", site=s, custom_icons=custom_icons, custom_fonts=custom_fonts
    )


@bp.route("/frontend/forms")
@admin_required
def frontend_forms():
    """Every form, built in and your own, as cards or a list; each opens
    its settings, where the selector menu moves between forms."""
    from ..content_index import form_groups

    s = _get_site_setting()
    return render_template("frontend_content_index.html", site=s, kind="form", groups=form_groups(s))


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
    """Legacy redirect — the standalone website Visitor Metrics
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
    from .. import visitor_metrics as vm

    return jsonify(
        summary=vm.summary(days=30),
        sparkline=vm.sparkline_views(days=14),
    )

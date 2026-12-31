# SPDX-License-Identifier: AGPL-3.0-or-later
"""The admin sidebar and the module switches: sidebar order, live counts,
module roles and the toggles for posts, stories, the email list, recovery
contacts and the blog."""

from flask import flash, jsonify, redirect, render_template, request, url_for
from flask_login import login_required

from .. import attention
from ..models import AccessRequest, NavLink, db
from ..runbook.starters import add_included
from .core import _get_site_setting, _safe_referrer, admin_required, bp


@bp.route("/settings/sidebar-save", methods=["POST"])
@admin_required
def sidebar_save():
    """Persist sidebar mode + manual order. Mode validates against the
    known set; manual JSON is parsed and only known keys are kept so a
    handcrafted POST can't poison the sidebar with stray entries."""
    import json as _json

    from ..sidebar import _MAIN_CATALOG  # noqa: WPS437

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
        from ..sidebar import PINNED_KEYS as _PINNED  # noqa: WPS437
        from ..sidebar import SECTION_KEYS as _SECTION_KEYS  # noqa: WPS437

        valid_section_keys = set(_SECTION_KEYS)
        # Pinned keys (Dashboard) are excluded from validation so they
        # can't be saved into the manual order — they're always rendered
        # first by the helper regardless of stored JSON.
        valid_main = {it["key"] for it in _MAIN_CATALOG if it["key"] not in _PINNED}
        # Intergroup keys are *dynamic* — the section's content includes
        # ``ig_email`` plus one ``ig_lib_<id>`` per Intergroup-flagged
        # library. Resolve the valid set from the live reorder catalog
        # so admin-added libraries don't get stripped out at save time.
        from ..sidebar import admin_reorder_catalog  # noqa: WPS437

        valid_intergroup = {it["key"] for it in admin_reorder_catalog(s).get("intergroup", [])}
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
    return jsonify(attention.counts(include_dashboard=include_dash))


@bp.route("/_sidebar/nav")
@login_required
def sidebar_nav_fragment():
    """Return the rendered inner-HTML of the sidebar nav. Used by the
    live-refresh JS so the sidebar reflects role / toggle / order
    changes immediately without a full page reload."""
    s = _get_site_setting()
    nav_items = NavLink.query.order_by(NavLink.position, NavLink.id).all()
    pending = AccessRequest.query.filter_by(status="pending", is_archived=False).count()
    return render_template("_sidebar_nav.html", site=s, nav_links=nav_items, pending_access_count=pending)


@bp.route("/_sidebar/order-manual")
@admin_required
def sidebar_order_manual_fragment():
    """Inner HTML of the Settings → Sidebar tab's manual drag-drop
    section. Used by the live-refresh JS so the manual reorder list
    mirrors which module-gated items are on immediately after a
    module change, without a page reload."""
    s = _get_site_setting()
    nav_items = NavLink.query.order_by(NavLink.position, NavLink.id).all()
    return render_template("_sidebar_order_manual.html", site=s, nav_links=nav_items)


@bp.route("/settings/module-role-save", methods=["POST"])
@admin_required
def module_role_save():
    """Update a single module's required-role gate. Form posts a hidden
    ``module`` key that maps to one of the four supported columns; only
    pre-validated keys are accepted so a handcrafted POST can't toggle
    arbitrary settings."""
    from ..permissions import ROLE_TIER_KEYS

    s = _get_site_setting()
    module = (request.form.get("module") or "").strip()
    role = (request.form.get("required_role") or "").strip().lower()
    columns = {
        "intergroup": "intergroup_required_role",
        "intergroup_module": "intergroup_module_required_role",
        "zoom_tech": "zoom_tech_required_role",
        "posts": "posts_required_role",
        "stories": "stories_required_role",
        "blog": "blog_required_role",
        "frontend_module": "frontend_module_required_role",
        "trusted_servants": "trusted_servants_required_role",
        "recovery_contacts": "recovery_contacts_required_role",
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


@bp.route("/settings/stories-toggle", methods=["POST"])
@admin_required
def stories_toggle():
    s = _get_site_setting()
    s.stories_enabled = request.form.get("stories_enabled") == "1"
    db.session.commit()
    flash("Stories " + ("enabled" if s.stories_enabled else "disabled"), "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/trusted-servants-toggle", methods=["POST"])
@admin_required
def trusted_servants_toggle():
    s = _get_site_setting()
    s.trusted_servants_enabled = request.form.get("trusted_servants_enabled") == "1"
    db.session.commit()
    flash(
        "Trusted Servants Email List " + ("enabled" if s.trusted_servants_enabled else "disabled"), "success"
    )
    return redirect(_safe_referrer() or url_for("main.index"))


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


@bp.route("/settings/runbook-toggle", methods=["POST"])
@admin_required
def runbook_toggle():
    s = _get_site_setting()
    s.runbook_enabled = request.form.get("runbook_enabled") == "1"
    db.session.commit()
    add_included()
    flash("Run Book " + ("enabled" if s.runbook_enabled else "disabled"), "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/blog-toggle", methods=["POST"])
@admin_required
def blog_toggle():
    s = _get_site_setting()
    s.blog_enabled = request.form.get("blog_enabled") == "1"
    db.session.commit()
    flash("Blog " + ("enabled" if s.blog_enabled else "disabled"), "success")
    return redirect(_safe_referrer() or url_for("main.index"))

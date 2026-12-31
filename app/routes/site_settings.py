# SPDX-License-Identifier: AGPL-3.0-or-later
"""Site-wide admin settings: branding, the public URL, the admin nav
links, the icon and sharing images, the Public Information Chair, the
help contact and each user's theme."""

import time

from flask import abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .. import help_contact
from ..models import NavLink, db
from .core import _get_site_setting, _safe_referrer, admin_required, bp
from .locations import _sync_pic_officer
from .uploads import _cleanup_retired_asset, _save_upload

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
        logo_src = (
            (url_for("public.site_footer_logo") + f"?v={int(time.time())}") if s.footer_logo_filename else ""
        )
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


@bp.route("/settings/help-contact-save", methods=["POST"])
@admin_required
def help_contact_save():
    help_contact.choose(_get_site_setting(), request.form)
    db.session.commit()
    flash("Help contact updated", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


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

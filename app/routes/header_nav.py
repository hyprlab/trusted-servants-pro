# SPDX-License-Identifier: AGPL-3.0-or-later
"""The frontend header: the utility bar, alert bars, header and mega menu
appearance, navigation items and the Header, Navigation, Branding and Fonts
and icons saves."""

import json
import re as _re

from flask import abort, flash, g, jsonify, redirect, render_template, request, url_for

from ..models import FrontendNavItem, db
from .core import _get_site_setting, _safe_referrer, admin_required, bp
from .frontend_helpers import _dynbg_config_from_form
from .uploads import _cleanup_retired_asset, _save_upload

ALERT_ICONS = {
    "",
    "info",
    "alert-triangle",
    "bell",
    "megaphone",
    "star",
    "heart",
    "calendar",
    "zap",
    "mail",
    "phone",
    "help-circle",
}
HEX_RE = None


def _apply_alert_form(s, form, prefix):
    """Save one alert-bar (top or header) from a POST form. prefix is 'top' or 'header'."""
    import re

    global HEX_RE
    if HEX_RE is None:
        HEX_RE = re.compile(r"#[0-9a-fA-F]{6}")
    setattr(s, f"{prefix}_alert_enabled", form.get(f"{prefix}_alert_enabled") == "1")
    setattr(s, f"{prefix}_alert_message", (form.get(f"{prefix}_alert_message") or "").strip() or None)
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

    from ..utility_bar import parse_form_items, parse_form_payload, serialise_items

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
    left = parse_form_payload(request.form, "left")
    right = parse_form_payload(request.form, "right")
    if left is None:
        left = parse_form_items(request.form, "left")
    if right is None:
        right = parse_form_items(request.form, "right")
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
        try:
            i = int(idx)
        except (TypeError, ValueError):
            i = -1
        if side == "left" and 0 <= i < len(left):
            chosen = f"left:{i}"
        if side == "right" and 0 <= i < len(right):
            chosen = f"right:{i}"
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

_HEX = _re.compile(r"#[0-9a-fA-F]{6}")


def _all_fonts_list():
    from ..fonts import all_fonts

    return all_fonts()


def _font_overrides(s):
    try:
        return json.loads(s.frontend_fonts_json or "{}") or {}
    except (ValueError, TypeError):
        return {}


def _font_theme_defaults(theme_key):
    from ..fonts import THEME_DEFAULTS

    return THEME_DEFAULTS.get(theme_key) or THEME_DEFAULTS.get("classic") or {}


def _save_header_appearance(s, form):
    """Apply Design → Header: the bar's width, height and logo size, and
    the utility and alert bar colors in light and dark. A dark color equal
    to its light one is stored empty, which means "same as light". The
    caller commits."""
    from ..widths import normalize_width_mode

    def _int(name, lo, hi, default):
        try:
            v = int(form.get(name) or default)
        except ValueError:
            v = default
        return max(lo, min(v, hi))

    s.frontend_header_width_mode = normalize_width_mode(
        form.get("frontend_header_width_mode"), s.frontend_header_width_mode or "boxed"
    )
    s.frontend_header_max_width = _int("frontend_header_max_width", 600, 2400, 1160)
    s.frontend_header_padding_pct = _int("frontend_header_padding_pct", 0, 20, 5)
    s.frontend_header_height = _int("frontend_header_height", 48, 100, 72)
    s.frontend_logo_width = _int("frontend_logo_width", 16, 200, 40)
    for base in (
        "utility_bar_bg_color",
        "utility_bar_text_color",
        "header_alert_bg_color",
        "header_alert_text_color",
    ):
        light = (form.get(base) or "").strip()
        dark = (form.get(base + "_dark") or "").strip()
        if _HEX.fullmatch(light):
            setattr(s, base, light)
        if base + "_dark" in form:
            setattr(
                s,
                base + "_dark",
                dark if _HEX.fullmatch(dark) and dark.lower() != (light or "").lower() else None,
            )


def _save_mega_appearance(s, form):
    """Apply the mega menu panel settings from the Design page's Mega menu
    tab to ``s``. Every field posts on each save, so an unchecked switch
    reads as off. The caller commits."""
    bg = (form.get("frontend_mega_bg_color") or "").strip()
    fg = (form.get("frontend_mega_text_color") or "").strip()
    if _HEX.fullmatch(bg):
        s.frontend_mega_bg_color = bg
    if _HEX.fullmatch(fg):
        s.frontend_mega_text_color = fg
    # Independent dark-mode colours.
    bgd = (form.get("frontend_mega_bg_color_dark") or "").strip()
    fgd = (form.get("frontend_mega_text_color_dark") or "").strip()
    if _HEX.fullmatch(bgd):
        s.frontend_mega_bg_color_dark = bgd
    if _HEX.fullmatch(fgd):
        s.frontend_mega_text_color_dark = fgd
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
    from .. import dynbg as _dynbg

    s.frontend_mega_bg_dynamic_key = _dynbg.normalize(form.get("frontend_mega_bg_dynamic_key"))
    s.frontend_mega_bg_dynbg_config_json = _dynbg_config_from_form(form, "frontend_mega_bg_dynbg_config_json")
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

    s.frontend_megamenu_heading_size = _read_pct("frontend_megamenu_heading_size", 50, 200)
    s.frontend_megamenu_subheading_size = _read_pct("frontend_megamenu_subheading_size", 50, 200)


# The mega menu layouts are drawn for up to three columns side by side.
MEGAMENU_MAX_COLUMNS = 3


def _apply_nav_item_form(item, form):
    from ..forms_registry import form_keys as _form_keys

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
    s.frontend_apple_touch_icon_name = (request.form.get("frontend_apple_touch_icon_name") or "").strip()[
        :100
    ] or None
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
    from ..forms_registry import all_forms

    s = _get_site_setting()
    nav_items = FrontendNavItem.query.order_by(FrontendNavItem.position, FrontendNavItem.id).all()
    mm_item = None
    raw = (request.args.get("item") or "").strip()
    if raw.isdigit():
        mm_item = next((n for n in nav_items if n.id == int(raw)), None)
    return render_template(
        "frontend_header.html", site=s, nav_items=nav_items, mm_item=mm_item, form_registry_all=all_forms()
    )


@bp.route("/frontend/navigation")
@admin_required
def frontend_navigation():
    """Navigation now lives on the Header page's Menu tab."""
    return redirect(url_for("main.frontend_header") + "#menu")

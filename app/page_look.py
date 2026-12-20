# SPDX-License-Identifier: AGPL-3.0-or-later
"""A page's look: its width, spacing, background and particles.

The builder's Page settings panel (static/builder/js/page-settings.js)
edits it; the page's edit screen carries it as fields out of sight, so a
save, a draft, History and the MCP tools treat it like any other setting.
This module is the one place that names those fields, reads them from a
form (``from_form``) and writes them out (``form_values``).

``PageView`` is a page with other values laid over it, for drawing a draft
or unsaved changes without touching the row.
"""

import json
import re

from flask import g, url_for

from . import dynbg
from .design import DESIGN_FIELDS_BY_KEY, resolve_design
from .login_bg import EFFECTS
from .models import MediaItem, db
from .widths import normalize_width_mode

# Whole-number settings: column -> (lowest, highest, default).
RANGES = {
    "max_width": (640, 1600, 1160),
    "full_padding_pct": (0, 20, 4),
    "pad_top": (0, 400, 80),
    "pad_bottom": (0, 400, 96),
    "pad_x": (0, 200, 16),
    "section_gap": (0, 200, 32),
    "block_margin_y": (0, 80, 12),
    "bg_tile_scale": (25, 400, 100),
    "particle_speed": (10, 300, 100),
    "particle_size": (10, 300, 100),
    "particle_opacity": (0, 100, 100),
}
# The sign-in screen's particle effects (static/js/login_fx.js); a page
# with none has a blank ``particle_effect``.
PARTICLE_EFFECTS = tuple(e for e in EFFECTS if e != "off")
PARTICLE_FIELDS = (
    "particle_effect",
    "particle_speed",
    "particle_size",
    "particle_opacity",
    "particle_color",
    "particle_color_dark",
    "particle_color_dark_mode",
)
BG_MODES = ("cover", "tile")
DARK_MODES = ("same", "auto", "manual")
# What ``bg_image_media_id`` posts to take the image off the page.
NO_IMAGE = "none"

_HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def clean_color(value):
    """A hex color, or ``token:<key>`` for a color set in Design (kept as
    a reference, so the page follows it), else None."""
    value = (value or "").strip()
    if value.lower().startswith("token:"):
        key = value[6:]
        field = DESIGN_FIELDS_BY_KEY.get(key)
        return f"token:{key}" if field and field.get("kind") == "color" else None
    return value if _HEX.match(value) else None


def _choice(form, name, allowed):
    """The posted choice, or the first allowed one."""
    value = str(form.get(name) or "").strip().lower()
    return value if value in allowed else allowed[0]


def _whole(form, name):
    low, high, default = RANGES[name]
    value = form.get(name)
    try:
        value = default if value in (None, "") else int(value)
    except (TypeError, ValueError):
        value = default
    return max(low, min(high, value))


def particle_values(source):
    """The particle columns from a form, or from a page in an export
    bundle, checked. One made before pages had particles has none."""
    return {
        "particle_effect": _choice(source, "particle_effect", ("", *PARTICLE_EFFECTS)) or None,
        "particle_speed": _whole(source, "particle_speed"),
        "particle_size": _whole(source, "particle_size"),
        "particle_opacity": _whole(source, "particle_opacity"),
        "particle_color": clean_color(source.get("particle_color")),
        "particle_color_dark": clean_color(source.get("particle_color_dark")),
        "particle_color_dark_mode": _choice(source, "particle_color_dark_mode", DARK_MODES),
    }


def from_form(form):
    """The page columns a form posts, checked. The colors only when the
    form has them (``bg_color_present``), so a partial one keeps them; the
    image is the caller's (a File Browser pick or an upload)."""
    from .routes.frontend_helpers import _dynbg_config_from_form

    look = {name: _whole(form, name) for name in RANGES}
    look["width_mode"] = normalize_width_mode(form.get("width_mode"), "boxed")
    look["bg_mode"] = _choice(form, "bg_mode", BG_MODES)
    look["bg_dynamic_key"] = dynbg.normalize(form.get("bg_dynamic_key"))
    look["bg_dynbg_config_json"] = _dynbg_config_from_form(form, "bg_dynbg_config_json")
    look.update(particle_values(form))
    if form.get("bg_color_present") == "1":
        look["bg_color"] = clean_color(form.get("bg_color"))
        look["bg_color_dark"] = clean_color(form.get("bg_color_dark"))
        look["bg_color_dark_mode"] = _choice(form, "bg_color_dark_mode", DARK_MODES)
    return look


def _blob(value):
    return json.dumps(value, separators=(",", ":")) if value else ""


def form_values(page):
    """Every look field of a page as its form posts it, ``from_form``'s
    other direction. The dynamic background goes out under the key the
    page draws (an older one's ``-classic`` twin) with its settings per
    mode, so the first save writes down what was seen."""
    config = dynbg.decode_config(page.bg_dynbg_config_json)
    values = {}
    for name, (_low, _high, default) in RANGES.items():
        value = getattr(page, name, None)
        values[name] = str(default if value is None else value)
    values.update(
        width_mode=normalize_width_mode(page.width_mode, "site"),
        bg_mode=page.bg_mode or BG_MODES[0],
        bg_dynamic_key=dynbg.render_key(page.bg_dynamic_key, page.bg_dynbg_config_json) or "",
        bg_dynbg_config_json__modes=_blob(dynbg.normalize_modes(config["modes"], fill_defaults=False)),
        bg_dynbg_config_json__animate_off="1" if config.get("animate") is False else "",
        bg_dynbg_config_json__knobs=_blob(config.get("knobs")),
        bg_color_present="1",
        bg_color=page.bg_color or "",
        bg_color_dark=page.bg_color_dark or "",
        bg_color_dark_mode=page.bg_color_dark_mode or DARK_MODES[0],
        bg_image_media_id=_image_id(page.bg_image_filename),
        particle_effect=page.particle_effect or "",
        particle_color=page.particle_color or "",
        particle_color_dark=page.particle_color_dark or "",
        particle_color_dark_mode=page.particle_color_dark_mode or DARK_MODES[0],
    )
    return values


def _image_id(stored):
    """The background image as ``bg_image_media_id`` posts it: its Media
    library id, "none", or blank (keep it) for one the library lacks."""
    if not stored:
        return NO_IMAGE
    item = MediaItem.query.filter_by(stored_filename=stored).first()
    return str(item.id) if item else ""


def particle_inks(page, site):
    """The particles' color in light and in dark mode, as hexes: the
    page's own, else the site's text colors, which show on any page."""
    design = resolve_design(site)

    def hex_of(value):
        value = value or ""
        return design.get(value[6:]) if value.startswith("token:") else value

    light = hex_of(page.particle_color)
    dark = light or design.get("color_text_dark")
    light = light or design.get("color_text")
    if page.particle_color_dark_mode in ("auto", "manual"):
        dark = hex_of(page.particle_color_dark) or dark
    return light, dark


class PageView:
    """A page with ``values`` laid over its columns, read only. The row
    itself is never changed, so nothing here can be saved by accident."""

    def __init__(self, page, values=None):
        self._page = page
        self._values = dict(values or {})

    def __getattr__(self, name):
        values = self.__dict__.get("_values", {})
        return values[name] if name in values else getattr(self.__dict__["_page"], name)


def draft_values(page):
    """A published page's pending draft, or an empty dict."""
    if not page.draft_json or not page.is_published:
        return {}
    try:
        draft = json.loads(page.draft_json)
    except (ValueError, TypeError):
        return {}
    return draft if isinstance(draft, dict) else {}


def draft_view(page):
    """The page as its edit screen and builder show it: with its draft."""
    return PageView(page, draft_values(page))


def unsaved_view(page, form):
    """The page as a form's unsaved look fields would leave it."""
    values = {**draft_values(page), **from_form(form)}
    picked = (form.get("bg_image_media_id") or "").strip()
    if picked == NO_IMAGE:
        values["bg_image_filename"] = None
    elif picked.isdigit():
        item = db.session.get(MediaItem, int(picked))
        if item and item.stored_filename:
            values["bg_image_filename"] = item.stored_filename
    return PageView(page, values)


def bg_image_url(page):
    """The address of a page's background image. The public one serves
    only what is live, so a view or a staged preview uses the builder's."""
    if isinstance(page, PageView) or g.get("staged_preview"):
        return url_for("builder.page_bg", doc_id=page.id, stored=page.bg_image_filename)
    version = int(page.updated_at.timestamp()) if page.updated_at else 0
    return url_for("public.public_page_bg", page_id=page.id, v=version)

# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reading and saving design values: the theme-plus-override resolver, the
form parser, dark-color derivation, and the Design screen's data.
"""

import json

from .fields import DESIGN_FIELDS, DESIGN_FIELDS_BY_KEY
from .scales import _HEX_RE, SCALES, SHADOW_SCALE_COMPONENTS
from .theme_defaults import THEME_DEFAULTS


def derive_dark_color(hex_str):
    """Return a dark-mode-friendly variant of an arbitrary hex color.

    Strategy: convert to HLS, preserve hue + saturation, clamp lightness
    into a dark band (12% or 16% depending on saturation so very
    saturated colours don't disappear into black). Returns None on
    invalid input. Used by the two-panel split's dark-mode-aware bg
    toggle so an admin's chosen pastel automatically gets a sensible
    dark companion in dark mode."""
    import colorsys

    if not isinstance(hex_str, str) or not _HEX_RE.match(hex_str):
        return None
    h = hex_str.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) == 8:  # drop alpha; we only emit #rrggbb output
        h = h[:6]
    try:
        r = int(h[0:2], 16) / 255.0
        g = int(h[2:4], 16) / 255.0
        b = int(h[4:6], 16) / 255.0
    except ValueError:
        return None
    hue, light, sat = colorsys.rgb_to_hls(r, g, b)
    new_l = 0.16 if sat > 0.5 else 0.12
    nr, ng, nb = colorsys.hls_to_rgb(hue, new_l, sat)
    return f"#{int(nr * 255):02x}{int(ng * 255):02x}{int(nb * 255):02x}"


def _coerce(field, value):
    """Validate + coerce a single override value. Returns the safe value
    or None if the input is invalid (caller skips invalid overrides)."""
    if value is None:
        return None
    kind = field["kind"]
    if kind == "color":
        if isinstance(value, str) and _HEX_RE.match(value):
            return value
    elif kind == "scale":
        scale = SCALES.get(field.get("scale")) or {}
        if value in scale:
            return value
    elif kind == "select":
        if value in field.get("choices", []):
            return value
    elif kind == "int":
        try:
            iv = int(value)
        except (TypeError, ValueError):
            return None
        lo = field.get("min", 0)
        hi = field.get("max", 1_000_000)
        if lo <= iv <= hi:
            return iv
    elif kind == "text":
        if isinstance(value, str):
            v = value.strip()
            if 0 < len(v) <= field.get("max_len", 80):
                return v
    return None


def resolve_design(site):
    """Layer site overrides on top of the active theme's defaults."""
    theme = (site.frontend_theme if site else None) or "classic"
    base = dict(THEME_DEFAULTS.get(theme) or THEME_DEFAULTS["classic"])
    if site and site.is_marathon:
        from ..marathons import settings as marathon_settings

        return {**THEME_DEFAULTS["classic"], **marathon_settings.design_tokens(site)}
    raw = (site.frontend_design_json if site else None) or ""
    try:
        overrides = json.loads(raw) if raw else {}
    except (ValueError, TypeError):
        overrides = {}
    for key, val in (overrides or {}).items():
        f = DESIGN_FIELDS_BY_KEY.get(key)
        if not f:
            continue
        coerced = _coerce(f, val)
        if coerced is not None:
            base[key] = coerced
    return base


def parse_design_form(form):
    """Read posted form fields keyed ``design_<token_key>`` and return a
    dict of valid overrides only. Empty / missing / invalid inputs are
    treated as 'not overridden' so the theme default takes over.

    Color fields are gated by a ``design_<key>_enabled`` checkbox: native
    ``<input type=color>`` always submits a value, so without the
    checkbox we couldn't tell "user picked this colour" from "user left
    it on the theme default". When the checkbox is missing, the colour
    is treated as not-overridden."""
    out = {}
    for f in DESIGN_FIELDS:
        if f["kind"] == "color" and form.get("design_" + f["key"] + "_enabled") != "1":
            continue
        raw = form.get("design_" + f["key"])
        if raw is None:
            continue
        if isinstance(raw, str) and not raw.strip():
            continue
        coerced = _coerce(f, raw)
        if coerced is not None:
            out[f["key"]] = coerced
    return out


# ----- Design page presentation ---------------------------------------
# Slider stops for the admin Design page, per scale: (key, tick label
# under the track, readout beside the label). Keys must match the scale
# dicts above; "weight" covers WEIGHT_KEYS.
SCALE_UI = {
    "border_width": [
        ("0", "0", "None"),
        ("1", "1", "1px"),
        ("2", "2", "2px"),
        ("3", "3", "3px"),
        ("4", "4", "4px"),
    ],
    "shadow": [
        ("none", "None", "None"),
        ("sm", "S", "Small"),
        ("md", "M", "Medium"),
        ("lg", "L", "Large"),
        ("xl", "XL", "Extra large"),
    ],
    "radius": [
        ("none", "0", "Square"),
        ("sm", "4", "4px"),
        ("md", "8", "8px"),
        ("lg", "16", "16px"),
        ("pill", "Pill", "Pill"),
    ],
    "transition": [
        ("none", "Off", "Instant"),
        ("fast", "Fast", "Fast, 120ms"),
        ("normal", "Normal", "Normal, 200ms"),
        ("slow", "Slow", "Slow, 320ms"),
    ],
    "transform": [
        ("none", "None", "No lift"),
        ("lift-sm", "1px", "Lifts 1px"),
        ("lift-md", "2px", "Lifts 2px"),
        ("lift-lg", "4px", "Lifts 4px"),
    ],
    "weight": [
        ("400", "400", "Regular"),
        ("500", "500", "Medium"),
        ("600", "600", "Semibold"),
        ("700", "700", "Bold"),
        ("800", "800", "Extra bold"),
    ],
}


def design_studio_data(site):
    """Everything the admin Design page needs: the active theme's
    defaults, the valid saved overrides, and the scales and shadow parts
    its live preview resolves tokens through."""
    theme = (site.frontend_theme if site else None) or "classic"
    defaults = THEME_DEFAULTS.get(theme) or THEME_DEFAULTS["classic"]
    raw = (site.frontend_design_json if site else None) or ""
    try:
        saved = json.loads(raw) if raw else {}
    except (ValueError, TypeError):
        saved = {}
    overrides = {}
    for key, val in (saved or {}).items():
        f = DESIGN_FIELDS_BY_KEY.get(key)
        coerced = _coerce(f, val) if f else None
        if coerced is not None:
            overrides[key] = coerced
    return {
        "defaults": defaults,
        "overrides": overrides,
        "scales": SCALES,
        "scale_ui": SCALE_UI,
        "shadow_parts": SHADOW_SCALE_COMPONENTS,
    }

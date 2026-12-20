# SPDX-License-Identifier: AGPL-3.0-or-later
"""Per-template appearance overrides (background, fonts, sizes, typography)
and the CSS variables they resolve to.
"""

import re as _re_tpl

# ---------------------------------------------------------------------------
# Per-template appearance overrides.
#
# Stored as a JSON blob on SiteSetting.frontend_template_settings_json keyed
# by content-type then template key. Each leaf is a dict with:
#   bg            — hex color (page background) or "" to fall through to the
#                   site's design tokens
#   heading_font  — font key from app.fonts (inter / fraunces / custom:N)
#                   or "" for theme default
#   body_font     — same shape as heading_font
#   heading_size  — int percent scale (default 100)
#   body_size     — int percent scale (default 100)
#   heading_weight, heading_spacing, heading_case, heading_link_hover,
#   body_weight, body_line_height — a key from TPL_TYPE_CHOICES
#
# Resolves at render time into a CSS-vars string injected onto the template's
# top-level <section> via inline style. Each template's CSS reads those vars
# (--tpl-bg, --tpl-heading-font, --tpl-body-font, --tpl-heading-scale,
# --tpl-body-scale) with the page-level design tokens as fallback — so when
# a value is empty the template falls through to the global Design page.
# ---------------------------------------------------------------------------


_HEX_RE_TPL = _re_tpl.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")

# Typography settings every page template offers besides font and size:
# setting -> (CSS variable, [(stored key, label, CSS value)]). The rules
# that apply them to any layout are under "Per-template typography" in
# static/css/frontend/page-blocks.css.
_TPL_WEIGHTS = [
    ("300", "Light", "300"),
    ("400", "Regular", "400"),
    ("500", "Medium", "500"),
    ("600", "Semibold", "600"),
    ("700", "Bold", "700"),
    ("800", "Extra bold", "800"),
    ("900", "Black", "900"),
]
TPL_TYPE_CHOICES = {
    "heading_weight": ("--tpl-heading-weight", _TPL_WEIGHTS),
    "heading_spacing": (
        "--tpl-heading-spacing",
        [
            ("tighter", "Tighter", "-0.03em"),
            ("tight", "Tight", "-0.015em"),
            ("normal", "Normal", "0"),
            ("wide", "Wide", "0.03em"),
            ("wider", "Wider", "0.08em"),
        ],
    ),
    "heading_case": (
        "--tpl-heading-case",
        [("none", "As typed", "none"), ("uppercase", "Uppercase", "uppercase")],
    ),
    "heading_link_hover": (
        "--tpl-heading-link-hover",
        [("underline", "Underline", "underline"), ("none", "No underline", "none")],
    ),
    "body_weight": ("--tpl-body-weight", _TPL_WEIGHTS[:5]),
    "body_line_height": (
        "--tpl-body-line",
        [
            ("compact", "Compact", "1.4"),
            ("normal", "Normal", "1.6"),
            ("relaxed", "Relaxed", "1.8"),
            ("loose", "Loose", "2"),
        ],
    ),
}


def template_settings(site, kind, key):
    """Return the saved per-template overrides as a dict, with sane defaults
    for any missing keys. Never raises — bad/missing JSON returns the
    all-defaults dict so the page still renders.

    ``heading_size`` / ``body_size`` are absolute font sizes in *rem*.
    A value of ``0`` means "no override" (the template falls through to its
    own responsive default). Valid range is 0.5–4.0 rem."""
    import json

    defaults = {
        "bg": "",
        "bg_dark": "",
        "bg_dark_mode": "same",
        "heading_font": "",
        "body_font": "",
        "heading_size": 0.0,
        "body_size": 0.0,
        **{k: "" for k in TPL_TYPE_CHOICES},
    }
    raw = (site.frontend_template_settings_json if site else None) or ""
    if not raw:
        return defaults
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return defaults
    leaf = ((data.get(kind) or {}).get(key)) or {}
    out = dict(defaults)
    if isinstance(leaf.get("bg"), str) and _HEX_RE_TPL.match(leaf["bg"]):
        out["bg"] = leaf["bg"]
    if isinstance(leaf.get("bg_dark"), str) and _HEX_RE_TPL.match(leaf["bg_dark"]):
        out["bg_dark"] = leaf["bg_dark"]
    if leaf.get("bg_dark_mode") in ("same", "auto", "manual"):
        out["bg_dark_mode"] = leaf["bg_dark_mode"]
    if isinstance(leaf.get("heading_font"), str):
        out["heading_font"] = leaf["heading_font"].strip()
    if isinstance(leaf.get("body_font"), str):
        out["body_font"] = leaf["body_font"].strip()
    for k in ("heading_size", "body_size"):
        try:
            v = float(leaf.get(k))
            if 0.5 <= v <= 4.0:
                out[k] = round(v, 1)
        except (TypeError, ValueError):
            pass
    for k, (_var, choices) in TPL_TYPE_CHOICES.items():
        if leaf.get(k) in {c[0] for c in choices}:
            out[k] = leaf[k]
    # Pass through every dynbg-related leaf key so the admin's
    # customize panel and the public-render shell can both read what
    # was saved. Earlier the function silently dropped these keys
    # (returning only the bg/font/size five), which made every save
    # via the new customize panel appear to "not stick" — the picker
    # opened the next time with an empty current value because
    # `settings.get('bg_dynamic_key')` always returned None even
    # after the JSON had recorded `aurora-blobs`.
    for k in (
        "bg_dynamic_key",
        "bg_dynbg_overlay",
        "bg_dynbg_colors",
        "bg_dynbg_overlay_scope",
        "bg_dynbg_overlay_size",
        "bg_dynbg_overlay_intensity",
        "bg_dynbg_randomize_colors",
        "bg_dynbg_randomize_positions",
        "bg_dynbg_animate",
        "bg_dynbg_tone",
        "bg_dynbg_modes",
        "bg_dynbg_knobs",
        # `bg_dynbg_v` marks a leaf written since the light/dark
        # rework and `bg_dynbg_pastel_light` is the retired
        # light-mode wash — the classic-recipe fallback reads both
        # (see dynbg.render_key / _legacy_mode_from), so they have
        # to survive this allowlist or every per-template surface
        # would look un-migrated forever.
        "bg_dynbg_v",
        "bg_dynbg_pastel_light",
        # Classic blog detail rail toggles — present only when
        # explicitly disabled, so a missing key means "show".
        "show_related_widget",
        "show_categories_widget",
        # Card body preview controls (announcements + events list
        # templates). Missing keys fall through to the per-list
        # default in the partial.
        "card_body_mode",
        "card_body_max_chars",
    ):
        if k in leaf:
            out[k] = leaf[k]
    return out


def _fluid_clamp(rem, abs_floor, min_vp=320, max_vp=1200):
    """Convert a desktop-intent rem override into a mobile-aware
    ``clamp(min, calc(offset + slope*vw), max)`` expression that
    interpolates linearly between ``min_vp`` (mobile floor) and
    ``max_vp`` (the admin's intended desktop size).

    Result for a 4rem override with 1.25rem floor over the default
    320–1200px range::

        clamp(2rem, calc(1.273rem + 3.64vw), 4rem)

    At 320px viewport: ≈2rem (the floor).
    At 768px viewport: ≈3.02rem.
    At 1200px viewport and beyond: 4rem (the max, capped).

    When the override value is small enough that the floor would meet
    or exceed it, the expression collapses to a plain rem constant —
    no scaling needed."""
    floor = max(abs_floor, round(rem * 0.5, 2))
    floor = min(rem, floor)
    if floor >= rem:
        return f"{rem:.2f}rem".rstrip("0").rstrip(".")
    diff_px = (rem - floor) * 16
    span_px = max_vp - min_vp
    slope_vw = round(diff_px / span_px * 100, 2)  # vw units
    offset_px = floor * 16 - (diff_px / span_px) * min_vp
    offset_rem = round(offset_px / 16, 3)
    return f"clamp({floor:g}rem, calc({offset_rem}rem + {slope_vw}vw), {rem:.2f}rem)".replace(
        ".00rem)", "rem)"
    )


def template_css_vars(settings):
    """Inline ``style=""`` value for the template's top-level section.
    Empty/default values are skipped so the template falls through to the
    page-level design tokens / template responsive defaults.

    Heading and body size overrides are emitted as ``clamp()`` expressions
    so the admin-chosen rem value behaves as the *desktop* size and shrinks
    on narrow viewports — matching the responsive behavior of each
    template's built-in defaults."""

    parts = []
    bg = settings.get("bg")
    if bg:
        parts.append(f"--tpl-bg: {bg};")
        # Dark-mode variant. `bg_dark_mode` is 'same' (no override),
        # 'auto' (use the Design "Surface — Darkmode" token so the
        # template tracks the admin's site palette), or 'manual' (use
        # the admin-provided `bg_dark` hex; fall back to the token if
        # blank). Emitted as `--tpl-bg-dark`; the global rule under
        # `html[data-theme="dark"] [style*="--tpl-bg-dark"]` swaps
        # `--tpl-bg` to it so every consumer of the variable picks up
        # the dark colour automatically.
        bg_dm_mode = (settings.get("bg_dark_mode") or "same").strip()
        bg_dark_val = None
        if bg_dm_mode == "auto":
            bg_dark_val = "var(--fe-color-surface-dark)"
        elif bg_dm_mode == "manual":
            manual = (settings.get("bg_dark") or "").strip()
            bg_dark_val = manual or "var(--fe-color-surface-dark)"
        if bg_dark_val:
            parts.append(f"--tpl-bg-dark: {bg_dark_val};")
    type_vars = template_type_vars(settings)
    if type_vars:
        parts.append(type_vars)
    return " ".join(parts)


def template_type_vars(settings):
    """The typography part of ``template_css_vars``: fonts, sizes and the
    TPL_TYPE_CHOICES settings. List pages put only this on their outer
    element, since their background comes from the dynamic background."""
    from ..fonts import font_stack

    parts = []
    if settings.get("heading_font"):
        parts.append(f"--tpl-heading-font: {font_stack(settings['heading_font'])};")
    if settings.get("body_font"):
        parts.append(f"--tpl-body-font: {font_stack(settings['body_font'])};")
    hs = settings.get("heading_size") or 0
    if hs:
        parts.append(f"--tpl-heading-size: {_fluid_clamp(hs, 1.25)};")
    bs = settings.get("body_size") or 0
    if bs:
        parts.append(f"--tpl-body-size: {_fluid_clamp(bs, 1.0)};")
    for k, (var, choices) in TPL_TYPE_CHOICES.items():
        css = next((c[2] for c in choices if c[0] == settings.get(k)), None)
        if css is not None:
            parts.append(f"{var}: {css};")
    return " ".join(parts)

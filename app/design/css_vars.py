# SPDX-License-Identifier: AGPL-3.0-or-later
"""Turning resolved design values into the CSS custom properties the public
``<body>`` carries.
"""

from ..chance import chance
from .scales import (
    BORDER_WIDTH_SCALE,
    RADIUS_SCALE,
    SHADOW_SCALE,
    SPACING_SCALE,
    TRANSFORM_SCALE,
    TRANSITION_SCALE,
    shadow_with_color,
)
from .theme_defaults import FOOTER_DARK_DEFAULTS
from .values import resolve_design


def text_decoration(key):
    """CSS ``text-decoration`` value for a LINK_DECORATION_KEYS choice.
    A bare ``dotted`` only sets the line style, so the shorthand drew no
    line at all; it needs the ``underline`` line as well."""
    return "underline dotted" if key == "dotted" else key


def design_css_vars(site):
    """CSS custom-property string for the public ``<body>`` style.

    Emits both the raw scales (so any consumer can write
    ``padding: var(--fe-space-md)`` etc.) AND the resolved per-token
    defaults (e.g. ``--fe-color-brand``, ``--fe-btn-radius``)."""
    parts = []

    # Scales (always available, identical site-wide).
    for k, v in SPACING_SCALE.items():
        parts.append(f"--fe-space-{k}: {v};")
    for k, v in RADIUS_SCALE.items():
        parts.append(f"--fe-radius-{k}: {v};")
    for k, v in SHADOW_SCALE.items():
        parts.append(f"--fe-shadow-{k}: {v};")
    for k, v in BORDER_WIDTH_SCALE.items():
        parts.append(f"--fe-bw-{k}: {v};")
    for k, v in TRANSITION_SCALE.items():
        # Dashes are CSS-safe; transition keys already use them ("fast", "slow")
        parts.append(f"--fe-transition-{k}: {v};")
    for k, v in TRANSFORM_SCALE.items():
        parts.append(f"--fe-transform-{k}: {v};")

    chosen = resolve_design(site)

    # Colors (raw hex).
    for key in (
        "color_brand",
        "color_accent",
        "color_surface",
        "color_surface_alt",
        "color_surface_dark",
        "color_border",
        "color_text",
        "color_text_dark",
        "color_text_soft",
        "color_link",
        "color_link_hover",
        "color_nav_link",
        "color_nav_link_hover",
        "color_megamenu_link",
        "color_megamenu_link_hover",
        "color_btn_primary_bg",
        "color_btn_primary_hover_bg",
        "color_btn_primary_text",
        "color_btn_primary_border",
        "color_btn_primary_hover_border",
        "color_btn_secondary_bg",
        "color_btn_secondary_hover_bg",
        "color_btn_secondary_text",
        "color_btn_secondary_border",
        "color_btn_secondary_hover_border",
        "color_card_primary_bg",
        "color_card_primary_bg_dark",
        "color_card_primary_border",
        "color_card_primary_border_dark",
        "color_card_secondary_bg",
        "color_card_secondary_bg_dark",
        "color_card_secondary_border",
        "color_card_secondary_border_dark",
        "color_card_primary_hover_border",
        "color_card_secondary_hover_border",
        *FOOTER_DARK_DEFAULTS,
    ):
        parts.append("--fe-{}: {};".format(key.replace("_", "-"), chosen[key]))

    # Auto-derived dark-mode variants for chrome links that sit on dark
    # surfaces (mega menu). Uses the existing colors.dark_variant helper
    # which brightens hue-preserving toward the 0.70–0.92 lightness band
    # so a pure-white input becomes a slightly-dimmed off-white in dark
    # mode rather than staying harsh #ffffff.
    from ..colors import dark_variant

    parts.append(f"--fe-color-megamenu-link-dark: {dark_variant(chosen['color_megamenu_link'])};")
    parts.append(f"--fe-color-megamenu-link-hover-dark: {dark_variant(chosen['color_megamenu_link_hover'])};")

    # Layout.
    parts.append(f"--fe-section-gap: var(--fe-space-{chosen['section_gap']});")
    parts.append(f"--fe-container-max: {chosen['container_max_px']}px;")
    parts.append(f"--fe-container-pad-desktop: {chosen.get('container_pad_desktop', '0')};")
    parts.append(f"--fe-container-pad-mobile: {chosen.get('container_pad_mobile', '5vw')};")
    parts.append(f"--fe-card-radius: var(--fe-radius-{chosen['card_radius']});")
    parts.append(f"--fe-card-shadow: var(--fe-shadow-{chosen['card_shadow']});")

    # Buttons.
    parts.append(f"--fe-btn-radius: var(--fe-radius-{chosen['btn_radius']});")
    parts.append(f"--fe-btn-padding-x: {chosen['btn_padding_x']};")
    parts.append(f"--fe-btn-padding-y: {chosen['btn_padding_y']};")
    # Per-style border widths — resolved through the BORDER_WIDTH_SCALE
    # so the consumer can write a plain `border-width: var(--fe-btn-…)`.
    for kind in ("primary", "secondary"):
        for which in ("border_width", "hover_border_width"):
            key = f"btn_{kind}_{which}"
            parts.append(f"--fe-btn-{kind}-{which.replace('_', '-')}: var(--fe-bw-{chosen[key]});")
    parts.append(f"--fe-btn-weight: {chosen['btn_weight']};")
    parts.append(f"--fe-btn-text-transform: {chosen['btn_text_transform']};")
    parts.append(f"--fe-btn-decoration: {text_decoration(chosen['btn_decoration'])};")
    # Primary-button effect tokens — empty/`none` when disabled so the
    # CSS rule's `box-shadow: var(--fe-btn-shadow)` resolves to no
    # shadow / no transform without needing a separate disabled rule.
    _shadow = "0 8px 20px rgba(15, 23, 42, 0.18)" if chosen.get("btn_shadow") != "off" else "none"
    _hover_t = "translateY(-1px)" if chosen.get("btn_hover_transform") != "off" else "none"
    _hover_g = "0 10px 28px rgba(81, 100, 255, 0.32)" if chosen.get("btn_hover_glow") != "off" else "none"
    parts.append(f"--fe-btn-shadow: {_shadow};")
    parts.append(f"--fe-btn-hover-transform: {_hover_t};")
    parts.append(f"--fe-btn-hover-glow: {_hover_g};")

    # Links.
    parts.append(f"--fe-link-decoration: {text_decoration(chosen['link_decoration'])};")
    parts.append(f"--fe-link-decoration-hover: {text_decoration(chosen['link_decoration_hover'])};")
    parts.append(f"--fe-megamenu-link-decoration: {text_decoration(chosen['megamenu_link_decoration'])};")
    parts.append(
        f"--fe-megamenu-link-decoration-hover: {text_decoration(chosen['megamenu_link_decoration_hover'])};"
    )

    # Text.
    parts.append(f"--fe-text-size-base: {chosen['text_size_base']};")
    parts.append(f"--fe-text-line-height: {chosen['text_line_height']};")

    # Card-style structural tokens — resolved to the underlying scale
    # values so cards can write a plain `border-width: var(--fe-card-
    # primary-border-width)` without indirection.
    for which in ("primary", "secondary"):
        parts.append(
            f"--fe-card-{which}-border-width: var(--fe-bw-{chosen['card_' + which + '_border_width']});"
        )
        # Card shadows compose the scale's offset+blur with rgba derived
        # from the admin's shadow_color choice. Two parallel pairs of
        # vars are emitted — light (``-shadow`` / ``-hover-shadow``) and
        # dark (``-shadow-dark`` / ``-hover-shadow-dark``). The
        # ``html[data-theme="dark"]`` rules in the frontend stylesheet read the
        # dark pair on every consumer of ``.fe-card-primary`` /
        # ``.fe-card-secondary`` so the operator's dark-mode shadow
        # tint kicks in without affecting the light-mode value.
        # ``shadow_with_color`` preserves the scale's alpha so a
        # saturated brand colour still reads as a soft glow rather
        # than an opaque block, and falls back to the canonical
        # SHADOW_SCALE value if the colour can't be parsed.
        _shadow_color_light = chosen.get("card_" + which + "_shadow_color", "#0f172a")
        _shadow_color_dark = chosen.get("card_" + which + "_shadow_color_dark", _shadow_color_light)
        parts.append(
            f"--fe-card-{which}-shadow: "
            f"{shadow_with_color(chosen['card_' + which + '_shadow'], _shadow_color_light)};"
        )
        parts.append(
            f"--fe-card-{which}-hover-shadow: "
            f"{shadow_with_color(chosen['card_' + which + '_hover_shadow'], _shadow_color_light)};"
        )
        parts.append(
            f"--fe-card-{which}-shadow-dark: "
            f"{shadow_with_color(chosen['card_' + which + '_shadow'], _shadow_color_dark)};"
        )
        parts.append(
            f"--fe-card-{which}-hover-shadow-dark: "
            f"{shadow_with_color(chosen['card_' + which + '_hover_shadow'], _shadow_color_dark)};"
        )
        parts.append(
            f"--fe-card-{which}-transition: var(--fe-transition-{chosen['card_' + which + '_transition']});"
        )
        parts.append(
            f"--fe-card-{which}-hover-transform: "
            f"var(--fe-transform-{chosen['card_' + which + '_hover_transform']});"
        )

    return " ".join(parts)


def neobrutal_hero_css_vars(site):
    """Per-request random positions for the Neobrutal hero's geometric
    primitives. Returns a CSS custom-property string when the active theme is
    Neobrutal (empty otherwise), so each page load scatters the shapes anew.
    Each shape roams a generous region in its own corner so the centred
    headline always stays clear of them.

    Consumed by neobrutal.css's ``.fe-hero::before`` (four outlined circles)
    and ``::after`` (the tilted square) via ``var(--nb-s*-*, <default>)`` — the
    defaults keep a sensible static layout if this ever returns empty.
    """
    if not site or (getattr(site, "frontend_theme", "") or "") != "neobrutal":
        return ""
    random = chance()

    def p(lo, hi):
        return f"{random.randint(lo, hi)}%"

    parts = [
        f"--nb-s1-x: {p(5, 20)}",
        f"--nb-s1-y: {p(12, 42)}",
        f"--nb-s2-x: {p(80, 94)}",
        f"--nb-s2-y: {p(8, 30)}",
        f"--nb-s3-x: {p(80, 94)}",
        f"--nb-s3-y: {p(68, 90)}",
        f"--nb-s4-x: {p(8, 28)}",
        f"--nb-s4-y: {p(70, 92)}",
        f"--nb-sq-right: {p(4, 14)}",
        f"--nb-sq-rot: {random.randint(-18, 18)}deg",
    ]
    return "; ".join(parts) + ";"

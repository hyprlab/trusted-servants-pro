# SPDX-License-Identifier: AGPL-3.0-or-later
"""The design language's scales: spacing, radius, shadow, border width,
transition and transform steps, the keyword lists, the shadow-color
helpers built on them, and the hex-color pattern every module checks with.
"""

import re

# ----- Scales — the design language's vocabulary --------------------

# Spacing scale. Every gap/margin/padding default — and every per-section
# spacing dropdown — should resolve through one of these keys.
SPACING_SCALE = {
    "none": "0",
    "xs": "0.25rem",
    "sm": "0.5rem",
    "md": "1rem",
    "lg": "2rem",
    "xl": "4rem",
    "2xl": "6rem",
}
SPACING_KEYS = list(SPACING_SCALE.keys())

RADIUS_SCALE = {
    "none": "0",
    "sm": "4px",
    "md": "8px",
    "lg": "16px",
    "pill": "999px",
}
RADIUS_KEYS = list(RADIUS_SCALE.keys())

SHADOW_SCALE = {
    "none": "none",
    "sm": "0 1px 2px rgba(15, 23, 42, 0.06)",
    "md": "0 4px 12px rgba(15, 23, 42, 0.10)",
    "lg": "0 12px 28px rgba(15, 23, 42, 0.14)",
    "xl": "0 12px 32px rgba(15, 23, 42, 0.18)",
}
SHADOW_KEYS = list(SHADOW_SCALE.keys())

# Parallel decomposition of SHADOW_SCALE: same offset+blur as the
# canonical shadow values above, but with the colour split out so a
# per-card shadow_color override can substitute the RGB while keeping
# the scale's alpha. Keys must mirror SHADOW_SCALE; alpha values must
# match the alpha baked into each SHADOW_SCALE entry. Used by the
# card-shadow emission below — operators tune the colour from the
# Design page, the size still resolves through the scale dropdown.
SHADOW_SCALE_COMPONENTS = {
    "none": None,
    "sm": ("0 1px 2px", 0.06),
    "md": ("0 4px 12px", 0.10),
    "lg": ("0 12px 28px", 0.14),
    "xl": ("0 12px 32px", 0.18),
}


def _hex_to_rgb_triplet(hex_str):
    """Return ``(r, g, b)`` 0-255 ints from a 3/6/8-char ``#`` hex, or
    None if the input doesn't parse. Strips any alpha byte from an
    8-char hex — alpha is supplied separately by the shadow scale."""
    if not isinstance(hex_str, str) or not _HEX_RE.match(hex_str):
        return None
    h = hex_str.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) == 8:
        h = h[:6]
    try:
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except ValueError:
        return None


def shadow_with_color(scale_key, hex_color):
    """Compose a ``box-shadow`` value combining the SHADOW_SCALE
    preset's offset+blur with rgba derived from ``hex_color`` + the
    preset's alpha. Falls back to the canonical SHADOW_SCALE value
    when the colour can't be parsed, so an invalid override never
    drops the shadow entirely.

    ``scale_key`` must be a SHADOW_SCALE key. ``hex_color`` is a 3, 6,
    or 8 char hex with leading ``#``. The same colour value works in
    both light and dark mode — alpha is low enough that a neutral
    tint stays visually correct on either background."""
    components = SHADOW_SCALE_COMPONENTS.get(scale_key)
    if components is None:
        return "none"
    offsets, alpha = components
    rgb = _hex_to_rgb_triplet(hex_color)
    if rgb is None:
        return SHADOW_SCALE.get(scale_key, "none")
    r, g, b = rgb
    return f"{offsets} rgba({r}, {g}, {b}, {alpha})"


# Card-style scales — small dedicated vocabularies for the card-token
# group's structural knobs. Concrete pixel / millisecond / transform
# values keep these usable straight from the CSS `var(...)` reads in
# every card class without needing per-component arithmetic.
BORDER_WIDTH_SCALE = {
    "0": "0",
    "1": "1px",
    "2": "2px",
    "3": "3px",
    "4": "4px",
}
BORDER_WIDTH_KEYS = list(BORDER_WIDTH_SCALE.keys())

TRANSITION_SCALE = {
    "none": "none",
    "fast": "120ms cubic-bezier(0.2, 0.8, 0.2, 1)",
    "normal": "200ms cubic-bezier(0.2, 0.8, 0.2, 1)",
    "slow": "320ms cubic-bezier(0.2, 0.8, 0.2, 1)",
}
TRANSITION_KEYS = list(TRANSITION_SCALE.keys())

TRANSFORM_SCALE = {
    "none": "none",
    "lift-sm": "translateY(-1px)",
    "lift-md": "translateY(-2px)",
    "lift-lg": "translateY(-4px)",
}
TRANSFORM_KEYS = list(TRANSFORM_SCALE.keys())

WEIGHT_KEYS = ["400", "500", "600", "700", "800"]
TEXT_TRANSFORM_KEYS = ["none", "uppercase"]
LINK_DECORATION_KEYS = ["none", "underline", "dotted"]
ON_OFF_KEYS = ["on", "off"]

# Map "scale" name → the actual scale dict.
SCALES = {
    "spacing": SPACING_SCALE,
    "radius": RADIUS_SCALE,
    "shadow": SHADOW_SCALE,
    "border_width": BORDER_WIDTH_SCALE,
    "transition": TRANSITION_SCALE,
    "transform": TRANSFORM_SCALE,
}


_HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")

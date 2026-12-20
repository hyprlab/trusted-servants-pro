# SPDX-License-Identifier: AGPL-3.0-or-later
"""Validating stored background colors, and the pastel wash applied to
them in light mode.
"""

import re as _re

# Hex colour validation. Up to three custom colours travel alongside
# each dynbg via the shared persistence helpers. The colour gate is
# permissive (3-digit + 6-digit hex with optional alpha) but rejects
# anything that doesn't look like a colour so a tampered POST can't
# inject arbitrary CSS via the inline style stamp.

_HEX_COLOR_RE = _re.compile(r"^#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


def normalize_color(value):
    """Return the value if it parses as a hex colour, else None."""
    if not value:
        return None
    v = str(value).strip()
    return v if _HEX_COLOR_RE.match(v) else None


# Palette width. Most presets use 1-3 slots; the pattern preset needs
# more (up to three ink colours for a multi-colour motif, plus the
# backdrop and its gradient end), so the persistence layer carries
# MAX_COLOR_SLOTS and each preset declares how many it actually shows.
MAX_COLOR_SLOTS = 6


def normalize_colors(raw):
    """Normalise an iterable / sequence of colour values into a
    fixed-shape list of (hex|None) for the persistence layer.

    Always returns a MAX_COLOR_SLOTS-element list — None for any slot
    the admin didn't fill or that didn't parse as a colour. The callers
    then drop trailing Nones when persisting / stamping CSS so an empty
    palette costs nothing in storage or DOM weight.
    """
    if raw is None:
        raw = []
    if isinstance(raw, str):
        # Comma-separated form ("#aaa,#bbb") — defensive against
        # callers that pre-joined the values.
        raw = [s for s in raw.split(",")]
    out = [None] * MAX_COLOR_SLOTS
    for i, v in enumerate(raw[:MAX_COLOR_SLOTS]):
        out[i] = normalize_color(v)
    return out


_PASTEL_HEX_RE = __import__("re").compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


def normalize_pastel_strength(v, default=0):
    """Coerce a stored ``pastel_light`` value into an int 0-100 strength.

    The oldest storage was a boolean (``True`` = pastelise); later it
    became the 0-100 strength an admin set on the slider. Both decode
    here so every vintage of saved config keeps behaving the same:

        True  -> 100   (full pastel, matches the boolean era)
        False -> 0     (off)
        '1'   -> 1     (purely numeric - 1% strength, NOT "on")
        out-of-range -> clamped;  garbage -> ``default``
    """
    if v is True:
        return 100
    if v is False or v is None or v == "":
        return default
    try:
        n = int(round(float(v)))
    except (TypeError, ValueError):
        return default
    return max(0, min(100, n))


def pastelize(hex_str, strength=100):
    """Return a pastel-soft variant of a hex colour at ``strength`` 0-100.

    The pre-rework light-mode wash, restored verbatim (see the "Classic
    recipes" block above). It is what an old ``pastel_light`` config
    actually did to a palette, and the classic recipes' pale opacities
    alone don't reproduce it — the colours themselves were softened too.
    At 100 the colour lands in the full pastel band; at 0 it comes back
    untouched; in between it lerps from the source HSL to the target.

    Returns None on invalid input so callers can skip the slot.
    """
    import colorsys

    if not isinstance(hex_str, str) or not _PASTEL_HEX_RE.match(hex_str):
        return None
    st = max(0, min(100, int(strength) if strength is not None else 0))
    if st == 0:
        return hex_str if hex_str.startswith("#") else "#" + hex_str
    t = st / 100.0
    h = hex_str.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) == 8:
        h = h[:6]
    try:
        r = int(h[0:2], 16) / 255.0
        g = int(h[2:4], 16) / 255.0
        b = int(h[4:6], 16) / 255.0
    except ValueError:
        return None
    hue, light, sat = colorsys.rgb_to_hls(r, g, b)
    # Full-strength target: the pastel band (saturation clipped to
    # 0.339, lightness clamped 0.69-0.75) pushed a further 50% toward
    # white. Lower strengths lerp from the source into it.
    legacy_target_s = min(sat, 0.339)
    legacy_target_l = max(0.69, min(0.75, light * 0.24 + 0.53))
    target_s = legacy_target_s * 0.5
    target_l = legacy_target_l + (1.0 - legacy_target_l) * 0.5
    new_s = sat * (1 - t) + target_s * t
    new_l = light * (1 - t) + target_l * t
    nr, ng, nb = colorsys.hls_to_rgb(hue, new_l, new_s)
    return f"#{int(nr * 255):02x}{int(ng * 255):02x}{int(nb * 255):02x}"


# Neutral pale tints used when a pastel config never picked colours of
# its own: the recipes' brand fallbacks ignore the palette vars
# entirely, so without these a pastel surface with no palette would
# render at full brand strength.
PASTEL_FALLBACKS = ("#ecf0f6", "#f4ecef", "#eef4ee")

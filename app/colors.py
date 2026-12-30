# SPDX-License-Identifier: AGPL-3.0-or-later
"""Small colour utilities: the dark-mode variant of a hex colour, and ``mix()``,
which gives in plain hex what color-mix() does in CSS.

The dark variant inverts HSL lightness around 50% while preserving hue and
saturation, then clamps to a 15–85% band so extreme colours stay visible on
the opposite background. Exposed as a Jinja filter ``| dark_variant``.
"""


def _hex_to_rgb(h):
    if not h:
        raise ValueError("empty color")
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) not in (6, 8):
        raise ValueError(f"bad hex color: {h!r}")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _rgb_to_hex(r, g, b):
    return f"#{max(0, min(255, int(round(r)))):02x}{max(0, min(255, int(round(g)))):02x}{max(0, min(255, int(round(b)))):02x}"


def _rgb_to_hsl(r, g, b):
    r, g, b = r / 255.0, g / 255.0, b / 255.0
    mx, mn = max(r, g, b), min(r, g, b)
    l = (mx + mn) / 2.0
    if mx == mn:
        return 0.0, 0.0, l
    d = mx - mn
    s = d / (2.0 - mx - mn) if l > 0.5 else d / (mx + mn)
    if mx == r:
        h = ((g - b) / d + (6.0 if g < b else 0.0)) / 6.0
    elif mx == g:
        h = ((b - r) / d + 2.0) / 6.0
    else:
        h = ((r - g) / d + 4.0) / 6.0
    return h, s, l


def _hsl_to_rgb(h, s, l):
    if s == 0:
        r = g = b = l
    else:

        def hue2rgb(p, q, t):
            if t < 0:
                t += 1
            if t > 1:
                t -= 1
            if t < 1 / 6:
                return p + (q - p) * 6 * t
            if t < 1 / 2:
                return q
            if t < 2 / 3:
                return p + (q - p) * (2 / 3 - t) * 6
            return p

        q = l * (1 + s) if l < 0.5 else l + s - l * s
        p = 2 * l - q
        r = hue2rgb(p, q, h + 1 / 3)
        g = hue2rgb(p, q, h)
        b = hue2rgb(p, q, h - 1 / 3)
    return r * 255, g * 255, b * 255


import re as _re


def slugify(text):
    """Lowercase, replace any run of non-alphanumerics with a single hyphen,
    and strip leading/trailing hyphens. Returns ``meeting`` for empty input."""
    if text is None:
        return "meeting"
    s = _re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return s or "meeting"


def hex_lightness(hex_color):
    """Return the HSL lightness (0–1) for a hex colour, or None if invalid."""
    try:
        r, g, b = _hex_to_rgb(hex_color)
    except (ValueError, AttributeError, TypeError):
        return None
    _, _, l = _rgb_to_hsl(r, g, b)
    return l


def avg_lightness(hex_colors):
    """Average HSL lightness of a list/tuple of hex colours. Returns None
    when the list is empty or every colour is invalid."""
    if not hex_colors:
        return None
    vals = [hex_lightness(c) for c in hex_colors]
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    return sum(vals) / len(vals)


def dark_variant(hex_color, target_l=0.70, sat_cap=0.75):
    """Return a hex colour suitable for a dark-mode background.

    Assumes the input was picked for a light background and brightens it enough
    to stay readable on a dark one. Strategy: preserve hue, lift HSL lightness
    to at least ``target_l``, and cap saturation at ``sat_cap`` so fully
    saturated colours don't look neon on dark. Near-white inputs are clamped
    to 0.92 so they don't become pure white and lose contrast with true-white
    UI chrome. If the input is not a valid hex colour it's returned unchanged.
    """
    try:
        r, g, b = _hex_to_rgb(hex_color)
    except (ValueError, AttributeError, TypeError):
        return hex_color
    h, s, l = _rgb_to_hsl(r, g, b)
    new_l = max(target_l, min(0.92, l if l > target_l else target_l))
    new_s = min(sat_cap, s)
    nr, ng, nb = _hsl_to_rgb(h, new_s, new_l)
    return _rgb_to_hex(nr, ng, nb)


# ———— Mixing, as CSS color-mix() does ————


def _channels(color):
    digits = color.lstrip("#")
    digits = "".join(c * 2 for c in digits) if len(digits) == 3 else digits
    return [int(digits[i : i + 2], 16) / 255 for i in (0, 2, 4)]


def _joined(rgb):
    return "#" + "".join(f"{round(min(1, max(0, c)) * 255):02x}" for c in rgb)


def _times(rows, values):
    return [sum(a * b for a, b in zip(row, values, strict=True)) for row in rows]


# sRGB to OKLab and back (https://bottosson.github.io/posts/oklab/).
_TO_LMS = (
    (0.4122214708, 0.5363325363, 0.0514459929),
    (0.2119034982, 0.6806995451, 0.1073969566),
    (0.0883024619, 0.2817188376, 0.6299787005),
)
_TO_LAB = (
    (0.2104542553, 0.7936177850, -0.0040720468),
    (1.9779984951, -2.4285922050, 0.4505937099),
    (0.0259040371, 0.7827717662, -0.8086757660),
)
_FROM_LAB = (
    (1, 0.3963377774, 0.2158037573),
    (1, -0.1055613458, -0.0638541728),
    (1, -0.0894841775, -1.2914855480),
)
_FROM_LMS = (
    (4.0767416621, -3.3077115913, 0.2309699292),
    (-1.2684380046, 2.6097574011, -0.3413193965),
    (-0.0041960863, -0.7034186147, 1.7076147010),
)


def _oklab(rgb):
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return _times(_TO_LAB, [c ** (1 / 3) for c in _times(_TO_LMS, linear)])


def _from_oklab(lab):
    linear = _times(_FROM_LMS, [c**3 for c in _times(_FROM_LAB, lab)])
    return [12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055 for c in linear]


def mix(first, share, second, space="oklab"):
    """``share`` percent of one hex color in another, as CSS color-mix()."""
    a, b = _channels(first), _channels(second)
    if space == "oklab":
        a, b = _oklab(a), _oklab(b)
    mixed = [x * share / 100 + y * (1 - share / 100) for x, y in zip(a, b, strict=True)]
    return _joined(_from_oklab(mixed) if space == "oklab" else mixed)

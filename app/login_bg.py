# SPDX-License-Identifier: AGPL-3.0-or-later
"""The sign-in screen's left panel: its background and particle layer.

One resolver feeds the three screens that show the panel (sign in, MFA
challenge, MFA setup) and the Settings > Appearance > Login Screen
preview, so they all paint the same thing. The background is one of four
types:

  wave      the soft wave gradient rendered by login_fx.js (2-5 colors)
  gradient  a CSS gradient: linear, radial or conic, any direction or
            position, optionally repeating
  solid     one color
  dynbg     a dynamic background from the shared picker (app/dynbg.py)

Each type keeps its own settings, so switching type in the panel and
back loses nothing.
"""
import json
import re

MODES = ("wave", "gradient", "solid", "dynbg")
DEFAULT_WAVE = ["#16c2ba", "#1883d5", "#5a1ce5"]
DEFAULT_SOLID = "#1153e7"
MIN_COLORS, MAX_COLORS = 2, 5

GRADIENT_TYPES = ("linear", "radial", "conic")
GRADIENT_SHAPES = ("ellipse", "circle")
# Position keys for radial and conic gradients, as a 3x3 pad.
POSITIONS = ("top left", "top", "top right",
             "left", "center", "right",
             "bottom left", "bottom", "bottom right")
DEFAULT_GRADIENT = {
    "type": "linear", "angle": 135, "pos": "center", "shape": "ellipse",
    "repeat": False, "band": 40,
    "colors": ["#0a3eb5", "#1153e7", "#7bb8ff"],
}

EFFECTS = ("off", "network", "stars", "fireflies", "bubbles", "snow",
           "waves", "orbits", "rain")

_HEX = re.compile(r"#[0-9a-fA-F]{6}")


def hex_or_none(v):
    v = (v or "").strip()
    return v.lower() if _HEX.fullmatch(v) else None


def clean_colors(raw, default):
    """2-5 valid hex colors, else ``default``."""
    out = [c for c in (hex_or_none(x) for x in (raw or [])) if c][:MAX_COLORS]
    return out if len(out) >= MIN_COLORS else list(default)


def clamp_int(v, lo, hi, default):
    try:
        n = int(float(v))
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, n))


def normalize_gradient(raw):
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raw = None
    raw = raw if isinstance(raw, dict) else {}
    d = DEFAULT_GRADIENT
    return {
        "type": raw.get("type") if raw.get("type") in GRADIENT_TYPES else d["type"],
        "angle": clamp_int(raw.get("angle"), 0, 359, d["angle"]),
        "pos": raw.get("pos") if raw.get("pos") in POSITIONS else d["pos"],
        "shape": raw.get("shape") if raw.get("shape") in GRADIENT_SHAPES else d["shape"],
        "repeat": bool(raw.get("repeat")),
        "band": clamp_int(raw.get("band"), 5, 100, d["band"]),
        "colors": clean_colors(raw.get("colors"), d["colors"]),
    }


def gradient_css(g):
    """The CSS ``background-image`` for a normalized gradient. Kept in
    step with gradientCss() in static/js/login_appearance.js."""
    colors = list(g["colors"])
    if g["type"] == "conic" and not g["repeat"]:
        colors.append(colors[0])  # close the circle without a seam
    n = len(colors)
    if g["repeat"]:
        stops = ", ".join(f"{c} {round(g['band'] * i / (n - 1), 2)}%"
                          for i, c in enumerate(colors))
    else:
        stops = ", ".join(colors)
    if g["type"] == "linear":
        head = f"{g['angle']}deg"
    elif g["type"] == "radial":
        head = f"{g['shape']} at {g['pos']}"
    else:
        head = f"from {g['angle']}deg at {g['pos']}"
    fn = ("repeating-" if g["repeat"] else "") + g["type"] + "-gradient"
    return f"{fn}({head}, {stops})"


def _json_list(v):
    try:
        out = json.loads(v) if v else None
    except ValueError:
        return None
    return out if isinstance(out, list) else None


def resolve(site):
    """Everything the panel needs to paint, with defaults filled in."""
    legacy_colors = _json_list(getattr(site, "login_bg_colors", None))
    solid = hex_or_none(getattr(site, "login_bg_color", None))
    mode = getattr(site, "login_bg_mode", None)
    if mode not in MODES:
        # Saved before the background types existed: two or more colors
        # meant the wave, one color meant solid, nothing meant the
        # default wave.
        mode = "wave" if (legacy_colors and len(legacy_colors) >= 2) or not solid else "solid"
    gradient = normalize_gradient(getattr(site, "login_bg_gradient_json", None))
    effect = getattr(site, "login_particle_effect", None)
    return {
        "mode": mode,
        "wave_colors": clean_colors(legacy_colors, DEFAULT_WAVE),
        "solid": solid or DEFAULT_SOLID,
        "gradient": gradient,
        "gradient_css": gradient_css(gradient),
        "dynbg_key": getattr(site, "login_bg_dynamic_key", None) or "",
        "dynbg_config": getattr(site, "login_bg_dynbg_config_json", None),
        "effect": effect if effect in EFFECTS else "stars",
        "speed": clamp_int(getattr(site, "login_particle_speed", None), 10, 300, 85),
        "size": clamp_int(getattr(site, "login_particle_size", None), 25, 400, 185),
        "particle_color": hex_or_none(getattr(site, "login_particle_color", None)) or "#ffffff",
        "particle_opacity": clamp_int(getattr(site, "login_particle_opacity", None), 0, 100, 100),
        "transition": bool(getattr(site, "login_transition_enabled", True)) if site else True,
    }

# SPDX-License-Identifier: AGPL-3.0-or-later
"""The sign-in screen's left panel, its background and particle layer, and
the transition that follows signing in.

One resolver feeds the three screens that show the panel (sign in, MFA
challenge, MFA setup) and the Settings > Login Screen
preview, so they all paint the same thing. The background is one of four
types:

  wave      the soft wave gradient rendered by login_fx.js (2-5 colors)
  gradient  a CSS gradient: linear, radial or conic, any direction or
            position, optionally repeating
  solid     one color
  dynbg     a dynamic background from the shared picker (app/dynbg/)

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
POSITIONS = (
    "top left",
    "top",
    "top right",
    "left",
    "center",
    "right",
    "bottom left",
    "bottom",
    "bottom right",
)
DEFAULT_GRADIENT = {
    "type": "linear",
    "angle": 135,
    "pos": "center",
    "shape": "ellipse",
    "repeat": False,
    "band": 40,
    "colors": ["#0a3eb5", "#1153e7", "#7bb8ff"],
}

# Theme modes in which the fellowship logo is recolored with the text.
LOGO_ADAPT = ("off", "light", "dark", "both")

# What plays between signing in and the app (static/js/login_transitions/).
# The flights need WebGL 2; a browser without it gets the spectrum.
FLIGHTS = ("strata", "lattice", "basalt", "veil", "stream")
TRANSITIONS = ("off", "spectrum", *FLIGHTS)
# Saved under the name of one that is gone: what took its place.
REPLACED = {"prism": "strata"}

EFFECTS = ("off", "network", "stars", "fireflies", "bubbles", "snow", "waves", "orbits", "rain")

# The sign-in screen of a new install, until an admin changes it: the
# mesh-gradient dynamic background with a random pastel palette in light
# mode and a muted one in dark, no particle layer, the fellowship logo
# recolored with the text in dark mode, and Stream on the way in. The settings row's column defaults
# read these (app/models/site_settings.py), so they apply to a row created from now on;
# an install that already has one keeps what it shows today, including the
# wave that a row with no saved type falls back to in resolve().
NEW_INSTALL = {
    "login_bg_mode": "dynbg",
    "login_bg_dynamic_key": "mesh-gradient",
    "login_bg_dynbg_config_json": json.dumps(
        {
            "modes": {
                "light": {
                    "colors": ["#fffde4", "#ecffcf", "#b4b6ff", "#ffbdc1", "#ffeef1", "#c2fffc"],
                    "randomize_colors": True,
                    "randomize_positions": True,
                    "rnd_light": 95,
                },
                "dark": {
                    "randomize_colors": True,
                    "randomize_positions": True,
                    "sat": 19,
                    "bright": 120,
                    "rnd_light": 33,
                },
            },
            "v": 2,
        }
    ),
    "login_particle_effect": "off",
    "login_particle_speed": 30,
    "login_logo_adapt": "dark",
    "login_transition": "stream",
}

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


def transition(site):
    """The key of the transition after signing in, or "off"."""
    if not getattr(site, "login_transition_enabled", True):
        return "off"
    # No settings row yet: what the row will hold once it is created.
    key = site.login_transition if site else NEW_INSTALL["login_transition"]
    key = REPLACED.get(key, key)
    return key if key in TRANSITIONS else "spectrum"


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
        stops = ", ".join(f"{c} {round(g['band'] * i / (n - 1), 2)}%" for i, c in enumerate(colors))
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


# ── Text contrast ──────────────────────────────────────────────────
# The panel's title, button and footer logo are white, and turn
# near-black once white would fall below 3:1 contrast (WCAG AA for large
# text), which is a background of relative luminance 0.30. The stricter
# midpoint (0.179) would turn the default teal-to-violet wave's text
# black. Kept in step with the copy in static/js/login_appearance.js.
INK_SPLIT = 0.30
# A dynamic background is the page colour with the palette painted
# over part of it; how much depends on the recipe (blobs and meshes
# cover most of the panel, grids and lines very little) plus the
# picker's Colour fill. The base colours are dynbg.css's fallbacks.
_DYN_BASE = {"light": "#f8fafc", "dark": "#0b1220"}
_DYN_BRAND = "#0b5cff"
_DYN_COVER = {"aurora-blobs": 0.6, "mesh-gradient": 0.7, "aurora-bands": 0.5}
_DYN_COVER_DEFAULT = 0.15


def luminance(hex_color):
    """WCAG relative luminance of ``#rrggbb``."""
    out = []
    for i in (1, 3, 5):
        c = int(hex_color[i : i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]


def mean_luminance(colors):
    vals = [luminance(c) for c in (hex_or_none(x) for x in colors or []) if c]
    return sum(vals) / len(vals) if vals else None


def dynbg_luminance(key, block, colors, mode):
    """Estimated luminance of a dynamic background in one theme mode.
    ``block`` is that mode's picker settings, ``colors`` its palette."""
    block = block if isinstance(block, dict) else {}
    pal = mean_luminance(colors)
    if pal is None:
        pal = luminance(_DYN_BRAND)
    pastel = clamp_int(block.get("pastel"), 0, 100, 0) / 100
    pal += (1 - pal) * pastel
    base = luminance(_DYN_BASE[mode])
    cover = _DYN_COVER.get((key or "").removesuffix("-classic"), _DYN_COVER_DEFAULT)
    fill = clamp_int(block.get("fill"), 0, 100, 0) / 100
    w = cover + (1 - cover) * fill
    return base * (1 - w) + pal * w


def ink_class(on_light):
    """The panel class for ``{"light": bool, "dark": bool}``: whether the
    background is light in each theme mode, so the text goes dark."""
    if on_light["light"] and on_light["dark"]:
        return "on-light"
    if on_light["light"]:
        return "on-light-lt"
    if on_light["dark"]:
        return "on-light-dk"
    return ""


def _json_list(v):
    try:
        out = json.loads(v) if v else None
    except ValueError:
        return None
    return out if isinstance(out, list) else None


def resolve(site):
    """Everything the panel needs to paint, with defaults filled in."""
    if site is None:
        # No settings row yet (the first pages of a new install): paint
        # what the row will hold once it is created.
        from types import SimpleNamespace

        site = SimpleNamespace(**NEW_INSTALL)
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
    logo_adapt = getattr(site, "login_logo_adapt", None)
    wave_colors = clean_colors(legacy_colors, DEFAULT_WAVE)
    dynbg_key = getattr(site, "login_bg_dynamic_key", None) or ""
    dynbg_config = getattr(site, "login_bg_dynbg_config_json", None)
    dynbg_colors = None
    if mode == "dynbg" and dynbg_key:
        from . import dynbg as _dynbg

        cfg = _dynbg.decode_config(dynbg_config)
        # Resolved once here, so a random palette and the text colour
        # chosen for it come from the same roll.
        dynbg_colors = _dynbg.resolve_colors(cfg)
        blocks = cfg.get("modes") or {}
        on_light = {
            m: dynbg_luminance(dynbg_key, blocks.get(m), dynbg_colors.get(m), m) > INK_SPLIT
            for m in ("light", "dark")
        }
    else:
        lum = {
            "wave": lambda: mean_luminance(wave_colors),
            "gradient": lambda: mean_luminance(gradient["colors"]),
            "solid": lambda: luminance(solid or DEFAULT_SOLID),
        }.get(mode, lambda: None)()
        light = lum is not None and lum > INK_SPLIT
        on_light = {"light": light, "dark": light}
    return {
        "mode": mode,
        "wave_colors": wave_colors,
        "solid": solid or DEFAULT_SOLID,
        "gradient": gradient,
        "gradient_css": gradient_css(gradient),
        "dynbg_key": dynbg_key,
        "dynbg_config": dynbg_config,
        "dynbg_colors": dynbg_colors,
        "ink_class": ink_class(on_light),
        "effect": effect if effect in EFFECTS else "stars",
        "speed": clamp_int(getattr(site, "login_particle_speed", None), 10, 300, 85),
        "size": clamp_int(getattr(site, "login_particle_size", None), 25, 400, 185),
        "particle_color": hex_or_none(getattr(site, "login_particle_color", None)) or "#ffffff",
        "particle_opacity": clamp_int(getattr(site, "login_particle_opacity", None), 0, 100, 100),
        "logo_adapt": logo_adapt if logo_adapt in LOGO_ADAPT else "off",
        "transition": transition(site),
    }

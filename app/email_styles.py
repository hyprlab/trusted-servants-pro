# SPDX-License-Identifier: AGPL-3.0-or-later
"""The looks of the emails TS Pro sends (templates/email/branded.html). The
layout is always the same; a look is its colors, fonts, corners and borders.

Each theme of the website that is on has a look, worked out from the theme's
own colors, and the emails follow the website's theme unless an admin picks
one (Website > Email style). With both websites off, or on request, emails
have the standard look."""

from markupsafe import Markup

from .colors import mix
from .fonts import FONTS_BY_KEY, font_by_key, resolve_fonts
from .fonts import THEME_DEFAULTS as THEME_FONTS
from .login_bg import luminance

STANDARD = "standard"
RED = "#b91c1c"

# Read by the template: every color of the email, then its type and shape.
STANDARD_LOOK = {
    "page": "#eef2f8",
    "card": "#ffffff",
    "bar": "#0b5cff",
    "head": "",
    "head_ink": "#0f172a",
    "head_soft": "#64748b",
    "ink": "#0f172a",
    "text": "#334155",
    "soft": "#64748b",
    "faint": "#94a3b8",
    "line": "#e9eef5",
    "link": "#0b5cff",
    "button": "#0b5cff",
    "button_ink": "#ffffff",
    "button_line": "#0b5cff",
    "other_line": "#c7d2e8",
    "danger": RED,
    "danger_line": "#f2c2c2",
    "foot": "#f7f9fc",
    "foot_soft": "#64748b",
    "foot_faint": "#94a3b8",
    "corner": "12px",
    "button_corner": "8px",
    "border": "",
    "shadow": "0 10px 34px rgba(15,23,42,0.10)",
    "font": Markup("-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"),
    "heading": "",
    "button_type": "font-weight:600;",
    "themed": False,
    "dark": False,
    "font_sheets": (),
    "font_faces": (),
}


# ———— Colors that read on each other ————


def contrast(a, b):
    light, dark = sorted((luminance(a), luminance(b)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def faded(pixels, ground):
    """How much of a picture (``#rrggbb`` colors) fades into ``ground``: 0 to 1."""
    return sum(contrast(p, ground) < 1.6 for p in pixels) / len(pixels) if pixels else 0


def plate(pixels, ground):
    """The color to put behind a picture that would be lost on ``ground``, or ""."""
    if faded(pixels, ground) <= 0.25:
        return ""
    return min("#ffffff", "#17131a", key=lambda color: faded(pixels, color))


def long(color):
    """#rgb as #rrggbb, and without an alpha part, which few mail apps know."""
    digits = color.lstrip("#")
    return "#" + ("".join(c * 2 for c in digits) if len(digits) in (3, 4) else digits)[:6]


def legible(color, ground, least=4.5):
    """``color``, moved toward black or white until it reads on ``ground``:
    a site's own colors can come close to the color of the card."""
    color, ground = long(color), long(ground)
    toward = max(("#000000", "#ffffff"), key=lambda end: contrast(end, ground))
    for share in range(0, 100, 10):
        moved = mix(toward, share, color, "srgb") if share else color
        if contrast(moved, ground) >= least:
            return moved
    return toward


# ———— Fonts ————


def _plain(text):
    """Admins name their own fonts: nothing in a name can end the attribute or
    the declaration it is written in."""
    return Markup("".join(c for c in text if c not in '"<>&;{}\\\n'))


def _stack(key):
    return _plain((font_by_key(key) or FONTS_BY_KEY["inter"])["stack"])


def _hosted(keys):
    """Where the mail apps that load fonts get these, as ``(endpoint, values)``:
    the stylesheets, and the uploaded files with their family names."""
    sheets, faces = [("static", {"filename": "css/admin/00-fonts.css"})], []
    for font in filter(None, map(font_by_key, dict.fromkeys(keys))):
        if font["kind"] != "custom":
            continue
        file = ("public.public_custom_font", {"fid": font["id"]})
        if font["source"] == "google":
            sheets.append(file)
        else:
            faces.append((_plain(font["family"]), *file))
    return {"font_sheets": tuple(sheets), "font_faces": tuple(faces)}


def _heading(key, weight, track, capitals):
    """Most display faces have one weight. Bold is for the font that stands in
    where a mail app doesn't load them; the face itself isn't thickened."""
    weight = 700 if weight <= 400 else weight
    case = "text-transform:uppercase; " if capitals else ""
    track = track if track.endswith("em") else "0"
    return Markup(
        f"font-family:{_stack(key)}; font-weight:{weight}; font-synthesis:none; letter-spacing:{track}; {case}"
    )


def made(colors, *, fonts, weight, track, capitals, dark):
    """A whole look from a theme's own colors. What isn't given is taken from
    what is, and whatever is read is made to read."""
    look = {k: long(v) if str(v).startswith("#") else v for k, v in colors.items()}
    card, foot = look["card"], look["foot"]
    look["soft"] = legible(look["soft"], card)
    danger = legible(RED, card)
    if not look["border"] and look["head"] == look["page"]:  # the top would run into the page
        look["border"] = f"1px solid {look['line']}"
    return {
        **STANDARD_LOOK,
        **look,
        "head_ink": legible(look["head_ink"], look["head"]),
        "head_soft": legible(look["soft"], look["head"]),
        "text": look["ink"],
        "faint": look["soft"],
        "foot_soft": legible(look["soft"], foot),
        "foot_faint": legible(look["soft"], foot),
        "link": legible(look["link"], card),
        "button_ink": legible(look["button_ink"], look["button"]),
        "other_line": look["line"],
        "danger": danger,
        "danger_line": danger,
        "font": _stack(fonts["body"]),
        "heading": _heading(fonts["heading"], weight, track, capitals),
        **_hosted(fonts.values()),
        "themed": True,
        "dark": dark,
    }


# ———— Fellowship website ————


def _own_design(site, key):
    """The design values, fonts and light or dark of a theme: this site's own
    for the one it uses, and as the theme was made for any other."""
    from .design import resolve_design
    from .design.theme_defaults import THEME_DEFAULTS
    from .frontend.themes import THEME_DEFAULT_MODE

    dark = THEME_DEFAULT_MODE.get(key) == "dark"
    if key != (site.frontend_theme or "classic"):
        return THEME_DEFAULTS[key], THEME_FONTS[key], dark
    mode = site.frontend_default_theme
    return resolve_design(site), resolve_fonts(site), mode == "dark" or (mode == "system" and dark)


def _shades(d, dark):
    """The surfaces and text of a theme, light or dark."""
    if dark:
        ground, ink = long(d["color_surface_dark"]), long(d["color_text_dark"])
        line = d["color_card_primary_border_dark"]
        return {
            "page": ground,
            "card": d["color_card_primary_bg_dark"],
            "head": ground,
            "foot": ground,
            "ink": ink,
            "soft": mix(ink, 66, ground, "srgb"),
            "line": line,
        }, line
    plain = long(d["color_surface"]) == long(d["color_card_primary_bg"])
    return {
        "page": d["color_surface_alt"] if plain else d["color_surface"],
        "card": d["color_card_primary_bg"],
        "head": d["color_card_primary_bg"] if plain else d["color_surface"],
        "foot": d["color_card_primary_bg"],
        "ink": d["color_text"],
        "soft": d["color_text_soft"],
        "line": d["color_border"],
    }, d["color_card_primary_border"]


def _fellowship(site, key):
    from .design.scales import RADIUS_SCALE

    d, fonts, dark = _own_design(site, key)
    shades, edge = _shades(d, dark)
    width = int(d["card_primary_border_width"])
    thick = width > 1
    colors = {
        **shades,
        "bar": d["color_brand"],
        "head_ink": shades["ink"],
        "link": d["color_brand"] if dark else d["color_link"],
        "button": d["color_btn_primary_bg"],
        "button_ink": d["color_btn_primary_text"],
        "button_line": d["color_btn_primary_border"],
        "corner": RADIUS_SCALE[d["card_radius"]],
        "button_corner": RADIUS_SCALE[d["btn_radius"]],
        "border": f"{width}px solid {edge}" if width else "",
        "shadow": f"6px 6px 0 {edge}" if thick else "none" if dark else STANDARD_LOOK["shadow"],
        "button_type": f"font-weight:{d['btn_weight']}; text-transform:{d['btn_text_transform']};",
    }
    if thick:  # Neobrutal and what is made like it: a block of color at the foot
        colors["foot"] = d["color_accent"]
        colors["line"] = edge
    # A single-weight display face is said to be regular, so it stays itself.
    weight = 400 if fonts["heading"] == "archivo-black" else 600
    return made(colors, fonts=fonts, weight=weight, track="-.01em", capitals=False, dark=dark)


# ———— Choosing ————


def _themes(site):
    """``(key, name)`` of the themes of the website that is on."""
    return site.website.email_themes()


def current_theme(site):
    """``(key, name)`` of the theme the website uses."""
    key, names = site.website.theme_key(site), dict(_themes(site))
    return (key, names[key]) if key in names else next(iter(names.items()))


def chosen(site):
    """The style an admin picked: a theme, STANDARD, or "" to follow the
    website's theme."""
    key = site.website.email_style(site)
    return key if key in styles(site) else ""


def styles(site):
    """The names of the styles that can be picked, by key."""
    return {"": f"Match the website ({current_theme(site)[1]})", **dict(_themes(site)), STANDARD: "Standard"}


def choose(site, key):
    site.website.set_email_style(site, key)


def look(site, key=None):
    """What an email looks like: in the style that is chosen, or in ``key``."""
    if not site or not site.frontend_module_enabled:
        return STANDARD_LOOK
    key = chosen(site) if key is None else key
    if key == STANDARD:
        return STANDARD_LOOK
    key = key or current_theme(site)[0]
    return site.website.email_look(site, key) or _fellowship(site, key)

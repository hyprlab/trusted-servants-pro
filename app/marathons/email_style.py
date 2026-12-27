# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website's emails: their look in each of its themes
(app/email_styles.py), the logo at their top, and the examples Website > Email
style shows."""

import os

from ..email_styles import STANDARD_LOOK, long, made
from ..frontend.branded_email import _email_asset_url
from ..mail_pictures import EMAIL_BOX
from . import logos, settings, themes
from .context import ink_on
from .theme_css import reader

UPPERCASE = {"playbill", "noticeboard", "accordion"}  # themes with headings in capitals
# The buttons of the themes that don't take the accent color.
BUTTONS = {("accordion", False): ("#07210f", "#fff6fb"), ("patchwork", False): ("#b5462c", "#fff6f0")}
BUTTONS[("patchwork", True)] = BUTTONS[("patchwork", False)]

# A message to a person, and a form's entry to an admin.
SAMPLES = {
    "message": {
        "title": "Your account is approved",
        "intro": "The Sunrise Group can now post marathons. Choose a password to start. After that you sign in "
        "with group@example.org, and nothing you post needs our approval.",
        "buttons": [{"url": "#", "label": "Choose a password"}],
        "meta_text": "The link works once, for seven days.",
    },
    "entry": {
        "title": "New fellowship account to approve",
        "intro": "The Sunrise Group asked for an account to post marathons.",
        "fields": [
            {"label": "Fellowship", "value": "The Sunrise Group"},
            {"label": "Contact", "value": "Alex R."},
            {"label": "Email", "value": "group@example.org", "type": "email"},
            {"label": "Phone", "value": "555-0142", "type": "phone"},
        ],
        "buttons": [{"url": "#", "label": "Review the account"}],
    },
}


def look(site, key):
    theme, now = themes.find(key), settings.get(site)
    chosen = now if now["theme"] == key else {k: getattr(theme, k) for k in themes.LOOK}
    dark, accent = chosen["mode"] == "dark", chosen["accent"]
    read = reader(
        key,
        dark=dark,
        brand=chosen["brand"],
        accent=accent,
        on_brand=ink_on(chosen["brand"]),
        on_accent=ink_on(accent),
    )
    button, button_ink = BUTTONS.get((key, dark), (accent, ink_on(accent)))
    page, card, line = read("--mx-bg"), read("--mx-surface"), read("--mx-line")
    outline = read("--mx-lift").startswith("0 0 0 ")  # an outline in place of a shadow
    width = read("--mx-lift").split()[3] if outline else ""
    colors = {
        "page": read("--mx-sunk") if long(page) == long(card) else page,
        "card": card,
        "bar": accent,
        "head": read("--mx-top"),
        "head_ink": read("--mx-top-ink"),
        # A tint at the foot of a light card would run into the page around it.
        "foot": read("--mx-sunk") if dark else card,
        "ink": read("--mx-ink"),
        "soft": read("--mx-soft"),
        "line": line,
        "link": read("--mx-link"),
        "button": button,
        "button_ink": button_ink,
        "button_line": button,
        "corner": read("--mx-r"),
        "button_corner": read("--mx-r-btn"),
        "border": f"{width} solid {long(line)}" if outline else "",
        "shadow": "none" if outline or dark else STANDARD_LOOK["shadow"],
    }
    return made(
        colors,
        fonts={"heading": chosen["heading_font"], "body": chosen["body_font"]},
        weight=int(read("--mx-head-weight")),
        track=read("--mx-head-track"),
        capitals=key in UPPERCASE,
        dark=dark,
    )


def logo(site, look):
    """The version of the Marathon website's logo that reads on the top of the
    email. ``v`` changes with the picture, past what mail apps have kept."""
    found = logos.on_color(settings.get(site), look["head"] or look["card"])
    path = logos.path_of(found["stored"]) if found else ""
    if not os.path.isfile(path):
        return "", ""
    v = f"{found['stored'].removeprefix('marathon-')[:8]}-{EMAIL_BOX[1]}"
    return _email_asset_url(site, "marathons.email_logo", made_for=found["made_for"], v=v), path

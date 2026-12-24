# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website's settings: one JSON object in
``SiteSetting.marathon_settings_json``, laid over these defaults."""

import json
import re

from ..models.marathons import load_settings

DEFAULTS = {
    "name": "Marathon Meetings",
    "tagline": "Around-the-clock recovery meetings, all in one place.",
    "logo": "",
    "logo_height": 34,
    "share_image": "",
    "brand": "#005bff",
    "accent": "#fec11e",
    "heading_font": "bricolage",
    "body_font": "figtree",
    "mode": "system",
    "menu": [
        {"label": "Marathons", "url": "/marathons"},
        {"label": "Calendar", "url": "/calendar"},
        {"label": "Fellowships", "url": "/fellowships"},
    ],
    "footer_text": "Listings are posted by the fellowships that host them.",
    "footer_links": [],
    "contact_email": "",
    "signup_open": True,
    "signup_intro": "Tell us who you are. Once your account is approved, you can post and update your "
    "marathons whenever you like.",
    "notify": "",
    "timezone": "",
}
MODES = ("system", "light", "dark")
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def get(site):
    """The settings with the defaults under them."""
    stored = load_settings(site.marathon_settings_json if site else None)
    return {k: stored.get(k, v) for k, v in DEFAULTS.items()}


def save(site, values):
    """Store the given settings; the ones left out keep their value."""
    stored = load_settings(site.marathon_settings_json)
    stored.update({k: v for k, v in values.items() if k in DEFAULTS})
    site.marathon_settings_json = json.dumps(stored)


def default_zone(site):
    """The clock a visitor sees until their browser says otherwise."""
    return get(site)["timezone"] or (site.timezone if site else "") or "America/New_York"


def design_tokens(site):
    """This site's colors by the page builder's token names, so its color
    lists and the blocks on a page follow Design & branding."""
    from ..colors import hex_lightness

    s = get(site)
    ink_on = "#0b1020" if (hex_lightness(s["brand"]) or 0) > 0.62 else "#ffffff"
    tokens = dict.fromkeys(("color_brand", "color_link", "color_btn_primary_bg"), s["brand"])
    tokens.update(dict.fromkeys(("color_btn_primary_border", "color_nav_link_hover"), s["brand"]))
    tokens.update(
        color_accent=s["accent"],
        color_btn_primary_text=ink_on,
        color_text="#0b1020",
        color_text_soft="#55607a",
        color_surface="#ffffff",
        color_surface_alt="#f1f5fd",
        color_surface_dark="#0a0e1a",
        color_border="#dfe6f3",
        card_radius="lg",
        btn_radius="pill",
        container_max_px=1160,
    )
    return tokens


def fonts(site):
    s = get(site)
    return {"heading": s["heading_font"], "body": s["body_font"]}

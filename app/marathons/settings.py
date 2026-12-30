# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website's settings: one JSON object in
``SiteSetting.marathon_settings_json``, laid over these defaults and the
theme's own (themes.py)."""

import json
import re

from ..models.marathons import load_settings
from . import themes

DEFAULTS = {
    "name": "Marathon Meetings",
    "tagline": "Marathon Meetings is a free service that helps recovery fellowships list their seasonal online and "
    "in-person marathons for easy sharing.",
    "logo": "",
    "logo_dark": "",
    "logo_height": 34,
    "logo_name": True,
    "mode_switch": False,
    "tab_icon": "",
    "home_icon": "",
    "home_name": "Marathons",
    "og_enabled": True,
    "og_title": "",
    "share_image": "",
    "theme": themes.DEFAULT.key,
    "footer_text": "Marathon Meetings is a free service to help recovery fellowships list their marathons for easy "
    "sharing and managing. Marathons are hosted and managed by individual groups and fellowships.",
    "footer_menu": True,
    "footer_menu_title": "Browse",
    "footer_account": True,
    "footer_account_title": "For fellowships",
    "footer_zone": True,
    "footer_powered": True,
    "contact_email": "",
    "donations": {},
    "signup": "open",
    "signup_check": True,
    "signup_tell": True,
    "signup_intro": "",
    "claim_auto": False,  # claims need no answer (claims.ask)
    "require_2fa": False,
    # Who is emailed about groups and about claims (alerts.py).
    "notify": "",
    "claims_to": "",
    "timezone": "",
    "email_style": "",
}
PICTURES = ("logo", "logo_dark", "tab_icon", "home_icon", "share_image")
MODES = ("system", "light", "dark")
# Who gets an account, and the text over the sign-up form when it has none of
# its own: anyone, those an admin approves, or nobody. The first two confirm
# their email address first.
SIGNUPS = {
    "open": "Tell us who you are. We'll email you a code to confirm your address, and then you can post "
    "and update your marathons whenever you like.",
    "approval": "Tell us who you are. Once your account is approved, you can post and update your marathons "
    "whenever you like.",
    "closed": "",
}
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _theme_look(theme):
    return {k: getattr(theme, k) for k in themes.LOOK}


def _signup(site, s):
    """What the sign-up settings come to. An address is confirmed by email, so
    without email nobody can sign up; the check needs the Turnstile keys under
    Settings > Security."""
    mode = s["signup"] if s["signup"] in SIGNUPS else "approval"
    no_mail = mode != "closed" and not (site and site.mail_ready())
    mode = "closed" if no_mail else mode
    keys = bool(site and site.turnstile_site_key and site.turnstile_secret_key_enc)
    return {
        "signup_mode": mode,
        "signup_no_mail": no_mail,
        "signup_open": mode != "closed",
        # Whether someone without an account has the marathon right after the code.
        "claim_at_once": s["claim_auto"] and mode == "open",
        "signup_text": s["signup_intro"] or SIGNUPS[mode],
        "check_key": site.turnstile_site_key if keys and s["signup_check"] else "",
    }


def get(site):
    """The settings, over the theme's look, over the defaults, and what the
    sign-up ones come to on this site."""
    stored = load_settings(site.marathon_settings_json if site else None)
    theme = themes.find(stored.get("theme"))
    values = {**DEFAULTS, **_theme_look(theme)}
    s = {**{k: stored.get(k, v) for k, v in values.items()}, "theme": theme.key}
    return {**s, **_signup(site, s)}


def save(site, values):
    """Store the given settings; the ones left out keep their value. A color
    or font that is the theme's own isn't stored, so it follows the theme."""
    stored = load_settings(site.marathon_settings_json)
    look = _theme_look(themes.find(stored.get("theme")))
    for key, value in values.items():
        if key in look and value == look[key]:
            stored.pop(key, None)
        elif key in DEFAULTS or key in look:
            stored[key] = value
    site.marathon_settings_json = json.dumps(stored)


def use_theme(site, key, *, restore=True):
    """Change the theme, keeping the colors and fonts chosen in the one left.
    The new one comes back as it was last used, or with ``restore`` off as it
    was made."""
    stored = load_settings(site.marathon_settings_json)
    looks = stored.get("looks") if isinstance(stored.get("looks"), dict) else {}
    own = {k: stored.pop(k) for k in themes.LOOK if k in stored}
    looks[themes.find(stored.get("theme")).key] = own
    stored["theme"] = themes.find(key).key
    back = looks.pop(stored["theme"], {})
    stored.update({k: v for k, v in back.items() if restore and k in themes.LOOK})
    stored["looks"] = looks
    site.marathon_settings_json = json.dumps(stored)


def default_zone(site):
    """The clock a visitor sees until their browser says otherwise."""
    return get(site)["timezone"] or (site.timezone if site else "") or "America/New_York"


def design_tokens(site):
    """This site's colors by the page builder's token names, so its color
    lists and the blocks on a page follow Design & branding."""
    from .context import ink_on

    s = get(site)
    theme = themes.find(s["theme"])
    tokens = dict.fromkeys(("color_brand", "color_link", "color_btn_primary_bg"), s["brand"])
    tokens.update(dict.fromkeys(("color_btn_primary_border", "color_nav_link_hover"), s["brand"]))
    tokens.update(
        color_accent=s["accent"],
        color_btn_primary_text=ink_on(s["brand"]),
        color_text="#1b171a",
        color_text_soft="#625c62",
        color_surface="#ffffff",
        color_surface_alt="#f4f2f3",
        color_surface_dark="#141115",
        color_border="#e2dee1",
        card_radius=theme.corners[0],
        btn_radius=theme.corners[1],
        # As wide as .mx-wrap in base.css: --mx-page and a gutter on each side.
        container_max_px=2592,
        container_pad_desktop="var(--mx-gutter)",
        container_pad_mobile="var(--mx-gutter)",
    )
    return tokens


def fonts(site):
    s = get(site)
    return {"heading": s["heading_font"], "body": s["body_font"]}

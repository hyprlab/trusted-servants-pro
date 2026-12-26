# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which website the public side is: the Fellowship website or the Marathon
website. Only one is on at a time, and each remembers whether it was live."""

import json

from .models.marathons import load_settings

LABELS = {"fellowship": "Fellowship website", "marathon": "Marathon website"}


def label(site):
    return LABELS.get(site.site_kind if site else "", LABELS["fellowship"])


def face(site):
    """How the website that is on shows itself in a search result: its name,
    description and browser tab icon, and the admin screen that sets them."""
    from flask import url_for

    if site and site.is_marathon:
        from .marathons.context import art_url
        from .marathons.settings import get

        s = get(site)
        icon = art_url(s["tab_icon"]) or url_for("static", filename="marathons/img/favicon-32.png")
        return {"name": s["name"], "about": s["tagline"], "icon": icon, "screen": "Design & branding"}
    own = bool(site and site.frontend_favicon_filename)
    icon = url_for("public.site_frontend_favicon") if own else url_for("static", filename="img/favicon.png")
    about = (site.frontend_og_description or site.frontend_tagline) if site else ""
    name = (site.frontend_title if site else "") or ""
    return {"name": name, "about": about or "", "icon": icon, "screen": "Branding"}


def overview_endpoint(site):
    return "main.marathon_dashboard" if site and site.is_marathon else "main.frontend_dashboard"


def is_live(site, kind):
    """Whether ``kind`` is live, or would be once it is turned on."""
    if not site or site.site_kind == kind:
        return bool(site and site.frontend_enabled)
    return bool(_remembered(site)[1].get(kind))


def _remembered(site):
    """The Marathon website's settings, and in them which site was live."""
    settings = load_settings(site.marathon_settings_json)
    live = settings.get("live")
    return settings, live if isinstance(live, dict) else {}


def turn_on(site, kind):
    """Make ``kind`` the website that is on. The one turned off keeps its
    pages, settings and whether it was live, and gets them back when it is
    turned on again; one never used before starts off the air."""
    settings, live = _remembered(site)
    if site.site_kind != kind:
        live[site.site_kind] = bool(site.frontend_enabled)
        site.site_kind = kind
        site.frontend_enabled = bool(live.get(kind))
        settings["live"] = live
        site.marathon_settings_json = json.dumps(settings)
    site.frontend_module_enabled = True

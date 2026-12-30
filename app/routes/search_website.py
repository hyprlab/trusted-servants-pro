# SPDX-License-Identifier: AGPL-3.0-or-later
"""The website admin's screens in the search: the menu of the website that is
on (app/fe_admin_nav.py), each found by its name and the words below."""

from flask_login import current_user

from ..fe_admin_nav import fe_subnav
from ..site_kind import label
from .core import _get_site_setting

WORDS = {
    "overview": "website dashboard status live staging sync pull push",
    "branding": "logo brand name seo favicon og meta search sharing",
    "emails": "email mail template look theme colors style",
    "library": "custom fonts icons typography upload",
    "design": "theme colors design palette fonts width logo name sharing preview",
    "caching": "cache performance speed",
    "cookies": "cookie banner consent gdpr privacy policy",
    "header": "header editor utility bar alert top menu nav mega menu links navigation",
    "footer": "footer editor bottom",
    "templates": "page templates layouts",
    "forms": "submission contact forms public",
    "maintenance": "maintenance mode page down closed offline be right back cover 503",
    "redirects": "url redirects 301 moved",
    "homepage": "home front page builder",
    "pages": "page builder pages list",
    "popups": "popups modals",
    "404": "404 not found missing page",
    "agents": "mcp ai assistant agent token api",
    "metrics": "analytics visitors traffic statistics page views",
}


def website_find(site):
    """The website's screens, each with the words it is found by. The search
    in Settings lists them too (base/_settings_modal.html)."""
    words = {**WORDS, **(site.website.search_words if site else {})}
    return [
        {**screen, "words": words.get(screen["key"], "")}
        for _, screens in fe_subnav(site)
        for screen in screens
    ]


def website_section(match, limit):
    """The section of matching screens, or None. ``match`` takes the texts a
    search is compared with."""
    if not current_user.can_edit_frontend():
        return None
    site = _get_site_setting()
    name = label(site)
    items = [
        {
            "label": f"{name} · {screen['label']}",
            "snippet": f"Open {name} → {screen['label']}",
            "url": screen["href"],
            "icon": "layout-grid",
            "_ts": 0.0,
        }
        for screen in website_find(site)
        if match("website", name, screen["label"], screen["words"])
    ]
    if not items:
        return None
    return {"type": "frontend_section", "label": name, "icon": "layout-grid", "items": items[:limit]}

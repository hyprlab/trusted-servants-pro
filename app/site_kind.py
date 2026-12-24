# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which website the public side is: the Fellowship website or the Marathon
website. Only one is on at a time, and each remembers whether it was live."""

import json

from .models.marathons import load_settings

LABELS = {"fellowship": "Fellowship website", "marathon": "Marathon website"}


def label(site):
    return LABELS.get(site.site_kind if site else "", LABELS["fellowship"])


def overview_endpoint(site):
    return "main.marathon_dashboard" if site and site.is_marathon else "main.frontend_dashboard"


def turn_on(site, kind):
    """Make ``kind`` the website that is on. The one turned off keeps its
    pages, settings and whether it was live, and gets them back when it is
    turned on again; one never used before starts off the air."""
    settings = load_settings(site.marathon_settings_json)
    live = settings.get("live") if isinstance(settings.get("live"), dict) else {}
    if site.site_kind != kind:
        live[site.site_kind] = bool(site.frontend_enabled)
        site.site_kind = kind
        site.frontend_enabled = bool(live.get(kind))
        settings["live"] = live
        site.marathon_settings_json = json.dumps(settings)
    site.frontend_module_enabled = True

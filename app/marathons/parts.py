# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website's header and footer.

Its Header and Footer screens and their builder are the Fellowship website's.
They read and write fields of ``SiteSetting`` by name, so ``of(site)`` gives
them a stand-in for the row: the fields below are the Marathon website's own,
kept as one JSON object in ``marathon_parts_json``, and every other one is the
row's."""

import json
from types import SimpleNamespace

from ..models import FrontendNavItem, MarathonNavItem
from ..models.marathons import load_settings

# Each field and what it is until the admin sets it.
FIELDS = {
    "frontend_header_builder": False,
    "frontend_header_tree_json": None,
    "frontend_footer_builder": False,
    "frontend_footer_tree_json": None,
    "frontend_footer_template": "classic",
    "frontend_footer_blocks_json": None,
    "utility_bar_enabled": False,
    "utility_bar_live_meetings": False,
    "utility_bar_bg_color": None,
    "utility_bar_text_color": None,
    "utility_bar_left_json": None,
    "utility_bar_right_json": None,
    "utility_bar_mobile_default": None,
    "header_alert_enabled": False,
    "header_alert_message": None,
    "header_alert_bg_color": None,
    "header_alert_text_color": None,
    "header_alert_icon": None,
    "header_alert_icon_position": "before",
}


class Parts:
    """A site's settings, with the header and footer of its Marathon website."""

    def __init__(self, site):
        object.__setattr__(self, "row", site)
        object.__setattr__(self, "held", load_settings(site.marathon_parts_json))

    def __getattr__(self, name):
        if name in FIELDS:
            return self.held.get(name, FIELDS[name])
        return getattr(self.row, name)

    def __setattr__(self, name, value):
        if name in FIELDS:
            self.held[name] = value
            self.row.marathon_parts_json = json.dumps(self.held)
        else:
            setattr(self.row, name, value)


def of(site):
    """The settings to draw or change the header and footer of the website
    that is on with."""
    return Parts(site) if site is not None and site.is_marathon and not isinstance(site, Parts) else site


def nav_model(site):
    """The menu items of the website that is on."""
    return MarathonNavItem if site is not None and site.is_marathon else FrontendNavItem


def utility_bar(site):
    """The bar above the header. The GSR Summary is the Fellowship website's."""
    from ..utility_bar import utility_bar_context

    parts = of(site)
    if not isinstance(parts, Parts):
        return utility_bar_context(parts)
    fields = {k: getattr(parts, k) for k in FIELDS if k.startswith("utility_bar_")}
    bar = utility_bar_context(SimpleNamespace(**fields, posts_enabled=False))
    # It has something to show only once an admin put it there: the search
    # button alone is no bar.
    bar["empty"] = all(it["kind"] == "search_trigger" for it in bar["left"] + bar["right"])
    return bar

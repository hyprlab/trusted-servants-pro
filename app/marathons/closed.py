# SPDX-License-Identifier: AGPL-3.0-or-later
"""The hero of the Marathon website's maintenance page (app/maintenance.py)."""

from datetime import datetime
from zoneinfo import ZoneInfo

from .context import site_context
from .queries import listed_programs
from .settings import default_zone

DECORATED = ("lamp", "quilt", "sky", "wall")  # heroes whose pictures are of no page


def hero(site, words):
    """The theme's hero, with nothing in it that leads to another page."""
    context = site_context(site)
    form = context["mx_theme"].hero
    here = datetime.now(ZoneInfo(default_zone(site)))
    return {
        **context,
        "v": {
            "heading": words["heading"],
            "text": words["message"],
            "back": words["back"],
            "hide_zone": True,
            "closed": True,
        },
        "heading_tag": "h1",
        "look": "",
        "hero": form,
        "types": [],
        "tiles": listed_programs() if form in DECORATED else [],
        "flyers": [],
        "buildings": [],
        "hours": [0] * 24,
        "hour_now": here.hour + here.minute / 60,
    }

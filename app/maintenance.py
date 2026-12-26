# SPDX-License-Identifier: AGPL-3.0-or-later
"""The maintenance page: while an admin has it on, it stands in for every
public page of the website that is on. Admins and website editors still see
the site, and TS Pro admin works as always.

One switch and one set of words serve both websites. They belong to this
install: the staging sync and the website bundle leave them alone."""

import json
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from flask import make_response, render_template, request
from flask_login import current_user

from .models import SiteSetting
from .models.marathons import load_settings
from .timezone import site_timezone

HEADING = "We'll be right back"
MESSAGE = "We're working on the site. Everything will be here again soon."
MOST = {"heading": 120, "message": 600}
DECORATED = ("lamp", "quilt", "sky", "wall")  # heroes whose pictures are of no page
RETRY = 600  # seconds, for search engines, when no time is given
WEBSITES = ("frontend", "marathons")  # the blueprints with the public pages
# Addresses that hold no page: files, pictures and what other programs call.
_FILES = ("/static/", "/pub/", "/site-branding/", "/api/", "/tspro", "/robots.txt", "/favicon.ico")


def _zone(site):
    """The clock the time is typed in and shown with."""
    if site and site.is_marathon:
        from .marathons.settings import default_zone

        return ZoneInfo(default_zone(site))
    return site_timezone(site)


def get(site):
    """What the page says. ``back`` is None once the time given is over."""
    stored = load_settings(site.maintenance_json if site else None)
    try:
        at = datetime.fromisoformat(stored.get("back_at") or "").astimezone(_zone(site))
    except ValueError:
        at = None
    ahead = at is not None and at > datetime.now(UTC)
    return {
        "on": bool(site and site.maintenance_on),
        "heading": stored.get("heading") or "",
        "message": stored.get("message") or "",
        "typed": at.strftime("%Y-%m-%dT%H:%M") if at else "",
        "zone": at.tzname() if at else datetime.now(_zone(site)).tzname(),
        "back": at if ahead else None,
    }


def save(site, form):
    """Store what the form says; False when the time can't be read."""
    words = {k: (form.get(k) or "").strip()[:most] for k, most in MOST.items()}
    typed = (form.get("back_at") or "").strip()
    try:
        at = datetime.fromisoformat(typed).replace(tzinfo=_zone(site)).isoformat() if typed else ""
    except ValueError:
        return False
    site.maintenance_json = json.dumps({**words, "back_at": at})
    return True


def _hero(site, words):
    """The theme's hero, with nothing in it that leads to another page."""
    from .marathons.context import site_context
    from .marathons.queries import listed_programs

    context = site_context(site)
    hero = context["mx_theme"].hero
    here = datetime.now(_zone(site))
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
        "hero": hero,
        "types": [],
        "tiles": listed_programs() if hero in DECORATED else [],
        "flyers": [],
        "buildings": [],
        "hours": [0] * 24,
        "hour_now": here.hour + here.minute / 60,
    }


def page(site):
    """The page, in the look of the website that is on."""
    now = get(site)
    words = {**now, "heading": now["heading"] or HEADING, "message": now["message"] or MESSAGE}
    alone = {"maintenance": words, "bare_page": True, "cookie_compliance": {"enabled": False}}
    if site.is_marathon:
        return render_template("marathons/maintenance.html", **{**_hero(site, words), **alone})
    from .frontend import _frontend_context

    return render_template("frontend/maintenance.html", **{**_frontend_context(site), **alone})


def cover(site=None):
    """The maintenance page as the answer to a request, or None when the
    visitor gets what they asked for. The status tells search engines to keep
    the pages they know and come back."""
    if request.path.startswith(_FILES) or (request.endpoint and request.blueprint not in WEBSITES):
        return None
    site = site or SiteSetting.query.first()
    if site is None or not site.maintenance_on or not site.frontend_module_enabled:
        return None
    if current_user.is_authenticated and current_user.can_edit_frontend():
        return None
    back = get(site)["back"]
    response = make_response(page(site), 503)
    wait = (back - datetime.now(UTC)).total_seconds() if back else RETRY
    response.headers["Retry-After"] = str(max(60, int(wait)))
    return response

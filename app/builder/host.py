# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the builder needs from TS Pro: its stored settings and the
addresses of the pages its links point at.

The builder came from Hyprweb, where these lived in that app's own
settings table and models. Here its settings are one JSON object in
``SiteSetting.builder_settings_json``, keyed by name (``design_presets``,
``global_styles``).
"""

from __future__ import annotations

import json


def _site():
    from ..models import SiteSetting

    return SiteSetting.query.first()


def _all() -> dict:
    site = _site()
    raw = getattr(site, "builder_settings_json", None) if site else None
    try:
        data = json.loads(raw) if raw else {}
    except ValueError:
        data = {}
    return data if isinstance(data, dict) else {}


def get_setting(name: str):
    """A setting as JSON text (None when unset), as Hyprweb's was."""
    value = _all().get(name)
    return None if value is None else json.dumps(value)


def json_setting(name: str, default=None):
    value = _all().get(name)
    return default if value is None else value


def set_json_setting(name: str, value) -> None:
    from ..models import db

    site = _site()
    if site is None:
        return
    data = _all()
    data[name] = value
    site.builder_settings_json = json.dumps(data, separators=(",", ":"))
    db.session.commit()


def page_url(page_id) -> str:
    """A TS Pro page's public address, for links that point at one by id."""
    from ..models import Page, db

    try:
        page = db.session.get(Page, int(page_id))
    except (TypeError, ValueError):
        return ""
    if page is None:
        return ""
    site = _site()
    if site is not None and (site.current_homepage_id or 0) == page.id:
        return "/"
    return "/" + page.slug

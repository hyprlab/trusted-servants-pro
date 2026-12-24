# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the Marathon website starts with the first time it is turned on: the
fellowship types and three pages. Anything the admin changed or deleted
afterwards is left alone."""

import json

from ..colors import slugify
from ..models import MarathonProgram, Page, db
from ..models.marathons import load_settings
from . import page_templates
from .vocab import PROGRAMS

# (template, title, address)
PAGES = [
    ("mx-home", "Home", "marathon-home"),
    ("mx-host", "For fellowships", "for-fellowships"),
    ("mx-about", "About", "about-marathons"),
]


def _seed_programs():
    for i, (code, name, color) in enumerate(PROGRAMS):
        db.session.add(MarathonProgram(code=code, name=name, slug=slugify(code), color=color, position=i))


def _free_slug(slug):
    base, n = slug, 2
    while Page.query.filter_by(slug=slug).first():
        slug, n = f"{base}-{n}", n + 1
    return slug


def _new_page(key, title, slug):
    page = Page(
        title=title,
        slug=_free_slug(slug),
        site_kind="marathon",
        template="standard",
        is_published=True,
        is_private=False,
    )
    page_templates.fill(page, key)
    db.session.add(page)
    db.session.flush()
    return page


def ensure_site(site):
    """Seed once, and always leave the site with a homepage. The caller
    commits."""
    stored = load_settings(site.marathon_settings_json)
    if not stored.get("seeded"):
        if MarathonProgram.query.first() is None:
            _seed_programs()
        made = {key: _new_page(key, title, slug) for key, title, slug in PAGES}
        if db.session.get(Page, site.marathon_homepage_page_id or 0) is None:
            site.marathon_homepage_page_id = made["mx-home"].id
        stored["seeded"] = True
        stored["menu"] = _menu(made)
        site.marathon_settings_json = json.dumps(stored)
    elif db.session.get(Page, site.marathon_homepage_page_id or 0) is None:
        site.marathon_homepage_page_id = _new_page("mx-home", "Home", "marathon-home").id


def _menu(made):
    from .settings import DEFAULTS

    return [*DEFAULTS["menu"], {"label": "Host a marathon", "url": f"/{made['mx-host'].slug}"}]

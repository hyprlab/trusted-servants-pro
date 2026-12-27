# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the Marathon website starts with the first time it is turned on: the
fellowship types, three pages, and the logos, icon and link preview image in
``starter/``, each named for its setting. Its texts are the defaults in
settings.py, donations.py and page_templates.py. Anything the admin changed or deleted
afterwards is left alone."""

import json
from pathlib import Path

from sqlalchemy import update

from ..colors import slugify
from ..models import MarathonNavItem, MarathonProgram, Page, SiteSetting, db
from ..models.marathons import load_settings
from . import artwork, page_templates, parts
from .vocab import PROGRAMS

# (template, title, address)
PAGES = [
    ("mx-home", "Home", "marathon-home"),
    ("mx-host", "Post a marathon", "post-a-marathon"),
    ("mx-about", "About", "about"),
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


MENU = [("Marathons", "/marathons"), ("Fellowships", "/fellowships")]
STARTER = Path(__file__).parent / "starter"
# What the settings of a website that has all this hold.
DONE = {"menu_made": True, "seeded": True}


def _claim(site, stored):
    """Mark the menu as made, for whichever of two workers starting at once
    gets there first."""
    kept = {k: v for k, v in stored.items() if k not in ("menu", "footer_links")}
    column = SiteSetting.marathon_settings_json
    made = db.session.execute(
        update(SiteSetting)
        .where(SiteSetting.id == site.id, column == site.marathon_settings_json)
        .values(marathon_settings_json=json.dumps({**kept, "menu_made": True}))
        .execution_options(synchronize_session=False)
    )
    db.session.refresh(site, ["marathon_settings_json"])
    return made.rowcount == 1


def _seed_header_and_footer(site, stored):
    """The menu as menu items, and the links an early version kept for the
    footer as a column of links."""
    rows = stored.get("menu")
    menu = [(r["label"], r["url"]) for r in rows] if isinstance(rows, list) else MENU
    for i, (label, url) in enumerate(menu):
        db.session.add(MarathonNavItem(position=i, label=label, url=url))
    links = [{"label": r["label"], "url": r["url"]} for r in stored.get("footer_links") or []]
    if links:
        parts.of(site).frontend_footer_blocks_json = json.dumps(
            {"columns": [{"title": "More", "links": links}]}
        )


def _add_to_menu(page):
    after = MarathonNavItem.query.count()
    db.session.add(MarathonNavItem(position=after, label=page.title, url=f"/{page.slug}"))


def _seed_look(stored):
    """The pictures, and light pages below Night Shift's dark hero."""
    stored.setdefault("mode", "light")
    for file in sorted(STARTER.iterdir()):
        if file.stem not in stored:
            stored[file.stem] = artwork.keep(file.read_bytes(), file.suffix[1:])


def ensure_site(site):
    """Seed once, and always leave the site with a homepage. The caller
    commits."""
    stored = load_settings(site.marathon_settings_json)
    if not stored.get("menu_made"):
        if _claim(site, stored):
            _seed_header_and_footer(site, stored)
        stored = load_settings(site.marathon_settings_json)
    if not stored.get("seeded"):
        if MarathonProgram.query.first() is None:
            _seed_programs()
        made = {key: _new_page(key, title, slug) for key, title, slug in PAGES}
        if db.session.get(Page, site.marathon_homepage_page_id or 0) is None:
            site.marathon_homepage_page_id = made["mx-home"].id
        _add_to_menu(made["mx-about"])
        _seed_look(stored)
        stored["seeded"] = True
        site.marathon_settings_json = json.dumps(stored)
    elif db.session.get(Page, site.marathon_homepage_page_id or 0) is None:
        site.marathon_homepage_page_id = _new_page("mx-home", "Home", "marathon-home").id

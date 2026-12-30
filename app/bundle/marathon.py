# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website in a bundle: its design and settings, header, footer,
menu, fellowship types and pages. Who may sign up belongs to each install, and
so do the accounts of the groups. The marathons go to a staging copy only
(marathon_listings.py)."""

import json

from ..marathons import parts, seed
from ..marathons import settings as marathon_settings
from ..marathons.themes import LOOK
from ..models import Page, db
from ..models.marathons import MarathonNavItem, MarathonProgram, load_settings
from . import library, marathon_listings, pages, pick, refs, replace_all, whole

KIND = "marathon"
# Each install's own: who is told about new accounts, and how one is made.
OWN = {"notify", "claims_to", "signup", "signup_check", "signup_tell", "claim_auto", "require_2fa"}
CARRIED = ({*marathon_settings.DEFAULTS, *LOOK, "looks"}) - OWN
TYPE = ("code", "name", "color", "position", "is_active")


def is_made(site):
    """Whether the website was ever turned on here."""
    return bool(load_settings(site.marathon_settings_json).get("seeded"))


# ———— Into a bundle ————


def _settings(site):
    """The settings that travel. What the donations brought in is counted on
    each install."""
    held = {k: v for k, v in load_settings(site.marathon_settings_json).items() if k in CARRIED}
    if isinstance(held.get("donations"), dict):
        held["donations"] = {k: v for k, v in held["donations"].items() if k != "received"}
    return held


def _content(site):
    from .fellowship import menu_item

    home = db.session.get(Page, site.marathon_homepage_page_id or 0)
    return {
        "settings": _settings(site),
        "homepage_slug": home.slug if home else None,
        "parts": {k: v for k, v in load_settings(site.marathon_parts_json).items() if k in parts.FIELDS},
        "nav_items": [menu_item(it) for it in MarathonNavItem.in_order()],
        "programs": [
            {"id": p.id, "slug": p.slug, **pick(p, TYPE)}
            for p in MarathonProgram.query.order_by(MarathonProgram.id)
        ],
        "pages": pages.entries(KIND),
    }


def collect(site):
    """The website as data, with the fonts and icons it uses."""
    content = _content(site)
    used = refs.used(content)
    fonts, icons = (library.entries(kind, used[kind]) for kind in ("font", "icon"))
    files = (
        refs.files(content["settings"], content["parts"], content["nav_items"])
        | pages.files(content["pages"])
        | library.font_files(fonts)
        | {ci["stored_filename"] for ci in icons}
    )
    return {
        **content,
        "custom_fonts": fonts,
        "custom_icons": icons,
        "media_items": library.media(files),
        "assets": sorted(files),
    }


# ———— Out of a bundle ————


def _store_types(given):
    """Update the fellowship types with the same address and add the others.
    One the bundle lacks stays: marathons and accounts may be filed under it.
    Returns the id each has here by the one it came with."""
    ids = {}
    for entry in given or []:
        slug = (entry.get("slug") or "").strip()[:60]
        if not slug or not entry.get("code"):
            continue
        row = MarathonProgram.query.filter_by(slug=slug).first()
        if row is None:
            row = MarathonProgram(slug=slug)
            db.session.add(row)
        row.code = entry["code"][:24]
        row.name = (entry.get("name") or row.code)[:160]
        row.color = (entry.get("color") or "#005bff")[:9]
        row.position = whole(entry, "position", 0)
        row.is_active = bool(entry.get("is_active", True))
        db.session.flush()
        ids[whole(entry, "id", 0)] = row.id
    return ids


def _store_settings(site, given):
    here = load_settings(site.marathon_settings_json)
    held = {
        **{k: v for k, v in here.items() if k not in CARRIED},
        **{k: v for k, v in given.items() if k in CARRIED},
        **seed.DONE,
    }
    received = (here.get("donations") or {}).get("received")
    if received:
        held["donations"] = {**(held.get("donations") or {}), "received": received}
    site.marathon_settings_json = json.dumps(held)
    return len([k for k in given if k in CARRIED])


def store(site, given, upload_dir):
    """Put the website of a bundle in place of this one, and say how much of
    each there was. The caller commits."""
    from .fellowship import menu_values

    ids = {kind: library.store(kind, given.get(f"custom_{kind}s"), upload_dir) for kind in library.KINDS}
    ids["program"] = _store_types(given.get("programs"))
    listings = given.pop("listings", None)
    given = refs.moved(given, {**ids, "address": pages.moved(given.get("pages"), KIND)})
    applied = _store_settings(site, given.get("settings") or {})
    own = {k: v for k, v in (given.get("parts") or {}).items() if k in parts.FIELDS}
    site.marathon_parts_json = json.dumps(own)
    replace_all(MarathonNavItem, [MarathonNavItem(**menu_values(ni)) for ni in given.get("nav_items") or []])
    library.store_media(given.get("media_items"), upload_dir)
    pages.store(given.get("pages"), KIND)
    home = pages.find(given.get("homepage_slug"), KIND)
    if home is not None:
        site.marathon_homepage_page_id = home.id
    counted = ("nav_items", "programs", "custom_fonts", "custom_icons", "pages")
    taken = listings and marathon_listings.may_store()
    return {
        "settings": applied,
        **{k: len(given.get(k) or []) for k in counted},
        **(marathon_listings.store(listings, ids["program"]) if taken else {}),
    }

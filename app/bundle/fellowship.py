# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Fellowship website in a bundle: its settings, menu, buttons, layouts,
fonts, icons, pages, officers and, unless left out, stories."""

import json

from .. import websites
from ..models import (
    CustomLayout,
    FrontendHeroButton,
    FrontendNavColumn,
    FrontendNavItem,
    FrontendNavLink,
    Page,
    SiteSetting,
    db,
)
from ..routes.icons_fonts import _NAV_LINK_SIZES, _sanitize_icon_color, _sanitize_icon_size
from . import editorial, library, pages, pick, refs, replace_all, whole

KIND = "fellowship"
# The columns of SiteSetting that make up the website, by how they begin. The
# list is read from the model, so a new column joins by itself. Secrets and
# what belongs to the admin begin otherwise.
PREFIXES = (
    "frontend_",
    "footer_",
    "utility_bar_",
    "header_alert_",
    "hero_",
    "mega_",
    "submission_form_",
    "contact_form_",
    "posts_",
    "stories_",
    "blog_",
)
# Settings whose text can name files.
CONTENT = (
    "frontend_blocks_json",
    "frontend_footer_blocks_json",
    "frontend_header_tree_json",
    "frontend_footer_tree_json",
    "frontend_design_json",
    "frontend_fonts_json",
    "frontend_template_settings_json",
    "frontend_meetings_list_protips_json",
    "frontend_hero_sinewave_colors",
    "utility_bar_left_json",
    "utility_bar_right_json",
)
SWITCHES = ("frontend_enabled", "frontend_module_enabled")
ITEM = ("style", "label", "line1", "line2", "url", "form_trigger")
ITEM_FLAGS = ("has_megamenu", "open_in_new_tab")
ICONS = ("icon_before", "icon_after")
ICON_COLORS = ("icon_before_color", "icon_after_color")
ICON_SIZES = ("icon_before_size", "icon_after_size")
LINK = ("kind", "label", "url", *ICONS, *ICON_COLORS, *ICON_SIZES, "link_size", "link_size_pct")
LINK += ("override_color", "custom_color", "button_style", "open_in_new_tab", "form_trigger")
BUTTON = ("label", "url", "style", "custom_bg_color", "custom_text_color")
BUTTON += (*ICONS, *ICON_COLORS, *ICON_SIZES, "open_in_new_tab")
LAYOUT = ("key", "name", "description", "kind", "blocks_json")


def setting_keys():
    """Every setting of the website. Those ending in ``_to`` say where mail
    goes, which is each install's own."""
    names = (c.name for c in SiteSetting.__table__.columns)
    return tuple(sorted(n for n in names if n.startswith(PREFIXES) and not n.endswith("_to")))


# ———— Into a bundle ————


def menu_item(it):
    return {**pick(it, ("position", *ITEM, *ITEM_FLAGS)), "megamenu_tree": it.megamenu_tree}


def _menu():
    def column(c):
        links = sorted(c.links, key=lambda x: x.position)
        return {**pick(c, ("position", "heading")), "links": [pick(ln, ("position", *LINK)) for ln in links]}

    items = FrontendNavItem.query.order_by(FrontendNavItem.position)
    return [
        {**menu_item(it), "columns": [column(c) for c in sorted(it.columns, key=lambda x: x.position)]}
        for it in items
    ]


def _settings(site):
    """The settings, and the homepage by its address: ids differ from one
    install to the next."""
    home = db.session.get(Page, site.homepage_page_id or 0)
    return {**pick(site, setting_keys()), "homepage_page_slug": home.slug if home else None}


def _files(site, content):
    """The stored name of every file the content uses."""
    named = {v for k, v in content["settings"].items() if k.endswith("_filename") and v}
    return (
        named
        | refs.files(*(getattr(site, k, None) for k in CONTENT))
        | refs.files(content["nav_items"], *(cl["blocks_json"] for cl in content["custom_layouts"]))
        | library.font_files(content["custom_fonts"])
        | {ci["stored_filename"] for ci in content["custom_icons"]}
        | pages.files(content["pages"])
        | editorial.story_files(content.get("stories", ()))
    )


def collect(site, *, stories):
    """The website as data. The staging sync leaves the stories out: they are
    often sent in and edited on the live site."""
    buttons = FrontendHeroButton.query.order_by(FrontendHeroButton.position)
    layouts = CustomLayout.query.filter_by(is_prebuilt=False)
    content = {
        "settings": _settings(site),
        "nav_items": _menu(),
        "hero_buttons": [pick(b, ("position", *BUTTON)) for b in buttons],
        "custom_layouts": [pick(cl, LAYOUT) for cl in layouts],
        "custom_fonts": library.entries("font"),
        "custom_icons": library.entries("icon"),
        "pages": pages.entries(KIND),
        "intergroup_officers": editorial.officers(),
        **({"stories": editorial.stories()} if stories else {}),
    }
    files = _files(site, content)
    return {**content, "media_items": library.media(files), "assets": sorted(files)}


# ———— Out of a bundle ————


def menu_values(ni):
    """The columns of a menu item, of either website, from its entry."""
    tree = ni.get("megamenu_tree")
    made = isinstance(tree, dict) and tree.get("children")
    return {
        **{k: ni.get(k) for k in ITEM},
        **{k: bool(ni.get(k)) for k in ITEM_FLAGS},
        "position": whole(ni, "position", 0),
        "style": ni.get("style") or "text",
        "form_trigger": ni.get("form_trigger") or None,
        "megamenu_tree_json": json.dumps(tree) if made else None,
    }


def _icon_values(entry):
    return {
        **{k: entry.get(k) for k in ICONS},
        **{k: _sanitize_icon_color(entry.get(k)) for k in ICON_COLORS},
        **{k: _sanitize_icon_size(entry.get(k)) for k in ICON_SIZES},
        "position": whole(entry, "position", 0),
        "url": entry.get("url"),
        "open_in_new_tab": bool(entry.get("open_in_new_tab")),
    }


def _link(nl):
    size = (nl.get("link_size") or "").strip().lower()
    percent = whole(nl, "link_size_pct", None)
    percent = None if percent is None else max(50, min(percent, 200))
    return FrontendNavLink(
        **_icon_values(nl),
        kind=nl.get("kind") or "link",
        label=nl.get("label") or "",
        link_size=size if size in _NAV_LINK_SIZES else None,
        link_size_pct=None if percent == 100 else percent,
        override_color=bool(nl.get("override_color")),
        custom_color=_sanitize_icon_color(nl.get("custom_color")),
        button_style=nl.get("button_style") or "pill",
        form_trigger=nl.get("form_trigger") or None,
    )


def _item(ni):
    columns = [
        FrontendNavColumn(
            position=whole(nc, "position", 0),
            heading=nc.get("heading"),
            links=[_link(nl) for nl in nc.get("links") or []],
        )
        for nc in ni.get("columns") or []
    ]
    return FrontendNavItem(**menu_values(ni), columns=columns)


def _button(b):
    return FrontendHeroButton(
        **_icon_values(b),
        label=(b.get("label") or "")[:200],
        style=b.get("style") or "primary",
        custom_bg_color=_sanitize_icon_color(b.get("custom_bg_color")),
        custom_text_color=_sanitize_icon_color(b.get("custom_text_color")),
    )


def _store_layouts(given):
    """Replace the layouts an admin made. The built-in ones are the same
    everywhere and stay."""
    CustomLayout.query.filter_by(is_prebuilt=False).delete(synchronize_session=False)
    db.session.flush()
    taken = {key for (key,) in db.session.query(CustomLayout.key)}
    for cl in given or []:
        key = (cl.get("key") or "").strip()[:64]
        if not key or key in taken:
            continue
        taken.add(key)
        db.session.add(
            CustomLayout(
                key=key,
                name=(cl.get("name") or key)[:120],
                description=cl.get("description"),
                kind=(cl.get("kind") or "homepage")[:16],
                blocks_json=cl.get("blocks_json") or "[]",
                is_prebuilt=False,
            )
        )
    db.session.flush()


def _store_library(site, given, upload_dir):
    """Replace the fonts and icons, but for those the other websites use."""
    elsewhere = refs.used([w.collect(site) for w in websites.added() if w.is_made(site)])
    ids = {}
    for kind in library.KINDS:
        ids[kind] = library.store(kind, given.get(f"custom_{kind}s"), upload_dir)
        library.drop_others(kind, {*ids[kind].values(), *elsewhere.get(kind, ())})
    return ids


def _store_settings(site, given):
    """Whether the website is on isn't changed where another one is the one
    that is on: they share those switches."""
    left_alone = () if site.website.is_built_in else SWITCHES
    keys = [k for k in setting_keys() if k in given and k not in left_alone]
    for key in keys:
        setattr(site, key, given[key])
    return len(keys)


def _store_editorial(given):
    if "intergroup_officers" in given:
        editorial.store_officers(given["intergroup_officers"])
    if given.get("stories"):
        editorial.store_stories(given["stories"])
    if given.get("posts"):
        editorial.store_posts(given["posts"])
    if given.get("slug_history"):
        editorial.store_old_addresses(given["slug_history"])


def store(site, given, upload_dir):
    """Put the website of a bundle in place of this one, and say how much of
    each there was. The caller commits."""
    ids = _store_library(site, given, upload_dir)
    given = refs.moved(given, {**ids, "address": pages.moved(given.get("pages"), KIND)})
    settings = given.get("settings") or {}
    applied = _store_settings(site, settings)
    replace_all(FrontendNavItem, [_item(ni) for ni in given.get("nav_items") or []])
    replace_all(FrontendHeroButton, [_button(b) for b in given.get("hero_buttons") or []])
    _store_layouts(given.get("custom_layouts"))
    library.store_media(given.get("media_items"), upload_dir)
    pages.store(given.get("pages"), KIND)
    home = pages.find(settings.get("homepage_page_slug"), KIND)
    if home is not None:
        site.homepage_page_id = home.id
    _store_editorial(given)
    counted = (
        "nav_items",
        "hero_buttons",
        "custom_layouts",
        "custom_fonts",
        "custom_icons",
        "pages",
        "stories",
    )
    return {"settings": applied, **{k: len(given.get(k) or []) for k in counted}}

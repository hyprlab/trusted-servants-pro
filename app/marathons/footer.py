# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the Marathon website's footer holds: the content the Footer screen
keeps the way the Fellowship website does (link columns, social icons, small
links, contact, the copyright line), and its own settings for the text, the
menu and account links and the clock."""

import json

from ..blocks.footer import _normalize_footer
from ..models.marathons import load_settings
from . import parts, settings
from .times import is_zone, zone_choices

# Nothing is filled in to begin with; the Fellowship website's start with
# examples.
EMPTY = {"columns": [], "social": [], "secondary_nav": [], "contact_section": {"panes": []}}
TEXT = {"footer_text": 400, "contact_email": 254, "footer_menu_title": 60, "footer_account_title": 60}
SWITCHES = ("footer_menu", "footer_account", "footer_zone", "footer_powered")


def content(site):
    stored = load_settings(parts.of(site).frontend_footer_blocks_json)
    line = str(stored.get("copyright") or "").strip()
    return {**_normalize_footer({**EMPTY, **stored}), "copyright": line}


def off(site):
    """The parts that are switched off, by the Footer screen's names."""
    from .donations import summary

    now = settings.get(site)
    parts_of = {
        "footer_menu": "mx_site_menu",
        "footer_account": "mx_site_account_links",
        "footer_zone": "mx_site_zone",
        "footer_powered": "powered_by",
    }
    out = {name for switch, name in parts_of.items() if not now[switch]}
    return out if summary(site) else out | {"mx_donations"}


def save(site, form):
    """The Footer screen's form: each part is left alone unless it was on it."""
    from ..blocks import parse_footer
    from ..frontend import FOOTER_TEMPLATES

    place = parts.of(site)
    if form.get("frontend_footer_template") in {t["key"] for t in FOOTER_TEMPLATES}:
        place.frontend_footer_template = form["frontend_footer_template"]
    old = content(site)
    new = parse_footer(form, existing=old)
    typed = form.get("footer_copyright", "").strip()
    new["copyright"] = typed if "footer_copyright_present" in form else old["copyright"]
    place.frontend_footer_blocks_json = json.dumps({k: new[k] for k in (*EMPTY, "copyright")})
    if "footer_own_present" in form:
        settings.save(site, _own(form))


def _own(form):
    values = {k: form.get(k, "").replace("\r\n", "\n").strip()[:size] for k, size in TEXT.items()}
    values.update({k: form.get(k) == "1" for k in SWITCHES})
    values["timezone"] = form.get("timezone") if is_zone(form.get("timezone", "")) else ""
    return values


def screen(s):
    """The Footer screen renders with: the built-in layouts, and this
    website's own content and parts."""
    from ..builder import marathon_convert, site_convert
    from ..frontend import FOOTER_TEMPLATES
    from . import donations

    mx, key = settings.get(s), s.frontend_footer_template
    tree = site_convert.stored(s, "footer") or marathon_convert.footer_tree(key)
    common, rest = zone_choices(mx["timezone"])
    return dict(
        site=s,
        mx=mx,
        footer=content(s),
        footer_layouts=[{**t, "is_prebuilt": True} for t in FOOTER_TEMPLATES],
        active_key=key,
        active_name=next(t["name"] for t in FOOTER_TEMPLATES if t["key"] == key),
        used_types=site_convert.footer_block_types(tree),
        off_types=off(s),
        giving=donations.get(s),
        zones=common,
        more_zones=rest,
    )

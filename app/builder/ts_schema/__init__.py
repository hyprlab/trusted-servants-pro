# SPDX-License-Identifier: AGPL-3.0-or-later
"""TS Pro's own blocks as builder elements.

Every block a TS Pro page could hold before the builder came from Hyprweb
(paragraph, heading, container, hero, meetings...) is an element here,
``ts_<block type>``. Each keeps the block's data under its own field names:
a control's key IS the field the page renderer reads (``font_size``,
``bg_color_dark``...), so a block converts to an element and back without
losing anything (app/builder/legacy.py), and the element renders through
the same macros the page always used (app/builder/ts_render.py). The
public page therefore looks exactly as it did.

A field no control names (an older field, one written by hand) rides
along in the element's ``legacy`` props and goes back into the block's
data when it renders.
"""

from __future__ import annotations

import re
from functools import cache

from . import content, sections  # noqa: F401  registers the elements, in this order
from .controls import TYPES

# ———— Per-device values ————
# The same rules the page builder has always used (static/js/responsive.js):
# what a block says, links to or lists is one value for every device; its
# look may differ on a tablet or a phone.

SHARED = {
    "responsive",
    "blocks",
    "cell_lengths",
    "id",
    "label",
    "text",
    "md",
    "html",
    "code",
    "title",
    "subtitle",
    "heading",
    "subheading",
    "eyebrow",
    "intro",
    "caption",
    "alt",
    "name",
    "items",
    "item_ids",
    "buttons",
    "empty_message",
    "url",
    "href",
    "src",
    "poster",
    "new_tab",
    "lang",
    "text_dynamic",
    "tagline_enabled",
    "category_id",
    "library_id",
    "officer_id",
    "tag_id",
    "filter",
    "sort",
    "max_count",
    "max_items",
    "max_level",
    "show_first_n",
    "show_email",
    "show_name",
    "show_phone",
    "show_role",
    "level",
    "ordered",
    "display",
    "display_style",
    "bullet_style",
    "style",
    "variant",
    "card_style",
    "mode",
    "renderer",
    "animation",
    "playback",
    "autoplay",
    "loop",
    "speed",
    "sticky",
    "particle_effect",
    "stagger_ms",
    "tagline",
    "cta_style",
    "group_by_day",
}
SHARED_RE = re.compile(
    r"^(bg_|sinewave_|particle_|show_|hide_)|_(id|ids|url|src|text|md|html|title|caption|label|items|new_tab)$"
)

# Fields a phone value is kept in, as the page has always drawn them.
PHONE_ALIASES = {
    "container": {
        "direction": "mobile_direction",
        "padding_top": "padding_mobile_top",
        "padding_right": "padding_mobile_right",
        "padding_bottom": "padding_mobile_bottom",
        "padding_left": "padding_mobile_left",
    },
    "hero": {"height_vh_desktop": "height_vh_mobile"},
}


def is_shared(key: str) -> bool:
    return key in SHARED or bool(SHARED_RE.search(key))


# ———— Where each field lives ————


@cache
def paths_of(block_type: str) -> dict:
    """Each field of a block type by the path of its control
    ("design.typography.font_size"), repeaters holding their whole list."""
    spec = TYPES.get(block_type)
    if not spec:
        return {}
    out = {}

    def walk(nodes, base):
        for n in nodes:
            path = f"{base}.{n['key']}"
            if n.get("type") == "section":
                walk(n.get("children") or [], path)
            elif n.get("type") != "alert":
                out.setdefault(n["key"], path)

    walk(spec["content"], "content")
    walk(spec["design"], "design")
    return out

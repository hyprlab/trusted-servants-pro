# SPDX-License-Identifier: AGPL-3.0-or-later
"""TS Pro's own blocks as elements (app/builder/ts_schema.py describes
them, app/builder/ts_render.py draws them through the page's macros)."""

from __future__ import annotations

import copy

from ..legacy import props_from_data
from ..merged import MERGED
from ..theme_convert import CONVERTED
from ..ts_render import render_node
from ..ts_schema import TYPES, is_shared


def _responsive(nodes):
    """Style settings may differ by device, as in the old builder."""
    for n in nodes:
        if n.get("type") == "section":
            _responsive(n.get("children") or [])
        elif (
            n.get("type") not in ("alert", "repeater", "ts_lines")
            and not is_shared(n["key"])
            and n.get("responsive") is not False
        ):
            n["responsive"] = True
    return nodes


# The old builder's palette order, within each group (Layout starts with
# the two- and three-panel rows, added by the builder: main.js).
ORDER = [
    "container",
    "toc_sidebar",
    "separator",
    "heading",
    "paragraph",
    "image",
    "icon",
    "button",
    "list",
    "callout",
    "video",
    "lottie",
    "code",
    "intergroup_member",
    "intergroup_member_roster",
    "library",
    "blog_list",
    "hero",
    "meetings",
    "events",
    "features",
    "faq",
]


def ts_controls(t: str) -> dict:
    """A block type's controls by tab, as its element (and the element that
    holds it now, app/builder/merged.py) shows them."""
    spec = TYPES[t]
    return {
        "content": _responsive(copy.deepcopy(spec["content"])),
        "design": _responsive(copy.deepcopy(spec["design"])),
    }


def ts_defaults(t: str) -> dict:
    """What a new block of the type starts with: the old editor's blank."""
    return props_from_data(t, copy.deepcopy(TYPES[t].get("blank") or {}))


def _element(t: str, spec: dict) -> dict:
    el = {
        "type": "ts_" + t,
        "v": 2,
        "label": spec["label"],
        "category": spec["category"],
        "icon": spec["icon"],
        "ssr": True,
        "container": bool(spec.get("container")),
        # Text, Heading, Image... are the builder's own elements now
        # (theme_convert), and div, basic_list... hold Container, List...
        # (merged): theirs replace these in the Add panel.
        "hidden": bool(spec.get("hidden")) or t in CONVERTED or t in MERGED,
        "controls": ts_controls(t),
        "defaults": ts_defaults(t),
        "tspro": True,
        "order": 10 + (ORDER.index(t) if t in ORDER else len(ORDER)),
    }
    for k in ("parent", "children"):
        if spec.get(k):
            el[k] = spec[k]
    return el


ELEMENTS = [_element(t, spec) for t, spec in TYPES.items()]
RENDERERS = {el["type"]: render_node for el in ELEMENTS}

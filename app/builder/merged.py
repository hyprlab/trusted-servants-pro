# SPDX-License-Identifier: AGPL-3.0-or-later
"""Builder elements that took a TS Pro block in.

The Container, Divider, List, FAQ, Alert and Code Block elements (types
div, divider, basic_list, faq, alert, code_block) each hold a TS Pro
block (Container, Divider, List, FAQ, Callout, Code) as a style of their
own: **Site** (``content.site.style`` is ``"site"``). In that style the element has the block's settings and is
drawn as the block was, by the page's macros, so the site theme styles it
and a page made before looks exactly as it did; in any other it is the
builder's own element. A block of those types becomes the element in the
Site style when a page loads (app/builder/legacy.py).

The block's fields sit where its ``ts_<type>`` element kept them
(app/builder/ts_schema.py), under the same sections with ``ts_`` in front
(``design.layout.gap`` is ``design.ts_layout.gap``), so they can't meet
the element's own settings. Its ``legacy`` fields ride in
``content.site.legacy``: props may hold nothing but their tabs.
"""

from __future__ import annotations

import copy

# TS Pro block type -> the builder element that holds it.
MERGED = {
    "container": "div",
    "separator": "divider",
    "list": "basic_list",
    "faq": "faq",
    "callout": "alert",
    "code": "code_block",
}
BLOCK_OF = {el: bt for bt, el in MERGED.items()}

STYLE_PATH = "content.site.style"
SITE = "site"
TABS = ("content", "design")
SEC = "ts_"

# The Style choice: the Site style first, then the element's own.
CHOICES = {
    "div": ("Site", "Custom"),
    "divider": ("Site", "Custom"),
    "basic_list": ("Site", "Custom"),
    "faq": ("Site", "Custom"),
    "alert": ("Site", "Custom"),
    "code_block": ("Show code", "Run code"),
}
HELP = {
    "div": "Site is styled by the site theme; Custom has the builder's own layout, background and border settings.",
    "code_block": "Show code shows it on the page as text; Run code puts the HTML, CSS and JavaScript on the page.",
}


def _d(v) -> dict:
    return v if isinstance(v, dict) else {}


def is_site(type_, props) -> bool:
    return type_ in BLOCK_OF and _d(_d(_d(props).get("content")).get("site")).get("style") == SITE


def block_type_of(type_, props) -> str | None:
    """The TS Pro block an element is drawn as, when it is in the Site style."""
    return BLOCK_OF[type_] if is_site(type_, props) else None


# ———— Props: the ts_<type> element's shape <-> the merged element's ————


def from_ts_props(ts_props: dict) -> dict:
    """A ts_<type> element's props in the merged element's shape."""
    src = copy.deepcopy(_d(ts_props))
    out: dict = {}
    for tab in TABS:
        sections = _d(src.pop(tab, None))
        if sections:
            out[tab] = {SEC + k: v for k, v in sections.items()}
    site = {"style": SITE}
    legacy = src.pop("legacy", None)
    if isinstance(legacy, dict) and legacy:
        site["legacy"] = legacy
    out.setdefault("content", {})["site"] = site
    out.update(src)  # settings, meta, _label
    return out


def to_ts_props(props: dict) -> dict:
    """The merged element's props as its ts_<type> element had them: the
    block's sections, its legacy fields, and the shared tabs. The
    element's own settings for its other style are left out."""
    src = _d(props)
    out: dict = {}
    for tab in TABS:
        sections = {k[len(SEC) :]: copy.deepcopy(v) for k, v in _d(src.get(tab)).items() if k.startswith(SEC)}
        if sections:
            out[tab] = sections
    legacy = _d(_d(src.get("content")).get("site")).get("legacy")
    if isinstance(legacy, dict) and legacy:
        out["legacy"] = copy.deepcopy(legacy)
    for k, v in src.items():
        if k not in TABS:
            out[k] = copy.deepcopy(v)
    return out


# ———— The merged element's settings ————


def _remap_if(cond, sections: set):
    if isinstance(cond, list):
        return [_remap_if(c, sections) for c in cond]
    if not isinstance(cond, dict):
        return cond
    path = str(cond.get("path") or "")
    tab, _, rest = path.partition(".")
    sec, _, tail = rest.partition(".")
    if tab in TABS and sec in sections:
        cond = {**cond, "path": f"{tab}.{SEC}{sec}" + (f".{tail}" if tail else "")}
    return cond


def _remap(nodes: list, sections: set) -> list:
    out = []
    for n in nodes:
        n = dict(n)
        if "if" in n:
            n["if"] = _remap_if(n["if"], sections)
        if n.get("children"):
            n["children"] = _remap(n["children"], sections)
        if n.get("fields"):
            n["fields"] = _remap(n["fields"], sections)
        out.append(n)
    return out


def _when(nodes: list, cond: dict) -> list:
    """Top-level sections shown only while ``cond`` holds (with any test
    of their own)."""
    out = []
    for n in nodes:
        n = dict(n)
        own = n.get("if")
        if own is None:
            n["if"] = cond
        elif isinstance(own, dict):
            n["if"] = [[cond, own]]
        else:
            # Groups of tests, any of which holds: each gets cond as well.
            n["if"] = [[cond] + (list(g) if isinstance(g, list) else [g]) for g in own]
        out.append(n)
    return out


SITE_ON = {"path": STYLE_PATH, "op": "equals", "value": SITE}
SITE_OFF = {"path": STYLE_PATH, "op": "not_equals", "value": SITE}


def controls(el_type: str, own: dict) -> dict:
    """The element's own controls (by tab), with the Style choice first and
    the block's settings beside them, each set shown in its style."""
    from .elements.tspro import ts_controls

    bt = BLOCK_OF[el_type]
    ts = ts_controls(bt)
    site_label, own_label = CHOICES[el_type]
    style = {
        "key": "site",
        "type": "section",
        "label": "Style",
        "children": [
            {
                "key": "style",
                "type": "buttonbar",
                "label": "Style",
                "responsive": False,
                "options": [{"value": SITE, "label": site_label}, {"value": "custom", "label": own_label}],
                **({"help": HELP[el_type]} if el_type in HELP else {}),
            },
        ],
    }
    out = {}
    for tab in TABS:
        mine = list(_d(own).get(tab) or [])
        theirs = [dict(n, key=SEC + n["key"]) for n in ts.get(tab) or []]
        theirs = _remap(theirs, {n["key"] for n in ts.get(tab) or []})
        out[tab] = ([style] if tab == "content" else []) + _when(theirs, SITE_ON) + _when(mine, SITE_OFF)
    for tab, nodes in _d(own).items():
        if tab not in TABS:
            out[tab] = nodes
    return out


def defaults(el_type: str) -> dict:
    """A new element: the block's blank, in the Site style."""
    from .elements.tspro import ts_defaults

    return from_ts_props(ts_defaults(BLOCK_OF[el_type]))

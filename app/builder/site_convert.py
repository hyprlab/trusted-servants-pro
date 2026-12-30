# SPDX-License-Identifier: AGPL-3.0-or-later
"""The site's header and footer as builder trees.

``header_tree`` turns the theme's header into the builder's elements for its
parts (elements/site_parts.py), and ``footer_tree`` the chosen footer layout
(a prebuilt template or a custom layout's rows) into the footer's: each
part drawn by the same macro the template draws it with, in the same
places, so the builder's header or footer looks exactly as the original
did. ``render_part`` draws a stored tree on the public site
(frontend/base.html).
"""

from __future__ import annotations

import json
import uuid

from flask import g
from jinja2 import pass_context
from markupsafe import Markup

from ..websites import added
from . import render as R
from .elements.site_parts import BLOCK_ELEMENT

DOC_IDS = {"header": "hdr", "footer": "ftr"}


def _id() -> str:
    return uuid.uuid4().hex[:8]


def _node(type_: str, children: list | None = None, **site) -> dict:
    node = {"id": _id(), "type": type_, "props": {"content": {"site": site}}}
    if children is not None:
        node["children"] = children
    return node


def _root(children: list) -> dict:
    return {"type": "root", "children": children}


# ———— The header ————


def header_tree(vars_: dict) -> dict:
    """The theme's header: Classic draws the utility bar above it, Recovery
    Blue and the other themes inside it (frontend/base.html)."""
    from .elements.site_parts import header_variant

    row = _node("site_header_row", [_node("site_logo"), _node("site_menu"), _node("site_menu_button")])
    if header_variant(vars_) == "classic":
        return _root([_node("site_utility_bar"), _node("site_header", [row])])
    return _root([_node("site_header", [_node("site_utility_bar"), row])])


# ———— The footer ————


def _block(block_type: str, form: str | None = None) -> dict:
    t = BLOCK_ELEMENT[block_type]
    return _node(t, **({"form": form} if form else {}))


def _group(kind: str, children: list, **extra) -> dict:
    return _node("site_footer_group", children, kind=kind, **extra)


def _prebuilt(key: str) -> list:
    """Each prebuilt footer (templates/frontend/footers/<key>.html), part by
    part."""
    if key == "mega":
        return [
            _group(
                "mega_grid",
                [
                    _group("mega_brand", [_block("brand"), _block("social_row", "plain")]),
                    _block("link_columns", "bare"),
                ],
            ),
            _group("bottom", [_block("copyright", "plain"), _block("secondary_nav", "plain")]),
        ]
    if key == "minimal":
        return [_group("minimal_row", [_block("copyright", "plain"), _block("secondary_nav", "plain")])]
    if key == "stacked":
        return [
            _group("brand_center", [_block("brand")]),
            _block("link_columns", "center"),
            _block("social_row", "center"),
            _group("bottom_center", [_block("copyright", "plain"), _block("secondary_nav", "plain")]),
        ]
    # Classic: its bottom bar only when it has something in it.
    return [
        _group(
            "classic_grid", [_block("brand"), _block("link_columns", "grid"), _block("copyright", "padded")]
        ),
        _group("bottom", [_block("secondary_nav", "plain"), _block("social_row", "plain")], hide_empty=True),
    ]


def _custom(rows: list) -> list:
    """A custom layout's rows (CustomLayout.blocks_json, as
    footers/_custom.html draws them)."""
    out = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        cols = []
        for col in row.get("columns") or []:
            kids = []
            for b in col or []:
                t = b.get("type") if isinstance(b, dict) else None
                if t in BLOCK_ELEMENT:
                    kids.append(_block(t))
            cols.append(_group("column", kids))
        out.append(_group("row", cols, cols=row.get("cols") or 1))
    return [_group("stack", out)]


def footer_tree(vars_: dict) -> dict:
    key = vars_.get("footer_template_key") or "classic"
    if vars_.get("footer_template_partial") == "frontend/footers/_custom.html":
        return _root([_node("site_footer", _custom(vars_.get("footer_blocks") or []), variant="custom")])
    return _root(
        [
            _node(
                "site_footer",
                _prebuilt(key),
                variant=key if key in ("mega", "minimal", "stacked") else "classic",
            )
        ]
    )


# ———— Stored trees ————


def stored(site, kind: str) -> dict | None:
    """The builder's tree for the header or footer when it is switched on,
    else None (the theme's or the layout's is drawn)."""
    site = site.website.parts(site) if site else None
    if not site or not getattr(site, f"frontend_{kind}_builder", False):
        return None
    raw = getattr(site, f"frontend_{kind}_tree_json", None)
    try:
        tree = json.loads(raw) if raw else None
    except ValueError:
        tree = None
    if not isinstance(tree, dict):
        return None
    return R.load_tree(json.dumps(tree))


def footer_block_types(tree: dict) -> set:
    """The footer's parts a builder tree shows, as the Footer screen names
    them (brand, link_columns, ...). Those of a module's website go by their
    element."""
    from .elements.site_parts import FOOTER_BLOCKS

    names = {t: t for w in added() for t in w.element_types()} | {
        t: block[0] for t, block in FOOTER_BLOCKS.items()
    }

    out = set()

    def walk(node):
        if not isinstance(node, dict):
            return
        if node.get("type") in names:
            out.add(names[node["type"]])
        for child in node.get("children") or []:
            walk(child)

    walk(tree)
    return out


def _own_tree(kind: str, vars_: dict) -> dict | None:
    """The header or footer of a module's website, which is a tree too."""
    site = vars_.get("site")
    if site is None:
        return None
    website = site.website
    if website.is_built_in:
        return None
    return website.header_tree() if kind == "header" else website.footer_tree(vars_["footer_template_key"])


def convert(kind: str, vars_: dict) -> dict:
    own = _own_tree(kind, vars_)
    if own is not None:
        return own
    return header_tree(vars_) if kind == "header" else footer_tree(vars_)


def context(kind: str, tree: dict, vars_: dict, builder: bool = False, keep_markers: bool = False):
    """A render context for a header or footer: the public site's template
    values for its parts, and what TS Pro's blocks in it need (the page's
    macros, as on a page)."""
    from . import legacy as L
    from .ts_render import _context, page_macros

    ctx = _context(
        L.View(tree), page_macros(vars_), "page", DOC_IDS[kind], builder=builder, keep_markers=keep_markers
    )
    ctx.site_vars = vars_
    ctx.keep_markers = keep_markers
    return ctx


def render_tree(kind: str, tree: dict, vars_: dict, builder: bool = False, keep_markers: bool = False):
    """A header or footer tree drawn: the HTML with its CSS (ts_render.Rendered,
    which puts the CSS in the page's head)."""
    from .ts_render import Rendered

    ctx = context(kind, tree, vars_, builder, keep_markers)
    html = R.render_tree(tree, DOC_IDS[kind], ctx)
    return Rendered(str(html), ctx)


@pass_context
def render_site_part(context, kind: str):
    """The builder's header or footer on a public page (frontend/base.html),
    or "" when the theme's or the layout's is drawn. The website of a
    module has trees of its own (_own_tree)."""
    site = context.get("site")
    tree = stored(site, kind)
    if tree is None:
        tree = _own_tree(kind, context.get_all())
    if tree is None:
        return Markup("")
    cache = getattr(g, "_site_parts", None)
    if cache is None:
        cache = g._site_parts = {}
    if kind not in cache:
        cache[kind] = render_tree(kind, tree, context.get_all())
    return cache[kind]


@pass_context
def site_part_on(context, kind: str) -> bool:
    """Whether the page draws the builder's header or footer."""
    return stored(context.get("site"), kind) is not None

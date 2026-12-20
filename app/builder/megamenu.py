# SPDX-License-Identifier: AGPL-3.0-or-later
"""Mega menus as builder trees.

A menu item's mega menu is made in the builder now: a row of columns
(elements/megamenu_parts.py) kept on FrontendNavItem.megamenu_tree_json.
``convert`` turns the columns and blocks the old editor made into one,
each block drawn by the same macro the theme's mega menu template draws
it with, so the converted mega menu looks exactly as it did.
``render_megamenu`` draws a stored tree inside the theme's panel
(templates/frontend/megamenus/), and ``mm_canvas`` tells the template
when the builder's canvas draws it instead.
"""

from __future__ import annotations

import json
import uuid

from flask import g
from jinja2 import pass_context

from . import render as R
from .elements.megamenu_parts import CONTENT, FIELDS, TYPE_OF_KIND, TYPES


def doc_key(nav_item_id: int) -> str:
    return f"mm{nav_item_id}"


def _id() -> str:
    return uuid.uuid4().hex[:8]


def _node(type_: str, children: list | None = None, **mm) -> dict:
    node = {"id": _id(), "type": type_, "props": {"content": {"mm": mm}}}
    if children is not None:
        node["children"] = children
    return node


def _block(link) -> dict | None:
    t = TYPE_OF_KIND.get(link.kind or "link")
    if not t:
        return None
    # The fields the block's kind has (the old editor kept the others too).
    keys = {c["key"] for c in CONTENT[t]} & set(FIELDS)
    mm = {}
    for k in FIELDS:
        if k not in keys:
            continue
        v = getattr(link, k, None)
        if v in (None, "", False):
            continue
        mm[k] = v
    # The old editor kept a color while its toggle was off.
    if not link.override_color:
        mm.pop("custom_color", None)
    return _node(t, **mm)


def convert(nav_item) -> dict:
    """The item's columns (the first three, as the templates drew) and
    their blocks as a tree; a mega menu with none starts with one column
    holding a title and a link."""
    cols = []
    for col in list(nav_item.columns)[:3]:
        kids = [b for b in (_block(link) for link in col.links) if b]
        cols.append(_node("mm_column", kids))
    if not cols:
        cols = [
            _node(
                "mm_column", [_node("mm_title", label="Title"), _node("mm_link", label="New link", url="/")]
            )
        ]
    return {"type": "root", "children": cols}


def tree_for(nav_item) -> dict:
    """What the item's builder starts from: the tree made before, or its
    columns converted."""
    return nav_item.megamenu_tree or convert(nav_item)


def form_labels(nav_item, key: str) -> list[str]:
    """The labels of the item's mega menu blocks that open a form."""
    tree = nav_item.megamenu_tree
    if tree is None:
        return [
            link.label or "Link" for col in nav_item.columns for link in col.links if link.form_trigger == key
        ]
    out = []

    def walk(node):
        for child in node.get("children") or []:
            mm = ((child.get("props") or {}).get("content") or {}).get("mm") or {}
            if child.get("type") in TYPES and mm.get("form_trigger") == key:
                out.append(mm.get("label") or "Link")
            walk(child)

    walk(tree)
    return out


def stored(raw) -> dict | None:
    try:
        tree = json.loads(raw) if raw else None
    except ValueError:
        return None
    if not isinstance(tree, dict) or not tree.get("children"):
        return None
    return R.load_tree(json.dumps(tree))


def _indexes(tree: dict) -> dict:
    """Each block's place in its column (the template's ``--i``, which
    staggers the links' reveal)."""
    out = {}

    def walk(node):
        for i, child in enumerate(node.get("children") or []):
            if isinstance(child, dict):
                out[child.get("id")] = i
                walk(child)

    walk(tree)
    return out


def context(nav_item_id: int, tree: dict, vars_: dict, builder: bool = False, keep_markers: bool = False):
    from . import legacy as L
    from .ts_render import _context, page_macros

    vars_ = {k: v for k, v in vars_.items() if k != "ni"}
    ctx = _context(
        L.View(tree),
        page_macros(vars_),
        "page",
        doc_key(nav_item_id),
        builder=builder,
        keep_markers=keep_markers,
    )
    ctx.site_vars = vars_
    ctx.keep_markers = keep_markers
    ctx.mm_index = _indexes(tree)
    return ctx


def render_tree(nav_item_id: int, tree: dict, vars_: dict, builder: bool = False, keep_markers: bool = False):
    from .ts_render import Rendered

    ctx = context(nav_item_id, tree, vars_, builder, keep_markers)
    html = R.render_tree(tree, doc_key(nav_item_id), ctx)
    return Rendered(str(html), ctx)


@pass_context
def render_megamenu(context, ni, tree):
    """A mega menu made in the builder, inside the theme's panel."""
    cache = getattr(g, "_megamenus", None)
    if cache is None:
        cache = g._megamenus = {}
    if ni.id not in cache:
        cache[ni.id] = render_tree(ni.id, tree, context.get_all())
    return cache[ni.id]


@pass_context
def mm_canvas(context, ni) -> bool:
    """Whether this is the builder's canvas for this item's mega menu (the
    builder draws its content)."""
    return (
        bool(context.get("builder_canvas"))
        and context.get("builder_kind") == "megamenu"
        and context.get("builder_doc_id") == ni.id
    )

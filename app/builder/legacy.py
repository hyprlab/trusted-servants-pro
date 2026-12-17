# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pages and popups in either shape: the builder's tree of elements, or the
list of sections of blocks they were saved as before it.

``Page.blocks_json`` and ``Popup.blocks_json`` hold one or the other. A list
is the older shape (``[{"id", "title", "blocks": [{"id", "type", "data"}]}]``)
and reads as a tree through ``tree_from_sections``; the builder saves trees.
Anything that walks blocks the old way (search, the wiki sidebar, the
meetings and events data) reads a tree through ``View``, which gives the
same sections back.

The conversion keeps everything a block holds: each field sits at the
control named after it (app/builder/ts_schema.py), a field no control
names rides in ``props["legacy"]``, per-device values become the
builder's breakpoint values, and a grid container's columns
(``cell_lengths``) become column elements.

Sections were invisible in the old builder: an untitled section holding
one block was just "a block at the top of the page". Those become that
block at the top of the tree; the page renderer gives every element at
the top a section of its own, as before. Any other section (a title,
several blocks, none, the "Unplaced blocks" group) stays a section
element.
"""

from __future__ import annotations

import copy
import json

from . import merged, theme_convert
from . import render as R
from .ts_schema import PHONE_ALIASES, TYPES, paths_of

PREFIX = "ts_"
STUB_TYPE = "__tc"  # a child's place in a block rendered alone (ts_render)
NOID = "__noid"  # a block saved without an id keeps having none
HW_PREFIX = "hw:"  # a builder element (not a TS Pro block) in the section list
OWN = "__props"  # a TS Pro element's builder settings (Settings tab, name...) in its block
OWN_KEYS = ("settings", "meta", "_label")


def node_type(block_type) -> str:
    return PREFIX + str(block_type or "")


def block_type(node_type_: str) -> str:
    return node_type_[len(PREFIX) :] if str(node_type_).startswith(PREFIX) else node_type_


def is_ts(node_type_) -> bool:
    return str(node_type_ or "").startswith(PREFIX)


def key_paths(block_type_: str) -> dict:
    return paths_of(block_type_)


# ———— Block data ↔ element props ————


def _is_bp(v) -> bool:
    return isinstance(v, dict) and bool(v) and all(isinstance(k, str) and k.startswith("@") for k in v)


def _put(props: dict, path: str, value) -> None:
    cur = props
    parts = path.split(".")
    for part in parts[:-1]:
        cur = cur.setdefault(part, {})
    cur[parts[-1]] = value


def props_from_data(block_type_: str, data) -> dict:
    """A block's data as an element's props. The values are the block's
    own (not copied): callers hand in data parsed for the purpose."""
    data = dict(data) if isinstance(data, dict) else {}
    data.pop("blocks", None)
    layers = data.pop("responsive", None)
    layers = (
        {d: dict(v) for d, v in layers.items() if isinstance(v, dict)} if isinstance(layers, dict) else {}
    )
    aliases = PHONE_ALIASES.get(block_type_, {})
    blank = TYPES.get(block_type_, {}).get("blank", {})
    props: dict = {}
    for key, path in key_paths(block_type_).items():
        bp = {}
        if key in data:
            bp["@base"] = data.pop(key)
        alias = aliases.get(key)
        for device in ("tablet", "phone"):
            layer = layers.get(device) or {}
            # A phone value for a field with its own phone field renders
            # differently from that field: it stays where it was.
            if key in layer and not (device == "phone" and alias):
                bp["@" + device] = layer.pop(key)
        if (
            alias
            and "@phone" not in bp
            and alias in data
            and data[alias] not in ("", None, blank.get(alias, ""))
        ):
            bp["@phone"] = data.pop(alias)
        if not bp:
            continue
        _put(props, path, bp["@base"] if list(bp) == ["@base"] else bp)
    layers = {d: v for d, v in layers.items() if v}
    if layers:
        data["responsive"] = layers
    if data:
        props["legacy"] = data
    return props


def data_from_props(block_type_: str, props) -> dict:
    props = props if isinstance(props, dict) else {}
    data = copy.deepcopy(props.get("legacy")) if isinstance(props.get("legacy"), dict) else {}
    layers = data.pop("responsive", None)
    layers = (
        {d: dict(v) for d, v in layers.items() if isinstance(v, dict)} if isinstance(layers, dict) else {}
    )
    aliases = PHONE_ALIASES.get(block_type_, {})
    for key, path in key_paths(block_type_).items():
        v = _get(props, path)
        if v is _MISSING:
            continue
        if not _is_bp(v):
            data[key] = copy.deepcopy(v)
            continue
        if "@base" in v:
            data[key] = copy.deepcopy(v["@base"])
        for device in ("tablet", "phone"):
            if "@" + device not in v:
                continue
            if device == "phone" and key in aliases:
                data[aliases[key]] = copy.deepcopy(v["@phone"])
            else:
                layers.setdefault(device, {})[key] = copy.deepcopy(v["@" + device])
    layers = {d: v for d, v in layers.items() if v}
    if layers:
        data["responsive"] = layers
    return data


_MISSING = object()


def _get(props, path):
    cur = props
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return _MISSING
        cur = cur[part]
    return cur


# ———— Blocks ↔ nodes ————


def _cells(data, blocks) -> list | None:
    """A container's columns, as runs of its blocks, when it has them."""
    cl = data.get("cell_lengths")
    if not (
        isinstance(cl, list)
        and len(cl) > 1
        and all(isinstance(n, int) and not isinstance(n, bool) and n >= 0 for n in cl)
    ):
        return None
    if sum(cl) != len(blocks):
        return None
    out, i = [], 0
    for n in cl:
        out.append(blocks[i : i + n])
        i += n
    return out


def node_from_block(b) -> dict | None:
    if not isinstance(b, dict):
        return None
    t = b.get("type")
    data = b.get("data") if isinstance(b.get("data"), dict) else {}
    hw = (
        data.get("hw")
        if t == "container"
        else (t[len(HW_PREFIX) :] if str(t).startswith(HW_PREFIX) else None)
    )
    if hw:
        # A builder element, back from the section list (View).
        props = data.get("props") if isinstance(data.get("props"), dict) else {}
        return {
            "id": str(b.get("id") or "") or R.new_id(),
            "type": str(hw),
            "props": copy.deepcopy(props),
            "children": [n for n in (node_from_block(k) for k in data.get("blocks") or []) if n],
        }
    own = data.get(OWN) if isinstance(data.get(OWN), dict) else {}
    if t in theme_convert.CONVERTED:
        # Text, Heading, Image... are the builder's own elements now.
        el_type, props = theme_convert.convert(
            t, {k: v for k, v in data.items() if k != OWN}, {k: own[k] for k in OWN_KEYS if k in own}
        )
        return {"id": str(b.get("id") or "") or R.new_id(), "type": el_type, "props": props, "children": []}
    node = {"id": str(b.get("id") or ""), "type": node_type(t), "props": {}, "children": []}
    data = {k: v for k, v in data.items() if k != OWN}
    if t in TYPES:
        node["props"] = props_from_data(t, data)
    else:
        rest = {k: v for k, v in data.items() if k != "blocks"}
        if rest:
            node["props"] = {"legacy": copy.deepcopy(rest)}
    for k in OWN_KEYS:
        if k in own:
            node["props"][k] = copy.deepcopy(own[k])
    if not b.get("id"):
        node["id"] = R.new_id()
        node["props"].setdefault("legacy", {})[NOID] = True
    kids = data.get("blocks") if t == "container" else None
    if isinstance(kids, list):
        cells = _cells(data, kids)
        if cells is not None:
            node["children"] = [
                {
                    "id": R.new_id(),
                    "type": node_type("cell"),
                    "props": {},
                    "children": [n for n in (node_from_block(k) for k in run) if n],
                }
                for run in cells
            ]
        else:
            node["children"] = [n for n in (node_from_block(k) for k in kids) if n]
    if t == "container" and isinstance(node["props"].get("legacy"), dict):
        # Columns became cell elements; lengths that didn't describe the
        # children were ignored by the renderer, and are dropped so a later
        # edit can't bring them to life.
        node["props"]["legacy"].pop("cell_lengths", None)
        if not node["props"]["legacy"]:
            node["props"].pop("legacy", None)
    if t in merged.MERGED:
        # Container, List... blocks are div, basic_list... in their Site style.
        node["type"] = merged.MERGED[t]
        node["props"] = merged.from_ts_props(node["props"])
    return node


def _implicit(sec) -> bool:
    """An untitled section holding one block: a block at the top of the page."""
    return (
        set(sec) <= {"id", "title", "blocks"}
        and sec.get("title") == ""
        and isinstance(sec.get("blocks"), list)
        and len(sec["blocks"]) == 1
        and isinstance(sec["blocks"][0], dict)
    )


def tree_from_sections(sections) -> dict:
    children = []
    for sec in sections if isinstance(sections, list) else []:
        if not isinstance(sec, dict):
            continue
        if _implicit(sec):
            n = node_from_block(sec["blocks"][0])
            if n:
                children.append(n)
            continue
        legacy = {k: copy.deepcopy(v) for k, v in sec.items() if k not in ("id", "blocks")}
        if "blocks" not in sec:
            legacy["__noblocks"] = True
        node = {
            "id": str(sec.get("id") or "") or R.new_id(),
            "type": node_type("section"),
            "props": {"legacy": legacy} if legacy else {},
            "children": [n for n in (node_from_block(b) for b in sec.get("blocks") or []) if n],
        }
        children.append(node)
    return {"id": "root", "type": "root", "props": {}, "children": children}


def load(raw) -> dict:
    """A page's or popup's content as a tree, from either shape (text or
    already parsed). Anything unreadable is an empty page."""
    data = raw
    if isinstance(raw, str):
        try:
            data = json.loads(raw) if raw.strip() else []
        except ValueError:
            data = []
    if isinstance(data, list):
        return clean(tree_from_sections(data))
    if isinstance(data, dict) and data.get("type") == "root":
        return clean(_convert_nodes(data))
    return clean({"id": "root", "type": "root", "props": {}, "children": []})


def _convert_nodes(tree: dict) -> dict:
    """A tree saved while Text, Heading, Image... were TS Pro elements
    (ts_paragraph...): those nodes as the builder's own elements."""

    def visit(node):
        kids = node.get("children")
        if isinstance(kids, list):
            for i, child in enumerate(kids):
                if not isinstance(child, dict):
                    continue
                bt = block_type(child.get("type")) if is_ts(child.get("type")) else None
                if bt in merged.MERGED:
                    child["type"] = merged.MERGED[bt]
                    child["props"] = merged.from_ts_props(child.get("props"))
                    visit(child)
                elif bt in theme_convert.CONVERTED:
                    props = child.get("props") if isinstance(child.get("props"), dict) else {}
                    data = data_from_props(bt, props)
                    data.pop(NOID, None)
                    el_type, new_props = theme_convert.convert(
                        bt, data, {k: props[k] for k in OWN_KEYS if k in props}
                    )
                    kids[i] = {
                        "id": str(child.get("id") or "") or R.new_id(),
                        "type": el_type,
                        "props": new_props,
                        "children": [],
                    }
                else:
                    visit(child)

    visit(tree)
    return tree


def clean(tree: dict) -> dict:
    return R.clean_tree(tree)


def dumps(tree: dict) -> str:
    return json.dumps(tree, separators=(",", ":"), ensure_ascii=False)


def is_tree_json(raw) -> bool:
    if not isinstance(raw, str):
        return isinstance(raw, dict)
    s = raw.lstrip()
    return s.startswith("{")


# ———— Trees as sections, for what reads blocks the old way ————


class View:
    """A tree as the section list it would have been saved as, and each
    node's block in it. ``sections`` is what the old code walked; its
    block dicts are the ones the renderer draws, so whatever is written
    into them before rendering (a heading's anchor) shows."""

    def __init__(self, tree: dict):
        self.tree = tree
        self.blocks: dict[str, dict] = {}  # node id -> its block
        self.sections: list[dict] = []
        self.section_of: dict[str, dict] = {}  # top node id -> its section
        for node in tree.get("children") or []:
            if node.get("type") == node_type("section"):
                legacy = copy.deepcopy((node.get("props") or {}).get("legacy") or {})
                noblocks = legacy.pop("__noblocks", False)
                sec = {"id": node["id"], **legacy}
                kids = [self._block(c) for c in node.get("children") or []]
                if not (noblocks and not kids):
                    sec["blocks"] = [k for k in kids if k is not None]
            else:
                b = self._block(node)
                sec = {"id": node["id"] + "s", "title": "", "blocks": [b] if b is not None else []}
            self.sections.append(sec)
            self.section_of[node["id"]] = sec

    def _block(self, node) -> dict | None:
        t = node.get("type") or ""
        props = node.get("props") or {}
        site = merged.block_type_of(t, props)
        if site:
            # div, basic_list... in their Site style read as the block.
            props = merged.to_ts_props(props)
            t = node_type(site)
        if is_ts(t):
            bt = block_type(t)
            data = data_from_props(bt, props) if bt in TYPES else copy.deepcopy(props.get("legacy") or {})
        elif node.get("children"):
            # A builder element that holds others reads as a container, so
            # what walks blocks (the wiki sidebar's headings, the meetings
            # data) finds what it holds; "hw" says what it really is.
            bt, data = "container", {"hw": t, "props": copy.deepcopy(props)}
        else:
            bt, data = HW_PREFIX + t, {"props": copy.deepcopy(props)}
        noid = data.pop(NOID, False)
        if is_ts(t):
            own = {k: copy.deepcopy(props[k]) for k in OWN_KEYS if props.get(k) not in (None, {}, "")}
            if own:
                data[OWN] = own
        children = node.get("children") or []
        if bt == "container" and is_ts(t):
            cells = [c for c in children if c.get("type") == node_type("cell")]
            if cells:
                runs = [
                    c.get("children") or [] if c.get("type") == node_type("cell") else [c] for c in children
                ]
                data["blocks"] = [b for run in runs for b in (self._block(k) for k in run) if b is not None]
                data["cell_lengths"] = [len(run) for run in runs]
            else:
                data["blocks"] = [b for b in (self._block(c) for c in children) if b is not None]
        elif bt == "container":
            data["blocks"] = [b for b in (self._block(c) for c in children) if b is not None]
        block = {"type": bt, "data": data} if noid else {"id": node["id"], "type": bt, "data": data}
        self.blocks[node["id"]] = block
        return block


def sections_of(raw) -> list:
    """The section list of a page or popup in either shape."""
    return View(load(raw)).sections


def dump_sections(raw) -> str:
    """A page's or popup's content as the section list, as text: what the
    edit form and the MCP tools read and write. A list reads back as the
    same tree (``load``), builder elements included."""
    return json.dumps(sections_of(raw), separators=(",", ":"), ensure_ascii=False)

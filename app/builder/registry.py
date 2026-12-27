"""The element registry.

Each element is a module in builder/elements/ that defines ``ELEMENT`` (a
dict) beside a template of the same name (``<type>.html``). Elements of the
current format (``"v": 2``) keep their control tree in ``<type>.json`` and
their CSS in ``<type>.css``, a template rendered once per breakpoint
(builder/tree.py, builder/css.py). The registry completes each definition
with the Settings tab every element shares and hands the lot to the builder
as JSON. docs/BUILDER.md says how to add one.
"""

from __future__ import annotations

import importlib
import json
import pkgutil
from functools import cache, lru_cache
from pathlib import Path

from .. import websites
from . import controls as C
from . import merged
from . import tree as T
from .breakpoints import normalize as _normalize_bps
from .merged import BLOCK_OF

ELEMENTS_DIR = Path(__file__).parent / "elements"

# Breakdance's categories, in its order.
CATEGORIES = [
    # The site header's and footer's parts (elements/site_parts.py) and
    # Hyprweb's Menu Builder, shown only in their builders.
    {"id": "site_header", "label": "Site header"},
    {"id": "site_footer", "label": "Site footer"},
    {"id": "site_menu", "label": "Menu builder"},
    {"id": "megamenu", "label": "Mega menu"},
    # TS Pro's own blocks first, as the page builder grouped them.
    {"id": "ts_layout", "label": "Layout"},
    {"id": "ts_content", "label": "Content"},
    {"id": "ts_site", "label": "From the site"},
    *(w.builder_category for w in websites.added() if w.builder_category),
    {"id": "basic", "label": "Basic"},
    {"id": "blocks", "label": "Blocks"},
    {"id": "site", "label": "Site"},
    {"id": "advanced", "label": "Advanced"},
    {"id": "dynamic", "label": "Dynamic"},
    {"id": "forms", "label": "Forms"},
]
_OLD_CATEGORIES = {
    "layout": "basic",
    "media": "blocks",
    "content": "blocks",
    "interactive": "blocks",
    "navigation": "site",
}

DEFAULT_COMMON = {"spacing", "size", "background", "borders", "position", "effects"}


def _complete(el: dict) -> dict:
    """A definition completed, its breakpoint ids read as TS Pro's."""
    return _normalize_bps(_complete_raw(el))


def _complete_raw(el: dict) -> dict:
    el = dict(el)
    el.setdefault("category", "basic")
    el.setdefault("icon", "square")
    el.setdefault("container", False)
    el.setdefault("defaults", {})
    el.setdefault("hidden", False)
    el.setdefault("ssr", False)
    el.setdefault("v", 1)
    el["category"] = _OLD_CATEGORIES.get(el["category"], el["category"])
    universal = T.expand(T.universal(el), "settings")
    if el["v"] >= 2:
        source = ELEMENTS_DIR / f"{el['type']}.json"
        data = json.loads(source.read_text()) if source.exists() else {}
        given = el.get("controls") or data.get("controls") or {}
        if "defaults" in data and not el["defaults"]:
            el["defaults"] = data["defaults"]
        if el["type"] in BLOCK_OF:
            # It holds a TS Pro block as its Site style (merged.py): new
            # ones start in it, and the server draws it in the canvas.
            given = merged.controls(el["type"], given)
            el["defaults"] = merged.defaults(el["type"])
            el["ssr"] = True
        el.pop("controls", None)
        # A new element always carries "content" (even empty), which tells
        # it apart from an old one saved with no props (upgrade_props).
        el["defaults"] = dict(el["defaults"] or {})
        el["defaults"].setdefault("content", {})
        # Always in this order: the CSS compilers walk the controls tab by
        # tab, and JSON from Flask comes with its keys sorted.
        el["tabs"] = {
            "content": T.expand(given.get("content") or [], "content"),
            "design": T.expand(given.get("design") or [], "design"),
            "settings": T.expand(given.get("settings") or [], "settings") + universal,
        }
        return el
    given = dict(el.get("tabs") or {})
    common = set(el.get("common", DEFAULT_COMMON))
    el["tabs"] = {
        "content": T.expand(T.from_v1(given.get("content") or []), "", flat=True),
        "design": T.expand(
            T.from_v1(list(given.get("design") or []) + C.common_design(common)), "", flat=True
        ),
        "settings": T.expand(T.from_v1(given.get("settings") or []), "", flat=True) + universal,
    }
    el.pop("common", None)
    return el


def _shared(value, parts: dict):
    """``value`` with every part equal to one in ``parts`` replaced by it.

    Elements repeat the same controls: 736,000 parts between them, of which
    21,000 differ. Kept once each, they save every worker about 30 MB. So a
    definition's controls must never be changed in place."""
    if isinstance(value, dict):
        value = {k: _shared(v, parts) for k, v in value.items()}
        key = (dict, *((k, id(v)) for k, v in value.items()))
    elif isinstance(value, list):
        value = [_shared(v, parts) for v in value]
        key = (list, *map(id, value))
    else:
        key = (type(value), value)
    return parts.setdefault(key, value)


_renderers: dict = {}


@lru_cache(maxsize=1)
def definitions() -> dict[str, dict]:
    out = {}
    parts: dict = {}
    pkg = __name__.rpartition(".")[0] + ".elements"
    for info in pkgutil.iter_modules([str(ELEMENTS_DIR)]):
        if info.name.startswith("_"):
            continue
        mod = importlib.import_module(f"{pkg}.{info.name}")
        found = getattr(mod, "ELEMENTS", None) or [mod.ELEMENT]
        for el in found:
            defn = out[el["type"]] = _complete(el)
            defn["tabs"] = _shared(defn["tabs"], parts)
        # An element the server renders itself (it reads the database) gives
        # RENDER(node, p, doc_id, ctx) -> Markup, or RENDERERS {type: fn}.
        if getattr(mod, "RENDER", None):
            _renderers[found[0]["type"]] = mod.RENDER
        _renderers.update(getattr(mod, "RENDERERS", None) or {})
        # An element whose props changed shape gives UPGRADE(props) -> props
        # (or UPGRADERS {type: fn}), for documents saved before.
        if getattr(mod, "UPGRADE", None):
            _upgraders[found[0]["type"]] = mod.UPGRADE
        _upgraders.update(getattr(mod, "UPGRADERS", None) or {})
        # UPGRADE_NODE(node) -> node may also reshape the element's children
        # (an old menu's link list into link elements).
        if getattr(mod, "UPGRADE_NODE", None):
            _node_upgraders[found[0]["type"]] = mod.UPGRADE_NODE
    return out


_node_upgraders: dict = {}


def upgrade_node(node: dict) -> dict:
    fn = _node_upgraders.get(str(node.get("type")))
    return fn(node) if fn else node


_upgraders: dict = {}
TAB_KEYS = {"content", "design", "settings", "meta", "_label"}


def upgrade_props(type_: str, props: dict) -> dict:
    """Props as the element reads them now: the shared Settings tab's
    values under "settings", and a version 2 element's own upgrade for flat
    props saved before it changed."""
    p = T.upgrade_settings(props) if isinstance(props, dict) else {}
    defn = get(type_)
    # Flat keys, or nothing of a version 2 element's own: saved before it
    # changed (an untouched version 1 element kept no props at all).
    if (
        defn
        and defn.get("v", 1) >= 2
        and (any(k not in TAB_KEYS for k in p) or ("content" not in p and "design" not in p))
    ):
        fn = _upgraders.get(type_)
        if fn:
            keep = {k: v for k, v in p.items() if k in TAB_KEYS}
            p = T.merge(fn({k: v for k, v in p.items() if k not in TAB_KEYS}) or {}, keep)
    return p


def renderer(type_: str):
    definitions()
    return _renderers.get(type_)


def get(type_: str) -> dict | None:
    return definitions().get(type_)


def controls_of(defn: dict):
    """Every control of an element, from all three tabs, repeaters' fields
    excluded."""
    for tab in defn["tabs"].values():
        yield from T.controls(tab)


@cache
def control_index(type_: str) -> dict:
    """An element's controls by path, hover paths included."""
    defn = get(type_)
    out = {}
    if not defn:
        return out
    for c in controls_of(defn):
        out[c["path"]] = c
        if c.get("hover_path"):
            out[c["hover_path"]] = c
    return out


@cache
def css_controls(type_: str) -> tuple:
    defn = get(type_)
    if not defn:
        return ()
    return tuple(c for c in controls_of(defn) if c.get("css"))


@lru_cache(maxsize=1)
def template_sources() -> dict[str, str]:
    """Element templates, and the shared ones (``_*.html``) they import."""
    out = {}
    for type_ in definitions():
        path = ELEMENTS_DIR / f"{type_}.html"
        if path.exists():
            out[type_] = path.read_text()
    for path in sorted(ELEMENTS_DIR.glob("_*.html")):
        out[path.stem] = path.read_text()
    return out


@lru_cache(maxsize=1)
def css_template_sources() -> dict[str, str]:
    """Version 2 elements' CSS templates, and the shared ones (``_*.css``)."""
    out = {}
    for type_ in definitions():
        path = ELEMENTS_DIR / f"{type_}.css"
        if path.exists():
            out[type_] = path.read_text()
    for path in sorted(ELEMENTS_DIR.glob("_*.css")):
        out[path.stem] = path.read_text()
    return out


def as_json() -> dict:
    """What the builder needs: every definition, the categories, and the
    templates' source."""
    return {
        "elements": definitions(),
        "categories": CATEGORIES,
        "templates": template_sources(),
        "css_templates": css_template_sources(),
    }


def clear_caches() -> None:
    definitions.cache_clear()
    css_controls.cache_clear()
    control_index.cache_clear()
    template_sources.cache_clear()
    css_template_sources.cache_clear()

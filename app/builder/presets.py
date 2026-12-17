"""Design presets: an element's design saved under a name, as Breakdance's
"Choose Design Preset" keeps them, and applied to other elements of the
same type.

Stored as one JSON setting ("design_presets"), a list of
``{"id", "name", "type", "design"}``. An element using one names it in
``props["meta"]["preset"]``; it renders with the preset's design under its
own (its own values win), so changing the preset changes every element that
uses it. The builder's twin is ``Renderer.merged`` in
static/builder/js/render.js.
"""

from __future__ import annotations

import json
import re

from . import registry
from . import tree as T

KEY = "design_presets"
MAX_PRESETS = 500
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
_cache: dict = {"raw": None, "list": [], "by_id": {}}


def _parse(raw: str | None) -> list:
    try:
        data = json.loads(raw) if raw else []
    except ValueError:
        data = []
    return [p for p in data if isinstance(p, dict) and p.get("id")] if isinstance(data, list) else []


def get() -> list:
    """Every preset; an empty list outside a request or app context."""
    from .host import get_setting

    try:
        raw = get_setting(KEY)
    except RuntimeError:
        return []
    if raw != _cache["raw"]:
        items = _parse(raw)
        _cache.update(raw=raw, list=items, by_id={p["id"]: p for p in items})
    return _cache["list"]


def by_id(preset_id) -> dict | None:
    if not isinstance(preset_id, str) or not preset_id:
        return None
    get()
    return _cache["by_id"].get(preset_id)


def clean(items) -> list:
    """Presets as they may be stored; raises ValueError for what can't be."""
    if not isinstance(items, list):
        raise ValueError("Presets must be a list.")
    if len(items) > MAX_PRESETS:
        raise ValueError(f"There can be at most {MAX_PRESETS} design presets.")
    out, seen = [], set()
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Each preset must be an object.")
        pid = str(item.get("id") or "")
        if not _ID_RE.match(pid):
            raise ValueError(f"“{pid}” can't be a preset id: use lower-case letters, digits and dashes.")
        if pid in seen:
            raise ValueError(f"Two presets have the id “{pid}”.")
        seen.add(pid)
        type_ = str(item.get("type") or "")
        if registry.get(type_) is None:
            raise ValueError(f"There is no element type “{type_}”.")
        name = str(item.get("name") or "").strip()[:80] or pid
        design = item.get("design")
        out.append(
            {"id": pid, "name": name, "type": type_, "design": design if isinstance(design, dict) else {}}
        )
    return out


def save(items) -> list:
    from .host import set_json_setting

    set_json_setting(KEY, clean(items))
    return get()


def preset_of(props) -> str | None:
    meta = props.get("meta") if isinstance(props, dict) else None
    pid = meta.get("preset") if isinstance(meta, dict) else None
    return pid if isinstance(pid, str) and pid else None


def apply(defn: dict, props: dict) -> dict:
    """Props with the preset they name laid under the element's own design.
    A version 2 element's design is ``props["design"]``; an older element's
    is its flat props."""
    pid = preset_of(props)
    if not pid:
        return props
    preset = by_id(pid)
    if not preset or preset.get("type") != defn.get("type"):
        return props
    design = preset.get("design") or {}
    if defn.get("v", 1) >= 2:
        out = dict(props)
        own = props.get("design") if isinstance(props.get("design"), dict) else {}
        out["design"] = T.merge(design, own)
        return out
    out = dict(design)
    out.update(props)
    return out

"""Control trees: what an element's panel shows and where each value lives.

An element's controls are a tree per tab (content, design, settings). A node
is a section or a control:

    {"type": "section", "key": "button", "label": "Button",
     "ui": "popout" | "accordion" | None, "children": [...], "if": cond}
    {"type": "section", "key": "typography", "label": "Typography",
     "preset": "typography_with_hoverable_color"}            a shared section
    {"key": "style", "label": "Style", "type": "buttonbar", "layout": "inline",
     "responsive": true, "hover": true, "options": [...], "if": cond, ...}

Each section adds its key to the path of what it holds, so a value lives at
``props["design"]["button"]["style"]`` ("design.button.style"). A control
marked ``hover`` keeps its hover value beside it, at "<key>_hover".

Conditions (``if``) show a node only when other values match:

    {"path": "%%CURRENTPATH%%.style", "op": "equals", "value": "custom"}
    [[cond, cond], [cond]]       any group whose conditions all hold

``op`` is equals, not_equals, set, unset, in, not_in, includes or contains.
%%CURRENTPATH%% is the path of the section the node sits in (inside a
repeater, the item). Shared sections live in schema/presets.json, the
Settings tab every element shares in schema/universal.json; ``expand``
puts them in place.

Elements written before this format (version 1) have flat props and
``tabs`` of sections holding ``controls``; ``from_v1`` reads those into the
same shape with every control at its bare key.
"""

from __future__ import annotations

import copy
import json
from functools import lru_cache
from pathlib import Path

SCHEMA_DIR = Path(__file__).parent / "schema"
TABS = ("content", "design", "settings")


@lru_cache(maxsize=1)
def presets() -> dict:
    return json.loads((SCHEMA_DIR / "presets.json").read_text())


@lru_cache(maxsize=1)
def universal_source() -> list:
    return json.loads((SCHEMA_DIR / "universal.json").read_text())


def _fix_cond(cond, current: str, preset_base: str | None, in_repeater: bool):
    if cond is None:
        return None
    if isinstance(cond, list):
        return [_fix_cond(c, current, preset_base, in_repeater) for c in cond]
    if not isinstance(cond, dict):
        return cond
    path = str(cond.get("path") or "")
    if preset_base is not None and path.startswith("%%PRESET%%"):
        path = preset_base + path[len("%%PRESET%%") :]
    if path.startswith("%%CURRENTPATH%%") and not in_repeater:
        path = current + path[len("%%CURRENTPATH%%") :]
    elif in_repeater and current and path.startswith(("%%CURRENTPATH%%", "%%PARENTPATH%%")):
        # Inside a repeater item: stay relative to the item, through the
        # sections the node sits in (%%PARENTPATH%% is one section up).
        marker = "%%CURRENTPATH%%" if path.startswith("%%CURRENTPATH%%") else "%%PARENTPATH%%"
        base = current if marker == "%%CURRENTPATH%%" else current.rpartition(".")[0]
        path = "%%CURRENTPATH%%" + (f".{base}" if base else "") + path[len(marker) :]
    elif in_repeater and path.startswith("%%PARENTPATH%%"):
        path = "%%CURRENTPATH%%" + path[len("%%PARENTPATH%%") :]
    return {**cond, "path": path}


def expand(
    nodes: list, base: str, *, preset_base: str | None = None, in_repeater: bool = False, flat: bool = False
) -> list:
    """A tree with its shared sections put in place and every node's
    ``path`` (and a hover control's ``hover_path``) filled in. ``base`` is
    the path the nodes sit at; ``flat`` keeps sections out of paths
    (version 1 elements)."""
    out = []
    for raw in nodes or []:
        if not isinstance(raw, dict):
            continue
        n = {k: v for k, v in raw.items() if k not in ("children", "fields")}
        key = str(n.get("key") or "")
        flat_here = bool(raw["flat"]) if raw.get("flat") is not None else flat
        path = key if flat_here or not base else f"{base}.{key}"
        if "if" in n:
            n["if"] = _fix_cond(n["if"], base, preset_base, in_repeater)
        if n.get("type") == "section":
            n["path"] = base if flat_here else path
            child_base = base if flat_here else path
            if n.get("preset"):
                kids = copy.deepcopy(presets().get(n["preset"]) or [])
                n["children"] = expand(
                    kids, child_base, preset_base=child_base, in_repeater=in_repeater, flat=flat_here
                )
            else:
                n["children"] = expand(
                    raw.get("children") or [],
                    child_base,
                    preset_base=preset_base,
                    in_repeater=in_repeater,
                    flat=flat_here,
                )
            out.append(n)
            continue
        n["path"] = path
        if n.get("hoverable"):
            n["hover"] = True
        if n.get("type") == "typography":
            # Typography is set per breakpoint as a whole.
            n["responsive"] = True
        if n.get("hover"):
            n["hover_path"] = (path + ":hover") if flat_here else (path + "_hover")
        if raw.get("fields") is not None:
            # A repeater's fields sit at paths inside one item.
            n["fields"] = expand(
                raw.get("fields") or [], "", preset_base=None, in_repeater=True, flat=flat_here
            )
        if raw.get("children") is not None:
            n["children"] = expand(
                raw.get("children") or [],
                path,
                preset_base=preset_base,
                in_repeater=in_repeater,
                flat=flat_here,
            )
        out.append(n)
    return out


def walk(nodes):
    """Every node of a tree, depth first (repeaters' fields excluded)."""
    for n in nodes or []:
        yield n
        if n.get("children"):
            yield from walk(n["children"])


def controls(nodes):
    for n in walk(nodes):
        if n.get("type") != "section":
            yield n


# ———— Version 1 definitions ————


def _v1_cond(show):
    if not isinstance(show, dict) or not show.get("key"):
        return None
    return {"path": show["key"], "op": "in", "value": list(show.get("in") or [])}


def _v1_control(c: dict) -> dict:
    n = dict(c)
    if c.get("show"):
        n["if"] = _v1_cond(c["show"])
    n.pop("show", None)
    if c.get("states") and "hover" in c["states"]:
        n["hover"] = True
    if c.get("fields"):
        n["fields"] = [_v1_control(f) for f in c["fields"]]
    return n


def from_v1(sections: list) -> list:
    out = []
    for s in sections or []:
        n = {
            "type": "section",
            "key": s.get("key"),
            "label": s.get("label"),
            "flat": True,
            "children": [_v1_control(c) for c in s.get("controls") or []],
        }
        if s.get("show"):
            n["if"] = _v1_cond(s["show"])
        out.append(n)
    return out


# ———— The Settings tab every element shares ————


def universal(defn: dict) -> list:
    """The shared Settings sections, with the element's Tag choice (when it
    has tag options) and, for sections, Draft."""
    tree = copy.deepcopy(universal_source())
    tag_options = defn.get("tag_options") or []
    for sec in tree:
        if sec.get("key") != "advanced":
            continue
        kids = sec["children"]
        if tag_options:
            kids.append(
                {
                    "key": "tag",
                    "label": "Tag",
                    "type": "select",
                    "layout": "inline",
                    "options": [{"value": t, "label": t} for t in tag_options],
                }
            )
        if defn.get("type") == "section":
            kids.append({"key": "draft", "label": "Draft", "type": "toggle", "layout": "inline"})
    tree.append(
        {
            "type": "section",
            "key": "interactions",
            "label": "Interactions",
            "ui": "accordion",
            "children": [
                {
                    "key": "interactions",
                    "label": "Interactions",
                    "type": "interactions",
                    "layout": "vertical",
                    "no_label": True,
                }
            ],
        }
    )
    return tree


# ———— Reading and writing values by path ————


def get_path(props, path: str):
    cur = props
    for part in path.split(".") if path else []:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def set_path(props: dict, path: str, value) -> None:
    parts = path.split(".")
    cur = props
    for part in parts[:-1]:
        nxt = cur.get(part)
        if not isinstance(nxt, dict) or any(str(k).startswith("@") for k in nxt):
            nxt = {}
            cur[part] = nxt
        cur = nxt
    if value is None:
        cur.pop(parts[-1], None)
    else:
        cur[parts[-1]] = value


def merge(base: dict, over: dict) -> dict:
    """Defaults under props: nested dicts merge, anything else replaces.
    A responsive value ({"@base": ...}) counts as one value."""
    out = dict(base or {})
    for k, v in (over or {}).items():
        b = out.get(k)
        if (
            isinstance(v, dict)
            and isinstance(b, dict)
            and not _responsive(v)
            and not _responsive(b)
            and "$dyn" not in v
            and "$dyn" not in b
        ):
            out[k] = merge(b, v)
        else:
            out[k] = v
    return out


def _responsive(v) -> bool:
    return isinstance(v, dict) and any(isinstance(k, str) and k.startswith("@") for k in v)


# ———— Props from before the shared Settings tab ————

_ANIM = {
    "fade": "fade",
    "fade-up": "slideUp",
    "fade-down": "slideDown",
    "fade-left": "slideLeft",
    "fade-right": "slideRight",
    "zoom-in": "zoomIn",
    "zoom-out": "zoomOut",
    "flip-up": "flipUp",
    "slide-up": "slideUp",
    "blur": "fade",
}
_EASE = {
    "": "power2.out",
    "ease": "power1.out",
    "linear": "linear",
    "ease-in-out": "power1.inOut",
    "cubic-bezier(.34,1.56,.64,1)": "back.out",
}


def upgrade_settings(props: dict) -> dict:
    """Props written before the shared Settings tab (``_html_id``,
    ``_classes``...) with those values moved under ``settings``."""
    if not isinstance(props, dict) or not any(str(k).startswith("_") and k != "_label" for k in props):
        return props
    p = dict(props)
    s = copy.deepcopy(p.get("settings")) if isinstance(p.get("settings"), dict) else {}

    def put(path, value):
        if value is None or value == "" or value == [] or value == {}:
            return
        set_path(s, path, value)

    put("advanced.id", p.pop("_html_id", None))
    put("advanced.classes", p.pop("_classes", None))
    put("advanced.attributes", p.pop("_attributes", None))
    put("advanced.css", p.pop("_custom_css", None))
    put("hide_on_breakpoint.hide", p.pop("_hide_on", None))
    put("conditions.conditions", p.pop("_conditions", None))
    put("interactions.interactions", p.pop("_interactions", None))
    anim = p.pop("_anim", None)
    duration, delay = p.pop("_anim_duration", None), p.pop("_anim_delay", None)
    easing, repeat = p.pop("_anim_easing", None), p.pop("_anim_repeat", None)
    if anim:
        put("animations.entrance_animation.animation_type", _ANIM.get(anim, "fade"))
        if duration not in (None, ""):
            put("animations.entrance_animation.duration", f"{duration}ms")
        if delay not in (None, ""):
            put("animations.entrance_animation.delay", f"{delay}ms")
        put("animations.entrance_animation.advanced.ease", _EASE.get(easing or "", "power2.out"))
        if not repeat:
            put("animations.entrance_animation.advanced.once", True)
    parallax = p.pop("_parallax", None)
    try:
        amount = float(parallax or 0)
    except (TypeError, ValueError):
        amount = 0
    if amount:
        n = int(amount) if amount.is_integer() else amount
        put("animations.scrolling_animation.enabled", True)
        put("animations.scrolling_animation.y.start", f"{n}px")
        put("animations.scrolling_animation.y.end", f"{-n}px")
    if s:
        p["settings"] = s
    return p


# ———— Upgrading version 1 props ————


def _map_resp(v, fn):
    """fn applied to a value, or to each breakpoint's value."""
    if _responsive(v):
        out = {k: fn(x) for k, x in v.items()}
        return {k: x for k, x in out.items() if x not in (None, "", {}, [])} or None
    return fn(v)


def _v1_border(v):
    if not isinstance(v, dict):
        return None
    side = {k: v.get(k) for k in ("top", "right", "bottom", "left")}
    out = {}
    for k, width in side.items():
        if width not in (None, ""):
            out[k] = {
                "width": width if not isinstance(width, (int, float)) else f"{width}px",
                "style": v.get("style") or "solid",
                **({"color": v["color"]} if v.get("color") else {}),
            }
    if not out and (v.get("color") or v.get("style")):
        out["all"] = {k: v[k] for k in ("style", "color") if v.get(k)}
    return out or None


def _v1_transform(v):
    if not isinstance(v, dict):
        return None
    out = []
    if v.get("x") not in (None, "") or v.get("y") not in (None, ""):
        out.append(
            {"type": "translate", "translate_x": v.get("x") or "0px", "translate_y": v.get("y") or "0px"}
        )
    if v.get("rotate") not in (None, ""):
        out.append({"type": "rotate", "rotate_z": f"{v['rotate']}deg"})
    if v.get("scale") not in (None, ""):
        out.append({"type": "scale", "scale": v["scale"]})
    if v.get("skew_x") not in (None, "") or v.get("skew_y") not in (None, ""):
        out.append(
            {"type": "skew", "skew_x": f"{v.get('skew_x') or 0}deg", "skew_y": f"{v.get('skew_y') or 0}deg"}
        )
    return out or None


_FILTER_KEYS = [
    ("blur", "blur", "blur_amount", "px"),
    ("brightness", "brightness", "amount", "%"),
    ("contrast", "contrast", "amount", "%"),
    ("grayscale", "grayscale", "amount", "%"),
    ("hue", "hue-rotate", "rotate", "deg"),
    ("invert", "invert", "amount", "%"),
    ("saturate", "saturate", "amount", "%"),
    ("sepia", "sepia", "amount", "%"),
]


def _v1_filter(v):
    if not isinstance(v, dict):
        return None
    out = [{"type": t, key: f"{v[k]}{u}"} for k, t, key, u in _FILTER_KEYS if v.get(k) not in (None, "")]
    return out or None


def _v1_background(v):
    """A version 1 background ({type, color, gradient, image, size...}) as
    the Background preset section ({color, layers})."""
    if not isinstance(v, dict):
        return None
    out = {}
    if v.get("color"):
        out["color"] = v["color"]
    layers = []
    kind = v.get("type") or "color"
    if kind == "gradient" and v.get("gradient"):
        layers.append({"type": "gradient", "gradient": v["gradient"]})
    img = v.get("image")
    if kind == "image" and img:
        layer = {"type": "image", "image": img if isinstance(img, dict) else {"url": img}}
        for k in ("size", "repeat", "attachment", "position"):
            if v.get(k):
                layer[k] = v[k]
        if layer.get("position") and layer["position"] not in ("center",):
            pos = str(layer.pop("position")).split()
            if len(pos) == 2:
                layer.update(
                    {"position": "custom", "position_manual_left": pos[0], "position_manual_top": pos[1]}
                )
        layers.append(layer)
        if v.get("gradient"):
            layers.append({"type": "gradient", "gradient": v["gradient"]})
    if v.get("overlay"):
        layers.append({"type": "overlay_color", "overlay_color": v["overlay"]})
    if layers:
        out["layers"] = layers
    return out or None


def upgrade_common(p: dict) -> dict:
    """The sections every version 1 element had (spacing, size, background,
    borders, position, effects), moved to Settings > Advanced > Wrapper,
    where Breakdance keeps the same choices. Returns what's left of ``p``."""
    p = dict(p)
    wrapper: dict = {}
    hover: dict = {}

    def put(target, path, value):
        if value not in (None, "", {}, []):
            set_path(target, path, value)

    put(wrapper, "spacing.margin", p.pop("margin", None))
    put(wrapper, "spacing.padding", p.pop("padding", None))
    for k in ("width", "min_width", "max_width", "height", "min_height", "max_height"):
        put(wrapper, f"size.{k}", p.pop(k, None))
    put(wrapper, "layout.advanced.overflow", p.pop("overflow", None))
    aspect = p.pop("aspect_ratio", None)
    align_self = p.pop("align_self", None)
    put(wrapper, "layout.advanced.flex_child.align_self", align_self)
    put(wrapper, "layout.advanced.flex_child.flex_grow", p.pop("flex_grow", None))
    put(wrapper, "layout.advanced.flex_child.flex_shrink", p.pop("flex_shrink", None))
    put(wrapper, "layout.advanced.flex_child.order", p.pop("order", None))
    bg = p.pop("background", None)
    put(wrapper, "background", _map_resp(bg, _v1_background) if bg is not None else None)
    bgh = p.pop("background:hover", None)
    put(hover, "background", _map_resp(bgh, _v1_background) if bgh is not None else None)
    put(wrapper, "borders.border", _map_resp(p.pop("border", None), _v1_border))
    put(hover, "borders.border", _map_resp(p.pop("border:hover", None), _v1_border))
    put(wrapper, "borders.radius", p.pop("radius", None))
    put(wrapper, "effects.box_shadow", p.pop("shadow", None))
    put(hover, "effects.box_shadow", p.pop("shadow:hover", None))
    for k in ("position", "top", "right", "bottom", "left"):
        put(wrapper, f"layout.advanced.position.{k}", p.pop(k, None))
    put(wrapper, "layout.advanced.z_index", p.pop("z_index", None))
    put(wrapper, "effects.opacity", p.pop("opacity", None))
    put(hover, "effects.opacity", p.pop("opacity:hover", None))
    put(wrapper, "effects.transform.transforms", _map_resp(p.pop("transform", None), _v1_transform))
    put(hover, "effects.transform.transforms", _map_resp(p.pop("transform:hover", None), _v1_transform))
    put(wrapper, "effects.filter", _map_resp(p.pop("filter", None), _v1_filter))
    put(hover, "effects.filter", _map_resp(p.pop("filter:hover", None), _v1_filter))
    t = p.pop("transition", None)
    if t not in (None, ""):
        put(wrapper, "effects.transition", [{"duration": t, "timing_function": "ease", "property": "all"}])
    put(wrapper, "effects.mix_blend_mode", p.pop("blend", None))
    p.pop("cursor", None)
    if aspect not in (None, ""):
        p["_aspect_ratio"] = aspect
    typo = p.pop("typography", None)
    put(wrapper, "typography.typography", typo)
    if wrapper or hover:
        s = p.setdefault("settings", {})
        if wrapper:
            set_path(s, "advanced.wrapper", merge(get_path(s, "advanced.wrapper") or {}, wrapper))
        if hover:
            set_path(s, "advanced.wrapper_hover", merge(get_path(s, "advanced.wrapper_hover") or {}, hover))
    return p

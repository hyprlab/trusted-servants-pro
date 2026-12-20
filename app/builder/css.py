"""Element props to CSS.

Each control with a ``css`` mapping turns its value into declarations for a
selector under the element's own class, once per breakpoint the value is set
for and once more for its hover state. Composite types (typography, spacing,
border, background...) know their own properties.

static/builder/js/compiler.js is the same compiler for the builder's canvas;
the two must produce the same text for the same input
(tests/test_builder_parity.py). Keep every change mirrored there.
"""

from __future__ import annotations

import re

from . import registry
from .breakpoints import IDS, at, is_responsive, media_query

GENERIC_FONTS = {"serif", "sans-serif", "monospace", "cursive", "system-ui", "inherit", "initial"}


def is_empty(v) -> bool:
    return v is None or v == "" or v == {} or v == []


def fmt(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def px(v) -> str:
    """A length that may have come in as a bare number."""
    s = fmt(v).strip()
    if re.fullmatch(r"-?\d+(\.\d+)?", s):
        return s + "px" if s not in ("0", "-0") else "0"
    return s


# A color with a dark-mode twin travels through the templates as one value,
# marked, and the sheet splits it: the light color where it was, the dark
# one in the same rule under html[data-theme="dark"] (TS Pro's dark mode),
# which outranks the light rule at every breakpoint, as the old blocks'
# dark colors did.
DARK_RE = re.compile(r"@@lt:(.*?):dk:(.*?):kd@@")
DARK_SCOPE = 'html[data-theme="dark"] '


def dark_marker(light: str, dark: str) -> str:
    return f"@@lt:{light}:dk:{dark}:kd@@"


def dark_split(value: str) -> tuple[str, str | None]:
    """A value's light and dark forms; dark is None when it has no twin,
    and light is "" when a twin has no light color (only dark mode is set)."""
    if "@@lt:" not in value:
        return value, None
    if any(not m.group(1).strip() for m in DARK_RE.finditer(value)):
        light = ""
    else:
        light = DARK_RE.sub(lambda m: m.group(1), value).strip()
    return light, DARK_RE.sub(lambda m: m.group(2), value).strip()


def dark_selector(selector: str) -> str:
    return ", ".join(DARK_SCOPE + p.strip() for p in selector.split(","))


class Sheet:
    """Rules grouped by media query, then selector; a declaration set twice
    keeps its first place and its last value."""

    def __init__(self):
        self.buckets: dict[str, dict[str, dict[str, str]]] = {}

    def add(self, media: str, selector: str, decls: list[tuple[str, str]]) -> None:
        if not decls:
            return
        light, dark = [], []
        for prop, value in decls:
            lt, dk = dark_split(value)
            if dk is None:
                light.append((prop, value))
                continue
            if lt:
                light.append((prop, lt))
            dark.append((prop, dk))
        self._add(media, selector, light)
        if dark:
            self._add(media, dark_selector(selector), dark)

    def _add(self, media: str, selector: str, decls: list[tuple[str, str]]) -> None:
        if not decls:
            return
        bucket = self.buckets.setdefault(media, {})
        rule = bucket.setdefault(selector, {})
        for prop, value in decls:
            rule[prop] = value

    def raw(self, media: str, text: str) -> None:
        bucket = self.buckets.setdefault(media, {})
        bucket.setdefault("\0raw", {})[str(len(bucket["\0raw"]))] = text

    def text(self) -> str:
        order = [""] + [media_query(b) for b in IDS[1:]]
        medias = order + [m for m in self.buckets if m not in order]
        out = []
        for media in medias:
            bucket = self.buckets.get(media)
            if not bucket:
                continue
            body = "".join(_rule(sel, decls) for sel, decls in bucket.items())
            out.append(body if not media else f"{media}{{{body}}}")
        return "".join(out)


def _rule(selector: str, decls: dict) -> str:
    if selector == "\0raw":
        return "".join(decls.values())
    return selector + "{" + "".join(f"{p}:{v};" for p, v in decls.items()) + "}"


def _join_selector(root: str, part: str) -> str:
    if "%%SEL%%" in part:
        return part.replace("%%SEL%%", root)
    return root + part


def _parts(selector: str) -> list[str]:
    """A selector list's parts, each still starting with its own space (" h2")
    or not (":hover"), as written."""
    return [p.rstrip() for p in selector.split(",")]


def selector_for(root: str, mapping: dict, state: str | None) -> str:
    part = mapping.get("selector") or ""
    if state == "hover":
        if mapping.get("hover_selector") is not None:
            return ",".join(_join_selector(root, p) for p in _parts(mapping["hover_selector"]))
        parts = _parts(part) if part else [""]
        return ",".join(_join_selector(root, p) + ":hover" for p in parts)
    if not part:
        return root
    return ",".join(_join_selector(root, p) for p in _parts(part))


def _font_family(v: str) -> str:
    v = v.strip()
    if not v or v.startswith("var(") or "," in v or v in GENERIC_FONTS or v.startswith(("'", '"')):
        return v
    return f'"{v}", sans-serif'


TYPO = [
    ("family", "font-family"),
    ("size", "font-size"),
    ("weight", "font-weight"),
    ("line_height", "line-height"),
    ("letter_spacing", "letter-spacing"),
    ("transform", "text-transform"),
    ("style", "font-style"),
    ("decoration", "text-decoration"),
    ("color", "color"),
]
SIDES = ["top", "right", "bottom", "left"]
CORNERS = [("tl", "top-left"), ("tr", "top-right"), ("br", "bottom-right"), ("bl", "bottom-left")]
FILTERS = [
    ("blur", "blur({}px)"),
    ("brightness", "brightness({}%)"),
    ("contrast", "contrast({}%)"),
    ("grayscale", "grayscale({}%)"),
    ("hue", "hue-rotate({}deg)"),
    ("invert", "invert({}%)"),
    ("saturate", "saturate({}%)"),
    ("sepia", "sepia({}%)"),
]


def declarations(type_: str, mapping: dict, v) -> list[tuple[str, str]]:
    """The declarations one value makes."""
    prop = mapping.get("property")
    if "map" in mapping:
        v = mapping["map"].get(fmt(v))
        if is_empty(v):
            return []
    if type_ == "typography":
        if not isinstance(v, dict):
            return []
        out = []
        for key, css_prop in TYPO:
            val = _color(v.get(key)) if key == "color" else v.get(key)
            if is_empty(val):
                continue
            out.append((css_prop, _font_family(fmt(val)) if key == "family" else fmt(val)))
        return out
    if type_ == "spacing":
        if not isinstance(v, dict):
            return []
        return [(f"{prop}-{s}", px(v[s])) for s in SIDES if not is_empty(v.get(s))]
    if type_ == "border":
        if not isinstance(v, dict):
            return []
        # Sides left empty are 0 once any is set: border-style would draw
        # them at the browser's medium width otherwise.
        out = (
            [(f"border-{s}-width", px(v[s]) if not is_empty(v.get(s)) else "0") for s in SIDES]
            if any(not is_empty(v.get(s)) for s in SIDES)
            else []
        )
        if out or not is_empty(v.get("style")):
            out.append(("border-style", fmt(v.get("style") or "solid")))
        if not is_empty(_color(v.get("color"))):
            out.append(("border-color", _color(v["color"])))
        return out
    if type_ == "radius":
        if not isinstance(v, dict):
            return [("border-radius", px(v))] if not is_empty(v) else []
        return [(f"border-{name}-radius", px(v[k])) for k, name in CORNERS if not is_empty(v.get(k))]
    if type_ == "shadow":
        if not isinstance(v, list):
            return []
        parts = []
        for s in v:
            if not isinstance(s, dict) or is_empty(s.get("color")):
                continue
            bits = [px(s.get("x") or 0), px(s.get("y") or 0), px(s.get("blur") or 0)]
            if prop != "text-shadow":
                bits.append(px(s.get("spread") or 0))
            bits.append(_color(s["color"]))
            if s.get("inset") and prop != "text-shadow":
                bits.insert(0, "inset")
            parts.append(" ".join(bits))
        return [(prop or "box-shadow", ", ".join(parts))] if parts else []
    if type_ == "filter":
        if not isinstance(v, dict):
            return []
        parts = [tpl.format(fmt(v[k])) for k, tpl in FILTERS if not is_empty(v.get(k))]
        return [(prop or "filter", " ".join(parts))] if parts else []
    if type_ == "transform":
        if not isinstance(v, dict):
            return []
        parts = []
        if not is_empty(v.get("x")) or not is_empty(v.get("y")):
            parts.append(f"translate({px(v.get('x') or 0)}, {px(v.get('y') or 0)})")
        if not is_empty(v.get("rotate")):
            parts.append(f"rotate({fmt(v['rotate'])}deg)")
        if not is_empty(v.get("scale")):
            parts.append(f"scale({fmt(v['scale'])})")
        if not is_empty(v.get("skew_x")) or not is_empty(v.get("skew_y")):
            parts.append(f"skew({fmt(v.get('skew_x') or 0)}deg, {fmt(v.get('skew_y') or 0)}deg)")
        return [("transform", " ".join(parts))] if parts else []
    if type_ == "background":
        return _background(v)
    if type_ == "color" and isinstance(v, dict):
        v = _color(v)
        if is_empty(v):
            return []
    if isinstance(v, (dict, list)):
        return []
    value = fmt(v)
    if mapping.get("template"):
        num = re.match(r"-?\d*\.?\d+", value)
        value = mapping["template"].replace("{v}", value).replace("{n}", num.group(0) if num else "0")
    return [(prop, value)] if prop else []


def _color(v) -> str:
    """A color as CSS, a dark-mode twin marked for the sheet (csstpl.color)."""
    from .csstpl import color

    return color(v)


def _background(v) -> list[tuple[str, str]]:
    if not isinstance(v, dict):
        return []
    out = []
    kind = v.get("type") or "color"
    if not is_empty(v.get("color")):
        out.append(("background-color", _color(v["color"])))
    layers = []
    if kind == "gradient" and not is_empty(v.get("gradient")):
        layers.append(fmt(v["gradient"]))
    image = v.get("image")
    url = image.get("url") if isinstance(image, dict) else image
    if kind == "image" and not is_empty(url):
        if not is_empty(v.get("gradient")):
            layers.append(fmt(v["gradient"]))
        layers.append(f'url("{fmt(url)}")')
    if layers:
        out.append(("background-image", ", ".join(layers)))
    if kind == "image" and not is_empty(url):
        for key, css_prop in (
            ("position", "background-position"),
            ("size", "background-size"),
            ("repeat", "background-repeat"),
            ("attachment", "background-attachment"),
        ):
            if not is_empty(v.get(key)):
                out.append((css_prop, fmt(v[key])))
    return out


def _overlay(sheet: Sheet, media: str, root: str, v) -> None:
    """A background's overlay: a layer over the background and under the
    content, drawn by ::before."""
    if not isinstance(v, dict):
        return
    ov = v.get("overlay")
    if is_empty(ov):
        return
    sheet.add(media, root, [("position", "relative"), ("isolation", "isolate")])
    decls = [
        ("content", '""'),
        ("position", "absolute"),
        ("inset", "0"),
        ("z-index", "-1"),
        ("pointer-events", "none"),
        ("border-radius", "inherit"),
        ("background", fmt(ov)),
    ]
    if not is_empty(v.get("overlay_opacity")):
        decls.append(("opacity", fmt(v["overlay_opacity"])))
    sheet.add(media, root + "::before", decls)


def element_css(type_: str, props: dict, root: str, sheet: Sheet, builder: bool = False) -> None:
    """Add one element's rules to the sheet. ``props`` are the element's
    props with its defaults merged in and dynamic values resolved."""
    from . import csstpl

    defn = registry.get(type_) or {}
    if defn.get("v", 1) >= 2:
        if type_ in registry.css_template_sources():
            csstpl.element_css(type_, props, root, sheet)
    else:
        for ctl in registry.css_controls(type_):
            emit_control(ctl, props, root, sheet)
    csstpl.settings_css(props, root, sheet, builder)


def emit_control(ctl: dict, props: dict, root: str, sheet: Sheet) -> None:
    states = [None] + list(ctl.get("states") or [])
    for state in states:
        key = ctl["key"] if state is None else f"{ctl['key']}:{state}"
        value = props.get(key)
        if is_empty(value):
            continue
        bps = IDS if is_responsive(value) else ["base"]
        for bp in bps:
            v = at(value, bp)
            if is_empty(v):
                continue
            media = media_query(bp) or ""
            for mapping in ctl["css"]:
                sel = selector_for(root, mapping, state)
                sheet.add(media, sel, declarations(ctl["type"], mapping, v))
                if ctl["type"] == "background" and state is None:
                    _overlay(sheet, media, sel, v)

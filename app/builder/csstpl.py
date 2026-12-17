"""CSS templates: how version 2 elements style themselves.

An element's ``<type>.css`` is a Jinja2 template (Nunjucks in the builder,
static/builder/js/csstpl.js, which must give the same text). It is rendered
once per breakpoint with these names:

    content, design, settings   the props as they apply at that breakpoint:
                                a responsive value is its own value there,
                                else the nearest larger breakpoint's; any
                                other value is the same at every breakpoint
    breakpoint                  "base", "tablet_landscape", ... "phone_portrait"
    isBaseBreakpoint            true at "base"
    macros                      the shared macros (elements/_macros.css)
    %%SELECTOR%%                stands for the element's own selector

plus the value helpers below: unit, color, font, focus, empty and
at_or_below(breakpoint, chosen) (for "Full Width At" and the like, which
hold from the chosen breakpoint down), and under
``css.`` typography, spacing, border, radius, shadow, text_shadow, filters,
transforms, transition and background_layers, each giving declarations or a
value. Each
breakpoint's text is read as rules; a declaration a larger breakpoint
already gave the same value is left out, and the rest go inside that
breakpoint's media query.
"""

from __future__ import annotations

import re
from functools import lru_cache

from jinja2 import ChainableUndefined, Environment, FunctionLoader, Undefined

from . import css, registry
from .breakpoints import IDS, effective, is_responsive, media_query, range_query

GENERIC_FONTS = {"serif", "sans-serif", "monospace", "cursive", "system-ui", "inherit", "initial"}
NUM_RE = re.compile(r"-?\d+(\.\d+)?")


# ———— Values for one breakpoint ————


def at_breakpoint(v, bp: str):
    """Props as a CSS template sees them at one breakpoint."""
    if is_responsive(v):
        return at_breakpoint(effective(v, bp), bp)
    if isinstance(v, dict):
        return {k: at_breakpoint(x, bp) for k, x in v.items()}
    if isinstance(v, list):
        return [at_breakpoint(x, bp) for x in v]
    return v


# ———— Value helpers (twins in csstpl.js) ————


def empty(v) -> bool:
    return v is None or isinstance(v, Undefined) or v == "" or v == {} or v == [] or v is False


def fmt(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def unit(v, default: str = "px") -> str:
    """A length: bare numbers get ``default``."""
    if empty(v) or isinstance(v, (dict, list)):
        return ""
    s = fmt(v).strip()
    if NUM_RE.fullmatch(s):
        return s if s in ("0", "-0") else s + default
    return s


def font(v) -> str:
    v = fmt(v).strip() if not empty(v) else ""
    if not v or v.startswith("var(") or "," in v or v in GENERIC_FONTS or v.startswith(("'", '"')):
        return v
    return f'"{v}", sans-serif'


TYPO = [
    ("family", "font-family"),
    ("size", "font-size"),
    ("weight", "font-weight"),
    ("line_height", "line-height"),
    ("letter_spacing", "letter-spacing"),
    ("word_spacing", "word-spacing"),
    ("transform", "text-transform"),
    ("style", "font-style"),
    ("decoration", "text-decoration-line"),
    ("decoration_color", "text-decoration-color"),
    ("decoration_style", "text-decoration-style"),
    ("decoration_thickness", "text-decoration-thickness"),
    ("underline_offset", "text-underline-offset"),
    ("direction", "direction"),
    ("wrap", "text-wrap"),
    ("color", "color"),
]


def _typo_decls(t: dict) -> list[str]:
    out = []
    preset = t.get("preset")
    if isinstance(preset, str) and re.fullmatch(r"[a-z0-9_-]+", preset):
        out += [
            f"font-family:var(--hw-typo-{preset}-family)",
            f"font-size:var(--hw-typo-{preset}-size)",
            f"font-weight:var(--hw-typo-{preset}-weight)",
            f"line-height:var(--hw-typo-{preset}-line-height)",
            f"letter-spacing:var(--hw-typo-{preset}-letter-spacing)",
            f"text-transform:var(--hw-typo-{preset}-transform)",
            f"font-style:var(--hw-typo-{preset}-style)",
        ]
    for key, prop in TYPO:
        val = t.get(key)
        if key == "color" and isinstance(val, dict):
            val = color(val)
        if empty(val) or isinstance(val, (dict, list)):
            continue
        out.append(f"{prop}:{font(val) if key == 'family' else fmt(val)}")
    return out


def typography(v) -> str:
    """A typography value, or a typography section ({color, typography,
    text_align...}): its declarations."""
    if not isinstance(v, dict):
        return ""
    out = []
    if "typography" in v or (not any(k in v for k, _ in TYPO if k != "color") and "preset" not in v):
        if not empty(v.get("color")) and not isinstance(v.get("color"), list) and color(v["color"]):
            out.append(f"color:{color(v['color'])}")
        if not empty(v.get("text_align")) and not isinstance(v.get("text_align"), (dict, list)):
            out.append(f"text-align:{fmt(v['text_align'])}")
        t = v.get("typography")
        if isinstance(t, dict):
            out += _typo_decls(t)
    else:
        out += _typo_decls(v)
    return "".join(d + ";" for d in out)


SIDES = ["top", "right", "bottom", "left"]


def spacing(v, prop: str) -> str:
    if not isinstance(v, dict):
        return ""
    return "".join(f"{prop}-{s}:{unit(v[s])};" for s in SIDES if not empty(v.get(s)) and unit(v[s]))


def border(v) -> str:
    """A border: {"all": {"width", "style", "color"}, "top": {...}, ...},
    or the older {"top": width, ..., "style", "color"}."""
    if not isinstance(v, dict):
        return ""
    if any(isinstance(v.get(k), dict) for k in ["all"] + SIDES):
        out = []
        base = v.get("all") if isinstance(v.get("all"), dict) else {}
        for s in SIDES:
            side = v.get(s) if isinstance(v.get(s), dict) else {}
            width = side.get("width") if not empty(side.get("width")) else base.get("width")
            style = side.get("style") if not empty(side.get("style")) else base.get("style")
            col = side.get("color") if not empty(side.get("color")) else base.get("color")
            if empty(width) and empty(style) and empty(col):
                continue
            if not empty(width):
                out.append(f"border-{s}-width:{unit(width)};")
            out.append(f"border-{s}-style:{fmt(style) if not empty(style) else 'solid'};")
            if not empty(col) and color(col):
                out.append(f"border-{s}-color:{color(col)};")
        return "".join(out)
    out = []
    if any(not empty(v.get(s)) for s in SIDES):
        out += [f"border-{s}-width:{unit(v[s]) if not empty(v.get(s)) else '0'};" for s in SIDES]
    if out or not empty(v.get("style")):
        out.append(f"border-style:{fmt(v.get('style') or 'solid')};")
    if not empty(v.get("color")) and color(v["color"]):
        out.append(f"border-color:{color(v['color'])};")
    return "".join(out)


CORNERS = [("tl", "top-left"), ("tr", "top-right"), ("br", "bottom-right"), ("bl", "bottom-left")]


def radius(v) -> str:
    if empty(v):
        return ""
    if not isinstance(v, dict):
        return f"border-radius:{unit(v)};" if not isinstance(v, list) else ""
    if not empty(v.get("all")):
        return f"border-radius:{unit(v['all'])};"
    return "".join(f"border-{name}-radius:{unit(v[k])};" for k, name in CORNERS if not empty(v.get(k)))


def shadow_value(v, text: bool = False) -> str:
    if not isinstance(v, list):
        return ""
    parts = []
    for s in v:
        if not isinstance(s, dict) or empty(s.get("color")):
            continue
        bits = [unit(s.get("x") or 0), unit(s.get("y") or 0), unit(s.get("blur") or 0)]
        if not text:
            bits.append(unit(s.get("spread") or 0))
        bits.append(color(s["color"]))
        if s.get("inset") and not text:
            bits.insert(0, "inset")
        parts.append(" ".join(bits))
    return ", ".join(parts)


def shadow(v) -> str:
    val = shadow_value(v)
    return f"box-shadow:{val};" if val else ""


def text_shadow(v) -> str:
    val = shadow_value(v, True)
    return f"text-shadow:{val};" if val else ""


FILTER_UNITS = {"blur": ("blur_amount", "px"), "hue-rotate": ("rotate", "deg")}


def filters(v) -> str:
    """A filter list ([{type, amount | blur_amount | rotate}]): the value of
    ``filter``."""
    if not isinstance(v, list):
        return ""
    parts = []
    for f in v:
        if not isinstance(f, dict) or empty(f.get("type")):
            continue
        t = fmt(f["type"])
        key, dflt = FILTER_UNITS.get(t, ("amount", "%"))
        if empty(f.get(key)):
            continue
        parts.append(f"{t}({unit(f[key], dflt)})")
    return " ".join(parts)


def transforms(v) -> str:
    """A transform list ([{type, ...}]): the value of ``transform``."""
    if not isinstance(v, list):
        return ""
    parts = []
    for t in v:
        if not isinstance(t, dict):
            continue
        kind = t.get("type")
        g = lambda k, d="px": unit(t.get(k), d) if not empty(t.get(k)) else ("0" if d != "" else "1")  # noqa: E731
        if kind == "perspective" and not empty(t.get("perspective")):
            parts.append(f"perspective({unit(t['perspective'])})")
        elif kind == "rotate":
            for axis in ("x", "y", "z"):
                if not empty(t.get("rotate_" + axis)):
                    parts.append(f"rotate{axis.upper()}({unit(t['rotate_' + axis], 'deg')})")
        elif kind == "rotate3d":
            parts.append(
                f"rotate3d({fmt(t.get('x') or 0)}, {fmt(t.get('y') or 0)}, {fmt(t.get('z') or 0)}, "
                f"{unit(t.get('angle') or 0, 'deg')})"
            )
        elif kind == "scale" and not empty(t.get("scale")):
            parts.append(f"scale({fmt(t['scale'])})")
        elif kind == "scale3d":
            parts.append(
                f"scale3d({fmt(t.get('scale_x') if not empty(t.get('scale_x')) else 1)}, "
                f"{fmt(t.get('scale_y') if not empty(t.get('scale_y')) else 1)}, "
                f"{fmt(t.get('scale_z') if not empty(t.get('scale_z')) else 1)})"
            )
        elif kind == "skew":
            parts.append(f"skew({g('skew_x', 'deg')}, {g('skew_y', 'deg')})")
        elif kind == "translate":
            parts.append(f"translate3d({g('translate_x')}, {g('translate_y')}, {g('translate_z')})")
    return " ".join(parts)


def transition(v) -> str:
    """A transition list ([{duration, timing_function, property, delay}])."""
    if not isinstance(v, list):
        return ""
    parts = []
    for t in v:
        if not isinstance(t, dict) or empty(t.get("duration")):
            continue
        prop = (
            fmt(t.get("custom_property"))
            if t.get("property") == "custom" and not empty(t.get("custom_property"))
            else "all"
        )
        bits = [prop, unit(t["duration"], "ms"), fmt(t.get("timing_function") or "ease")]
        if not empty(t.get("delay")):
            bits.append(unit(t["delay"], "ms"))
        parts.append(" ".join(bits))
    return ", ".join(parts)


def background_layers(v) -> str:
    """Background layers ([{type, image, gradient, overlay_color, size...}]):
    background-image and its companions."""
    if not isinstance(v, list):
        return ""
    images, sizes, repeats, attach, pos, blends = [], [], [], [], [], []
    # The last layer in the list is drawn on top, as Breakdance does.
    for layer in reversed(v):
        if not isinstance(layer, dict):
            continue
        kind = layer.get("type") or "image"
        if kind == "none":
            continue
        if kind == "image":
            img = layer.get("image")
            url = img.get("url") if isinstance(img, dict) else img
            if empty(url):
                continue
            images.append(f'url("{fmt(url)}")')
        elif kind == "gradient":
            g = layer.get("gradient")
            g = g.get("value") if isinstance(g, dict) else g
            if empty(g):
                continue
            images.append(fmt(g))
        elif kind == "overlay_color":
            c = layer.get("overlay_color")
            if empty(c):
                continue
            images.append(f"linear-gradient({fmt(c)}, {fmt(c)})")
        else:
            continue
        size = layer.get("size") or "auto"
        if size == "custom":
            size = f"{unit(layer.get('size_manual_width')) or 'auto'} {unit(layer.get('size_manual_height')) or 'auto'}"
        sizes.append(fmt(size))
        repeats.append(fmt(layer.get("repeat") or ("no-repeat" if kind == "image" else "repeat")))
        attach.append(fmt(layer.get("attachment") or "scroll"))
        p = layer.get("position") or "center"
        if p == "custom":
            p = f"{unit(layer.get('position_manual_left')) or '0'} {unit(layer.get('position_manual_top')) or '0'}"
        pos.append(fmt(p))
        blends.append(fmt(layer.get("blend") or "normal"))
    if not images:
        return ""
    return (
        f"background-image:{', '.join(images)};background-size:{', '.join(sizes)};"
        f"background-repeat:{', '.join(repeats)};background-attachment:{', '.join(attach)};"
        f"background-position:{', '.join(pos)};background-blend-mode:{', '.join(blends)};"
    )


def color(v) -> str:
    """A color value, gradients included ({"value": "linear-gradient(...)"}),
    and a color with a dark-mode twin ({"value": light, "dark": dark}),
    which the sheet splits into a rule for each mode (css.dark_split)."""
    if isinstance(v, dict):
        light = fmt(v.get("value") or "")
        dark = v.get("dark")
        if isinstance(dark, str) and dark.strip():
            return css.dark_marker(light, fmt(dark.strip()))
        return light
    return "" if empty(v) else fmt(v)


def focus(v) -> str:
    """A focus point ({"x": 50, "y": 20}) as a position."""
    if not isinstance(v, dict) or (empty(v.get("x")) and empty(v.get("y"))):
        return ""
    return f"{fmt(v.get('x') if not empty(v.get('x')) else 50)}% {fmt(v.get('y') if not empty(v.get('y')) else 50)}%"


def at_or_below(bp, target) -> bool:
    """Whether breakpoint ``bp`` is ``target`` or smaller: for choices like
    "Full Width At" or "Vertical At", which hold from there down."""
    if empty(target) or not isinstance(target, str) or target not in IDS or bp not in IDS:
        return False
    return IDS.index(bp) >= IDS.index(target)


CSS_HELPERS = {
    "typography": typography,
    "spacing": spacing,
    "border": border,
    "radius": radius,
    "shadow": shadow,
    "shadow_value": shadow_value,
    "text_shadow": text_shadow,
    "filters": filters,
    "transforms": transforms,
    "transition": transition,
    "background_layers": background_layers,
}
HELPERS = {
    "unit": unit,
    "font": font,
    "color": color,
    "focus": focus,
    "empty": empty,
    "at_or_below": at_or_below,
    "css": CSS_HELPERS,
}


# ———— Rendering ————


class _CssEnvironment(Environment):
    def getattr(self, obj, attribute):
        if isinstance(obj, dict) and attribute in obj:
            return obj[attribute]
        return super().getattr(obj, attribute)


def _finalize(v):
    if v is None or v is True or v is False:
        return ""
    if isinstance(v, dict) and "dark" in v:
        # A color with its dark-mode twin, printed without color().
        return color(v)
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


def _load(name: str):
    sources = registry.css_template_sources()
    raw = src = sources.get(name)
    if src is None:
        return None
    if not name.startswith("_") and "_macros" in sources:
        src = '{% import "_macros" as macros %}' + src
    # Compiled once; again only after registry.clear_caches() reads the
    # sources anew (compiling them on every render took seconds a page).
    return src, None, lambda: registry.css_template_sources().get(name) is raw


@lru_cache(maxsize=1)
def env() -> Environment:
    e = _CssEnvironment(
        loader=FunctionLoader(_load),
        autoescape=False,
        undefined=ChainableUndefined,
        finalize=_finalize,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    e.globals.update(HELPERS)
    return e


def render(name: str, props: dict, bp: str, extra: dict | None = None) -> str:
    view = at_breakpoint(props or {}, bp)
    ctx = {
        "content": view.get("content") or {},
        "design": view.get("design") or {},
        "settings": view.get("settings") or {},
        "breakpoint": bp,
        "isBaseBreakpoint": bp == "base",
    }
    if extra:
        ctx.update(extra)
    return env().get_template(name).render(**ctx)


# ———— Reading the output ————

COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)


def _match_brace(text: str, i: int) -> int:
    """The index of the "}" closing the "{" at i (or the text's end)."""
    depth, quote = 0, ""
    n = len(text)
    while i < n:
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return n


def _declarations(body: str) -> list[tuple[str, str]]:
    out, buf, depth, quote = [], [], 0, ""
    pieces = []
    i = 0
    while i < len(body):
        ch = body[i]
        if quote:
            buf.append(ch)
            if ch == "\\" and i + 1 < len(body):
                buf.append(body[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
            buf.append(ch)
        elif ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch == ";" and depth == 0:
            pieces.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
        i += 1
    pieces.append("".join(buf))
    for piece in pieces:
        if ":" not in piece:
            continue
        prop, _, value = piece.partition(":")
        prop = prop.strip()
        value = " ".join(value.split())
        if not prop or not value or not re.fullmatch(r"-{0,2}[a-zA-Z][a-zA-Z0-9-]*", prop):
            continue
        out.append((prop, value))
    return out


def parse(text: str) -> list[tuple[str, object]]:
    """CSS text as [(selector, [(prop, value)])], at-rules as ("@", text)."""
    text = COMMENT_RE.sub("", text)
    out = []
    i, n = 0, len(text)
    while i < n:
        brace = text.find("{", i)
        if brace == -1:
            break
        selector = " ".join(text[i:brace].replace("}", " ").split())
        end = _match_brace(text, brace)
        body = text[brace + 1 : end]
        if selector.startswith("@"):
            out.append(("@", selector + "{" + " ".join(body.split()) + "}"))
        elif selector:
            decls = _declarations(body)
            if decls:
                out.append((", ".join(p.strip() for p in selector.split(",")), decls))
        i = end + 1
    return out


def add_rendered(sheet, root: str, texts: dict[str, str]) -> None:
    """Each breakpoint's rendered text into the sheet, leaving out what a
    larger breakpoint already says."""
    eff: dict[tuple[str, str], str] = {}
    raws: set[str] = set()
    for bp in IDS:
        text = texts.get(bp)
        if not text:
            continue
        media = media_query(bp) or ""
        for selector, decls in parse(text.replace("%%SELECTOR%%", root)):
            if selector == "@":
                if decls not in raws:
                    raws.add(decls)
                    sheet.raw(media, decls)
                continue
            keep = []
            for prop, value in decls:
                key = (selector, prop)
                if eff.get(key) == value:
                    continue
                eff[key] = value
                keep.append((prop, value))
            sheet.add(media, selector, keep)


def element_css(name: str, props: dict, root: str, sheet, extra: dict | None = None) -> None:
    texts = {bp: render(name, props, bp, extra) for bp in IDS}
    add_rendered(sheet, root, texts)


def settings_css(props: dict, root: str, sheet, builder: bool = False) -> None:
    """What the Settings tab every element shares styles: the wrapper,
    sticky, hiding at breakpoints and custom CSS."""
    element_css("_settings", props, root, sheet)
    settings = (props or {}).get("settings") or {}
    advanced = settings.get("advanced") or {}
    custom = advanced.get("css")
    done: set[str] = set()
    for bp in IDS:
        text = at_breakpoint(custom, bp)
        if isinstance(text, str) and text.strip() and text not in done:
            done.add(text)
            sheet.raw(media_query(bp) or "", text.replace("%%SELECTOR%%", root))
    hide = settings.get("hide_on_breakpoint") or {}
    chosen = hide.get("hide")
    if isinstance(chosen, str):
        chosen = [chosen]
    if isinstance(chosen, list):
        preview_hidden = hide.get("builder_preview") == "hide"
        for bp in IDS:
            if bp in chosen:
                decls = [("opacity", ".35")] if builder and not preview_hidden else [("display", "none")]
                sheet.add(range_query(bp), root, decls)
    # Conditions > In-Builder Preview: Always Hide hides it in the canvas.
    cond = settings.get("conditions") or {}
    rules = cond.get("conditions") if isinstance(cond, dict) else None
    if (
        builder
        and isinstance(cond, dict)
        and cond.get("builder_preview") == "hide"
        and (
            (isinstance(rules, list) and any(isinstance(g, list) and len(g) for g in rules))
            or (isinstance(rules, dict) and rules.get("rules"))
        )
    ):
        sheet.add("", root, [("display", "none")])

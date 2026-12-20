"""Helpers for declaring an element's controls.

An element's panel has three tabs: Content, Design and Settings. Each tab is a
list of sections, each section a list of controls. A control is a dict:

    key         the prop it edits (unique within the element)
    label       what the panel calls it
    type        text | textarea | richtext | code | number | unit | select |
                buttonbar | toggle | color | typography | spacing | border |
                radius | shadow | background | filter | transform | image |
                video | icon | link | repeater | classes | attributes |
                conditions | interactions | document | date | font | gallery |
                query | breakpoints
    responsive  True: a value per breakpoint ({"@base": v, "@tablet_portrait": v})
    states      ["hover"]: a second value under "<key>:hover"
    css         how the value becomes CSS: a list of
                {"selector": " .child", "property": "color", "template": "{v}",
                 "map": {...}, "hover_selector": ":hover .child"}
    dynamic     the kinds of dynamic data the field accepts ("text", "image", "url")
    show        {"key": "other", "in": [values]}: shown only when another prop matches
    options     for select / buttonbar: [{"value", "label", "icon"?}]
    fields      for repeater: the controls of one item
    units       for unit: the units offered, the first one the default

Only "type", "key" and "label" are required. builder/css.py and
static/builder/js/compiler.js read "css"; static/builder/js/controls.js maps
each type to the input that draws it.
"""

from __future__ import annotations

from .breakpoints import BREAKPOINTS

SIZE_UNITS = ["px", "%", "em", "rem", "vw", "vh", "auto"]
SPACE_UNITS = ["px", "%", "em", "rem", "vw", "vh"]
FONT_UNITS = ["px", "em", "rem", "vw", "clamp"]


def control(key: str, label: str, type_: str, **kw) -> dict:
    c = {"key": key, "label": label, "type": type_}
    c.update({k: v for k, v in kw.items() if v is not None})
    return c


def css(property: str | None = None, selector: str = "", template: str | None = None, **kw) -> dict:
    out = {"selector": selector}
    if property:
        out["property"] = property
    if template:
        out["template"] = template
    out.update(kw)
    return out


def opts(*pairs) -> list[dict]:
    """opts(("left", "Left"), ("center", "Center")) or opts("h1", "h2")."""
    out = []
    for p in pairs:
        if isinstance(p, (tuple, list)):
            o = {"value": p[0], "label": p[1]}
            if len(p) > 2:
                o["icon"] = p[2]
            out.append(o)
        else:
            out.append({"value": p, "label": str(p)})
    return out


def section(key: str, label: str, controls: list[dict], **kw) -> dict:
    s = {"key": key, "label": label, "controls": controls}
    s.update(kw)
    return s


# ———— Common controls ————


def text(key, label, **kw):
    return control(key, label, "text", dynamic=kw.pop("dynamic", "text"), **kw)


def textarea(key, label, **kw):
    return control(key, label, "textarea", dynamic=kw.pop("dynamic", "text"), **kw)


def richtext(key, label, **kw):
    return control(key, label, "richtext", dynamic=kw.pop("dynamic", "html"), **kw)


def select(key, label, options, **kw):
    return control(key, label, "select", options=options, **kw)


def buttonbar(key, label, options, **kw):
    return control(key, label, "buttonbar", options=options, **kw)


def toggle(key, label, **kw):
    return control(key, label, "toggle", **kw)


def number(key, label, **kw):
    return control(key, label, "number", **kw)


def unit(key, label, property=None, selector="", units=None, responsive=True, **kw):
    c = control(key, label, "unit", units=units or SIZE_UNITS, responsive=responsive, **kw)
    if property and "css" not in kw:
        c["css"] = [css(property, selector)]
    return c


def color(key, label, property="color", selector="", hover=False, hover_selector=None, **kw):
    c = control(key, label, "color", **kw)
    if property and "css" not in kw:
        m = css(property, selector)
        if hover_selector:
            m["hover_selector"] = hover_selector
        c["css"] = [m]
    if hover:
        c["states"] = ["hover"]
    return c


def typography(key="typography", label="Typography", selector="", hover=False, hover_selector=None, **kw):
    m = css(None, selector)
    if hover_selector:
        m["hover_selector"] = hover_selector
    c = control(key, label, "typography", responsive=True, css=[m], **kw)
    if hover:
        c["states"] = ["hover"]
    return c


def spacing(key, label, property, selector="", **kw):
    return control(
        key, label, "spacing", responsive=True, units=SPACE_UNITS, css=[css(property, selector)], **kw
    )


def background(key="background", label="Background", selector="", hover=True, **kw):
    c = control(key, label, "background", css=[css(None, selector)], **kw)
    if hover:
        c["states"] = ["hover"]
    return c


def border(key="border", label="Border", selector="", hover=True, **kw):
    c = control(key, label, "border", responsive=True, css=[css(None, selector)], **kw)
    if hover:
        c["states"] = ["hover"]
    return c


def radius(key="radius", label="Radius", selector="", **kw):
    return control(key, label, "radius", responsive=True, css=[css(None, selector)], **kw)


def shadow(key="shadow", label="Shadow", selector="", property="box-shadow", hover=True, **kw):
    c = control(key, label, "shadow", css=[css(property, selector)], **kw)
    if hover:
        c["states"] = ["hover"]
    return c


def image(key, label, **kw):
    return control(key, label, "image", dynamic=kw.pop("dynamic", "image"), **kw)


def icon(key, label, **kw):
    return control(key, label, "icon", **kw)


def link(key, label="Link", **kw):
    return control(key, label, "link", dynamic=kw.pop("dynamic", "url"), **kw)


def repeater(key, label, fields, item_label="{title}", **kw):
    return control(key, label, "repeater", fields=fields, item_label=item_label, **kw)


def code(key, label, lang="html", **kw):
    return control(key, label, "code", lang=lang, **kw)


def show(key, *values):
    return {"key": key, "in": list(values)}


ALIGN_TEXT = opts(
    ("left", "Left", "align-left"),
    ("center", "Center", "align-center"),
    ("right", "Right", "align-right"),
    ("justify", "Justify", "align-justify"),
)
JUSTIFY = opts(
    ("flex-start", "Start", "align-start-vertical"),
    ("center", "Center", "align-center-vertical"),
    ("flex-end", "End", "align-end-vertical"),
    ("space-between", "Space between", "align-horizontal-space-between"),
    ("space-around", "Space around", "align-horizontal-space-around"),
)
ALIGN_ITEMS = opts(
    ("flex-start", "Start", "align-start-horizontal"),
    ("center", "Center", "align-center-horizontal"),
    ("flex-end", "End", "align-end-horizontal"),
    ("stretch", "Stretch", "stretch-horizontal"),
)
DIRECTION = opts(
    ("column", "Vertical", "arrow-down"),
    ("row", "Horizontal", "arrow-right"),
    ("column-reverse", "Vertical, reversed", "arrow-up"),
    ("row-reverse", "Horizontal, reversed", "arrow-left"),
)
HEADING_TAGS = opts("h1", "h2", "h3", "h4", "h5", "h6", "p", "div", "span")


def flex_layout(selector="", default_direction=None) -> list[dict]:
    """The layout controls of a container: direction, alignment, gap, wrap."""
    return [
        buttonbar(
            "direction", "Direction", DIRECTION, responsive=True, css=[css("flex-direction", selector)]
        ),
        buttonbar(
            "align_items", "Align items", ALIGN_ITEMS, responsive=True, css=[css("align-items", selector)]
        ),
        buttonbar(
            "justify", "Justify content", JUSTIFY, responsive=True, css=[css("justify-content", selector)]
        ),
        unit("gap", "Gap", "gap", selector, units=SPACE_UNITS),
        select(
            "wrap",
            "Wrap",
            opts(("nowrap", "Don't wrap"), ("wrap", "Wrap"), ("wrap-reverse", "Wrap, reversed")),
            responsive=True,
            css=[css("flex-wrap", selector)],
        ),
        buttonbar("text_align", "Text align", ALIGN_TEXT, responsive=True, css=[css("text-align", selector)]),
    ]


def grid_layout(selector="") -> list[dict]:
    return [
        number(
            "grid_columns",
            "Columns",
            min=1,
            max=12,
            responsive=True,
            css=[css("grid-template-columns", selector, "repeat({v}, minmax(0, 1fr))")],
            show=show("display", "grid"),
        ),
        unit("grid_row_gap", "Row gap", "row-gap", selector, units=SPACE_UNITS, show=show("display", "grid")),
        unit(
            "grid_column_gap",
            "Column gap",
            "column-gap",
            selector,
            units=SPACE_UNITS,
            show=show("display", "grid"),
        ),
        select(
            "grid_auto_flow",
            "Auto flow",
            opts(("row", "Row"), ("column", "Column"), ("dense", "Dense"), ("row dense", "Row, dense")),
            css=[css("grid-auto-flow", selector)],
            show=show("display", "grid"),
        ),
        buttonbar(
            "grid_align",
            "Align items",
            opts(("start", "Start"), ("center", "Center"), ("end", "End"), ("stretch", "Stretch")),
            responsive=True,
            css=[css("align-items", selector)],
            show=show("display", "grid"),
        ),
    ]


# ———— Sections every element gets ————


def common_design(include: set[str]) -> list[dict]:
    out = []
    if "typography" in include:
        out.append(section("typography", "Typography", [typography(hover=True)]))
    if "spacing" in include:
        out.append(
            section(
                "spacing",
                "Spacing",
                [
                    spacing("margin", "Margin", "margin"),
                    spacing("padding", "Padding", "padding"),
                ],
            )
        )
    if "size" in include:
        out.append(
            section(
                "size",
                "Size",
                [
                    unit("width", "Width", "width"),
                    unit("min_width", "Min width", "min-width"),
                    unit("max_width", "Max width", "max-width", units=["px", "%", "em", "rem", "vw", "none"]),
                    unit("height", "Height", "height"),
                    unit("min_height", "Min height", "min-height"),
                    unit(
                        "max_height", "Max height", "max-height", units=["px", "%", "em", "rem", "vh", "none"]
                    ),
                    select(
                        "overflow",
                        "Overflow",
                        opts(
                            ("", "Default"),
                            ("visible", "Visible"),
                            ("hidden", "Hidden"),
                            ("auto", "Scroll when needed"),
                            ("clip", "Clip"),
                        ),
                        responsive=True,
                        css=[css("overflow")],
                    ),
                    unit(
                        "aspect_ratio", "Aspect ratio", "aspect-ratio", units=["ratio"], placeholder="16 / 9"
                    ),
                    buttonbar(
                        "align_self",
                        "Align self",
                        opts(
                            ("", "Auto"),
                            ("flex-start", "Start", "align-start-horizontal"),
                            ("center", "Center", "align-center-horizontal"),
                            ("flex-end", "End", "align-end-horizontal"),
                            ("stretch", "Stretch", "stretch-horizontal"),
                        ),
                        responsive=True,
                        css=[css("align-self")],
                    ),
                    number("flex_grow", "Grow", min=0, responsive=True, css=[css("flex-grow")]),
                    number("flex_shrink", "Shrink", min=0, responsive=True, css=[css("flex-shrink")]),
                    number("order", "Order", responsive=True, css=[css("order")]),
                ],
            )
        )
    if "background" in include:
        out.append(section("background", "Background", [background()]))
    if "borders" in include:
        out.append(section("borders", "Borders", [border(), radius(), shadow()]))
    if "position" in include:
        out.append(
            section(
                "position",
                "Position",
                [
                    select(
                        "position",
                        "Position",
                        opts(
                            ("", "Default"),
                            ("static", "Static"),
                            ("relative", "Relative"),
                            ("absolute", "Absolute"),
                            ("fixed", "Fixed"),
                            ("sticky", "Sticky"),
                        ),
                        responsive=True,
                        css=[css("position")],
                    ),
                    unit(
                        "top", "Top", "top", show=show("position", "relative", "absolute", "fixed", "sticky")
                    ),
                    unit(
                        "right",
                        "Right",
                        "right",
                        show=show("position", "relative", "absolute", "fixed", "sticky"),
                    ),
                    unit(
                        "bottom",
                        "Bottom",
                        "bottom",
                        show=show("position", "relative", "absolute", "fixed", "sticky"),
                    ),
                    unit(
                        "left",
                        "Left",
                        "left",
                        show=show("position", "relative", "absolute", "fixed", "sticky"),
                    ),
                    number("z_index", "Z-index", responsive=True, css=[css("z-index")]),
                ],
            )
        )
    if "effects" in include:
        out.append(
            section(
                "effects",
                "Effects",
                [
                    number(
                        "opacity",
                        "Opacity",
                        min=0,
                        max=1,
                        step=0.05,
                        states=["hover"],
                        responsive=True,
                        css=[css("opacity")],
                    ),
                    control("transform", "Transform", "transform", states=["hover"], css=[css("transform")]),
                    control("filter", "Filter", "filter", states=["hover"], css=[css("filter")]),
                    unit(
                        "transition",
                        "Transition",
                        "transition",
                        units=["ms", "s"],
                        responsive=False,
                        css=[css("transition", template="all {v} ease")],
                    ),
                    select(
                        "cursor",
                        "Cursor",
                        opts(
                            ("", "Default"),
                            ("pointer", "Pointer"),
                            ("default", "Arrow"),
                            ("text", "Text"),
                            ("move", "Move"),
                            ("not-allowed", "Not allowed"),
                            ("zoom-in", "Zoom in"),
                            ("grab", "Grab"),
                        ),
                        css=[css("cursor")],
                    ),
                    select(
                        "blend",
                        "Blend mode",
                        opts(
                            ("", "Normal"),
                            ("multiply", "Multiply"),
                            ("screen", "Screen"),
                            ("overlay", "Overlay"),
                            ("darken", "Darken"),
                            ("lighten", "Lighten"),
                            ("difference", "Difference"),
                            ("luminosity", "Luminosity"),
                        ),
                        css=[css("mix-blend-mode")],
                    ),
                ],
            )
        )
    return out


BREAKPOINT_OPTIONS = [{"value": b["id"], "label": b["label"]} for b in BREAKPOINTS]

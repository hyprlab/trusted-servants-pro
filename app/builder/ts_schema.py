# SPDX-License-Identifier: AGPL-3.0-or-later
"""TS Pro's own blocks as builder elements.

Every block a TS Pro page could hold before the builder came from Hyprweb
(paragraph, heading, container, hero, meetings...) is an element here,
``ts_<block type>``. Each keeps the block's data under its own field names:
a control's key IS the field the page renderer reads (``font_size``,
``bg_color_dark``...), so a block converts to an element and back without
losing anything (app/builder/legacy.py), and the element renders through
the same macros the page always used (app/builder/ts_render.py). The
public page therefore looks exactly as it did.

A field no control names (an older field, one written by hand) rides
along in the element's ``legacy`` props and goes back into the block's
data when it renders.
"""

from __future__ import annotations

import copy
import re
from functools import cache

# ———— Building controls ————


def _kw(kw):
    """Keyword arguments as node fields: ``if_`` is the node's ``if``."""
    if "if_" in kw:
        kw["if"] = kw.pop("if_")
    return kw


def C(key, label, type_="text", **kw):
    return {"key": key, "label": label, "type": type_, **_kw(kw)}


def S(key, label, children, **kw):
    return {"type": "section", "key": key, "label": label, "children": children, **_kw(kw)}


def opts(*pairs):
    return [{"value": v, "label": lbl} for v, lbl in pairs]


def hidden(key):
    """A field another control edits (a color's dark twin): placed so the
    conversion knows where it lives, drawn by nothing."""
    return C(key, key, "ts_hidden")


def color(key, label, dark=True, **kw):
    """A TS Pro color: a hex or a design token (``token:<key>``), and with
    ``dark`` its dark-mode twin (``<key>_dark``) and how that is chosen
    (``<key>_dark_mode``: same, auto or manual)."""
    out = [
        C(
            key,
            label,
            "ts_color",
            **({"dark": f"{key}_dark", "mode": f"{key}_dark_mode"} if dark else {}),
            **kw,
        )
    ]
    if dark:
        out += [hidden(f"{key}_dark"), hidden(f"{key}_dark_mode")]
    return out


def when(path, op, value=None):
    cond = {
        "path": f"%%CURRENTPATH%%.{path}" if not path.startswith(("content.", "design.")) else path,
        "op": op,
    }
    if value is not None:
        cond["value"] = value
    return cond


ALIGN = opts(("", "Auto"), ("left", "Left"), ("center", "Center"), ("right", "Right"))
WEIGHTS = opts(("", "Auto"), ("400", "400"), ("500", "500"), ("600", "600"), ("700", "700"), ("800", "800"))
SHADOWS = opts(("", "None"), ("sm", "Small"), ("md", "Medium"), ("lg", "Large"), ("xl", "Extra large"))
CONT_SHADOWS = opts(
    ("none", "None"), ("sm", "Small"), ("md", "Medium"), ("lg", "Large"), ("xl", "Extra large")
)
ANIMATIONS = opts(("fade", "Fade"), ("slide", "Slide"), ("none", "None"))


def typography(align=True):
    kids = [
        C("font_family", "Font", "select", options_from="fonts"),
        C("font_size", "Size", "text", placeholder="Default, e.g. 1.25rem or 20px"),
        C("line_height", "Line height", "text", placeholder="Default, e.g. 1.5"),
        C("font_weight", "Weight", "select", options=WEIGHTS),
        *color("color", "Color"),
    ]
    if align:
        kids.append(
            C(
                "align",
                "Alignment",
                "buttonbar",
                layout="vertical",
                options=ALIGN + opts(("justify", "Justify")),
            )
        )
    return S("typography", "Typography", kids)


# ———— The elements ————
# Each: label, icon (Lucide), category, the controls by tab, and the data a
# new block starts with (the old editor's blank block).

TYPES: dict[str, dict] = {}


def element(type_, label, icon, category, content=(), design=(), blank=None, **kw):
    TYPES[type_] = {
        "label": label,
        "icon": icon,
        "category": category,
        "content": list(content),
        "design": list(design),
        "blank": blank or {},
        **kw,
    }


TYPO_BLANK = {
    "font_family": "",
    "font_size": "",
    "font_weight": "",
    "color": "",
    "align": "",
    "line_height": "",
}

element(
    "paragraph",
    "Text",
    "type",
    "ts_content",
    content=[
        S(
            "text",
            "Text",
            [
                C(
                    "md",
                    "Text",
                    "textarea",
                    rows=6,
                    help="Markdown: **bold**, _italic_, [a link](https://example.org).",
                )
            ],
        )
    ],
    design=[typography()],
    blank={"md": "", **TYPO_BLANK},
)

element(
    "heading",
    "Heading",
    "heading",
    "ts_content",
    content=[
        S(
            "heading",
            "Heading",
            [
                C("text", "Text", "text"),
                C(
                    "level",
                    "Level",
                    "buttonbar",
                    options=[{"value": n, "label": f"H{n}"} for n in range(1, 7)],
                ),
            ],
        )
    ],
    design=[typography()],
    blank={"level": 3, "text": "", **TYPO_BLANK},
)

element(
    "image",
    "Image",
    "image",
    "ts_content",
    content=[
        S(
            "image",
            "Image",
            [
                C("src", "Image", "ts_media"),
                C("alt", "Alternative text", "text"),
                C("caption", "Caption", "text"),
            ],
        )
    ],
    design=[
        S(
            "size",
            "Size and position",
            [
                C("align", "Alignment", "buttonbar", options=ALIGN),
                C("width", "Width", "text", placeholder="Any CSS length, e.g. 240px or 50%"),
                C(
                    "max_width_pct",
                    "Maximum width (%)",
                    "number",
                    min=10,
                    max=100,
                    step=1,
                    if_={"path": "%%CURRENTPATH%%.width", "op": "unset"},
                ),
            ],
        ),
        S(
            "look",
            "Corners and shadow",
            [
                C("border_radius", "Corner radius (px)", "number", min=0, max=50, step=1),
                C("shadow", "Shadow", "select", options=SHADOWS),
            ],
        ),
        S(
            "caption_style",
            "Caption",
            [
                *color("caption_color", "Color", dark=False),
                C("caption_size", "Size", "text", placeholder="e.g. 0.875rem"),
            ],
        ),
    ],
    blank={
        "src": "",
        "alt": "",
        "caption": "",
        "width": "",
        "max_width_pct": 100,
        "align": "",
        "caption_color": "",
        "caption_size": "",
        "border_radius": 0,
        "shadow": "",
    },
)

element(
    "video",
    "Video",
    "video",
    "ts_content",
    content=[
        S(
            "video",
            "Video",
            [
                C("src", "Video", "text", placeholder="YouTube or Vimeo link, or a video file's address"),
                C("poster", "Poster image", "ts_media"),
            ],
        )
    ],
    blank={"src": "", "poster": ""},
)

element(
    "lottie",
    "Lottie animation",
    "sparkles",
    "ts_content",
    content=[
        S(
            "animation",
            "Animation",
            [
                C("src", "Animation file", "ts_media", accept="json", help="A Lottie JSON file."),
                C(
                    "playback",
                    "Plays",
                    "buttonbar",
                    options=opts(("auto", "By itself"), ("hover", "On hover")),
                ),
                C(
                    "autoplay",
                    "Autoplay",
                    "toggle",
                    if_={"path": "%%CURRENTPATH%%.playback", "op": "not_equals", "value": "hover"},
                ),
                C("loop", "Loop", "toggle"),
                C("speed", "Speed", "number", min=0.25, max=3, step=0.25),
                C("renderer", "Renderer", "buttonbar", options=opts(("svg", "SVG"), ("canvas", "Canvas"))),
            ],
        )
    ],
    design=[
        S(
            "size",
            "Size and position",
            [
                C("align", "Alignment", "buttonbar", options=ALIGN),
                C("width", "Width", "text", placeholder="Any CSS length"),
                C("max_width_pct", "Maximum width (%)", "number", min=10, max=100, step=1),
                *color("bg_color", "Background", dark=False),
            ],
        )
    ],
    blank={
        "src": "",
        "loop": True,
        "autoplay": True,
        "speed": 1,
        "width": "",
        "max_width_pct": 100,
        "align": "center",
        "bg_color": "",
        "renderer": "svg",
        "playback": "auto",
    },
)

SHOW_OFFICER = [
    C("show_role", "Role", "toggle"),
    C("show_name", "Name", "toggle"),
    C("show_phone", "Phone", "toggle"),
    C("show_email", "Email", "toggle"),
]

element(
    "intergroup_member",
    "Officer",
    "user",
    "ts_site",
    content=[
        S("officer", "Officer", [C("officer_id", "Officer", "select", options_from="officers")]),
        S("show", "Show", copy.deepcopy(SHOW_OFFICER)),
    ],
    blank={"officer_id": 0, "show_role": True, "show_name": True, "show_phone": True, "show_email": True},
)

element(
    "intergroup_member_roster",
    "Officer roster",
    "users",
    "ts_site",
    content=[S("show", "Show", copy.deepcopy(SHOW_OFFICER))],
    design=[
        S(
            "layout",
            "Layout",
            [
                C(
                    "columns",
                    "Columns",
                    "buttonbar",
                    options=[{"value": 2, "label": "2"}, {"value": 3, "label": "3"}],
                ),
                C("gap", "Gap", "text"),
            ],
        )
    ],
    blank={
        "columns": 3,
        "gap": "1rem",
        "show_role": True,
        "show_name": True,
        "show_phone": True,
        "show_email": True,
    },
)

element(
    "library",
    "Library",
    "book-open",
    "ts_site",
    content=[
        S(
            "library",
            "Library",
            [
                C("library_id", "Library", "select", options_from="libraries"),
                C("title", "Title", "text"),
                C("mode", "Items", "buttonbar", options=opts(("all", "All"), ("granular", "Chosen ones"))),
                C(
                    "item_ids",
                    "Chosen items",
                    "ts_library_items",
                    if_={"path": "%%CURRENTPATH%%.mode", "op": "equals", "value": "granular"},
                ),
                C(
                    "sort",
                    "Order",
                    "select",
                    options=opts(
                        ("manual", "Custom order"),
                        ("name-asc", "Name, A to Z"),
                        ("name-desc", "Name, Z to A"),
                        ("date-desc", "Date added, newest first"),
                        ("date-asc", "Date added, oldest first"),
                    ),
                ),
                C(
                    "max_items",
                    "Show at first",
                    "number",
                    min=0,
                    step=1,
                    help="0 shows every item; more adds a Load more button.",
                ),
            ],
        ),
        S(
            "show",
            "Show",
            [
                C("show_description", "Descriptions", "toggle"),
                C("show_thumbnails", "Thumbnails", "toggle"),
                C("show_categories", "Categories", "toggle"),
            ],
        ),
    ],
    design=[
        S(
            "layout",
            "Layout",
            [
                C(
                    "style",
                    "Style",
                    "buttonbar",
                    options=opts(("bulleted", "Bulleted"), ("list", "Plain list"), ("cards", "Cards")),
                ),
                C("columns", "Columns", "number", min=1, max=4, step=1),
                C("gap", "Gap", "text"),
            ],
        )
    ],
    blank={
        "library_id": 0,
        "mode": "all",
        "item_ids": [],
        "style": "cards",
        "columns": 2,
        "gap": "1rem",
        "show_description": True,
        "show_thumbnails": True,
        "show_categories": True,
        "title": "",
        "sort": "manual",
        "max_items": 0,
    },
)

element(
    "blog_list",
    "Blog list",
    "newspaper",
    "ts_site",
    content=[
        S(
            "posts",
            "Posts",
            [
                C("title", "Title", "text"),
                C("subtitle", "Subtitle", "text"),
                C("category_id", "Category", "select", options_from="blog_categories"),
                C("tag_id", "Tag", "select", options_from="blog_tags"),
                C(
                    "sort",
                    "Order",
                    "select",
                    options=opts(
                        ("newest", "Newest first"),
                        ("oldest", "Oldest first"),
                        ("title", "Title"),
                        ("random", "Random"),
                    ),
                ),
                C("max_items", "How many", "number", min=0, step=1, help="0 shows them all."),
                C("only_featured", "Featured posts only", "toggle"),
                C("only_pinned", "Pinned posts only", "toggle"),
            ],
        ),
        # The blog list shows each of these unless it is turned off.
        S(
            "show",
            "Show",
            [
                C("show_image", "Image", "toggle", on_when_unset=True),
                C("show_summary", "Summary", "toggle", on_when_unset=True),
                C("show_categories", "Categories", "toggle", on_when_unset=True),
                C("show_date", "Date", "toggle", on_when_unset=True),
                C("show_more_link", "Read more link", "toggle", on_when_unset=True),
            ],
        ),
    ],
    design=[
        S(
            "layout",
            "Layout",
            [
                C(
                    "style",
                    "Style",
                    "buttonbar",
                    options=opts(("cards", "Cards"), ("list", "List"), ("headlines", "Headlines")),
                ),
                C("columns", "Columns", "number", min=1, max=4, step=1),
                C("gap", "Gap", "text"),
            ],
        )
    ],
    blank={
        "category_id": 0,
        "tag_id": 0,
        "title": "",
        "subtitle": "",
        "style": "cards",
        "columns": 3,
        "gap": "1.25rem",
        "max_items": 6,
        "sort": "newest",
        "only_featured": False,
        "only_pinned": False,
        "show_image": True,
        "show_summary": True,
        "show_categories": True,
        "show_date": True,
        "show_more_link": True,
    },
)

element(
    "code",
    "Code",
    "code",
    "ts_content",
    content=[
        S(
            "code",
            "Code",
            [C("lang", "Language", "text", placeholder="e.g. python"), C("code", "Code", "code")],
        )
    ],
    blank={"lang": "", "code": ""},
)

element(
    "callout",
    "Callout",
    "triangle-alert",
    "ts_content",
    content=[
        S(
            "callout",
            "Callout",
            [
                C(
                    "variant",
                    "Kind",
                    "buttonbar",
                    options=opts(
                        ("info", "Info"), ("warn", "Warning"), ("danger", "Danger"), ("success", "Success")
                    ),
                ),
                C("title", "Title", "text"),
                C("md", "Text", "textarea", rows=5),
            ],
        )
    ],
    blank={"variant": "info", "title": "", "md": ""},
)

LIST_STYLES = opts(
    ("", "Bullets"),
    ("cards", "Numbered cards"),
    ("checklist", "Checklist"),
    ("arrows", "Arrows"),
    ("pills", "Pills"),
)
element(
    "list",
    "List",
    "list",
    "ts_content",
    content=[
        S(
            "list",
            "List",
            [
                C("items", "Items", "ts_lines", help="One item per line. Markdown works inside each."),
                C("display_style", "Style", "select", options=LIST_STYLES),
                C(
                    "ordered",
                    "Numbered",
                    "toggle",
                    if_={"path": "%%CURRENTPATH%%.display_style", "op": "unset"},
                ),
                C(
                    "bullet_style",
                    "Bullet",
                    "select",
                    options=opts(
                        ("", "Theme default"),
                        ("disc", "Disc"),
                        ("circle", "Circle"),
                        ("square", "Square"),
                        ("decimal", "Numbered"),
                        ("lower-alpha", "Letters"),
                        ("lower-roman", "Roman numerals"),
                        ("none", "None"),
                    ),
                    if_={"path": "%%CURRENTPATH%%.display_style", "op": "unset"},
                ),
            ],
        )
    ],
    design=[
        typography(),
        S(
            "cards",
            "Cards",
            [
                *color("card_bg", "Background"),
                *color("card_border_color", "Border"),
                C("card_border_radius", "Corner radius", "text"),
                C("card_padding", "Padding", "text"),
                C("card_gap", "Gap", "text"),
                C("card_shadow", "Shadow", "select", options=SHADOWS),
                C("card_hover_lift", "Lift on hover", "toggle", on_when_unset=True),
                *color("card_num_bg", "Number background"),
                *color("card_num_color", "Number color"),
            ],
            if_={"path": "%%CURRENTPATH%%.list.display_style", "op": "equals", "value": "cards"},
        ),
    ],
    blank={
        "ordered": False,
        "items": [""],
        "bullet_style": "",
        "display_style": "",
        "card_bg": "",
        "card_bg_dark": "",
        "card_bg_dark_mode": "same",
        "card_border_color": "",
        "card_border_color_dark": "",
        "card_border_color_dark_mode": "same",
        "card_border_radius": "",
        "card_padding": "",
        "card_gap": "",
        "card_shadow": "",
        "card_hover_lift": True,
        "card_num_bg": "",
        "card_num_bg_dark": "",
        "card_num_bg_dark_mode": "same",
        "card_num_color": "",
        "card_num_color_dark": "",
        "card_num_color_dark_mode": "same",
        **TYPO_BLANK,
    },
)

element(
    "separator",
    "Divider",
    "minus",
    "ts_layout",
    content=[
        S("divider", "Divider", [C("note", "A line across the page, in the theme's divider color.", "alert")])
    ],
    blank={},
)

element(
    "toc_sidebar",
    "Wiki sidebar",
    "panel-right",
    "ts_layout",
    content=[
        S(
            "toc",
            "Contents",
            [
                C("title", "Title", "text"),
                C(
                    "max_level",
                    "Headings down to",
                    "buttonbar",
                    options=[{"value": n, "label": f"H{n}"} for n in range(2, 7)],
                ),
                C("sticky", "Stays in view", "toggle"),
                C(
                    "sticky_offset",
                    "Distance from the top (px)",
                    "number",
                    min=0,
                    step=1,
                    if_={"path": "%%CURRENTPATH%%.sticky", "op": "set"},
                ),
            ],
        )
    ],
    blank={"title": "On this page", "max_level": 3, "sticky": True, "sticky_offset": 96},
)

element(
    "icon",
    "Icon",
    "star",
    "ts_content",
    content=[
        S(
            "icon",
            "Icon",
            [
                C("name", "Icon", "ts_icon"),
                C("url", "Link", "text", placeholder="Optional address"),
                C("new_tab", "Open in a new tab", "toggle"),
            ],
        )
    ],
    design=[
        S(
            "look",
            "Look",
            [
                C("size", "Size (px)", "number", min=8, max=256, step=1),
                *color("color", "Color"),
                C(
                    "align",
                    "Alignment",
                    "buttonbar",
                    options=opts(("left", "Left"), ("center", "Center"), ("right", "Right")),
                ),
            ],
        )
    ],
    blank={
        "name": "",
        "size": 32,
        "color": "",
        "color_dark": "",
        "color_dark_mode": "same",
        "align": "center",
        "url": "",
        "new_tab": False,
    },
)

BUTTON_COLORS = [
    *color("bg", "Background", dark=False),
    *color("hover_bg", "Background on hover", dark=False),
    *color("text_color", "Text", dark=False),
    *color("hover_text", "Text on hover", dark=False),
    *color("border", "Border", dark=False),
    *color("hover_border", "Border on hover", dark=False),
    *color("shadow", "Shadow", dark=False),
]
element(
    "button",
    "Button",
    "mouse-pointer-click",
    "ts_content",
    content=[
        S(
            "button",
            "Button",
            [
                C("label", "Text", "text"),
                C("url", "Link", "text", placeholder="/meetings or https://…"),
                C("new_tab", "Open in a new tab", "toggle"),
            ],
        )
    ],
    design=[
        S(
            "look",
            "Look",
            [
                C(
                    "style",
                    "Style",
                    "buttonbar",
                    options=opts(("primary", "Primary"), ("secondary", "Secondary"), ("custom", "Custom")),
                ),
                C(
                    "align",
                    "Alignment",
                    "buttonbar",
                    options=opts(("left", "Left"), ("center", "Center"), ("right", "Right")),
                ),
                S(
                    "custom",
                    "Custom colors",
                    BUTTON_COLORS,
                    ui="accordion",
                    if_={"path": "%%CURRENTPATH%%.style", "op": "equals", "value": "custom"},
                ),
            ],
        )
    ],
    blank={
        "label": "Click here",
        "url": "",
        "align": "left",
        "style": "primary",
        "new_tab": False,
        "bg": "",
        "hover_bg": "",
        "text_color": "",
        "hover_text": "",
        "border": "",
        "hover_border": "",
        "shadow": "",
    },
)

DIRECTIONS = opts(
    ("column", "Stack"),
    ("row", "Row"),
    ("column-reverse", "Stack, reversed"),
    ("row-reverse", "Row, reversed"),
)
JUSTIFY = opts(
    ("flex-start", "Start"),
    ("center", "Center"),
    ("flex-end", "End"),
    ("space-between", "Space between"),
    ("space-around", "Space around"),
    ("space-evenly", "Space evenly"),
)
ALIGN_ITEMS = opts(
    ("stretch", "Stretch"),
    ("flex-start", "Start"),
    ("center", "Center"),
    ("flex-end", "End"),
    ("baseline", "Baseline"),
)
BORDER_STYLES = opts(
    ("solid", "Solid"), ("dashed", "Dashed"), ("dotted", "Dotted"), ("double", "Double"), ("none", "None")
)
CSS_LEN = "e.g. 16px, 2rem or 5%"

element(
    "container",
    "Container",
    "layout-grid",
    "ts_layout",
    container=True,
    content=[
        S(
            "container",
            "Container",
            [
                C("label", "Name", "text", help="Its name in Structure; visitors never see it."),
                C(
                    "card_style",
                    "Card look",
                    "select",
                    options=opts(("", "None"), ("primary", "Primary card"), ("secondary", "Secondary card")),
                    help="Popups only: the card look from Design > Cards.",
                ),
            ],
        )
    ],
    design=[
        S(
            "layout",
            "Layout",
            [
                C("display", "Display", "buttonbar", options=opts(("flex", "Flex"), ("grid", "Grid"))),
                C(
                    "direction",
                    "Direction",
                    "select",
                    options=DIRECTIONS,
                    if_={"path": "%%CURRENTPATH%%.display", "op": "not_equals", "value": "grid"},
                ),
                C(
                    "grid_columns",
                    "Columns",
                    "text",
                    placeholder="repeat(2, 1fr)",
                    if_={"path": "%%CURRENTPATH%%.display", "op": "equals", "value": "grid"},
                ),
                C("justify", "Justify", "select", options=JUSTIFY),
                C("align", "Align", "select", options=ALIGN_ITEMS),
                C(
                    "wrap",
                    "Wrap",
                    "toggle",
                    if_={"path": "%%CURRENTPATH%%.display", "op": "not_equals", "value": "grid"},
                ),
                C("gap", "Gap", "text", placeholder=CSS_LEN),
            ],
        ),
        S(
            "spacing",
            "Padding",
            [
                C("padding_top", "Top", "text", placeholder=CSS_LEN),
                C("padding_right", "Right", "text", placeholder=CSS_LEN),
                C("padding_bottom", "Bottom", "text", placeholder=CSS_LEN),
                C("padding_left", "Left", "text", placeholder=CSS_LEN),
                C(
                    "padding",
                    "All sides",
                    "text",
                    placeholder="CSS shorthand",
                    help="Used when no side above is set.",
                ),
                C(
                    "padding_mobile",
                    "All sides on phones",
                    "text",
                    placeholder="CSS shorthand",
                    responsive=False,
                ),
            ],
        ),
        S(
            "size",
            "Size",
            [
                C("width_mode", "Width", "buttonbar", options=opts(("full", "Full"), ("boxed", "Boxed"))),
                C(
                    "max_width",
                    "Maximum width (px)",
                    "number",
                    min=0,
                    step=10,
                    if_={"path": "%%CURRENTPATH%%.width_mode", "op": "equals", "value": "boxed"},
                ),
                C("height", "Height", "text", placeholder="e.g. 100%"),
                C("min_height", "Minimum height", "text", placeholder="e.g. 320px"),
            ],
        ),
        S(
            "background",
            "Background",
            [
                *color("bg_color", "Color"),
                C("bg_dynamic_key", "Animated background", "ts_dynbg", prefix="bg_dynbg_"),
            ],
        ),
        S(
            "border",
            "Border",
            [
                C("border_style", "Style", "select", options=BORDER_STYLES),
                C("border_width", "Width (px)", "number", min=0, max=16, step=1),
                C("border_w_top", "Top (px)", "number", min=0, max=16, step=1),
                C("border_w_right", "Right (px)", "number", min=0, max=16, step=1),
                C("border_w_bottom", "Bottom (px)", "number", min=0, max=16, step=1),
                C("border_w_left", "Left (px)", "number", min=0, max=16, step=1),
                *color("border_color", "Color"),
                C("border_radius", "Corner radius (px)", "number", min=0, max=64, step=1),
                C("shadow", "Shadow", "select", options=CONT_SHADOWS),
            ],
        ),
        S(
            "hover",
            "On hover",
            [
                *color("hover_bg_color", "Background", dark=False),
                *color("hover_border_color", "Border", dark=False),
                C("hover_border_width", "Border width (px)", "number", min=0, max=16, step=1),
                C("hover_shadow", "Shadow", "select", options=opts(("", "No change")) + CONT_SHADOWS),
                C("hover_lift", "Lift", "toggle"),
            ],
        ),
    ],
    blank={
        "label": "",
        "display": "flex",
        "direction": "column",
        "mobile_direction": "",
        "justify": "flex-start",
        "align": "stretch",
        "wrap": False,
        "grid_columns": "repeat(2, 1fr)",
        "gap": "0",
        "padding": "0",
        "padding_mobile": "",
        "height": "",
        "min_height": "",
        "width_mode": "full",
        "max_width": 0,
        "bg_color": "",
        "border_width": 0,
        "border_w_top": "",
        "border_w_right": "",
        "border_w_bottom": "",
        "border_w_left": "",
        "border_style": "solid",
        "border_color": "",
        "border_radius": 0,
        "shadow": "none",
        "hover_bg_color": "",
        "hover_border_color": "",
        "hover_border_width": "",
        "hover_shadow": "",
        "hover_lift": False,
    },
)

HERO_BUTTON_FIELDS = [
    C("label", "Text", "text"),
    C("url", "Link", "text"),
    C(
        "style",
        "Style",
        "select",
        options=opts(
            ("primary", "Primary (filled)"),
            ("ghost", "Ghost (outline)"),
            ("yellow", "Yellow"),
            ("green", "Green"),
            ("blue", "Blue"),
        ),
    ),
    C("open_in_new_tab", "Open in a new tab", "toggle"),
    C("icon_before", "Icon before", "ts_icon"),
    *color("icon_before_color", "Icon before color", dark=False),
    C("icon_before_size", "Icon before size (px)", "number", min=8, max=64),
    C("icon_after", "Icon after", "ts_icon"),
    *color("icon_after_color", "Icon after color", dark=False),
    C("icon_after_size", "Icon after size (px)", "number", min=8, max=64),
    *color("custom_bg_color", "Background", dark=False),
    *color("custom_text_color", "Text color", dark=False),
    *color("custom_hover_bg_color", "Background on hover", dark=False),
    *color("custom_hover_text_color", "Text on hover", dark=False),
]
BG_STYLES = opts(
    ("solid", "Solid"),
    ("gradient", "Gradient"),
    ("frosty", "Frosty"),
    ("image", "Image"),
    ("sinewave", "Sine waves"),
    ("video", "Video"),
    ("dynamic", "Animated"),
)
PARTICLES = opts(
    ("network", "Network"),
    ("stars", "Stars"),
    ("fireflies", "Fireflies"),
    ("bubbles", "Bubbles"),
    ("snow", "Snow"),
    ("waves", "Waves"),
    ("orbits", "Orbits"),
    ("rain", "Rain"),
)
FONT_PAIR = opts(("fraunces", "Fraunces"), ("inter", "Inter"))


def bg_is(*styles):
    return {"path": "%%CURRENTPATH%%.bg_style", "op": "in", "value": list(styles)}


element(
    "hero",
    "Hero",
    "panel-top",
    "ts_site",
    content=[
        S(
            "text",
            "Text",
            [
                C("eyebrow", "Eyebrow", "text", help="The small pill above the heading."),
                C("tagline_enabled", "Show the eyebrow", "toggle", on_when_unset=True),
                C("heading", "Heading", "text"),
                C("subheading", "Subheading", "textarea", rows=4, help="Markdown and simple HTML."),
                C(
                    "text_dynamic",
                    "Dynamic text colors",
                    "toggle",
                    help="Picks contrasting heading and subheading colors from the background's lightness.",
                ),
            ],
        ),
        S(
            "buttons_section",
            "Buttons",
            [
                C(
                    "buttons",
                    "Buttons",
                    "repeater",
                    fields=HERO_BUTTON_FIELDS,
                    item_label="{label}",
                    button_name="Add a button",
                ),
            ],
        ),
    ],
    design=[
        S(
            "heading_style",
            "Heading",
            [
                C("heading_font", "Font", "buttonbar", options=FONT_PAIR),
                C("heading_size_pct", "Size (%)", "number", min=50, max=200, step=5),
                *color("heading_grad_start", "Gradient start", dark=False),
                hidden("heading_grad_start_dark"),
                *color("heading_grad_end", "Gradient end", dark=False),
                hidden("heading_grad_end_dark"),
            ],
        ),
        S(
            "subheading_style",
            "Subheading",
            [
                C("subheading_font", "Font", "buttonbar", options=FONT_PAIR),
                C("subheading_size_pct", "Size (%)", "number", min=50, max=200, step=5),
                *color("subheading_color", "Color", dark=False),
                hidden("subheading_color_dark"),
            ],
        ),
        S(
            "height",
            "Height",
            [
                C(
                    "height_vh_desktop",
                    "Height (% of the screen)",
                    "number",
                    min=0,
                    max=100,
                    step=1,
                    help="0 sizes it to its content.",
                ),
            ],
        ),
        S(
            "background",
            "Background",
            [
                C("bg_style", "Style", "select", options=BG_STYLES),
                *color("bg_color", "Color", dark=False, if_=bg_is("solid", "gradient")),
                *color("bg_color_2", "Second color", dark=False, if_=bg_is("gradient")),
                C("bg_gradient_angle", "Angle", "number", min=0, max=360, step=5, if_=bg_is("gradient")),
                C("bg_image_src", "Image", "ts_media", if_=bg_is("image")),
                C(
                    "bg_image_mode",
                    "Fit",
                    "buttonbar",
                    options=opts(("cover", "Cover"), ("tile", "Tile")),
                    if_=bg_is("image"),
                ),
                C("bg_image_scale", "Tile size (%)", "number", min=25, max=400, step=5, if_=bg_is("image")),
                C("bg_hue", "Hue", "number", min=0, max=360, if_=bg_is("frosty")),
                C("bg_hue_2", "Second hue", "number", min=0, max=360, if_=bg_is("frosty")),
                C("bg_blur", "Blur", "number", min=0, max=200, if_=bg_is("frosty")),
                C("bg_opacity", "Opacity", "number", min=0, max=100, if_=bg_is("frosty")),
                C("bg_randomize", "New colors on each visit", "toggle", if_=bg_is("frosty")),
                C("bg_sinewave_colors", "Wave colors", "ts_colors", max_items=4, if_=bg_is("sinewave")),
                C("bg_video_src", "Video", "ts_media", accept="video", if_=bg_is("video")),
                C("bg_video_speed", "Speed (%)", "number", min=25, max=400, step=5, if_=bg_is("video")),
                C(
                    "bg_dynamic_key",
                    "Animated background",
                    "ts_dynbg",
                    config="bg_dynbg_config_json",
                    if_=bg_is("dynamic"),
                ),
                hidden("bg_dynbg_config_json"),
            ],
        ),
        S(
            "particles",
            "Particles",
            [
                C("particle_enabled", "Particles", "toggle"),
                C(
                    "particle_effect",
                    "Effect",
                    "select",
                    options=PARTICLES,
                    if_={"path": "%%CURRENTPATH%%.particle_enabled", "op": "set"},
                ),
                C("particle_speed", "Speed (%)", "number", min=10, max=300, step=10),
                C("particle_size", "Size (%)", "number", min=10, max=300, step=10),
                C("particle_opacity", "Opacity", "number", min=0, max=100),
                hidden("particle_opacity_dark"),
                *color("particle_color", "Color", dark=False),
                hidden("particle_color_dark"),
            ],
        ),
    ],
    blank={
        "heading": "New hero",
        "subheading": "",
        "eyebrow": "",
        "tagline_enabled": True,
        "heading_font": "fraunces",
        "heading_size_pct": 100,
        "heading_grad_start": "#0f172a",
        "heading_grad_end": "#374151",
        "subheading_font": "inter",
        "subheading_size_pct": 100,
        "subheading_color": "#475569",
        "text_dynamic": False,
        "height_vh_desktop": 0,
        "height_vh_mobile": 0,
        "bg_style": "solid",
        "bg_color": "",
        "bg_color_2": "",
        "bg_gradient_angle": 180,
        "bg_image_src": "",
        "bg_image_mode": "cover",
        "bg_image_scale": 100,
        "bg_hue": 225,
        "bg_hue_2": 170,
        "bg_blur": 80,
        "bg_opacity": 45,
        "bg_randomize": False,
        "bg_sinewave_colors": ["#16c2ba", "#1883d5", "#5a1ce5", "#0a3eb5"],
        "bg_video_src": "",
        "bg_video_speed": 100,
        "bg_dynamic_key": "",
        "bg_dynbg_config_json": "",
        "particle_enabled": False,
        "particle_effect": "stars",
        "particle_speed": 100,
        "particle_size": 100,
        "buttons": [],
    },
)

LIST_ANIM = [
    C("animation", "Animation", "buttonbar", options=ANIMATIONS),
    C("stagger_ms", "Delay between items (ms)", "number", min=0, max=500, step=10),
]
element(
    "meetings",
    "Meetings list",
    "calendar-clock",
    "ts_site",
    content=[
        S(
            "text",
            "Text",
            [
                C("heading", "Heading", "text"),
                C("intro", "Introduction", "text"),
                C("empty_message", "When there are none", "text"),
            ],
        ),
        S(
            "meetings",
            "Meetings",
            [
                C(
                    "filter",
                    "Which meetings",
                    "select",
                    options=opts(
                        ("today_all", "Everything today"),
                        ("upcoming_today", "Today's upcoming (drops past)"),
                        ("next_24h", "Next 24 hours"),
                        ("next_7_days", "Next 7 days"),
                        ("this_week", "This calendar week (Mon to Sun)"),
                        ("all", "All meetings (next occurrence)"),
                    ),
                ),
                C("max_count", "How many", "number", min=0, step=1),
                C("group_by_day", "Group by day", "toggle"),
                C("show_type_chip", "Show the type", "toggle", on_when_unset=True),
                C("show_schedule", "Show the schedule", "toggle", on_when_unset=True),
                C("show_first_n", "Times shown before More", "number", min=1, step=1),
            ],
        ),
    ],
    design=[S("motion", "Motion", copy.deepcopy(LIST_ANIM))],
    blank={
        "heading": "Upcoming Meetings",
        "intro": "A quick look at what's on the schedule.",
        "filter": "upcoming_today",
        "max_count": 6,
        "group_by_day": False,
        "show_type_chip": True,
        "show_schedule": True,
        "show_first_n": 3,
        "empty_message": "No meetings scheduled — check back soon.",
        "animation": "fade",
        "stagger_ms": 60,
    },
)

element(
    "events",
    "Upcoming events",
    "calendar",
    "ts_site",
    content=[
        S(
            "text",
            "Text",
            [
                C("heading", "Heading", "text"),
                C("intro", "Introduction", "text"),
                C("empty_message", "When there are none", "text"),
            ],
        ),
        S(
            "events",
            "Events",
            [
                C("max_count", "How many", "number", min=0, step=1),
                C("show_image", "Show the image", "toggle", on_when_unset=True),
                C("show_summary", "Show the summary", "toggle", on_when_unset=True),
                C("show_location", "Show the location", "toggle", on_when_unset=True),
            ],
        ),
    ],
    design=[S("motion", "Motion", copy.deepcopy(LIST_ANIM))],
    blank={
        "heading": "Upcoming Events",
        "intro": "",
        "max_count": 6,
        "empty_message": "No upcoming events — check back soon.",
        "animation": "fade",
        "stagger_ms": 60,
        "show_image": True,
        "show_summary": True,
        "show_location": True,
    },
)

FEATURE_FIELDS = [
    C("title", "Title", "text"),
    C("body", "Text", "textarea", rows=4),
    C("icon", "Icon", "ts_icon"),
    *color("icon_color", "Icon color", dark=False),
    C("icon_size", "Icon size (px)", "text"),
    C("href", "Link", "text"),
    C("open_in_new_tab", "Open in a new tab", "toggle"),
    C("button_label", "Button text", "text"),
    C("button_style", "Button style", "select", options=opts(("primary", "Primary"), ("ghost", "Ghost"))),
]
element(
    "features",
    "Features",
    "layout-grid",
    "ts_site",
    content=[
        S("text", "Text", [C("heading", "Heading", "text"), C("subheading", "Subheading", "text")]),
        S(
            "cards",
            "Cards",
            [
                C(
                    "items",
                    "Cards",
                    "repeater",
                    fields=FEATURE_FIELDS,
                    item_label="{title}",
                    button_name="Add a card",
                )
            ],
        ),
        S(
            "cta",
            "Button below",
            [
                C("cta_label", "Text", "text"),
                C("cta_url", "Link", "text"),
                C(
                    "cta_style",
                    "Style",
                    "buttonbar",
                    options=opts(("primary", "Primary"), ("ghost", "Ghost")),
                ),
                C("cta_new_tab", "Open in a new tab", "toggle"),
            ],
        ),
    ],
    blank={
        "heading": "What we offer",
        "subheading": "Everything a fellowship needs to stay connected and welcoming.",
        "items": [],
    },
)

element(
    "faq",
    "FAQ",
    "circle-help",
    "ts_site",
    content=[
        S("text", "Text", [C("heading", "Heading", "text"), C("subheading", "Subheading", "text")]),
        S(
            "questions",
            "Questions",
            [
                C(
                    "items",
                    "Questions",
                    "repeater",
                    item_label="{question}",
                    button_name="Add a question",
                    fields=[
                        C("question", "Question", "text"),
                        C("answer", "Answer", "textarea", rows=4),
                        C("icon", "Icon", "ts_icon"),
                        C("icon_size", "Icon size (px)", "text"),
                    ],
                )
            ],
        ),
    ],
    design=[
        S(
            "layout",
            "Layout",
            [
                C("columns", "Columns", "buttonbar", options=opts(("1", "1"), ("2", "2"))),
                C(
                    "width_mode",
                    "Width",
                    "buttonbar",
                    options=opts(("", "Default"), ("full", "Full"), ("boxed", "Boxed")),
                ),
                C("pad_x", "Side padding (px)", "number", min=0, step=1),
            ],
        )
    ],
    blank={"heading": "", "subheading": "", "items": []},
)

# Structure: a page's sections and a grid container's cells. Neither is
# added from the Add panel: a block put at the top of the page gets a
# section of its own when the page renders (as it always did), and cells
# come with the two- and three-panel rows.
element(
    "section",
    "Section",
    "rows-3",
    "ts_layout",
    container=True,
    hidden=True,
    parent=["root"],
    content=[
        S(
            "section",
            "Section",
            [
                C(
                    "note",
                    "A group of blocks on the page. Its blocks render together, "
                    "with the page's section spacing around them.",
                    "alert",
                )
            ],
        )
    ],
)
element(
    "cell",
    "Column",
    "columns-2",
    "ts_layout",
    container=True,
    hidden=True,
    parent=["ts_container", "div"],
    content=[S("cell", "Column", [C("note", "A column of the grid container above it.", "alert")])],
)


# ———— Per-device values ————
# The same rules the page builder has always used (static/js/responsive.js):
# what a block says, links to or lists is one value for every device; its
# look may differ on a tablet or a phone.

SHARED = {
    "responsive",
    "blocks",
    "cell_lengths",
    "id",
    "label",
    "text",
    "md",
    "html",
    "code",
    "title",
    "subtitle",
    "heading",
    "subheading",
    "eyebrow",
    "intro",
    "caption",
    "alt",
    "name",
    "items",
    "item_ids",
    "buttons",
    "empty_message",
    "url",
    "href",
    "src",
    "poster",
    "new_tab",
    "lang",
    "text_dynamic",
    "tagline_enabled",
    "category_id",
    "library_id",
    "officer_id",
    "tag_id",
    "filter",
    "sort",
    "max_count",
    "max_items",
    "max_level",
    "show_first_n",
    "show_email",
    "show_name",
    "show_phone",
    "show_role",
    "level",
    "ordered",
    "display",
    "display_style",
    "bullet_style",
    "style",
    "variant",
    "card_style",
    "mode",
    "renderer",
    "animation",
    "playback",
    "autoplay",
    "loop",
    "speed",
    "sticky",
    "particle_effect",
    "stagger_ms",
    "tagline",
    "cta_style",
    "group_by_day",
}
SHARED_RE = re.compile(
    r"^(bg_|sinewave_|particle_|show_|hide_)|_(id|ids|url|src|text|md|html|title|caption|label|items|new_tab)$"
)

# Fields a phone value is kept in, as the page has always drawn them.
PHONE_ALIASES = {
    "container": {
        "direction": "mobile_direction",
        "padding_top": "padding_mobile_top",
        "padding_right": "padding_mobile_right",
        "padding_bottom": "padding_mobile_bottom",
        "padding_left": "padding_mobile_left",
    },
    "hero": {"height_vh_desktop": "height_vh_mobile"},
}


def is_shared(key: str) -> bool:
    return key in SHARED or bool(SHARED_RE.search(key))


# ———— Where each field lives ————


@cache
def paths_of(block_type: str) -> dict:
    """Each field of a block type by the path of its control
    ("design.typography.font_size"), repeaters holding their whole list."""
    spec = TYPES.get(block_type)
    if not spec:
        return {}
    out = {}

    def walk(nodes, base):
        for n in nodes:
            path = f"{base}.{n['key']}"
            if n.get("type") == "section":
                walk(n.get("children") or [], path)
            elif n.get("type") != "alert":
                out.setdefault(n["key"], path)

    walk(spec["content"], "content")
    walk(spec["design"], "design")
    return out

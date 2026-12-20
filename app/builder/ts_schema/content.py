# SPDX-License-Identifier: AGPL-3.0-or-later
"""The content elements: text, media, officers, the library, the blog
list, code, callouts, lists, dividers, the wiki sidebar, icons and
buttons. Importing this module registers them in ``TYPES``, in this order."""

from __future__ import annotations

import copy

from .controls import ALIGN, SHADOWS, TYPO_BLANK, C, S, color, element, opts, typography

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

# SPDX-License-Identifier: AGPL-3.0-or-later
"""The section elements: the container, the hero, the meetings and events
lists, features, the FAQ, and the section and column wrappers. Importing
this module registers them in ``TYPES``, after the content elements."""

from __future__ import annotations

import copy

from .controls import ANIMATIONS, CONT_SHADOWS, C, S, color, element, hidden, opts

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

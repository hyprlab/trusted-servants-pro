# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Design panels of the Marathon website's elements (marathon_parts.py).
Their CSS is in mx_<name>.css and the shared _marathon.css. Every control is
empty at first: the element then looks as the website's theme draws it."""


def _control(key, label, type_="unit", **more):
    return {"key": key, "label": label, "type": type_, "layout": "inline", "responsive": True, **more}


def _color(key, label, **more):
    return _control(key, label, "color", **more)


def _section(key, label, children):
    return {"key": key, "label": label, "type": "section", "children": children}


def _preset(key, label, preset):
    return {"key": key, "label": label, "type": "section", "ui": "popout", "preset": preset}


def _bar(key, label, options):
    choices = [{"value": v, "label": text, "icon": icon} for v, text, icon in options]
    return _control(key, label, "buttonbar", options=choices)


SIDES = [
    ("left", "Left", "align-left"),
    ("center", "Center", "align-center"),
    ("right", "Right", "align-right"),
]
HEIGHTS = [
    ("start", "Top", "arrow-up-to-line"),
    ("center", "Middle", "fold-vertical"),
    ("end", "Bottom", "arrow-down-to-line"),
]

BACKGROUND = _preset("background", "Background", "background")
COLORS = _section(
    "colors",
    "Colors",
    [
        _color("text", "Text"),
        _color("accent", "Accent"),
        _color("accent_text", "Text on the accent"),
        _color("link", "Links"),
    ],
)
HEADING = _preset("heading", "Heading", "typography_with_align")
TEXT = _preset("text", "Text", "typography_with_align")
SPACING = _section(
    "spacing",
    "Spacing",
    [
        _control("padding_top", "Padding top"),
        _control("padding_bottom", "Padding bottom"),
        _control("margin_top", "Margin top"),
        _control("margin_bottom", "Margin bottom"),
    ],
)
BUTTONS = _section(
    "buttons",
    "Buttons",
    [
        _color("background", "Background"),
        _color("text", "Text"),
        _color("background2", "Second, background"),
        _color("text2", "Second, text"),
        _control("radius", "Corners"),
        _preset("typography", "Typography", "typography"),
    ],
)
SEARCH = _section(
    "search",
    "Search box",
    [
        _color("background", "Background"),
        _color("text", "Text"),
        _color("button", "Button"),
        _color("button_text", "Button text"),
        _control("radius", "Corners"),
        _control("width", "Width"),
    ],
)
ICONS = _section(
    "icons",
    "Icons",
    [
        _color("color", "Color"),
        _color("background", "Background"),
        _control("size", "Size"),
        _control("radius", "Corners"),
    ],
)
WIDTH = _section("size", "Size", [_control("width", "Content width")])


def _boxes(label, *, columns=False):
    """The things in a section: cards, tiles, steps, answers."""
    grid = [_control("columns", "Columns", "number", min=1, max=6)] if columns else []
    return _section(
        "cards",
        label,
        [
            *grid,
            _control("gap", "Gap"),
            _color("background", "Background"),
            _color("text", "Text"),
            _preset("title", "Title", "typography"),
            _control("padding", "Padding"),
            _preset("borders", "Border and corners", "borders"),
        ],
    )


HERO = [
    BACKGROUND,
    _section(
        "layout",
        "Layout",
        [
            _control("height", "Height"),
            _control("width", "Content width"),
            _bar("align", "Alignment", SIDES),
            _bar("place", "Position", HEIGHTS),
        ],
    ),
    COLORS,
    HEADING,
    _section("faded", "Slanted words", [_color("color", "Color"), _control("opacity", "Opacity", "number")]),
    _preset("eyebrow", "Small line above", "typography"),
    TEXT,
    SEARCH,
    BUTTONS,
    _section(
        "types",
        "Fellowship types",
        [_color("background", "Background"), _color("text", "Text"), _control("radius", "Corners")],
    ),
    _section(
        "tiles",
        "Picture",
        [_control("radius", "Tile corners"), _control("opacity", "Opacity", "number")],
    ),
    SPACING,
]
_SECTION = [BACKGROUND, WIDTH, COLORS, HEADING, TEXT]

DESIGN = {
    "mx_hero": HERO,
    "mx_title": [BACKGROUND, COLORS, HEADING, TEXT, WIDTH, SPACING],
    "mx_live": [*_SECTION, _boxes("Meetings"), SPACING],
    "mx_featured": [*_SECTION, _boxes("Cards", columns=True), SPACING],
    "mx_daily": [*_SECTION, _boxes("Marathons"), SPACING],
    "mx_list": [*_SECTION, _boxes("Marathons", columns=True), SPACING],
    "mx_calendar": [*_SECTION, _boxes("Calendar"), SPACING],
    "mx_fellowships": [*_SECTION, _boxes("Types", columns=True), SPACING],
    "mx_text": [*_SECTION, BUTTONS, SPACING],
    "mx_steps": [*_SECTION, _boxes("Steps", columns=True), SPACING],
    "mx_points": [*_SECTION, _boxes("Points", columns=True), ICONS, SPACING],
    "mx_person": [
        *_SECTION,
        _section("photo", "Photo", [_control("size", "Size"), _color("ring", "Ring")]),
        SPACING,
    ],
    "mx_faq": [*_SECTION, _boxes("Questions", columns=True), SPACING],
    "mx_cta": [BACKGROUND, WIDTH, COLORS, HEADING, TEXT, BUTTONS, _boxes("Panel"), SPACING],
    "mx_join": [*_SECTION, BUTTONS, _boxes("Panel"), SPACING],
}

"""Advanced Accordion and Accordion Content: Breakdance's Advanced Accordion,
whose items are Accordion Content children (a title and any elements).
Its design is the accordion design (_accordion.css); the items open with
static/site/components/accordion.js."""

from .. import tree as T

_FALLS = (
    "McWay Falls is an 80-foot-tall waterfall on the coast of Big Sur in central California that flows "
    "year-round from McWay Creek in Julia Pfeiffer Burns State Park, about 37 miles south of Carmel, into the "
    "Pacific Ocean. During high tide, it is a tidefall, a waterfall that empties directly into the ocean"
)
_IMAGE = (
    "https://images.unsplash.com/photo-1510414842594-a61c69b5ae57?ixlib=rb-1.2.1&auto=format&fit=crop"
    "&w=2340&q=80"
)
_RICH = (
    "<h2>Rich Text</h2><p>This is my rich text.</p><h3>I am a subheading</h3><p>This is <strong>more</strong> "
    "rich text.</p><ul><li><p>I am a list</p></li><li><p>Lists are cool</p></li></ul>"
)


def _item(title, props=None, children=None):
    p = {"content": {"content": {"title": title}}}
    if props:
        p = T.merge(p, props)
    return {"type": "accordion_item", "props": p, "children": children or []}


_CHEVRON = {"name": "lucide:chevron-right", "svg": '<path d="m9 18 6-6-6-6"/>', "kind": "stroke"}
_PLUS = {"name": "lucide:plus", "svg": '<path d="M5 12h14"/><path d="M12 5v14"/>', "kind": "stroke"}
_MINUS = {"name": "lucide:minus", "svg": '<path d="M5 12h14"/>', "kind": "stroke"}

ELEMENTS = [
    {
        "type": "accordion",
        "v": 2,
        "label": "Advanced Accordion",
        "category": "advanced",
        "icon": "list-collapse",
        "container": True,
        "children": ["accordion_item"],
        "uses_items": True,
        "default_children": [
            _item(
                "Content",
                {
                    "design": {
                        "container": {
                            "background": "#E6F2FF",
                            "padding": {
                                "padding": {
                                    "@base": {
                                        "top": "16px",
                                        "right": "16px",
                                        "bottom": "16px",
                                        "left": "16px",
                                    }
                                }
                            },
                        },
                        "layout_v2": {"layout": "vertical", "v_gap": {"@base": "16px"}},
                    }
                },
                [
                    {"type": "heading", "props": {"content": {"content": {"text": "McWay Falls"}}}},
                    {"type": "text", "props": {"content": {"content": {"text": _FALLS}}}},
                    {
                        "type": "image",
                        "props": {"content": {"content": {"image": {"url": _IMAGE, "alt": ""}}}},
                    },
                ],
            ),
            _item(
                "Video",
                None,
                [
                    {
                        "type": "video",
                        "props": {
                            "content": {
                                "video": {
                                    "video": {
                                        "url": "https://www.youtube.com/watch?v=EngW7tLk6R8",
                                        "provider": "youtube",
                                    }
                                }
                            }
                        },
                    }
                ],
            ),
            _item("Text", None, [{"type": "rich_text", "props": {"content": {"content": {"text": _RICH}}}}]),
            _item(
                "Testimonial",
                {"design": {"layout_v2": {"layout": "vertical", "v_align": {"@base": "center"}}}},
                [{"type": "testimonial"}],
            ),
        ],
        "fixtures": "FIXTURES",
    },
    {
        "type": "accordion_item",
        "v": 2,
        "label": "Accordion Content",
        "category": "advanced",
        "icon": "chevrons-up-down",
        "container": True,
        "parent": ["accordion"],
        "hidden": True,
        "inline": {"key": "content.content.title", "mode": "plain", "selector": ".hw-accordion__title"},
        "fixtures": [
            {
                "props": {
                    "content": {"content": {"title": 'Q & "A"', "title_tag": "h2"}},
                    "design": {
                        "container": {
                            "background": "#fafafa",
                            "padding": {"padding": {"top": "10px", "bottom": "12px"}},
                        },
                        "layout_v2": {
                            "layout": "horizontal",
                            "h_align": "center",
                            "h_gap": {"@base": "12px", "@phone_portrait": "6px"},
                            "h_vertical_at": "phone_landscape",
                        },
                        "text_colors": {
                            "headings": "#111",
                            "text": "#444",
                            "link": "#06c",
                            "link_hover": "#039",
                            "brand": "#f60",
                        },
                    },
                },
                "children": [],
            },
            {
                "props": {
                    "content": {"content": {"title": "", "title_tag": "script"}},
                    "design": {"layout": {"align": "right", "vertical_align": "center", "gap": "4px"}},
                },
                "children": [],
            },
        ],
    },
]

ELEMENTS[0]["fixtures"] = [
    {
        "props": {
            "content": {"content": {"accordion": True, "first_item_opened": True, "faq_schema": True}},
            "design": {
                "container": {
                    "background": "#fff",
                    "width": {"@base": "800px", "@phone_portrait": "100%"},
                    "padding": {"padding": {"top": "8px", "bottom": "8px"}},
                },
                "item": {
                    "style": "pills",
                    "icon": {
                        "position": "left",
                        "icon": _PLUS,
                        "active_icon": _MINUS,
                        "size": {"@base": "20px", "@phone_portrait": "16px"},
                        "color": "#999",
                        "active_color": "#06c",
                    },
                    "background": "#f5f5f5",
                    "background_hover": "#eee",
                    "padding": {
                        "padding": {"top": "14px", "right": "20px", "bottom": "14px", "left": "20px"}
                    },
                    "borders": {
                        "radius": {"all": "12px"},
                        "border": {"all": {"width": "1px", "style": "solid", "color": "#ddd"}},
                        "shadow": [{"x": 0, "y": 2, "blur": 4, "color": "#0001"}],
                    },
                    "typography": {
                        "color": "#222",
                        "color_hover": "#06c",
                        "text_align": "left",
                        "typography": {"size": "18px", "weight": "600"},
                    },
                    "active": {"text_color": "#06c", "background": "#e8f0ff"},
                    "transition_duration": "250ms",
                },
                "spacing": {
                    "between_items": {"@base": "12px"},
                    "below_item": "8px",
                    "container": {"margin_top": "20px", "margin_bottom": "20px"},
                },
            },
        },
        "children": [
            _item(
                "Is it </script> safe & sound?",
                None,
                [{"type": "text", "props": {"text": "Yes &amp; <em>no</em> &lt;b&gt;"}}],
            ),
            _item("Two"),
        ],
    },
    {
        "props": {
            "design": {
                "item": {
                    "style": "bordered",
                    "icon": {"icon": _CHEVRON},
                    "bordered": {
                        "border_color": "#ccc",
                        "border_width": "1px",
                        "border_radius": "4px",
                        "bottom_only": True,
                    },
                }
            }
        },
        "children": [_item("One")],
    },
    {"props": {"design": {"item": {"icon": {"icon": {"url": "/media/i.svg"}}}}}, "children": []},
]


# ———— Documents saved before Hyprweb took Breakdance's settings ————

_OLD_DEFAULTS = {
    "open_first": True,
    "multiple": False,
    "icon_style": "chevron",
    "icon_position": "right",
    "faq_schema": False,
    "item_border": {"bottom": "1px", "style": "solid", "color": "var(--hw-color-border)"},
    "header_padding": {"top": "18px", "bottom": "18px"},
    "title_typography": {"size": "1.125rem", "weight": "600", "line_height": "1.4"},
    "title_color": "var(--hw-color-heading)",
    "title_color:hover": "var(--hw-color-primary)",
    "open_title_color": "var(--hw-color-primary)",
    "icon_color": "var(--hw-color-muted)",
}


def _flat(v):
    return v.get("@base") if T._responsive(v) else v


def _color_of(bg):
    bg = _flat(bg)
    return bg.get("color") if isinstance(bg, dict) else bg


def UPGRADE(p: dict) -> dict:
    """Accordions saved before Hyprweb took Breakdance's settings."""
    p = {**_OLD_DEFAULTS, **p}
    out: dict = {}

    def put(path, v):
        if v not in (None, "", {}, []):
            T.set_path(out, path, v)

    put("content.content.first_item_opened", bool(p.pop("open_first", None)))
    put("content.content.accordion", not p.pop("multiple", None))
    put("content.content.faq_schema", bool(p.pop("faq_schema", None)))
    p.pop("title_tag", None)
    i = "design.item."
    style = p.pop("icon_style", None)
    if style == "plus":
        put(i + "icon.icon", _PLUS)
        put(i + "icon.active_icon", _MINUS)
    elif style == "chevron":
        put(i + "icon.icon", _CHEVRON)
    put(i + "icon.position", p.pop("icon_position", None))
    put(i + "icon.size", p.pop("icon_size", None))
    put(i + "icon.color", p.pop("icon_color", None))
    put(i + "icon.active_color", p.pop("open_icon_color", None))
    put("design.spacing.between_items", p.pop("item_gap", None))
    border = _flat(p.pop("item_border", None))
    radius = _flat(p.pop("item_radius", None))
    sides = [
        s
        for s in ("top", "right", "bottom", "left")
        if isinstance(border, dict) and border.get(s) not in (None, "", "0", 0, "0px")
    ]
    if sides == ["bottom"]:
        put(i + "style", "bordered")
        put(i + "bordered.bottom_only", True)
        put(i + "bordered.border_width", border.get("bottom"))
        put(i + "bordered.border_color", border.get("color"))
    elif sides:
        put(i + "style", "pills")
        put(
            i + "borders.border",
            {
                "all": {
                    "width": border.get(sides[0]),
                    "style": border.get("style") or "solid",
                    **({"color": border["color"]} if border.get("color") else {}),
                }
            },
        )
        put(i + "borders.radius", radius if radius not in (None, "") else "0px")
    else:
        put(i + "style", "pills")
        put(i + "borders.radius", radius if radius not in (None, "") else "0px")
    put(
        i + "background",
        _color_of(p.pop("item_background", None)) or _color_of(p.pop("header_background", None)),
    )
    put(i + "active.background", _color_of(p.pop("open_header_background", None)))
    put(i + "padding.padding", p.pop("header_padding", None))
    put(i + "typography.typography", p.pop("title_typography", None))
    put(i + "typography.color", p.pop("title_color", None))
    put(i + "typography.color_hover", p.pop("title_color:hover", None))
    put(i + "active.text_color", p.pop("open_title_color", None))
    for k in (
        "header_background",
        "open_icon_color",
        "body_padding",
        "body_background",
        "body_color",
        "header_background:hover",
    ):
        p.pop(k, None)
    p = T.upgrade_common(p)
    if p.get("settings"):
        out = T.merge(out, {"settings": p.pop("settings")})
    return out


def _upgrade_item(p: dict) -> dict:
    """An item saved before: its title, and its gap as a vertical layout's."""
    p = dict(p)
    out: dict = {}
    if p.get("title") not in (None, ""):
        T.set_path(out, "content.content.title", p["title"])
    p.pop("title", None)
    p.pop("open", None)
    gap = p.pop("content_gap", None)
    T.set_path(out, "design.layout_v2.layout", "vertical")
    if gap not in (None, ""):
        T.set_path(out, "design.layout_v2.v_gap", gap)
    p = T.upgrade_common(p)
    if p.get("settings"):
        out = T.merge(out, {"settings": p.pop("settings")})
    return out


UPGRADERS = {"accordion_item": _upgrade_item}

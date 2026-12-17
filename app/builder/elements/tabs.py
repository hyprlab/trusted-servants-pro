"""Advanced Tabs and Tab Content: Breakdance's Advanced Tabs, a list of tab
titles (a repeater) over Tab Content children, one per tab. The tab list
is the tabs atom (_tabs.html, _tabs.css); static/site/components/tabs.js
opens the tabs."""

from .. import tree as T


def _text(t):
    return {"type": "text", "props": {"content": {"content": {"text": t}}}}


_IMAGE = (
    "https://images.unsplash.com/photo-1510414842594-a61c69b5ae57?ixlib=rb-1.2.1&auto=format&fit=crop"
    "&w=2340&q=80"
)
_FALLS = (
    "McWay Falls is an 80-foot-tall waterfall on the coast of Big Sur in central California that flows "
    "year-round from McWay Creek in Julia Pfeiffer Burns State Park, about 37 miles south of Carmel, into the "
    "Pacific Ocean. During high tide, it is a tidefall, a waterfall that empties directly into the ocean"
)

ELEMENTS = [
    {
        "type": "tabs",
        "v": 2,
        "label": "Advanced Tabs",
        "category": "advanced",
        "icon": "panel-top",
        "container": True,
        "children": ["tab"],
        "uses_items": True,
        "default_children": [
            {
                "type": "tab",
                "props": {
                    "design": {
                        "container": {
                            "background": "#E5F5FF",
                            "padding": {
                                "padding": {
                                    "@base": {
                                        "top": "20px",
                                        "right": "20px",
                                        "bottom": "20px",
                                        "left": "20px",
                                    }
                                }
                            },
                            "borders": {"radius": {"@base": {"all": "16px"}}},
                        },
                        "layout_v2": {"layout": "vertical", "v_gap": {"@base": "24px"}},
                    }
                },
                "children": [
                    {"type": "heading", "props": {"content": {"content": {"text": "McWay Falls"}}}},
                    _text(_FALLS),
                    {
                        "type": "image",
                        "props": {"content": {"content": {"image": {"url": _IMAGE, "alt": ""}}}},
                    },
                ],
            },
            {
                "type": "tab",
                "props": {},
                "children": [
                    {
                        "type": "video",
                        "props": {
                            "content": {
                                "video": {
                                    "video": {
                                        "url": "https://www.youtube.com/watch?v=M32nAlCFLyU",
                                        "provider": "youtube",
                                    }
                                }
                            }
                        },
                    }
                ],
            },
            {"type": "tab", "props": {}, "children": [{"type": "faq"}]},
            {
                "type": "tab",
                "props": {},
                "children": [
                    {
                        "type": "heading",
                        "props": {
                            "content": {"content": {"text": "Tab Content", "tags": "h3"}},
                            "design": {"spacing": {"margin_bottom": {"@base": "16px"}}},
                        },
                    },
                    _text("This is a basic text element."),
                ],
            },
        ],
        "fixtures": "FIXTURES",
    },
    {
        "type": "tab",
        "v": 2,
        "label": "Tab Content",
        "category": "advanced",
        "icon": "rectangle-horizontal",
        "container": True,
        "parent": ["tabs"],
        "hidden": True,
    },
]

_TABS_DESIGN = {
    "vertical": True,
    "tabs_width": {"@base": "240px", "@tablet_portrait": "180px"},
    "horizontal_at": "tablet_portrait",
    "style": "pills",
    "position_vertical": "right",
    "space_between": "12px",
    "space_after": {"@base": "30px", "@phone_portrait": "12px"},
    "pill_radius": "999px",
    "text": {
        "typography": {
            "color": "#555",
            "text_align": "center",
            "typography": {"size": "15px", "weight": "600"},
        },
        "hover": "#000",
        "active": "#fff",
    },
    "background": {"inactive": "#eee", "hover": "#ddd", "active": "#123456"},
    "padding": {"vertical": "10px", "horizontal": "18px"},
    "icon": {"size": "18px", "nudge": {"nudge_x": "2px", "nudge_y": "-1px"}, "after_icon": "6px"},
    "responsive": {
        "show_as_dropdown": True,
        "visible_at": "phone_portrait",
        "dropdown_styles": {
            "background": "#fafafa",
            "borders": {
                "radius": {"all": "6px"},
                "border": {"all": {"width": "1px", "style": "solid", "color": "#ccc"}},
            },
            "padding": {"padding": {"top": "8px", "bottom": "8px"}},
            "typography": {"color": "#222"},
        },
    },
    "transition_effect": "250ms",
}
_TAB_KIDS = [
    {
        "type": "tab",
        "props": {
            "design": {
                "container": {
                    "background": "#f0f0f0",
                    "padding": {"padding": {"top": "10px", "left": "12px"}},
                    "borders": {"radius": "8px", "shadow": [{"x": 0, "y": 2, "blur": 6, "color": "#0002"}]},
                },
                "layout_v2": {
                    "layout": "horizontal",
                    "h_align": "space-between",
                    "h_gap": "10px",
                    "h_vertical_at": "phone_landscape",
                    "h_alignment_when_vertical": "center",
                },
                "text_colors": {
                    "headings": "#111",
                    "text": "#333",
                    "link": "#00f",
                    "link_hover": "#f00",
                    "brand": "#0a0",
                },
            }
        },
        "children": [_text("One")],
    },
    {
        "type": "tab",
        "props": {
            "design": {
                "layout": {"align": "center", "gap": "8px", "horizontal": {"vertical_at": "phone_portrait"}},
                "layout_v2": {
                    "layout": "grid",
                    "g_items_per_row": {"@base": 3, "@phone_portrait": 1},
                    "g_space_between_items": "14px",
                    "advanced": {"item_vertical_alignment": "center", "use_original_item_dimensions": True},
                },
            }
        },
        "children": [],
    },
    {
        "type": "tab",
        "props": {
            "design": {
                "layout_v2": {
                    "layout": "advanced",
                    "a_display": "grid",
                    "a_g_grid_template": "auto / 1fr 2fr",
                    "a_g_gap": "4px",
                    "a_g_grid_auto_flow": "row dense",
                }
            }
        },
        "children": [],
    },
]
ELEMENTS[0]["fixtures"] = [
    {
        "props": {
            "content": {
                "content": {
                    "tabs": [
                        {
                            "title": "Plans & prices",
                            "icon": {"svg": '<path d="M5 12h14"/>', "kind": "stroke"},
                        },
                        {"title": ""},
                        {"title": "Third"},
                    ],
                    "active_tab": 2,
                    "open_on_hover": True,
                }
            },
            "design": {
                "tabs": _TABS_DESIGN,
                "size": {"width": {"@base": "900px", "@phone_portrait": "100%"}, "min_height": "300px"},
                "spacing": {"wrapper": {"margin_top": "20px", "margin_bottom": {"@base": "40px"}}},
            },
        },
        "children": _TAB_KIDS,
    },
    {
        "props": {
            "content": {"content": {"tabs": [{"title": "A"}, {"title": "B"}], "active_tab": 9}},
            "design": {
                "tabs": {
                    "style": "bar",
                    "position": "inherit",
                    "bar": {
                        "separator": "#ddd",
                        "radius": "12px",
                        "shadow": [{"x": 0, "y": 1, "blur": 3, "color": "#0003"}],
                    },
                    "underline": {"active": "#f00", "hover": "#0f0", "width": "3px", "radius": "2px"},
                    "responsive": {"show_affordance": True, "affordance_color": "#fff"},
                }
            },
        },
        "children": [{"type": "tab", "props": {}, "children": []}],
    },
    {
        "props": {
            "design": {
                "tabs": {
                    "style": "tabs",
                    "separator": {"color": "#e00", "width": "2px"},
                    "underline": {"width": "4px"},
                    "text": {"active": "#123"},
                }
            }
        },
        "children": [
            {"type": "tab", "props": {"content": {"content": {"title": "Old title"}}}, "children": []},
            {"type": "tab", "props": {}, "children": []},
        ],
    },
    {"props": {}, "children": []},
]


# ———— Documents saved before Hyprweb took Breakdance's settings ————

_OLD_DEFAULTS = {
    "active": 1,
    "layout": "horizontal",
    "tab_align": "start",
    "tab_typography": {"weight": "600"},
    "tab_color": "var(--hw-color-muted)",
    "tab_color:hover": "var(--hw-color-heading)",
    "tab_padding": {"top": "12px", "right": "20px", "bottom": "12px", "left": "20px"},
    "tab_border": {"bottom": "2px", "style": "solid", "color": "transparent"},
    "nav_border": {"bottom": "1px", "style": "solid", "color": "var(--hw-color-border)"},
    "active_color": "var(--hw-color-primary)",
    "active_border_color": "var(--hw-color-primary)",
    "panel_spacing": "24px",
}
_POSITION = {"start": "flex-start", "center": "center", "end": "flex-end", "stretch": "inherit"}


def _flat(v):
    """A value set per breakpoint, as its desktop value."""
    return v.get("@base") if T._responsive(v) else v


def _first_smaller(v, base_value):
    """The first breakpoint where a responsive value stops being base_value."""
    if not T._responsive(v):
        return None
    from ..breakpoints import IDS

    for bp in IDS[1:]:
        x = v.get("@" + bp)
        if x not in (None, "") and x != base_value:
            return bp
    return None


def _color_of(bg):
    bg = _flat(bg)
    if isinstance(bg, dict):
        return bg.get("color")
    return bg


def UPGRADE(p: dict) -> dict:
    """Tabs saved before Hyprweb took Breakdance's settings. Their titles
    sat on each tab, where the template still finds them until the Tabs
    list is filled in."""
    p = {**_OLD_DEFAULTS, **p}
    out: dict = {}

    def put(path, v):
        if v not in (None, "", {}, []):
            T.set_path(out, path, v)

    d = "design.tabs."
    put("content.content.active_tab", p.pop("active", None))
    layout = p.pop("layout", None)
    if _flat(layout) == "vertical":
        put(d + "vertical", True)
        put(d + "horizontal_at", _first_smaller(layout, "vertical") or "")
    align = p.pop("tab_align", None)
    put(d + "position", _POSITION.get(_flat(align) or "start", "flex-start"))
    put(d + "space_between", p.pop("tab_spacing", None))
    put(d + "space_after", p.pop("panel_spacing", None))
    put(d + "tabs_width", p.pop("nav_width", None))
    put(d + "text.typography.typography", p.pop("tab_typography", None))
    put(d + "text.typography.color", p.pop("tab_color", None))
    put(d + "text.hover", p.pop("tab_color:hover", None))
    put(d + "text.active", p.pop("active_color", None))
    put(d + "background.inactive", _color_of(p.pop("tab_background", None)))
    put(d + "background.active", _color_of(p.pop("active_background", None)))
    radius = p.pop("tab_radius", None)
    pad = _flat(p.pop("tab_padding", None))
    if isinstance(pad, dict):
        put(d + "padding.vertical", pad.get("top"))
        put(d + "padding.horizontal", pad.get("left"))
    put(d + "icon.size", p.pop("tab_icon_size", None))
    tab_border = _flat(p.pop("tab_border", None)) or {}
    nav_border = _flat(p.pop("nav_border", None)) or {}
    underline = tab_border.get("bottom") if isinstance(tab_border, dict) else None
    if underline not in (None, "", "0", 0, "0px"):
        put(d + "style", "tabs")
        put(d + "underline.width", underline if not isinstance(underline, (int, float)) else f"{underline}px")
        put(d + "underline.active", p.pop("active_border_color", None))
    elif radius not in (None, "", {}):
        put(d + "style", "pills")
        r = _flat(radius)
        put(d + "pill_radius", r.get("tl") if isinstance(r, dict) else r)
    else:
        put(d + "style", "tabs")
        put(d + "underline.width", "0px")
    if isinstance(nav_border, dict):
        width = nav_border.get("bottom")
        put(d + "separator.width", "0px" if width in ("0", 0) else width)
        put(d + "separator.color", nav_border.get("color"))
    for k in (
        "active_border_color",
        "active_typography",
        "nav_background",
        "panel_padding",
        "panel_background",
        "panel_border",
        "panel_radius",
    ):
        p.pop(k, None)
    p = T.upgrade_common(p)
    if p.get("settings"):
        out = T.merge(out, {"settings": p.pop("settings")})
    return out


def _upgrade_tab(p: dict) -> dict:
    """A tab saved before: its title and icon stay where Advanced Tabs
    finds them, its gap becomes a vertical layout's."""
    p = dict(p)
    out: dict = {}
    if p.get("title") not in (None, ""):
        T.set_path(out, "content.content.title", p.pop("title"))
    if p.get("icon"):
        T.set_path(out, "content.content.icon", p.pop("icon"))
    p.pop("title", None)
    p.pop("icon", None)
    gap = p.pop("content_gap", None)
    T.set_path(out, "design.layout_v2.layout", "vertical")
    if gap not in (None, ""):
        T.set_path(out, "design.layout_v2.v_gap", gap)
    p = T.upgrade_common(p)
    if p.get("settings"):
        out = T.merge(out, {"settings": p.pop("settings")})
    return out


UPGRADERS = {"tab": _upgrade_tab}

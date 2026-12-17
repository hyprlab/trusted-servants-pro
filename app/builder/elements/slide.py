"""Advanced Slide: Breakdance's Advanced Slide, one slide of an Advanced
Slider, holding any elements."""

from .. import tree as T

ELEMENT = {
    "type": "slide",
    "v": 2,
    "label": "Advanced Slide",
    "category": "advanced",
    "icon": "rectangle-horizontal",
    "container": True,
    "parent": ["slider"],
    "hidden": True,
    "default_children": [{"type": "heading"}, {"type": "text"}],
    "fixtures": [
        {
            "props": {
                "design": {
                    "background": {
                        "color": "#f5f5f5",
                        "clip": "padding-box",
                        "layers": [{"type": "gradient", "gradient": {"value": "linear-gradient(red, blue)"}}],
                    },
                    "layout_v2": {
                        "layout": "horizontal",
                        "h_align": "space-between",
                        "h_vertical_align": "center",
                        "h_gap": {"@base": "20px", "@phone_portrait": "8px"},
                        "h_vertical_at": "tablet_portrait",
                        "h_alignment_when_vertical": "flex-start",
                    },
                    "spacing": {
                        "padding": {
                            "@base": {"top": "40px", "bottom": "40px"},
                            "@phone_portrait": {"top": "10px"},
                        }
                    },
                }
            }
        },
        {
            "props": {
                "design": {
                    "layout_v2": {
                        "layout": "vertical",
                        "v_align": "flex-start",
                        "v_vertical_align": "flex-end",
                        "v_gap": "12px",
                    }
                }
            }
        },
        {
            "props": {
                "design": {
                    "layout_v2": {
                        "layout": "grid",
                        "g_items_per_row": {"@base": 3, "@phone_portrait": 1},
                        "g_space_between_items": "16px",
                        "advanced": {
                            "item_vertical_alignment": "center",
                            "item_horizontal_alignment": "start",
                        },
                    }
                }
            }
        },
        {
            "props": {
                "design": {
                    "layout_v2": {
                        "layout": "advanced",
                        "a_display": "grid",
                        "a_g_grid_template": "auto / 1fr 1fr",
                        "a_g_gap": "10px",
                        "a_g_justify_items": "center",
                        "a_g_grid_auto_flow": "row dense",
                        "a_g_text_align": "center",
                    }
                }
            }
        },
        {
            "props": {
                "design": {
                    "layout_v2": {
                        "layout": "advanced",
                        "a_display": "flex",
                        "a_f_flex_direction": "row",
                        "a_f_flex_wrap": "wrap",
                        "a_f_gap": "6px",
                        "a_f_row_gap": "2px",
                        "a_f_text_align": "right",
                    }
                }
            }
        },
        {"props": {"design": {"layout": {"align_children": "right", "vertical_align_children": "bottom"}}}},
        {
            "props": {
                "design": {
                    "layout": {
                        "advanced": {
                            "flex_direction": "row",
                            "align_items": "baseline",
                            "justify_content": "space-around",
                            "flex_wrap": "wrap",
                            "align_content": "center",
                            "gap": "5px",
                        }
                    }
                }
            }
        },
    ],
}

# Version 1's values that weren't stored because they were its defaults.
_V1 = {
    "justify": "center",
    "padding": {"top": "48px", "right": "64px", "bottom": "48px", "left": "64px"},
    "background": {"type": "color", "color": "var(--hw-color-alternate)"},
    "radius": "12px",
}


def UPGRADE(p: dict) -> dict:
    """Slides saved before Hyprweb took Breakdance's settings. The old
    background, corners and the rest go to Settings > Advanced > Wrapper,
    together, as they were."""
    p = {**_V1, **p}
    out: dict = {}
    put = lambda path, v: T.set_path(out, path, v) if v not in (None, "", {}, []) else None  # noqa: E731
    put("design.layout_v2.layout", "vertical")
    put("design.layout_v2.v_vertical_align", p.pop("justify", None))
    put("design.layout_v2.v_align", p.pop("align_items", None))
    put("design.layout_v2.v_gap", p.pop("content_gap", None))
    put("design.spacing.padding", p.pop("padding", None))
    p = T.upgrade_common(p)
    if p.get("settings"):
        out = T.merge(out, {"settings": p.pop("settings")})
    return out

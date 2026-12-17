"""Content Toggle and Content Toggle - Content: Breakdance's Content Toggle,
a switch between two labels that shows one of two children.
static/site/components/content_toggle.js flips it."""

import re

from .. import tree as T

ELEMENTS = [
    {
        "type": "content_toggle",
        "v": 2,
        "label": "Content Toggle",
        "category": "advanced",
        "icon": "toggle-left",
        "container": True,
        "children": ["content_toggle_panel"],
        "uses_items": True,
        "default_children": [
            {
                "type": "content_toggle_panel",
                "props": {
                    "design": {
                        "layout_v2": {
                            "layout": "horizontal",
                            "h_align": {"@base": "center"},
                            "h_gap": {"@base": "30px"},
                        }
                    }
                },
                "children": [{"type": "pricing_table"}, {"type": "pricing_table"}],
            },
            {
                "type": "content_toggle_panel",
                "props": {
                    "design": {
                        "layout_v2": {
                            "layout": "horizontal",
                            "h_align": {"@base": "center"},
                            "h_gap": {"@base": "30px"},
                        }
                    }
                },
                "children": [{"type": "pricing_table"}, {"type": "pricing_table"}],
            },
        ],
        "fixtures": [
            {
                "props": {
                    "content": {"label": {"label_left": "Per month & more", "label_right": "Per year"}},
                    "design": {
                        "layout": {
                            "width": {"@base": "900px", "@phone_portrait": "100%"},
                            "fade_content": True,
                        },
                        "switch": {
                            "width": {"@base": "70px"},
                            "height": "34px",
                            "padding": "4px",
                            "radius": "20px",
                            "toggle": {"size": "34px", "radius": "50%", "inactive": "#fff", "active": "#ff0"},
                            "background": {"inactive": "#ccc", "active": "#06c"},
                            "vertical_at": "phone_landscape",
                        },
                        "label": {
                            "typography": {"color": "#999", "typography": {"size": "18px", "weight": "600"}},
                            "active_color": "#000",
                        },
                        "spacing": {
                            "below_toggle": {"@base": "40px", "@phone_portrait": "20px"},
                            "after_labels": "16px",
                            "wrapper": {"margin_top": "10px", "margin_bottom": "10px"},
                        },
                    },
                },
                "children": [
                    {"type": "content_toggle_panel", "props": {}, "children": []},
                    {"type": "content_toggle_panel", "props": {}, "children": []},
                ],
            },
            {
                "props": {},
                "children": [
                    {
                        "type": "content_toggle_panel",
                        "props": {"content": {"content": {"label": "Old label"}}},
                        "children": [],
                    }
                ],
            },
            {"props": {}, "children": []},
        ],
    },
    {
        "type": "content_toggle_panel",
        "v": 2,
        "label": "Content Toggle - Content",
        "category": "advanced",
        "icon": "square",
        "container": True,
        "parent": ["content_toggle"],
        "hidden": True,
        "fixtures": [
            {
                "props": {
                    "design": {
                        "layout_v2": {
                            "layout": "vertical",
                            "v_align": "center",
                            "v_vertical_align": "flex-start",
                            "v_gap": {"@base": "20px", "@phone_portrait": "10px"},
                        },
                        "size": {"width": "600px"},
                        "text_colors": {
                            "headings": "#111",
                            "text": "#444",
                            "link": "#06c",
                            "link_hover": "#039",
                            "primary": "#f60",
                        },
                        "background": {"color": "#fafafa"},
                        "borders": {
                            "radius": "12px",
                            "border": {"all": {"width": "1px", "style": "solid", "color": "#eee"}},
                        },
                        "spacing": {"padding": {"top": "20px", "bottom": "20px"}},
                    }
                },
                "children": [],
            },
            {
                "props": {
                    "design": {
                        "layout": {
                            "align": "left",
                            "gap": {"@base": "30px"},
                            "horizontal": {
                                "align": "space-between",
                                "vertical_align": "center",
                                "vertical_at": "tablet_portrait",
                            },
                        }
                    }
                },
                "children": [],
            },
        ],
    },
]


# ———— Documents saved before Hyprweb took Breakdance's settings ————

_OLD_DEFAULTS = {
    "switcher_gap": "12px",
    "switcher_spacing": "32px",
    "label_typography": {"weight": "600"},
    "label_color": "var(--hw-color-muted)",
    "active_label_color": "var(--hw-color-heading)",
    "switch_width": "52px",
    "switch_height": "28px",
    "track_color": "var(--hw-color-border)",
    "track_on_color": "var(--hw-color-primary)",
    "knob_color": "#ffffff",
    "switch_radius": "999px",
}
_PX = re.compile(r"^(\d+(?:\.\d+)?)(px)?$")


def _px(v):
    m = _PX.match(str(v if not T._responsive(v) else v.get("@base")).strip())
    return float(m.group(1)) if m else None


def _n(x):
    return f"{int(x)}px" if float(x).is_integer() else f"{x}px"


def UPGRADE(p: dict) -> dict:
    """Content toggles saved before Hyprweb took Breakdance's settings. Their
    labels sat on each panel, where the template still finds them."""
    p = {**_OLD_DEFAULTS, **p}
    out: dict = {}

    def put(path, v):
        if v not in (None, "", {}, []):
            T.set_path(out, path, v)

    p.pop("start_second", None)
    p.pop("switcher_align", None)
    put("design.spacing.after_labels", p.pop("switcher_gap", None))
    put("design.spacing.below_toggle", p.pop("switcher_spacing", None))
    put("design.label.typography.typography", p.pop("label_typography", None))
    put("design.label.typography.color", p.pop("label_color", None))
    p.pop("label_color:hover", None)
    put("design.label.active_color", p.pop("active_label_color", None))
    w, h = _px(p.pop("switch_width", None)), _px(p.pop("switch_height", None))
    if w and h:
        pad = 3
        put("design.switch.padding", _n(pad))
        put("design.switch.width", _n(max(w - 2 * pad, 1)))
        put("design.switch.height", _n(max(h - 2 * pad, 1)))
        put("design.switch.toggle.size", _n(max(h - 2 * pad, 1)))
    radius = p.pop("switch_radius", None)
    put("design.switch.radius", radius)
    put("design.switch.toggle.radius", radius)
    put("design.switch.background.inactive", p.pop("track_color", None))
    put("design.switch.background.active", p.pop("track_on_color", None))
    knob = p.pop("knob_color", None)
    put("design.switch.toggle.inactive", knob)
    put("design.switch.toggle.active", knob)
    p = T.upgrade_common(p)
    if p.get("settings"):
        out = T.merge(out, {"settings": p.pop("settings")})
    return out


def _upgrade_panel(p: dict) -> dict:
    """A panel saved before: its label stays where the toggle finds it, its
    gap becomes a vertical layout's."""
    p = dict(p)
    out: dict = {}
    if p.get("label") not in (None, ""):
        T.set_path(out, "content.content.label", p["label"])
    p.pop("label", None)
    gap = p.pop("content_gap", None)
    T.set_path(out, "design.layout_v2.layout", "vertical")
    if gap not in (None, ""):
        T.set_path(out, "design.layout_v2.v_gap", gap)
    p = T.upgrade_common(p)
    if p.get("settings"):
        out = T.merge(out, {"settings": p.pop("settings")})
    return out


UPGRADERS = {"content_toggle_panel": _upgrade_panel}

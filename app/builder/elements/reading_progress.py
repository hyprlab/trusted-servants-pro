"""Scroll Progress: Breakdance's Scroll Progress, a line or a circle that
fills as the reader scrolls through the page or a chosen element, fixed to
an edge when Sticky (static/site/components/reading_progress.js)."""

from .. import tree as T

ELEMENT = {
    "type": "reading_progress",
    "v": 2,
    "label": "Scroll Progress",
    "category": "blocks",
    "icon": "scroll-text",
    "fixtures": [
        {
            "props": {
                "content": {
                    "tracker": {
                        "type": "line",
                        "show_percentage": True,
                        "track_progress_of": "custom",
                        "custom_selector": ".hw-post-content",
                    }
                },
                "design": {
                    "tracker": {
                        "line": {
                            "background": {
                                "color": "#eee",
                                "padding": {"padding": {"top": "2px", "bottom": "2px"}},
                                "borders": {"radius": {"all": "4px"}},
                            },
                            "progress": {
                                "color": "#06c",
                                "height": {"@base": "6px", "@phone_portrait": "3px"},
                                "borders": {"radius": "4px"},
                            },
                        },
                        "direction": "both",
                        "percentage": {
                            "typography": {"color": "#333", "typography": {"size": "12px"}},
                            "align": "row-reverse",
                            "space_after": "10px",
                        },
                    },
                    "container": {
                        "sticky": True,
                        "vertical_align": "bottom",
                        "horizontal_align": "center",
                        "offset_y": {"@base": "4px"},
                        "width": {"@base": "80%"},
                    },
                },
            }
        },
        {
            "props": {
                "content": {"tracker": {"type": "circle", "show_percentage": True}},
                "design": {
                    "tracker": {
                        "circle": {
                            "size": "120px",
                            "padding": "6px",
                            "background": {"color": "#fff", "border_color": "#eee", "border_width": 6},
                            "progress": {"border_color": "#06c", "border_width": 6},
                        },
                        "direction": "right",
                    },
                    "container": {
                        "sticky": True,
                        "vertical_align": "center",
                        "horizontal_align": "center",
                        "offset_x": "10px",
                        "offset_y": "10px",
                    },
                },
            }
        },
        {
            "props": {
                "content": {"tracker": {"type": "line"}},
                "design": {
                    "container": {"sticky": False},
                    "tracker": {"direction": "right"},
                    "spacing": {"margin_top": "10px", "margin_bottom": "10px"},
                },
            }
        },
    ],
}


def UPGRADE(p: dict) -> dict:
    """Reading progress bars saved before Hyprweb took Breakdance's
    settings: a line fixed to the top or bottom of the window."""
    p = dict(p)
    out: dict = {}

    def put(path, v):
        if v not in (None, "", {}, []):
            T.set_path(out, path, v)

    put("content.tracker.type", "line")
    if (p.pop("measure", None) or "content") == "content":
        put("content.tracker.track_progress_of", "custom")
        put("content.tracker.custom_selector", ".hw-post-content")
    put("design.container.sticky", True)
    put("design.container.vertical_align", "bottom" if p.pop("bar_position", None) == "bottom" else "top")
    put("design.container.horizontal_align", "left")
    put("design.container.offset_y", "0px")
    put("design.tracker.direction", "left")
    put("design.tracker.line.progress.height", p.pop("bar_height", None) or "4px")
    put("design.tracker.line.progress.color", p.pop("bar_color", None) or "var(--hw-color-primary)")
    put("design.tracker.line.background.color", p.pop("track_color", None) or "transparent")
    layer = p.pop("bar_layer", None)
    p = T.upgrade_common(p)
    if layer not in (None, ""):
        T.set_path(p, "settings.advanced.wrapper.layout.advanced.z_index", layer)
    if p.get("settings"):
        out = T.merge(out, {"settings": p.pop("settings")})
    return out

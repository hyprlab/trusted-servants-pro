"""Hotspots: a Hyprweb element, markers over an image that each open a text
box on hover or click. Its panel follows Breakdance's (the icon atom for the
markers, the shared typography, spacing and border sections)."""

import re

from .. import tree as T

PLUS = {"name": "plus", "kind": "stroke", "svg": '<path d="M5 12h14"/><path d="M12 5v14"/>'}

ELEMENT = {
    "type": "hotspots",
    "v": 2,
    "label": "Hotspots",
    "category": "blocks",
    "icon": "map-pin",
    "fixtures": [
        {
            "props": {
                "content": {
                    "image": {
                        "image": {
                            "url": "/media/room.jpg",
                            "alt": "A room & a lamp",
                            "width": 1200,
                            "height": 800,
                        },
                        "alt": "Room",
                        "lazy_load": True,
                    },
                    "hotspots": {
                        "points": [
                            {
                                "position": {"x": 12.5, "y": 0},
                                "title": 'Lamp "one"',
                                "text": "Line one\nLine two",
                            },
                            {"title": "", "text": ""},
                        ]
                    },
                    "settings": {"trigger": "click", "placement": "bottom", "pulse": False, "icon": {}},
                },
                "design": {
                    "image": {
                        "width": {"@base": "100%", "@phone_portrait": "90%"},
                        "borders": {"radius": "12px"},
                    },
                    "marker": {
                        "style": "solid",
                        "corners": "round",
                        "background": "#f00",
                        "background_hover": "#000",
                        "color": "#fff",
                        "color_hover": "#ff0",
                        "size": "14px",
                        "padding": "6px",
                    },
                    "tooltip": {
                        "width": "200px",
                        "background": "#222",
                        "padding": {"padding": {"top": "8px"}},
                        "borders": {"radius": "4px"},
                        "title_typography": {"color": "#fff", "typography": {"weight": "700"}},
                        "text_typography": {"color": "#ccc"},
                    },
                    "spacing": {"margin_top": "10px"},
                },
            }
        },
        {
            "props": {
                "content": {
                    "image": {"image": {"url": "/media/room.jpg"}},
                    "hotspots": {"points": [{"position": {"x": 40, "y": 60}, "title": "Lamp"}]},
                    "settings": {"icon": PLUS, "pulse": True},
                }
            }
        },
    ],
}

_V1 = {
    "points": [
        {"x": 30, "y": 40, "title": "First point", "text": "What this part is."},
        {"x": 65, "y": 60, "title": "Second point", "text": "What this other part is."},
    ],
    "trigger": "hover",
    "tooltip_side": "top",
    "pulse": True,
    "marker_icon": PLUS,
    "marker_size": "32px",
    "marker_icon_size": "16px",
    "marker_background": {"type": "color", "color": "var(--hw-color-primary)"},
    "marker_color": "#ffffff",
    "marker_radius": "999px",
    "tooltip_width": "240px",
    "tooltip_background": {"type": "color", "color": "var(--hw-color-dark)"},
    "tooltip_color": "#ffffff",
    "tooltip_radius": "8px",
    "tooltip_padding": {"top": "12px", "right": "14px", "bottom": "12px", "left": "14px"},
    "tooltip_shadow": [{"x": 0, "y": 8, "blur": 24, "spread": 0, "color": "rgb(0 0 0 / .2)"}],
    "tooltip_title_typography": {"weight": "700", "size": "15px"},
    "tooltip_text_typography": {"size": "14px", "line_height": "1.5"},
}


def _bg(v):
    return v.get("color") if isinstance(v, dict) and not T._responsive(v) else v


def _px(v):
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)(px)?\s*", str(v or ""))
    return float(m.group(1)) if m else None


def UPGRADE(p: dict) -> dict:
    """Hotspots saved before Hyprweb took Breakdance's settings."""
    p = {**_V1, **p}
    out: dict = {}

    def put(path, v):
        if v not in (None, "", {}, []):
            T.set_path(out, path, v)

    put("content.image.image", p.pop("image", None))
    put("content.image.lazy_load", True)
    points = []
    for pt in p.pop("points") or []:
        if not isinstance(pt, dict):
            continue
        new = {k: pt[k] for k in ("title", "text") if pt.get(k)}
        pos = {}
        for k in ("x", "y"):
            try:
                pos[k] = float(pt.get(k)) if pt.get(k) not in (None, "") else 50
            except (TypeError, ValueError):
                pos[k] = 50
            if float(pos[k]).is_integer():
                pos[k] = int(pos[k])
        new["position"] = pos
        points.append(new)
    put("content.hotspots.points", points)
    put("content.settings.icon", p.pop("marker_icon"))
    put("content.settings.trigger", p.pop("trigger"))
    put("content.settings.placement", p.pop("tooltip_side"))
    put("content.settings.pulse", True if p.pop("pulse") else None)
    size, icon_size = p.pop("marker_size"), p.pop("marker_icon_size")
    put("design.marker.style", "solid")
    put(
        "design.marker.corners",
        "round" if str(p.pop("marker_radius")) in ("999px", "50%", "9999px") else "square",
    )
    put("design.marker.size", icon_size)
    if _px(size) is not None and _px(icon_size) is not None and _px(size) > _px(icon_size):
        n = (_px(size) - _px(icon_size)) / 2
        put("design.marker.padding", f"{int(n) if n.is_integer() else n}px")
    else:
        put("design.marker.padding", "8px")
    put("design.marker.background", _bg(p.pop("marker_background")) or "transparent")
    put("design.marker.color", p.pop("marker_color"))
    put("design.marker.color_hover", p.pop("marker_color:hover", None))
    p.pop("marker_shadow", None)
    put("design.tooltip.width", p.pop("tooltip_width"))
    put("design.tooltip.background", _bg(p.pop("tooltip_background")))
    color = p.pop("tooltip_color")
    put("design.tooltip.padding.padding", p.pop("tooltip_padding"))
    put("design.tooltip.borders.radius", p.pop("tooltip_radius"))
    put("design.tooltip.borders.shadow", p.pop("tooltip_shadow"))
    put("design.tooltip.title_typography.color", color)
    put("design.tooltip.title_typography.typography", p.pop("tooltip_title_typography"))
    put("design.tooltip.text_typography.color", color)
    put("design.tooltip.text_typography.typography", p.pop("tooltip_text_typography"))
    put("design.image.borders.radius", p.pop("image_radius", None))
    p = T.upgrade_common(p)
    if p.get("settings"):
        out = T.merge({"settings": p["settings"]}, out)
    return out

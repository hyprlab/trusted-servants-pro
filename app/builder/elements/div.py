"""Div: Breakdance's Div, a box that lays out what it holds (LayoutV2), with a
background, size, padding and borders."""

from .. import tree as T
from . import _layout as L

TAGS = [
    "div",
    "footer",
    "header",
    "nav",
    "aside",
    "main",
    "article",
    "section",
    "details",
    "summary",
    "figure",
    "ul",
    "ol",
    "li",
]

ELEMENT = {
    "type": "div",
    "v": 2,
    "label": "Container",
    "category": "ts_layout",
    "order": 10,
    "icon": "square-dashed",
    "container": True,
    "tag_options": TAGS,
    "fixtures": "FIXTURES",
}

ELEMENT["fixtures"] = [
    {
        "props": {
            "settings": {"advanced": {"tag": "article"}},
            "design": {
                "layout_v2": {
                    "layout": "vertical",
                    "v_align": "center",
                    "v_vertical_align": "flex-end",
                    "v_gap": {"@base": "20px", "@phone_portrait": "10px"},
                },
                "background": {
                    "color": "#fafafa",
                    "color_hover": "#f0f0f0",
                    "type": "image",
                    "image": {"url": "/media/a.jpg"},
                    "lazy_load": True,
                    "image_settings": {"size": "cover", "position": "left top"},
                    "overlay": {"color": "rgba(0,0,0,.3)", "opacity": 0.5},
                },
                "container": {
                    "width": {"@base": "600px", "@phone_portrait": "100%"},
                    "min_height": "200px",
                    "padding": {
                        "padding": {"top": "20px", "right": "20px", "bottom": "20px", "left": "20px"}
                    },
                    "borders": {
                        "radius": {"tl": "8px", "br": "8px"},
                        "border": {"all": {"width": "2px", "style": "dashed", "color": "#000"}},
                    },
                },
                "text_colors": {
                    "headings": "#111",
                    "text": "#444",
                    "link": "#06c",
                    "link_hover": "#039",
                    "brand": "#c00",
                },
                "spacing": {
                    "margin_top": "12px",
                    "margin_bottom": {"@base": "24px", "@phone_portrait": "12px"},
                },
            },
        }
    },
    {
        "props": {
            "content": {"link": {"link": {"type": "url", "url": "/about"}}},
            "design": {
                "layout_v2": {"layout": "grid", "g_items_per_row": 2},
                "background": {
                    "type": "gradient",
                    "gradient": "linear-gradient(90deg, #fff, #eee)",
                    "gradient_animation": {"speed": "6s"},
                },
            },
        }
    },
    # Version 1 props, upgraded.
    {
        "props": {
            "tag": "ul",
            "direction": {"@base": "row", "@phone_landscape": "column"},
            "gap": "12px",
            "align_items": {"@base": "center", "@phone_landscape": "flex-start"},
            "justify": "space-between",
            "max_width": "720px",
            "width": "100%",
            "padding": {"top": "10px"},
            "background": {"type": "color", "color": "#123"},
            "radius": {"tl": "20px", "tr": "20px", "br": "20px", "bl": "20px"},
        }
    },
    {
        "props": {
            "display": "grid",
            "grid_columns": {"@base": 3, "@phone_landscape": 1},
            "grid_column_gap": "24px",
            "grid_row_gap": "40px",
            "grid_align": "stretch",
            "link": {"type": "url", "url": "/x"},
        }
    },
]


def _grid(p: dict) -> dict | None:
    """A version 1 grid Div as LayoutV2's Advanced grid."""
    cols = p.pop("grid_columns", None)
    out = {
        "layout": "advanced",
        "a_display": "grid",
        "a_g_grid_template": T._map_resp(cols, lambda n: f"none / repeat({n}, minmax(0, 1fr))")
        if cols not in (None, "")
        else None,
        "a_g_gap": p.pop("grid_column_gap", None),
        "a_g_row_gap": p.pop("grid_row_gap", None),
        "a_g_grid_auto_flow": p.pop("grid_auto_flow", None),
        "a_g_align_items": p.pop("grid_align", None),
        "a_g_text_align": p.pop("text_align", None),
    }
    return {k: v for k, v in out.items() if v not in (None, "", {})}


def upgrade_box(p: dict, out: dict, put, default_align="flex-start") -> None:
    """What Div, Fancy Container and the like had in version 1: display,
    the flex or grid settings, background, size, padding and borders."""
    display = p.pop("display", None)
    flat = display.get("@base") if T._responsive(display) else display
    if flat == "grid":
        put("design.layout_v2", _grid(p))
        for k in ("direction", "align_items", "justify", "gap", "wrap"):
            p.pop(k, None)
    else:
        put(
            "design.layout_v2",
            L.layout_v2(
                p.pop("direction", None),
                p.pop("align_items", None),
                p.pop("justify", None),
                p.pop("gap", None),
                p.pop("wrap", None),
                p.pop("text_align", None),
                default_align=default_align,
            ),
        )
        for k in ("grid_columns", "grid_column_gap", "grid_row_gap", "grid_auto_flow", "grid_align"):
            p.pop(k, None)
        if flat in ("block", "inline-flex"):
            put("settings.advanced.wrapper.layout.display", display)
    put("design.background", L.background(p.pop("background", None)))
    put("design.container.width", p.pop("width", None))
    put("design.container.min_height", p.pop("min_height", None))
    put("design.container.padding.padding", p.pop("padding", None))
    L.borders(p, "design.container.borders", out, put)


def UPGRADE(p: dict) -> dict:
    """Divs saved before Hyprweb took Breakdance's settings."""
    p = dict(p)
    out: dict = {}
    put = L.putter(out)
    tag = p.pop("tag", None)
    put("settings.advanced.tag", tag if tag != "div" else None)
    put("content.link.link", p.pop("link", None))
    upgrade_box(p, out, put)
    return L.finish(out, p)

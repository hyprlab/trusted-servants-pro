"""Logo List: Breakdance's Logo List, a row of logos that scrolls by itself
(Animated), scrolls by hand (Side Scroll) or wraps onto lines (Show All)."""

from .. import tree as T

_LOGOS = [
    {"image": {"url": "/media/a.svg", "alt": "Acme"}},
    {
        "image": {"url": "/media/b.png", "alt": "Bolt & Co", "width": 300, "height": 100},
        "link": {"type": "url", "url": "https://bolt.example", "new_tab": True},
    },
    {"image": {"url": ""}},
]

ELEMENT = {
    "type": "logo_grid",
    "v": 2,
    "label": "Logo List",
    "category": "blocks",
    "icon": "gallery-horizontal",
    "fixtures": [
        {
            "props": {
                "content": {"setting": {"logos": _LOGOS}},
                "design": {
                    "list": {
                        "type": "animated",
                        "width": {"@base": "900px", "@phone_portrait": "100%"},
                        "animation": {
                            "direction": "to-right",
                            "animation_type": "start-on-hover",
                            "animation_duration": "30s",
                        },
                        "gradient_overlay": {
                            "type": "both",
                            "color": "#fff",
                            "width": {"@base": "40px", "@phone_portrait": "20px"},
                        },
                    },
                    "logo": {"height": {"@base": "40px", "@tablet_portrait": "30px"}},
                    "spacing": {"between_logos": "60px", "container": {"margin_top": "20px"}},
                },
            }
        },
        {
            "props": {
                "content": {"setting": {"logos": _LOGOS}},
                "design": {"list": {"type": "side-scroll", "gradient_overlay": {"type": "right"}}},
            }
        },
        {
            "props": {
                "content": {"setting": {"logos": _LOGOS}},
                "design": {
                    "list": {"type": "show-all", "vertical_gap": "20px", "alignment": "flex-end"},
                    "spacing": {"between_logos": {"@base": "30px", "@phone_portrait": "10px"}},
                },
            }
        },
        {"props": {"content": {"setting": {"logos": []}}, "design": {"list": {"type": "show-all"}}}},
    ],
}


def UPGRADE(p: dict) -> dict:
    """Logo grids saved before Hyprweb took Breakdance's settings: their
    logos, shown all at once, wrapped and centered."""
    p = dict(p)
    out: dict = {}

    def put(path, v):
        if v not in (None, "", {}, []):
            T.set_path(out, path, v)

    logos = []
    for item in p.pop("logos", None) or []:
        if not isinstance(item, dict):
            continue
        image = dict(item.get("image") or {}) if isinstance(item.get("image"), dict) else {}
        if item.get("alt") and not image.get("alt"):
            image["alt"] = item["alt"]
        new = {"image": image}
        if item.get("link"):
            new["link"] = item["link"]
        logos.append(new)
    put("content.setting.logos", logos)
    put("design.list.type", "show-all")
    put("design.list.vertical_gap", p.pop("row_gap", None) or "32px")
    put("design.spacing.between_logos", p.pop("column_gap", None) or "32px")
    put("design.logo.height", p.pop("logo_height", None) or "48px")
    put("design.list.alignment", p.pop("logo_align", None) or "center")
    for k in ("columns", "grayscale", "lazy", "item_background", "item_padding", "item_radius"):
        p.pop(k, None)
    p = T.upgrade_common(p)
    if p.get("settings"):
        out = T.merge({"settings": p["settings"]}, out)
    return out

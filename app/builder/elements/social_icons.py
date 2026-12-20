"""Social Icons: Breakdance's Social Icons, a row of links each drawn with a
network's icon (or one of your own) on its brand color.

NETWORKS (the icons from static/builder/data/icons-brands.json, with each
brand's color) is what team_member draws its links with, and what UPGRADE
reads to keep the icons of networks Breakdance's list doesn't have.
"""

import json
from pathlib import Path

from .. import tree as T
from ..controls import opts

_DATA = Path(__file__).resolve().parent.parent.parent / "static/builder/data"

# network: (label, brand color, icon set, icon name)
_SPEC = [
    ("facebook", "Facebook", "#0866FF", "brands", "facebook"),
    ("x", "X", "#000000", "brands", "x"),
    ("instagram", "Instagram", "#E4405F", "brands", "instagram"),
    ("linkedin", "LinkedIn", "#0A66C2", "brands", "linkedin"),
    ("youtube", "YouTube", "#FF0000", "brands", "youtube"),
    ("tiktok", "TikTok", "#000000", "brands", "tiktok"),
    ("github", "GitHub", "#181717", "brands", "github"),
    ("mastodon", "Mastodon", "#6364FF", "brands", "mastodon"),
    ("bluesky", "Bluesky", "#0285FF", "brands", "bluesky"),
    ("threads", "Threads", "#000000", "brands", "threads"),
    ("discord", "Discord", "#5865F2", "brands", "discord"),
    ("pinterest", "Pinterest", "#BD081C", "brands", "pinterest"),
    ("whatsapp", "WhatsApp", "#25D366", "brands", "whatsapp"),
    ("telegram", "Telegram", "#26A5E4", "brands", "telegram"),
    ("email", "Email", "#4B5563", "lucide", "mail"),
    ("rss", "RSS", "#FFA500", "brands", "rss"),
    ("custom", "Other", "#4B5563", "lucide", "globe"),
]


def _networks() -> dict:
    sets = {
        "brands": json.loads((_DATA / "icons-brands.json").read_text()),
        "lucide": json.loads((_DATA / "icons-lucide.json").read_text()),
    }
    out = {}
    for key, label, brand, set_, name in _SPEC:
        found = sets[set_].get(name) or {}
        out[key] = {
            "label": label,
            "color": brand,
            "icon": {
                "name": f"{set_}:{name}",
                "svg": found.get("s", ""),
                "kind": "fill" if set_ == "brands" else "stroke",
            },
        }
    return out


NETWORKS = _networks()
NETWORK_OPTIONS = opts(*[(k, NETWORKS[k]["label"]) for k, *_ in _SPEC])

_STAR = {"svg": '<path d="M12 2l3 7h7l-5.5 4.5L18.5 21 12 16.8 5.5 21l2-7.5L2 9h7z"/>', "kind": "fill"}

ELEMENT = {
    "type": "social_icons",
    "v": 2,
    "label": "Social Icons",
    "category": "blocks",
    "icon": "share-2",
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {
                        "social_networks": [
                            {
                                "type": "facebook",
                                "link": {"type": "url", "url": "https://facebook.com/x", "new_tab": True},
                            },
                            {
                                "type": "custom",
                                "icon": _STAR,
                                "icon_color": "#ff0",
                                "icon_color_hover": "#f00",
                                "background": "#123",
                                "background_hover": "#456",
                                "aria_label": "Stars",
                                "link": {"type": "url", "url": "/stars"},
                            },
                            {"type": "custom"},
                            {"type": "vimeo", "link": {"type": "url", "url": ""}},
                            {"type": "dribbble"},
                            {"type": "behance"},
                            {"type": "github"},
                            {"type": "youtube"},
                            {"type": "instagram"},
                            {"type": "twitter"},
                            {"type": "linkedin"},
                        ]
                    }
                },
                "design": {
                    "icons": {
                        "icon_color": "#eee",
                        "icon_color_hover": "#fff",
                        "background": "#333",
                        "background_hover": "#000",
                        "size": {"@base": "30px", "@phone_portrait": "20px"},
                        "padding": {"@base": "12px", "@tablet_portrait": "8px"},
                        "shape": "custom",
                        "radius": "6px",
                        "border": {"border": {"all": {"width": "2px", "style": "solid", "color": "#f00"}}},
                    },
                    "layout": {
                        "direction": {"@base": "row", "@phone_portrait": "column"},
                        "space_between": {"@base": "16px", "@phone_landscape": "8px"},
                    },
                    "effect": {
                        "transition_duration": "300ms",
                        "scale_on_hover": 1.2,
                        "opacity": 0.9,
                        "opacity_hover": 0.5,
                    },
                    "spacing": {
                        "margin_top": "10px",
                        "margin_bottom": {"@base": "20px", "@phone_portrait": "5px"},
                    },
                },
            }
        },
        {"props": {"design": {"icons": {"shape": "100%", "background": "#0a0"}}}},
        {"props": {"design": {"icons": {"shape": "custom"}}}},
        {"props": {"design": {"icons": {"shape": "icon"}}}},
        {
            "props": {
                "links": [
                    {"network": "email", "url": "hello@example.com"},
                    {"network": "github", "url": "https://github.com/example", "label": "Our code"},
                    {"network": "tiktok", "url": "https://tiktok.com/@x"},
                    {"network": "x", "url": "https://x.com/x"},
                ],
                "shape": "plain",
                "colors": "brand",
                "new_tab": False,
                "align": "center",
            }
        },
    ],
}

# Hyprweb's networks that Breakdance's list has.
_TYPES = {
    "facebook": "facebook",
    "x": "twitter",
    "instagram": "instagram",
    "linkedin": "linkedin",
    "youtube": "youtube",
    "github": "github",
}
# What a social icons element started with before it took Breakdance's settings.
_OLD_DEFAULTS = {
    "links": [
        {"network": "facebook", "url": "https://www.facebook.com/"},
        {"network": "instagram", "url": "https://www.instagram.com/"},
        {"network": "linkedin", "url": "https://www.linkedin.com/"},
        {"network": "youtube", "url": "https://www.youtube.com/"},
    ],
    "new_tab": True,
    "shape": "circle",
    "colors": "brand",
    "icon_size": "18px",
    "icon_padding": "11px",
    "gap": "10px",
    "icon_color": "var(--hw-color-heading)",
}
_SHAPES = {"circle": "100%", "square": "0", "rounded": "custom", "plain": "0"}
_MARGINS = {"center": {"left": "auto", "right": "auto"}, "flex-end": {"left": "auto"}}


def UPGRADE(p: dict) -> dict:
    """Social icons saved before Hyprweb took Breakdance's settings: their
    links, shape, colors and sizes, and the shared sections."""
    p = {**_OLD_DEFAULTS, **p}
    out: dict = {}
    put = lambda path, v: T.set_path(out, path, v) if v not in (None, "", {}, []) else None  # noqa: E731
    p.pop("networks", None)
    shape = p.pop("shape", None) or "circle"
    brand = (p.pop("colors", None) or "brand") == "brand"
    plain = shape == "plain"
    new_tab = bool(p.pop("new_tab", None))
    items = []
    for link in p.pop("links", None) or []:
        if not isinstance(link, dict):
            continue
        net = link.get("network") or "custom"
        spec = NETWORKS.get(net) or NETWORKS["custom"]
        url = str(link.get("url") or "").strip()
        if net == "email" and url and "mailto:" not in url:
            url = "mailto:" + url
        item: dict = {"type": _TYPES.get(net, "custom")}
        if url:
            item["link"] = {
                "type": "url",
                "url": url,
                **({"new_tab": True} if new_tab and "mailto:" not in url else {}),
            }
        given = link.get("icon")
        if isinstance(given, dict) and (given.get("svg") or given.get("url")):
            item["type"] = "custom"
            item["icon"] = given
        elif item["type"] == "custom":
            item["icon"] = spec["icon"]
        if link.get("label") or item["type"] == "custom":
            item["aria_label"] = link.get("label") or spec["label"]
        if brand and (item["type"] == "custom" or plain):
            item["icon_color"] = spec["color"] if plain else "#FFFFFF"
            if not plain:
                item["background"] = spec["color"]
        items.append(item)
    put("content.content.social_networks", items)
    i = "design.icons."
    put(i + "shape", _SHAPES.get(shape, "100%"))
    if shape == "rounded":
        put(i + "radius", "10px")
    if brand:
        put(i + "icon_color", "#FFFFFF")
        if plain:
            put(i + "background", "transparent")
    else:
        put(i + "icon_color", p.get("icon_color"))
        put(i + "icon_color_hover", p.get("icon_color:hover"))
        put(i + "background", p.get("icon_background") or "transparent")
        put(i + "background_hover", p.get("icon_background:hover"))
    for k in ("icon_color", "icon_color:hover", "icon_background", "icon_background:hover"):
        p.pop(k, None)
    put(i + "size", p.pop("icon_size", None))
    padding = p.pop("icon_padding", None)
    put(i + "padding", "0px" if plain else padding)
    put("design.layout.space_between", p.pop("gap", None))
    put("design.effect.transition_duration", "160ms")
    align = p.pop("align", None)
    p = T.upgrade_common(p)
    if p.get("settings"):
        out = T.merge(out, {"settings": p.pop("settings")})
    if align not in (None, ""):
        margin = (
            {k: _MARGINS.get(v) for k, v in align.items() if _MARGINS.get(v)}
            if T._responsive(align)
            else _MARGINS.get(align)
        )
        path = "settings.advanced.wrapper.spacing.margin"
        had = T.get_path(out, path)
        if margin and isinstance(had, dict) and not T._responsive(had) and not T._responsive(margin):
            margin = {**had, **margin}
        if margin:
            put(path, margin)
    return out

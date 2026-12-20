"""Badge: Breakdance's Badge, a short label with a background."""

from ._upgrade_b import Out, base, radius_value, start

ELEMENT = {
    "type": "badge",
    "v": 2,
    "label": "Badge",
    "category": "blocks",
    "icon": "tag",
    "inline": {"key": "content.content.text", "mode": "plain", "selector": ".hw-badge__text"},
    "tag_options": ["span", "p", "h1", "h2", "h3", "h4", "h5", "h6"],
    "fixtures": [
        {
            "props": {
                "content": {"content": {"text": "New & <b>hot</b>"}},
                "design": {
                    "badge": {
                        "background": "#000",
                        "border": "#f00",
                        "radius": "999px",
                        "padding": {
                            "padding": {
                                "@base": {"top": "4px", "bottom": "4px"},
                                "@phone_portrait": {"top": "2px"},
                            }
                        },
                    },
                    "typography": {"color": "#fff", "typography": {"size": "12px", "transform": "uppercase"}},
                    "spacing": {"margin_top": "4px", "margin_bottom": "4px"},
                },
                "settings": {"advanced": {"tag": "span"}},
            }
        },
        {
            "props": {
                "content": {
                    "content": {
                        "text": "Old",
                        "link": {"type": "url", "url": "/news"},
                        "icon": {"name": "lucide:star", "kind": "stroke", "svg": '<path d="M1 1"/>'},
                        "icon_position": "after",
                    }
                },
                "design": {"badge": {"background": {"value": "linear-gradient(red, blue)"}}},
            }
        },
    ],
}

OLD = {
    "text": "New",
    "icon_gap": "6px",
    "icon_size": "14px",
    "typography": {"size": "13px", "weight": "600", "line_height": "1.4", "color": "var(--hw-color-heading)"},
    "background": {"type": "color", "color": "var(--hw-color-alternate)"},
    "radius": {"tl": "999px", "tr": "999px", "br": "999px", "bl": "999px"},
    "padding": {"top": "4px", "right": "12px", "bottom": "4px", "left": "12px"},
    "align_self": "flex-start",
}


def UPGRADE(p: dict) -> dict:
    """Badges saved before Hyprweb took Breakdance's settings. Their icon
    and link are kept as they were."""
    rest = start(p, OLD)
    out = Out()
    c = "content.content."
    out.put(c + "text", rest.pop("text", None))
    out.put(c + "icon", rest.pop("icon", None))
    out.put(c + "icon_position", rest.pop("icon_position", None))
    out.put(c + "link", rest.pop("link", None))
    out.typo("design.typography", rest.pop("typography", None))
    bg = rest.pop("background", None)
    if isinstance(base(bg), dict) and (base(bg).get("type") or "color") == "color":
        out.put("design.badge.background", base(bg).get("color"))
    elif bg not in (None, ""):
        rest["background"] = bg
    border = base(rest.pop("border", None))
    if isinstance(border, dict) and border.get("color"):
        out.put("design.badge.border", border["color"])
    out.put("design.badge.radius", radius_value(base(rest.pop("radius", None))))
    out.put("design.badge.padding.padding", rest.pop("padding", None))
    size, gap, color = rest.pop("icon_size", None), rest.pop("icon_gap", None), rest.pop("icon_color", None)
    if out.p.get("content", {}).get("content", {}).get("icon"):
        decls = "".join(f"{k}: {v}; " for k, v in (("width", size), ("height", size), ("color", color)) if v)
        if decls:
            out.custom_css(f"%%SELECTOR%% .hw-badge__icon {{ {decls}}}")
        if gap:
            out.custom_css(f"%%SELECTOR%% {{ gap: {gap}; }}")
    return out.finish(rest)

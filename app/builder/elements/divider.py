"""Divider: Breakdance's Fancy Divider, a line or a pattern, with an icon
or text on it."""

from ._upgrade_b import Out, base, start

ELEMENT = {
    "type": "divider",
    "v": 2,
    "label": "Divider",
    "category": "ts_layout",
    "order": 12,
    "icon": "minus",
    "fixtures": [
        {
            "props": {
                "content": {"divider": {"content": "text", "text": "Or <b>this</b> & that", "tag": "h4"}},
                "design": {
                    "divider": {
                        "style": "dashed",
                        "pattern": {"color": "#ccc", "size": "3px"},
                        "width": {"@base": "80%", "@phone_portrait": "100%"},
                    },
                    "content": {
                        "space_around": "24px",
                        "position": "flex-start",
                        "typography": {"color": "#333", "typography": {"size": "14px"}},
                    },
                    "spacing": {"margin_top": "20px", "margin_bottom": "20px"},
                },
            }
        },
        {
            "props": {
                "content": {"divider": {"content": "icon"}},
                "design": {
                    "divider": {
                        "style": "waves",
                        "pattern": {"color": "#f60", "size": "10px", "amount": "30px"},
                    },
                    "content": {"size": "24px", "color": "#f60", "position": "flex-end"},
                },
            }
        },
        {
            "props": {
                "content": {
                    "divider": {
                        "content": "icon",
                        "icon": {"name": "lucide:star", "kind": "stroke", "svg": '<path d="M1 1"/>'},
                    }
                },
                "design": {"divider": {"style": "zigzag"}},
            }
        },
        {
            "props": {
                "content": {"divider": {"content": "image", "image": {"url": "/media/x.png", "alt": "X"}}},
                "design": {"content": {"width": "120px", "borders": {"radius": "50%"}}},
            }
        },
    ],
}


def UPGRADE(p: dict) -> dict:
    """Dividers saved before Hyprweb took Breakdance's settings: a 1px line
    in the text color unless they said otherwise."""
    rest = start(p, {"line_style": "solid"})
    out = Out()
    label, ico = rest.pop("label", None), rest.pop("icon", None)
    if label:
        out.put("content.divider.content", "text")
        out.put("content.divider.text", label)
    elif isinstance(ico, dict) and (ico.get("svg") or ico.get("url")):
        out.put("content.divider.content", "icon")
        out.put("content.divider.icon", ico)
    d = "design.divider."
    out.put(d + "style", rest.pop("line_style", None) or "solid")
    out.put(d + "pattern.size", rest.pop("weight", None) or "1px")
    out.put(d + "pattern.color", rest.pop("line_color", None) or "currentColor")
    out.put(d + "width", rest.pop("line_width", None))
    align = rest.pop("align", None)
    if align:
        rest.setdefault("align_self", align)
    gap = rest.pop("label_gap", None)
    if label or ico:
        out.put("design.content.space_around", base(gap) if gap else "0.75em")
    out.typo("design.content.typography", rest.pop("label_typography", None))
    out.put("design.content.size", rest.pop("icon_size", None))
    out.put("design.content.color", rest.pop("icon_color", None))
    return out.finish(rest)

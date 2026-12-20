"""Alert: a notice of a type (info, success, warning, error) with a title,
text and an optional close button. Hyprweb's own, set out the way
Breakdance sets out its elements."""

from ._upgrade_b import Out, base, start

ELEMENT = {
    "type": "alert",
    "v": 2,
    "label": "Alert",
    "category": "ts_content",
    "order": 19,
    "icon": "triangle-alert",
    "inline": {"key": "content.content.title", "mode": "inline", "selector": ".hw-alert__title"},
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {
                        "type": "warning",
                        "title": "",
                        "text": "<p>Careful & slow</p>",
                        "show_icon": True,
                    },
                    "dismiss": {"dismissible": True, "remember": True},
                },
                "design": {"close": {"color": "#333", "color_hover": "#000", "size": "18px"}},
            }
        },
        {
            "props": {
                "content": {
                    "content": {"type": "error", "title": "Oops <b>!</b>", "show_icon": False},
                    "dismiss": {"dismissible": True},
                },
                "design": {
                    "container": {
                        "background": "#fee",
                        "width": {"@base": "600px", "@phone_portrait": "100%"},
                        "gap": "10px",
                        "padding": {"padding": {"top": "8px"}},
                        "borders": {"border": {"left": {"width": "6px", "style": "solid", "color": "#000"}}},
                    },
                    "typography": {
                        "title": {"color": "#900", "typography": {"size": "20px"}},
                        "text": {"text_align": "center"},
                        "space_between": "8px",
                    },
                    "spacing": {"margin_top": "10px"},
                },
            }
        },
        {
            "props": {
                "content": {
                    "content": {
                        "type": "success",
                        "show_icon": True,
                        "title": "Done",
                        "icon": {"name": "lucide:star", "kind": "stroke", "svg": '<path d="M1 1"/>'},
                    }
                },
                "design": {"icon": {"color": "#0a0", "size": {"@base": "30px", "@phone_portrait": "20px"}}},
            }
        },
    ],
}

OLD = {
    "alert_type": "info",
    "show_icon": True,
    "title": "Heads up",
    "text": "The office is closed on public holidays. Orders placed then ship the next working day.",
    "icon_size": "22px",
    "close_color": "var(--hw-color-muted)",
    "part_gap": "14px",
    "title_typography": {
        "size": "17px",
        "weight": "700",
        "line_height": "1.4",
        "color": "var(--hw-color-heading)",
    },
    "text_typography": {"size": "15px", "line_height": "1.6", "color": "var(--hw-color-text)"},
    "border": {"top": "0", "right": "0", "bottom": "0", "left": "4px", "style": "solid"},
    "radius": {"tl": "8px", "tr": "8px", "br": "8px", "bl": "8px"},
    "padding": {"top": "16px", "right": "20px", "bottom": "16px", "left": "20px"},
}


def UPGRADE(p: dict) -> dict:
    """Alerts saved before they took the Breakdance-style settings."""
    rest = start(p, OLD)
    out = Out()
    c = "content.content."
    out.put(c + "type", rest.pop("alert_type", None))
    out.put(c + "title", rest.pop("title", None))
    out.put(c + "text", rest.pop("text", None))
    out.put(c + "show_icon", bool(rest.pop("show_icon", None)) or None)
    out.put(c + "icon", rest.pop("icon", None))
    out.put("content.dismiss.dismissible", bool(rest.pop("dismissible", None)) or None)
    out.put("content.dismiss.remember", bool(rest.pop("remember", None)) or None)
    k = "design.container."
    bg = rest.pop("alert_background", None)
    out.put(k + "background", bg)
    accent = rest.pop("accent_color", None)
    out.put("design.icon.color", accent)
    border = base(rest.pop("border", None))
    if isinstance(border, dict):
        sides = {}
        for s in ("top", "right", "bottom", "left"):
            w = border.get(s)
            if w not in (None, "", "0", 0, "0px"):
                sides[s] = {
                    "width": w if not isinstance(w, (int, float)) else f"{w}px",
                    "style": border.get("style") or "solid",
                    **({"color": border.get("color") or accent} if (border.get("color") or accent) else {}),
                }
        out.put(k + "borders.border", sides or None)
    radius = rest.pop("radius", None)
    if isinstance(base(radius), dict) and not base(radius).get("all"):
        r = base(radius)
        if len({r.get(x) for x in ("tl", "tr", "br", "bl")}) == 1:
            radius = r.get("tl")
    out.put(k + "borders.radius", radius)
    out.put(k + "padding.padding", rest.pop("padding", None))
    out.put(k + "gap", rest.pop("part_gap", None))
    out.put("design.icon.size", rest.pop("icon_size", None))
    out.typo("design.typography.title", rest.pop("title_typography", None))
    out.typo("design.typography.text", rest.pop("text_typography", None))
    # Version 1's fixed spacing and close button size, now settings.
    out.put("design.typography.space_between", "4px")
    out.put("design.close.size", "1.15em")
    out.put("design.close.color", rest.pop("close_color", None))
    out.put("design.close.color_hover", rest.pop("close_color:hover", None))
    return out.finish(rest)

"""Icon: Breakdance's Icon, the icon atom with an optional link."""

from ._upgrade_b import Out, base, radius_value, start

STAR = {
    "name": "lucide:star",
    "kind": "stroke",
    "svg": '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>',
}

ELEMENT = {
    "type": "icon",
    "v": 2,
    # TS Pro: drawn as its block was, styled by the site theme (render.is_theme),
    # and drawn by the server in the canvas too.
    "theme": True,
    "ssr": True,
    "label": "Icon",
    "category": "ts_content",
    "order": 16,
    "icon": "star",
    "fixtures": [
        {
            "props": {
                "content": {"content": {"icon": STAR, "rotate": 45, "link": {"type": "url", "url": "/x"}}},
                "design": {
                    "icon": {
                        "color": "#f00",
                        "color_hover": "#0f0",
                        "size": {"@base": "48px", "@phone_portrait": "24px"},
                        "style": "solid",
                        "corners": "custom",
                        "radius": "12px",
                        "padding": {"@base": "20px", "@tablet_portrait": "10px"},
                        "background": "#eee",
                        "background_hover": "#ddd",
                        "nudge": {"x": "2px", "y": {"@base": "-1px", "@phone_portrait": "0px"}},
                    },
                    "spacing": {"margin_top": "4px", "margin_bottom": "8px"},
                },
            }
        },
        {
            "props": {
                "content": {"content": {"icon": STAR}},
                "design": {
                    "icon": {
                        "style": "outline",
                        "corners": "round",
                        "border": "#00f",
                        "border_hover": "#f0f",
                        "outline_width": "2px",
                    }
                },
            }
        },
        {"props": {"design": {"icon": {"style": "solid", "corners": "square"}}}},
    ],
}


def UPGRADE(p: dict) -> dict:
    """Icons saved before Hyprweb took Breakdance's settings."""
    rest = start(p, {"icon": STAR})
    out = Out()
    c, d = "content.content.", "design.icon."
    out.put(c + "icon", rest.pop("icon", None))
    out.put(c + "link", rest.pop("link", None))
    label = rest.pop("label", None)
    if isinstance(label, str) and label:
        out.put(
            "settings.advanced.attributes",
            [{"name": "aria-label", "value": label}, {"name": "role", "value": "img"}],
        )
    # Version 1 icons were 32px and took the text color.
    out.put(d + "size", rest.pop("size", None) or "32px")
    out.put(d + "color", rest.pop("color", None) or "currentColor")
    out.put(d + "color_hover", rest.pop("color:hover", None))
    stroke = rest.pop("stroke", None)
    if stroke not in (None, ""):
        out.custom_css(f"%%SELECTOR%% svg {{ stroke-width: {stroke}; }}")
    bg = rest.pop("icon_background", None)
    bg = base(bg)
    bg_color = (bg.get("color") if isinstance(bg, dict) else bg) or None
    border = base(rest.pop("icon_border", None))
    border_color = border.get("color") if isinstance(border, dict) else None
    border_width = None
    if isinstance(border, dict):
        border_width = next(
            (border.get(k) for k in ("top", "right", "bottom", "left") if border.get(k)), None
        )
    pad = base(rest.pop("icon_padding", None))
    pad = (
        next((pad.get(k) for k in ("top", "right", "bottom", "left") if pad.get(k) not in (None, "")), None)
        if isinstance(pad, dict)
        else pad
    )
    rad = radius_value(base(rest.pop("icon_radius", None)))
    if bg_color or border_width or pad not in (None, ""):
        out.put(d + "style", "outline" if border_width else "solid")
        out.put(d + "background", bg_color or "transparent")
        out.put(d + "padding", pad if pad not in (None, "") else "0px")
        out.put(d + "corners", "custom")
        out.put(d + "radius", rad or "0px")
        if border_width:
            out.put(d + "border", border_color or "currentColor")
            out.put(
                d + "outline_width",
                border_width if not isinstance(border_width, (int, float)) else f"{border_width}px",
            )
    align = rest.pop("align", None)
    if align in (None, ""):
        # They sat in the middle of their space.
        out.put("settings.advanced.wrapper.layout.display", "flex")
        out.put("settings.advanced.wrapper.layout.justify_content", "center")
    else:
        rest["align_self"] = align
    return out.finish(rest)

"""Icon Box: Breakdance's Icon Box, an icon atom beside or above a title,
text and a button."""

from . import _upgrade_c as U

ELEMENT = {
    "type": "icon_box",
    "v": 2,
    "label": "Icon Box",
    "category": "blocks",
    "icon": "badge-check",
    "inline": {"key": "content.content.title", "mode": "inline", "selector": ".hw-icon-box__title"},
    "fixtures": "FIXTURES",
}

_ICON = {"svg": '<path d="M20 6 9 17l-5-5"/>', "kind": "stroke"}
ELEMENT["fixtures"] = [
    {
        "props": {
            "content": {
                "content": {
                    "icon": _ICON,
                    "rotate": 45,
                    "title": "Fast <em>&</em> light",
                    "text": "Body",
                    "title_tag": "h4",
                    "button": {"text": "Go", "link": {"type": "url", "url": "/go"}},
                }
            },
            "design": {
                "container": {
                    "alignment": {"@base": "center", "@phone_portrait": "right"},
                    "width": "420px",
                    "height": {"@base": "300px", "@tablet_portrait": "auto"},
                    "background": "#fafafa",
                    "borders": {
                        "radius": {"all": "8px"},
                        "border": {"all": {"width": "1px", "color": "#ddd"}},
                        "shadow": [{"x": 0, "y": 4, "blur": 10, "color": "rgba(0,0,0,.1)"}],
                    },
                    "padding": {"top": "20px", "bottom": "20px"},
                },
                "icon": {
                    "style": {
                        "style": "solid",
                        "color": "#fff",
                        "background": "#333",
                        "corners": "round",
                        "size": {"@base": "30px", "@phone_portrait": "20px"},
                        "padding": "12px",
                        "nudge": {"x": "2px"},
                    },
                    "position": "left",
                    "top_at": "tablet_portrait",
                    "vertical_alignment": "middle",
                },
                "typography": {
                    "title": {
                        "color": "#111",
                        "typography": {"size": "22px", "weight": "700"},
                        "effects": {"stroke_width": "1px", "stroke_color": "#f00"},
                    },
                    "text": {"color": {"@base": "#555", "@phone_portrait": "#333"}},
                },
                "button": {
                    "style": "custom",
                    "custom": {
                        "background": "#000",
                        "background_hover": "#222",
                        "typography": {"color": "#fff"},
                    },
                },
                "spacing": {
                    "after_icon": "24px",
                    "below_title": "6px",
                    "above_button": {"@base": "16px"},
                    "container": {"margin_top": "10px", "margin_bottom": "30px"},
                },
            },
        }
    },
    {
        "props": {
            "content": {"content": {"title": "Plain", "text": "No button"}},
            "design": {
                "icon": {
                    "style": {
                        "style": "outline",
                        "corners": "custom",
                        "radius": "6px",
                        "border": "#09f",
                        "outline_width": "2px",
                        "background": "#fff",
                    },
                    "position": "right",
                    "vertical_alignment": "bottom",
                },
                "container": {"alignment": "left", "background": {"value": "linear-gradient(#fff, #eee)"}},
                "button": {"style": "text"},
            },
        }
    },
]

# What version 1 rendered when a prop was left alone.
_V1 = {
    "icon": {
        "name": "lucide:zap",
        "kind": "stroke",
        "svg": (
            '<path d="M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 '
            '0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z"/>'
        ),
    },
    "title": "Fast by default",
    "text": "Pages are built on the server and cached, so visitors see them right away.",
    "title_tag": "h3",
    "button_style": "text",
    "button_size": "md",
    "layout": "top",
    "align": "left",
    "icon_style": "filled",
    "icon_size": "28px",
    "icon_color": "var(--hw-color-primary)",
    "icon_accent": "var(--hw-color-alternate)",
    "icon_padding": "16px",
    "frame_width": "2px",
    "icon_radius": {"tl": "12px", "tr": "12px", "br": "12px", "bl": "12px"},
    "content_gap": "20px",
    "body_gap": "8px",
    "title_typography": {"size": "21px", "line_height": "1.3"},
    "text_typography": {"color": "var(--hw-color-muted)"},
}
_BUTTON_STYLES = {
    "primary": "primary",
    "secondary": "secondary",
    "text": "text",
    "custom": "custom",
    "outline": "custom",
}
_SIZES = {"sm": "small", "md": "default", "lg": "large"}
_ICON_STYLES = {"plain": "none", "framed": "outline", "filled": "solid"}
_ORDER = ["tablet_landscape", "tablet_portrait", "phone_landscape", "phone_portrait"]


def UPGRADE(p: dict) -> dict:
    """Icon boxes saved before Hyprweb took Breakdance's settings."""
    p = U.start(p, _V1)
    o = U.Out()
    c = "content.content."
    o.put(c + "icon", p.pop("icon", None))
    o.put(c + "title", p.pop("title", None))
    o.put(c + "title_tag", p.pop("title_tag", None))
    o.put(c + "text", p.pop("text", None))
    lnk, btn = p.pop("link", None), p.pop("button_text", None)
    if btn:
        o.put(c + "button.text", btn)
        o.put(c + "button.link", lnk)
    p.pop("whole_link", None)
    style = p.pop("button_style", None) or "primary"
    o.put("design.button.style", _BUTTON_STYLES.get(style, "primary"))
    size = _SIZES.get(p.pop("button_size", None) or "")
    if style == "outline":
        o.put("design.button.custom.outline", True)
        o.put("design.button.custom.color", "var(--hw-color-headings)")
        o.put("design.button.custom.width", "2px")
    if _BUTTON_STYLES.get(style) == "custom" and size:
        o.put("design.button.custom.size.size", size)
    # Icon position: Breakdance keeps one position and a breakpoint where
    # it goes on top.
    layout = p.pop("layout", None)
    pos = U.base(layout) or "top"
    o.put("design.icon.position", pos if pos in ("top", "left", "right") else "top")
    if isinstance(layout, dict) and pos in ("left", "right"):
        top_at = next((bp for bp in _ORDER if layout.get("@" + bp) == "top"), None)
        o.put("design.icon.top_at", top_at)
    o.put("design.container.alignment", p.pop("align", None))
    s = "design.icon.style."
    istyle = _ICON_STYLES.get(p.pop("icon_style", None) or "plain", "none")
    o.put(s + "style", istyle)
    o.put(s + "size", p.pop("icon_size", None))
    o.put(s + "color", p.pop("icon_color", None))
    p.pop("icon_color:hover", None)
    accent = p.pop("icon_accent", None)
    if istyle == "solid":
        o.put(s + "background", accent)
    elif istyle == "outline":
        o.put(s + "border", accent)
        o.put(s + "background", "transparent")
    if istyle != "none":
        o.put(s + "padding", p.pop("icon_padding", None))
        r = U.radius_value(U.base(p.pop("icon_radius", None)))
        if not U.empty(r):
            o.put(s + "corners", "custom")
            o.put(s + "radius", r)
    p.pop("icon_padding", None)
    p.pop("icon_radius", None)
    fw = p.pop("frame_width", None)
    if istyle == "outline":
        o.put(s + "outline_width", fw)
    o.put("design.spacing.after_icon", p.pop("content_gap", None))
    o.put("design.spacing.below_title", p.pop("body_gap", None))
    o.typo("design.typography.title", p.pop("title_typography", None))
    o.typo("design.typography.text", p.pop("text_typography", None))
    p.pop("title_hover_color", None)
    # Version 1 had no padding or width of its own.
    o.put("design.container.padding", {"top": "0px", "right": "0px", "bottom": "0px", "left": "0px"})
    return o.finish(p)

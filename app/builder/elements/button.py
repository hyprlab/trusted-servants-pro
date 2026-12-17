"""Button: Breakdance's Button, the button atom with its text and link."""

from .. import tree as T

ELEMENT = {
    "type": "button",
    "v": 2,
    # TS Pro: drawn as its block was, styled by the site theme (render.is_theme),
    # and drawn by the server in the canvas too.
    "theme": True,
    "ssr": True,
    "label": "Button",
    "category": "ts_content",
    "order": 17,
    "icon": "mouse-pointer-click",
    "inline": {"key": "content.content.text", "mode": "plain", "selector": ".fe-btn"},
    "fixtures": "FIXTURES",
}

_CUSTOM = {
    "size": {
        "size": {"@base": "large", "@phone_portrait": "small"},
        "full_width_at": "phone_landscape",
        "override_width": "240px",
    },
    "background": "#111",
    "background_hover": "#333",
    "corners": "custom",
    "corner_radius": {"@base": "6px", "@tablet_portrait": "2px"},
    "typography": {"color": "#fff", "color_hover": "#eee", "typography": {"weight": "700"}},
    "icon": {
        "icon": {"svg": '<path d="M5 12h14"/>', "kind": "stroke"},
        "position": "before",
        "size": "14px",
        "color_hover": "red",
        "hover_transform": "3px",
    },
    "effects": {
        "transition_duration": "200ms",
        "scale_on_hover": 1.05,
        "shadow": [{"x": 0, "y": 2, "blur": 6, "color": "rgba(0,0,0,.2)"}],
    },
}
_TEXT = {
    "fancy_underline": "style-2",
    "underline_color": "#f00",
    "underline_color_hover": "#00f",
    "arrow": {"arrow": "arrow-1", "space_before": "6px", "arrow_size": "18px"},
    "typography": {
        "color": "#333",
        "color_hover": "#000",
        "typography": {"size": "18px"},
        "typography_hover": {"weight": "700"},
    },
    "padding": {"padding": {"top": "4px", "bottom": "4px"}},
}
ELEMENT["fixtures"] = [
    {
        "props": {
            "content": {"content": {"text": "Go", "link": {"type": "url", "url": "/x"}}},
            "design": {
                "button": {"style": "custom", "custom": _CUSTOM},
                "spacing": {
                    "margin_top": "10px",
                    "margin_bottom": {"@base": "20px", "@phone_portrait": "8px"},
                },
            },
        }
    },
    {
        "props": {
            "content": {"content": {"text": "More"}},
            "design": {"button": {"style": "text", "text": _TEXT}},
        }
    },
    {
        "props": {
            "design": {
                "button": {
                    "style": "custom",
                    "custom": {"outline": True, "color": "#123", "width": "3px", "no_fill_on_hover": True},
                }
            }
        }
    },
]

_STYLES = {
    "primary": "primary",
    "secondary": "secondary",
    "text": "text",
    "custom": "custom",
    "outline": "custom",
}
_SIZES = {"sm": "small", "md": "default", "lg": "large"}
_ALIGN = {"flex-start": "flex-start", "center": "center", "flex-end": "flex-end"}


def UPGRADE(p: dict) -> dict:
    """Buttons saved before Hyprweb took Breakdance's settings."""
    p = dict(p)
    out: dict = {}
    put = lambda path, v: T.set_path(out, path, v) if v not in (None, "", {}, []) else None  # noqa: E731
    put("content.content.text", p.pop("text", None))
    put("content.content.link", p.pop("link", None))
    p.pop("aria_label", None)
    style = _STYLES.get(p.pop("style", None) or "primary", "primary")
    old_style = style
    custom_keys = (
        "button_background",
        "button_background:hover",
        "text_color",
        "text_color:hover",
        "button_typography",
        "button_radius",
        "button_shadow",
        "button_shadow:hover",
        "button_padding",
        "button_border",
        "button_border:hover",
        "icon",
    )
    if any(p.get(k) not in (None, "", {}) for k in custom_keys) and style != "text":
        style = "custom"
    put("design.button.style", style)
    c = "design.button.custom."
    if old_style == "custom" or style == "custom":
        bg = p.pop("button_background", None)
        put(c + "background", bg.get("color") if isinstance(bg, dict) else bg)
        bgh = p.pop("button_background:hover", None)
        put(c + "background_hover", bgh.get("color") if isinstance(bgh, dict) else bgh)
        put(c + "typography.color", p.pop("text_color", None))
        put(c + "typography.color_hover", p.pop("text_color:hover", None))
        put(c + "typography.typography", p.pop("button_typography", None))
        r = p.pop("button_radius", None)
        if r not in (None, "", {}):
            put(c + "corners", "custom")
            put(
                c + "corner_radius",
                r
                if not isinstance(r, dict) or T._responsive(r)
                else next((x for x in r.values() if x not in (None, "")), None),
            )
        put(c + "effects.shadow", p.pop("button_shadow", None))
        put(c + "effects.shadow_hover", p.pop("button_shadow:hover", None))
        pad = p.pop("button_padding", None)
        if pad not in (None, "", {}):
            put(c + "size.size", "custom")
            put(c + "size.padding", pad)
        size = _SIZES.get(p.pop("size", None) or "")
        if size and not pad:
            put(c + "size.size", size)
        put(c + "icon.icon", p.pop("icon", None))
        put(c + "icon.position", "before" if p.pop("icon_position", None) == "before" else None)
        put(c + "icon.size", p.pop("icon_size", None))
        put(c + "icon.color", p.pop("icon_color", None))
        put(c + "icon.color_hover", p.pop("icon_color:hover", None))
        put(c + "icon.space_before", p.pop("icon_gap", None))
        if old_style == "outline":
            put(c + "outline", True)
    for k in (
        "size",
        "icon",
        "icon_position",
        "icon_size",
        "icon_color",
        "icon_color:hover",
        "icon_gap",
        "align",
        "button_border",
        "button_border:hover",
    ):
        p.pop(k, None)
    align = p.pop("button_align", None)
    p = T.upgrade_common(p)
    if align not in (None, ""):
        flat = align if not T._responsive(align) else align.get("@base")
        if flat == "stretch":
            put(c + "size.override_width", "100%")
        elif flat in _ALIGN:
            put("settings.advanced.wrapper.layout.display", "flex")
            put("settings.advanced.wrapper.layout.justify_content", _ALIGN[flat])
    if p.get("settings"):
        out = T.merge(out, {"settings": p.pop("settings")})
    return out


# Version 1 elements that still offer the old button styles.
from ..controls import opts  # noqa: E402

STYLES = opts(
    ("primary", "Primary"),
    ("secondary", "Secondary"),
    ("outline", "Outline"),
    ("text", "Text"),
    ("custom", "Custom"),
)

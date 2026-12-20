"""Flip Box: a Hyprweb element, a box that turns over on hover, focus or tap
to show its back. Its panel follows Breakdance's (the icon and button atoms,
the shared typography, spacing and border sections)."""

from .. import tree as T

ZAP = (
    '<path d="M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 '
    '1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z"/>'
)

ELEMENT = {
    "type": "flip_box",
    "v": 2,
    "label": "Flip Box",
    "category": "blocks",
    "icon": "flip-horizontal",
    "inline": {
        "key": "content.front.title",
        "mode": "plain",
        "selector": ".hw-flip-box__front .hw-flip-box__title",
    },
    "fixtures": [
        {
            "props": {
                "content": {
                    "front": {"icon": {}, "title": "A & B", "text": ""},
                    "back": {
                        "title": "A & B",
                        "text": "Line one\nLine two",
                        "button": {"text": "", "link": {"type": "url", "url": "#"}},
                    },
                    "flip": {"direction": "up"},
                }
            }
        },
        {
            "props": {
                "content": {
                    "front": {"icon": {"svg": ZAP, "kind": "stroke"}, "title": "Front", "text": "Text"},
                    "back": {"title": "Back", "button": {"text": "Go", "link": {"type": "url", "url": "/x"}}},
                    "flip": {"direction": "down"},
                },
                "design": {
                    "box": {
                        "height": {"@base": "320px", "@phone_portrait": "260px"},
                        "align": "left",
                        "vertical_align": "flex-end",
                        "gap": "10px",
                        "duration": "800ms",
                        "padding": {"padding": {"top": "20px", "left": "20px"}},
                        "borders": {"radius": "12px", "border": {"all": {"width": "1px", "color": "#ddd"}}},
                    },
                    "front": {
                        "background": "#eee",
                        "icon": {"color": "#f00", "size": "40px", "style": "solid", "background": "#fff"},
                        "title_typography": {"color": "#111", "typography": {"size": "22px"}},
                        "text_typography": {"color": "#333"},
                    },
                    "back": {
                        "background": {"value": "linear-gradient(#123, #456)"},
                        "title_typography": {"color": "#fff"},
                        "text_typography": {"color": "#eee"},
                    },
                    "button": {
                        "style": "custom",
                        "custom": {"background": "#fff", "typography": {"color": "#111"}},
                    },
                    "spacing": {"margin_bottom": "20px"},
                },
            }
        },
    ],
}

_V1 = {
    "front_icon": {"name": "zap", "kind": "stroke", "svg": ZAP},
    "front_title": "Fast pages",
    "front_text": "Hover or tap to see more.",
    "back_title": "Built to load quickly",
    "back_text": "Pages are plain HTML and CSS, with a small script only where something moves.",
    "button_text": "Learn more",
    "button_link": {"type": "url", "url": "#"},
    "flip": "right",
    "box_height": "320px",
    "face_padding": {"top": "32px", "right": "28px", "bottom": "32px", "left": "28px"},
    "face_radius": "12px",
    "face_align": "center",
    "face_justify": "center",
    "face_gap": "12px",
    "front_background": {"type": "color", "color": "var(--hw-color-alternate)"},
    "front_color": "var(--hw-color-text)",
    "back_background": {"type": "color", "color": "var(--hw-color-primary)"},
    "back_color": "#ffffff",
    "title_typography": {"size": "1.375rem", "weight": "700", "line_height": "1.25"},
    "front_icon_size": "40px",
    "front_icon_color": "var(--hw-color-primary)",
    "button_background": {"type": "color", "color": "#ffffff"},
    "button_color": "var(--hw-color-heading)",
    "button_padding": {"top": "10px", "right": "20px", "bottom": "10px", "left": "20px"},
    "button_radius": "999px",
    "button_typography": {"weight": "600", "size": "15px"},
}
_ALIGN = {"flex-start": "left", "center": "center", "flex-end": "right"}


def _bg(v):
    if isinstance(v, dict) and not T._responsive(v):
        return v.get("color") or v.get("gradient")
    return v


def UPGRADE(p: dict) -> dict:
    """Flip boxes saved before Hyprweb took Breakdance's settings."""
    p = {**_V1, **p}
    out: dict = {}

    def put(path, v):
        if v not in (None, "", {}, []):
            T.set_path(out, path, v)

    put("content.front.icon", p.pop("front_icon"))
    put("content.front.title", p.pop("front_title"))
    put("content.front.text", p.pop("front_text"))
    put("content.back.title", p.pop("back_title"))
    put("content.back.text", p.pop("back_text"))
    put("content.back.button.text", p.pop("button_text"))
    put("content.back.button.link", p.pop("button_link"))
    put("content.flip.direction", p.pop("flip"))
    put("design.box.height", p.pop("box_height"))
    put("design.box.padding.padding", p.pop("face_padding"))
    put("design.box.borders.radius", p.pop("face_radius"))
    put("design.box.borders.border", p.pop("face_border", None))
    put("design.box.borders.shadow", p.pop("face_shadow", None))
    align = p.pop("face_align")
    put("design.box.align", T._map_resp(align, lambda v: _ALIGN.get(v, v)) if align else None)
    put("design.box.vertical_align", p.pop("face_justify"))
    put("design.box.gap", p.pop("face_gap"))
    put("design.box.duration", p.pop("flip_speed", None))
    put("design.front.background", _bg(p.pop("front_background")))
    put("design.back.background", _bg(p.pop("back_background")))
    front_color, back_color = p.pop("front_color"), p.pop("back_color")
    title = p.pop("title_typography")
    text = p.pop("text_typography", None)
    for face, c in (("front", front_color), ("back", back_color)):
        put(f"design.{face}.title_typography.color", c)
        put(f"design.{face}.title_typography.typography", title)
        put(f"design.{face}.text_typography.color", c)
        put(f"design.{face}.text_typography.typography", text)
    put("design.front.icon.size", p.pop("front_icon_size"))
    put("design.front.icon.color", p.pop("front_icon_color"))
    b = "design.button.custom."
    put("design.button.style", "custom")
    put(b + "background", _bg(p.pop("button_background")))
    put(b + "background_hover", _bg(p.pop("button_background:hover", None)))
    put(b + "typography.color", p.pop("button_color"))
    put(b + "typography.color_hover", p.pop("button_color:hover", None))
    put(b + "typography.typography", p.pop("button_typography"))
    put(b + "size.size", "custom")
    put(b + "size.padding", p.pop("button_padding"))
    put(b + "corners", "custom")
    put(b + "corner_radius", p.pop("button_radius"))
    p.pop("button_border", None)
    p.pop("button_border:hover", None)
    p = T.upgrade_common(p)
    if p.get("settings"):
        out = T.merge({"settings": p["settings"]}, out)
    return out

"""Card: Hyprweb's own card (Breakdance has none; its panel follows the Image
Box): an image above, beside or behind an eyebrow, a title, text and a
button, optionally a link as a whole."""

from .. import tree as T
from . import _layout as L

ELEMENT = {
    "type": "card",
    "v": 2,
    "label": "Card",
    "category": "blocks",
    "icon": "panel-top",
    "inline": {"key": "content.content.title", "mode": "inline", "selector": ".hw-card__title"},
    "fixtures": "FIXTURES",
}

ELEMENT["fixtures"] = [
    {
        "props": {
            "content": {
                "content": {
                    "image": {"url": "/media/team.jpg", "alt": "The team", "width": 1200, "height": 800},
                    "image_options": {"alt": "Our team", "lazy_load": True},
                    "eyebrow": "News",
                    "title": "We <em>moved</em>",
                    "text": "<p>Come by.</p>",
                    "button": {"text": "Read", "link": {"type": "url", "url": "/news"}},
                    "link_whole_card": True,
                    "title_tag": "h2",
                }
            },
            "design": {
                "container": {
                    "content_position": {"@base": "center", "@phone_portrait": "left"},
                    "vertical_alignment": "middle",
                    "width": "360px",
                    "height": "420px",
                    "background": "#fff",
                    "background_hover": "#fafafa",
                    "borders": {"radius": "12px"},
                    "padding": {"top": "20px", "bottom": "20px"},
                    "lift_on_hover": True,
                    "transition_duration": "300ms",
                },
                "image": {
                    "position": "left",
                    "top_at": "tablet_portrait",
                    "width": "45%",
                    "object_position": {"x": 30, "y": 60},
                    "zoom_on_hover": True,
                    "radius": {"tl": "12px", "bl": "12px"},
                },
                "typography": {
                    "eyebrow": {"color": "#c00", "color_hover": "#900"},
                    "title": {"color": "#111", "typography": {"size": "24px"}},
                    "text": {"color": "#555"},
                },
                "button": {"style": "primary"},
                "spacing": {"after_image": "16px", "between": "8px", "container": {"margin_top": "10px"}},
            },
        }
    },
    {
        "props": {
            "content": {
                "content": {
                    "image": {"url": "/media/bg.jpg"},
                    "title": "Over an image",
                    "button": {"text": "", "link": {"type": "url", "url": "/x", "new_tab": True}},
                }
            },
            "design": {
                "image": {
                    "position": "background",
                    "overlay": "rgba(0,0,0,.5)",
                    "overlay_hover": "rgba(0,0,0,.7)",
                    "text_color": "#fff",
                },
                "container": {"height": "380px"},
            },
        }
    },
    {
        "props": {
            "content": {"content": {"title": "No image", "eyebrow": ""}},
            "design": {"image": {"position": "top", "aspect_ratio": "4 / 3"}},
        }
    },
    # Version 1 props, upgraded.
    {
        "props": {
            "image": {"url": "/media/a.jpg", "alt": "A"},
            "image_position": "left",
            "whole_link": True,
            "link": {"type": "url", "url": "/guide"},
            "eyebrow": "",
            "image_zoom": True,
            "button_style": "outline",
            "title_typography": {"size": "30px"},
            "content_padding": {"top": "10px"},
            "valign": "center",
            "align": {"@base": "center", "@phone_portrait": "left"},
        }
    },
]

# Version 1's defaults, merged under its props when it rendered.
_V1_DEFAULTS = {
    "image": {"url": "", "alt": ""},
    "eyebrow": "Guide",
    "title": "Plan your first site",
    "text": "Start with the pages visitors need most, then add the rest as you go.",
    "button_text": "Read the guide",
    "link": {"type": "url", "url": "#"},
    "title_tag": "h3",
    "button_style": "text",
    "button_size": "md",
    "image_position": "top",
    "image_ratio": "16 / 10",
    "image_width": "40%",
    "bg_min_height": "380px",
    "overlay_color": "rgba(17, 20, 24, 0.55)",
    "overlay_text_color": "#ffffff",
    "hover_lift": True,
    "lazy": True,
    "content_padding": {"top": "24px", "right": "24px", "bottom": "28px", "left": "24px"},
    "content_gap": "10px",
    "eyebrow_typography": {
        "size": "13px",
        "weight": "700",
        "transform": "uppercase",
        "letter_spacing": "0.1em",
        "color": "var(--hw-color-primary)",
    },
    "title_typography": {"size": "22px", "line_height": "1.3"},
    "text_typography": {"color": "var(--hw-color-muted)"},
    "background": {"type": "color", "color": "var(--hw-color-background)"},
    "border": {
        "top": "1px",
        "right": "1px",
        "bottom": "1px",
        "left": "1px",
        "style": "solid",
        "color": "var(--hw-color-border)",
    },
    "radius": {"tl": "14px", "tr": "14px", "br": "14px", "bl": "14px"},
    "shadow": [{"x": 0, "y": 1, "blur": 3, "spread": 0, "color": "rgba(17, 20, 24, 0.06)"}],
    "shadow:hover": [{"x": 0, "y": 14, "blur": 32, "spread": -8, "color": "rgba(17, 20, 24, 0.18)"}],
    "overflow": "hidden",
}
_VALIGN = {"flex-start": "top", "center": "middle", "flex-end": "bottom"}
_SIZES = {"sm": "small", "md": "default", "lg": "large"}


def _typo(v):
    """A version 1 typography value (color inside) as a typography section."""
    if not isinstance(v, dict) or not v:
        return None
    if T._responsive(v):
        return {"typography": v}
    t = {k: x for k, x in v.items() if k != "color"}
    out = {}
    if v.get("color"):
        out["color"] = v["color"]
    if t:
        out["typography"] = t
    return out or None


def UPGRADE(p: dict) -> dict:
    """Cards saved before Hyprweb took Breakdance's settings, with the
    defaults they rendered with then."""
    p = {**_V1_DEFAULTS, **p}
    out: dict = {}
    put = L.putter(out)
    c, d = "content.content.", "design."
    img = p.pop("image", None)
    if isinstance(img, dict) and img.get("url") or isinstance(img, dict) and "$dyn" in img:
        put(c + "image", img)
    put(c + "image_options.lazy_load", True if p.pop("lazy", None) else None)
    put(c + "eyebrow", p.pop("eyebrow", None))
    put(c + "title", p.pop("title", None))
    put(c + "text", p.pop("text", None))
    put(c + "title_tag", p.pop("title_tag", None))
    put(c + "button.text", p.pop("button_text", None))
    put(c + "button.link", p.pop("link", None))
    put(c + "link_whole_card", True if p.pop("whole_link", None) else None)
    style = p.pop("button_style", None) or "primary"
    size = _SIZES.get(p.pop("button_size", None) or "")
    if style == "outline":
        put(d + "button.style", "custom")
        put(d + "button.custom.outline", True)
        put(d + "button.custom.size.size", size)
    else:
        put(d + "button.style", style)
    pos = p.pop("image_position", None) or "top"
    put(d + "image.position", pos)
    if pos == "left":
        put(d + "image.top_at", "phone_landscape")
    put(d + "image.aspect_ratio", p.pop("image_ratio", None))
    put(d + "image.width", p.pop("image_width", None))
    bg_h = p.pop("bg_min_height", None)
    if pos == "background":
        put(d + "container.height", bg_h)
    put(d + "image.overlay", p.pop("overlay_color", None))
    put(d + "image.text_color", p.pop("overlay_text_color", None))
    op = p.pop("object_position", None)
    if isinstance(op, str) and len(op.split()) == 2 and all(x.endswith("%") for x in op.split()):
        try:
            x, y = (float(v[:-1]) for v in op.split())
            put(
                d + "image.object_position",
                {"x": int(x) if x.is_integer() else x, "y": int(y) if y.is_integer() else y},
            )
        except ValueError:
            pass
    put(d + "image.zoom_on_hover", True if p.pop("image_zoom", None) else None)
    put(d + "container.lift_on_hover", True if p.pop("hover_lift", None) else None)
    put(d + "container.padding", p.pop("content_padding", None))
    put(d + "spacing.between", p.pop("content_gap", None))
    put(d + "container.content_position", p.pop("align", None))
    put(d + "container.vertical_alignment", _VALIGN.get(p.pop("valign", None) or ""))
    put(d + "typography.eyebrow", _typo(p.pop("eyebrow_typography", None)))
    put(d + "typography.title", _typo(p.pop("title_typography", None)))
    put(d + "typography.text", _typo(p.pop("text_typography", None)))
    bg = p.pop("background", None)
    bg = bg.get("@base") if T._responsive(bg) else bg
    if isinstance(bg, dict) and bg.get("color"):
        put(d + "container.background", bg["color"])
    bgh = p.pop("background:hover", None)
    if isinstance(bgh, dict) and bgh.get("color"):
        put(d + "container.background_hover", bgh["color"])
    L.borders(p, "design.container.borders", out, put)
    put(d + "container.width", p.pop("width", None))
    put(d + "container.height", p.pop("min_height", None))
    return L.finish(out, p)

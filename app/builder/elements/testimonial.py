"""Fancy Testimonial: Breakdance's Fancy Testimonial, a quote with a title,
stars, a name, an occupation, a button and an image beside it. The type
keeps Hyprweb's older name, testimonial."""

from .. import tree as T

ELEMENT = {
    "type": "testimonial",
    "v": 2,
    "label": "Fancy Testimonial",
    "category": "blocks",
    "icon": "message-square-quote",
    "fixtures": "FIXTURES",
}

_QUOTE = {"svg": '<path d="M3 21c3 0 7-1 7-8V5H3v8h4"/>', "kind": "fill"}
ELEMENT["fixtures"] = [
    {
        "props": {
            "content": {
                "content": {
                    "image": {"url": "/media/anita.jpg", "alt": "Anita", "width": 800, "height": 800},
                    "image_options": {"size": "medium", "alt": "Photo of <Anita>"},
                    "stars": "two",
                    "title": "Opinion & more",
                    "testimonial": "It's <great>.",
                    "name": "Anita",
                    "occupation": "Designer",
                    "button": {"text": "Read", "link": {"type": "url", "url": "/r"}},
                }
            },
            "design": {
                "layout": {
                    "width": {"@base": "900px", "@phone_portrait": "100%"},
                    "stack_vertically_at": "phone_landscape",
                    "content_position": "center",
                },
                "wrapper": {
                    "boxed": True,
                    "background": "#fafafa",
                    "padding": {"padding": {"@base": {"top": "20px", "bottom": "20px"}}},
                    "borders": {
                        "radius": "4px",
                        "border": {"all": {"width": "1px", "style": "solid", "color": "#ddd"}},
                        "shadow": [{"x": 0, "y": 2, "blur": 4, "color": "#0002"}],
                    },
                },
                "image": {
                    "position": "right",
                    "width": {"@base": "300px", "@tablet_portrait": "200px"},
                    "height": "300px",
                    "borders": {"radius": "50%"},
                },
                "quotes": {
                    "icon": _QUOTE,
                    "color": "#ccc",
                    "size": {"@base": "60px", "@phone_portrait": "30px"},
                },
                "typography": {
                    "title": {"color": "#f00", "typography": {"size": "12px"}},
                    "testimonial": {
                        "typography": {"@base": {"size": "30px"}, "@phone_portrait": {"size": "20px"}},
                        "text_align": "left",
                    },
                    "name": {"color": "#111"},
                    "occupation": {"typography": {"style": "italic"}},
                },
                "stars": {"position": "0", "color": "#fc0", "size": "20px"},
                "button": {
                    "style": "custom",
                    "custom": {"background": "#000", "typography": {"color": "#fff"}},
                },
                "spacing": {
                    "after_image": "30px",
                    "below_title": "10px",
                    "below_testimonial": "12px",
                    "below_stars": "8px",
                    "below_name": "4px",
                    "below_occupation": "2px",
                    "wrapper": {"margin_top": "10px", "margin_bottom": "20px"},
                },
            },
        }
    },
    {
        "props": {
            "content": {"content": {"testimonial": "Short.", "stars": "four"}},
            "design": {
                "image": {"disable": True, "position": "left"},
                "layout": {"content_position": "right", "stack_vertically_at": "base"},
            },
        }
    },
    {
        "props": {
            "content": {
                "content": {"testimonial": "Odd stars", "stars": "zero", "image": {"url": "/media/x.jpg"}}
            },
            "design": {"layout": {"content_position": "left"}, "button": {"style": "text"}},
        }
    },
]

_STARS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}
# Version 1's values that weren't stored because they were its defaults.
_V1 = {
    "layout": "card",
    "rating": 5,
    "card_background": {"type": "color", "color": "var(--hw-color-background)"},
    "card_border": {
        "top": "1px",
        "right": "1px",
        "bottom": "1px",
        "left": "1px",
        "style": "solid",
        "color": "var(--hw-color-border)",
    },
    "card_radius": {"tl": "16px", "tr": "16px", "br": "16px", "bl": "16px"},
    "card_padding": {"top": "32px", "right": "32px", "bottom": "32px", "left": "32px"},
    "card_shadow": [{"x": 0, "y": 8, "blur": 24, "spread": -12, "color": "rgba(17, 20, 24, 0.16)"}],
    "content_gap": "20px",
    "author_gap": "14px",
    "avatar_size": "56px",
    "avatar_radius": {"tl": "50%", "tr": "50%", "br": "50%", "bl": "50%"},
    "star_size": "18px",
    "star_color": "var(--hw-color-accent)",
    "quote_typography": {"size": "18px", "line_height": "1.6", "color": "var(--hw-color-heading)"},
    "name_typography": {"weight": "700", "style": "normal", "color": "var(--hw-color-heading)"},
    "role_typography": {"size": "14px", "color": "var(--hw-color-muted)"},
}


def _typo(v):
    """A version 1 typography value ({size, ..., color}) as a typography
    section ({color, typography})."""
    if not isinstance(v, dict) or not v:
        return None
    per_bp = v if T._responsive(v) else {"@base": v}
    per_bp = {bp: x for bp, x in per_bp.items() if isinstance(x, dict)}
    color = next((x["color"] for x in per_bp.values() if x.get("color")), None)
    typo = {bp: {k: x for k, x in t.items() if k != "color"} for bp, t in per_bp.items()}
    typo = {bp: t for bp, t in typo.items() if t}
    out = {}
    if color:
        out["color"] = color
    if typo:
        out["typography"] = typo if T._responsive(v) else typo.get("@base")
    return out or None


def _radius(v):
    if isinstance(v, dict) and not T._responsive(v):
        vals = [v.get(k) for k in ("tl", "tr", "br", "bl")]
        if all(x == vals[0] for x in vals) and vals[0] not in (None, ""):
            return vals[0]
    return v


def UPGRADE(p: dict) -> dict:
    """Testimonials saved before Hyprweb took Breakdance's settings."""
    p = {**_V1, **p}
    out: dict = {}
    put = lambda path, v: T.set_path(out, path, v) if v not in (None, "", {}, []) else None  # noqa: E731
    c, d = "content.content.", "design."
    put(c + "testimonial", p.pop("quote", None))
    put(c + "name", p.pop("name", None))
    put(c + "occupation", p.pop("role", None))
    avatar = p.pop("avatar", None)
    has_photo = isinstance(avatar, dict) and avatar.get("url")
    if has_photo:
        put(c + "image", avatar)
    else:
        put(d + "image.disable", True)
    try:
        rating = round(float(p.pop("rating", 0) or 0))
    except (TypeError, ValueError):
        rating = 0
    put(c + "stars", _STARS.get(min(rating, 5)))
    put(d + "stars.position", "0")
    p.pop("logo", None)
    p.pop("logo_height", None)
    layout = p.pop("layout", None)
    card = {
        k: p.pop(k, None)
        for k in ("card_background", "card_border", "card_radius", "card_padding", "card_shadow")
    }
    if layout == "card":
        put(d + "wrapper.boxed", True)
        bg = card["card_background"]
        put(d + "wrapper.background", bg.get("color") if isinstance(bg, dict) else bg)
        put(d + "wrapper.padding.padding", card["card_padding"])
        put(
            d + "wrapper.borders.border",
            T._map_resp(card["card_border"], T._v1_border) if card["card_border"] else None,
        )
        put(d + "wrapper.borders.radius", _radius(card["card_radius"]))
        put(d + "wrapper.borders.shadow", card["card_shadow"])
    if layout in ("centered", "card"):
        put(d + "layout.stack_vertically_at", "base")
    put(d + "layout.content_position", "center" if layout == "centered" else "left")
    size = p.pop("avatar_size", None)
    put(d + "image.width", size)
    put(d + "image.height", size)
    put(d + "image.borders.radius", _radius(p.pop("avatar_radius", None)))
    put(d + "stars.size", p.pop("star_size", None))
    put(d + "stars.color", p.pop("star_color", None))
    p.pop("star_empty_color", None)
    put(d + "typography.testimonial", _typo(p.pop("quote_typography", None)))
    put(d + "typography.name", _typo(p.pop("name_typography", None)))
    put(d + "typography.occupation", _typo(p.pop("role_typography", None)))
    gap = p.pop("content_gap", None)
    for k in ("below_stars", "below_testimonial", "below_name"):
        put(d + "spacing." + k, gap)
    put(d + "spacing.after_image", p.pop("author_gap", None))
    p = T.upgrade_common(p)
    if p.get("settings"):
        out = T.merge(out, {"settings": p.pop("settings")})
    return out

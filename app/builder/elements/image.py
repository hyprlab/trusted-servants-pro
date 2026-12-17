"""Image: Breakdance's Image (Image2), an <img> from the media library or
an address, with its size, effects and borders."""

from .. import tree as T
from ._upgrade_b import Out, base, focus_point, start

ELEMENT = {
    "type": "image",
    "v": 2,
    # TS Pro: drawn as its block was, styled by the site theme (render.is_theme),
    # and drawn by the server in the canvas too.
    "theme": True,
    "ssr": True,
    "label": "Image",
    "category": "ts_content",
    "order": 15,
    "icon": "image",
    "fixtures": [
        {
            "props": {
                "content": {
                    "image": {
                        "from": "media_library",
                        "lazy_load": True,
                        "alt": "custom",
                        "custom_alt": 'A "dog" & cat',
                        "media": {"url": "/media/a.jpg", "alt": "Dog", "width": 800, "height": 600},
                        "set_html_width_height": True,
                        "width": 800,
                        "height": 600,
                    }
                },
                "design": {
                    "image": {
                        "width": {"@base": "400px", "@phone_portrait": "100%"},
                        "max_width": "90%",
                        "aspect_ratio": "16/9",
                        "object_fit": "cover",
                        "object_position": {"x": 30, "y": 70},
                    },
                    "effects": {
                        "opacity": 0.8,
                        "opacity_hover": 1,
                        "filters": {
                            "filters": [{"type": "grayscale", "amount": "100%"}],
                            "filters_hover": [{"type": "grayscale", "amount": "0%"}],
                        },
                        "transition_duration": "300ms",
                        "blend_mode": "multiply",
                    },
                    "borders": {
                        "radius": "12px",
                        "shadow": [{"x": 0, "y": 4, "blur": 8, "color": "#0003"}],
                        "border": {"all": {"width": "1px", "style": "solid", "color": "#ddd"}},
                    },
                    "spacing": {"margin_top": "10px", "margin_bottom": "20px"},
                },
            }
        },
        {
            "props": {
                "content": {
                    "image": {
                        "from": "url",
                        "url": "https://example.com/x.png?a=1&b=2",
                        "alt_when_from_url": "custom",
                        "custom_alt_when_from_url": "Logo",
                    }
                },
                "design": {
                    "image": {
                        "height": "200px",
                        "aspect_ratio": "custom",
                        "custom_ratio": {"width": 3, "height": {"@base": 2, "@phone_portrait": 1}},
                    }
                },
            }
        },
        {
            "props": {
                "content": {
                    "image": {
                        "from": "media_library",
                        "alt": "decorative",
                        "media": {"url": "/media/b.jpg", "alt": "B"},
                    }
                }
            }
        },
        {
            "props": {
                "content": {
                    "image": {
                        "from": "media_library",
                        "media": {"url": "/media/c.jpg", "alt": "C"},
                        "caption": "Old caption",
                        "link": {"type": "url", "url": "/x"},
                    }
                },
                "design": {"image": {"width": "100%", "height": "300px", "object_fit": "cover"}},
            }
        },
        {"props": {"content": {"image": {"media": {"url": "/media/d.jpg"}, "lightbox": True}}}},
    ],
}

RATIOS = {"1/1", "4/3", "3/2", "16/9", "8/5"}


def _ratio(v):
    """An old aspect ratio ("3 / 2") as Breakdance's choice."""
    if not isinstance(v, str) or v.strip() in ("", "auto"):
        return None, None
    compact = v.replace(" ", "")
    if compact in RATIOS:
        return compact, None
    parts = compact.split("/")
    try:
        w, h = float(parts[0]), float(parts[1] if len(parts) > 1 else 1)
    except (ValueError, IndexError):
        return None, None
    num = lambda x: int(x) if x.is_integer() else x  # noqa: E731
    return "custom", {"width": num(w), "height": num(h)}


def _map(v, fn):
    if T._responsive(v):
        out = {k: fn(x) for k, x in v.items()}
        return {k: x for k, x in out.items() if x not in (None, "")} or None
    return fn(v)


def UPGRADE(p: dict) -> dict:
    """Images saved before Hyprweb took Breakdance's settings. Their caption,
    link and lightbox are kept, wrapping the image as before."""
    rest = start(p, {"image": {"url": "", "alt": ""}, "link_to": "", "lazy": True})
    out = Out()
    c, d = "content.image.", "design.image."
    out.put(c + "from", "media_library")
    image = rest.pop("image", None)
    if isinstance(image, dict) and ("$dyn" in image or image.get("url")):
        out.put(c + "media", image)
    alt_text = rest.pop("alt", None)
    if isinstance(alt_text, str) and alt_text:
        out.put(c + "alt", "custom")
        out.put(c + "custom_alt", alt_text)
    else:
        out.put(c + "alt", "from_media_library")
    if rest.pop("lazy", None):
        out.put(c + "lazy_load", True)
    out.put(c + "caption", rest.pop("caption", None))
    link_to = rest.pop("link_to", None)
    link = rest.pop("link", None)
    if link_to == "url" and isinstance(link, dict) and (link.get("url") or link.get("id")):
        out.put(c + "link", link)
    elif link_to == "lightbox":
        out.put(c + "lightbox", True)
    out.put(d + "width", rest.pop("img_width", None))
    out.put(d + "height", rest.pop("img_height", None))
    out.put(d + "object_fit", rest.pop("fit", None))
    out.put(d + "object_position", focus_point(rest.pop("object_position", None)))
    ratio = rest.pop("aspect_ratio", None)
    kind, custom = _ratio(base(ratio))
    if kind:
        out.put(d + "aspect_ratio", kind)
        out.put(d + "custom_ratio", custom)
    out.put("design.borders.radius", rest.pop("img_radius", None))
    out.put("design.borders.shadow", rest.pop("img_shadow", None))
    hover = rest.pop("hover_effect", None)
    if hover == "grayscale":
        out.put("design.effects.filters.filters", [{"type": "grayscale", "amount": "100%"}])
        out.put("design.effects.filters.filters_hover", [{"type": "grayscale", "amount": "0%"}])
        out.put("design.effects.transition_duration", "300ms")
    elif hover in ("zoom", "lift"):
        move = (
            {"type": "scale", "scale": 1.06}
            if hover == "zoom"
            else {"type": "translate", "translate_x": "0px", "translate_y": "-4px"}
        )
        out.put("settings.advanced.wrapper_hover.effects.transform.transforms", [move])
        out.put(
            "settings.advanced.wrapper.effects.transition",
            [
                {
                    "duration": "500ms" if hover == "zoom" else "250ms",
                    "timing_function": "ease",
                    "property": "all",
                }
            ],
        )
    cap_typo = rest.pop("caption_typography", None)
    cap_align = rest.pop("caption_align", None)
    cap_gap = rest.pop("caption_gap", None)
    if out.p.get("content", {}).get("image", {}).get("caption"):
        from ..csstpl import typography as typo_css

        decls = typo_css(base(cap_typo)) if isinstance(base(cap_typo), dict) else ""
        if cap_align:
            decls += f"text-align:{cap_align};"
        if cap_gap:
            decls += f"margin-top:{cap_gap};"
        if decls:
            out.custom_css(f"%%SELECTOR%% figcaption {{ {decls} }}")
    align = rest.pop("align", None)
    if align and out.p.get("content", {}).get("image", {}).get("caption"):
        rest.setdefault("align_self", align)
    rest.pop("_aspect_ratio", None)
    return out.finish(rest)

"""Section: Breakdance's Section, the full-width band a page is made of, with
its contained inner box (Size), LayoutV2, fancy background, shape dividers
and the colors of the buttons inside it."""

from .. import tree as T
from . import _layout as L

TAGS = ["section", "div", "header", "footer", "article", "main", "aside", "nav", "a"]

ELEMENT = {
    "type": "section",
    "v": 2,
    "label": "Section",
    "category": "basic",
    "icon": "rectangle-horizontal",
    "container": True,
    "tag_options": TAGS,
    "fixtures": "FIXTURES",
}

_BG_VIDEO = {
    "color": "#111",
    "type": "video",
    "video": {"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
    "video_settings": {
        "fallback_image": {"url": "/media/poster.jpg"},
        "play_on_mobile": True,
        "no_loop": True,
        "pause_when_out_of_view": True,
        "youtube_privacy_mode": True,
        "start_time": 5,
        "end_time": 30,
        "zoom": {"@base": "120%", "@phone_portrait": "150%"},
        "offsety": "20px",
        "offsetx": "10px",
    },
    "overlay": {
        "color": "rgba(0,0,0,.4)",
        "color_hover": "rgba(0,0,0,.6)",
        "opacity": 0.8,
        "opacity_hover": 1,
        "effects": {
            "blend_mode": "multiply",
            "filter": {
                "filters": [{"type": "blur", "blur_amount": "2px"}],
                "filters_hover": [{"type": "grayscale", "amount": "50%"}],
            },
        },
    },
    "transition_duration": "400ms",
}
_SHAPE = '<path fill="currentColor" d="M0,320L0,262L1440,36L1440,320Z"></path>'
ELEMENT["fixtures"] = [
    {
        "props": {
            "settings": {"advanced": {"tag": "header"}},
            "design": {
                "layout_v2": {
                    "layout": "horizontal",
                    "h_align": "space-between",
                    "h_vertical_align": "center",
                    "h_gap": {"@base": "24px", "@phone_portrait": "8px"},
                    "h_vertical_at": "tablet_portrait",
                    "h_alignment_when_vertical": "flex-start",
                },
                "background": {
                    "color": "#fff",
                    "color_hover": "#eee",
                    "type": "image",
                    "image": {"@base": {"url": "/media/a.jpg"}, "@phone_portrait": {"url": "/media/b.jpg"}},
                    "image_hover": {"url": "/media/c.jpg"},
                    "lazy_load": True,
                    "image_settings": {
                        "size": "custom",
                        "width": "50%",
                        "height": "auto",
                        "width_hover": "60%",
                        "height_hover": "auto",
                        "repeat": "no-repeat",
                        "position": "custom",
                        "custom_position": {"x": 20, "y": 80},
                        "attachment": "fixed",
                        "unset_image_at": "phone_landscape",
                    },
                },
                "text_colors": {
                    "headings": "#111",
                    "text": "#333",
                    "link": "#00f",
                    "link_hover": "#f00",
                    "brand": "#0a0",
                },
                "buttons": {
                    "primary": {
                        "background": "#000",
                        "background_hover": "#333",
                        "typography": {"color": "#fff"},
                    }
                },
                "size": {
                    "height": "custom",
                    "custom_height": "80vh",
                    "min_height": "400px",
                    "width": {"@base": "custom", "@tablet_portrait": "full"},
                    "container_width": "960px",
                },
                "spacing": {
                    "padding": {
                        "@base": {"top": "80px", "bottom": "80px"},
                        "@phone_portrait": {"top": "40px", "bottom": "40px"},
                    },
                    "margin_top": "10px",
                    "margin_bottom": "20px",
                },
                "dividers": {
                    "shape_dividers_section": {
                        "dividers": [
                            {
                                "shape": _SHAPE,
                                "color": "#f5f5f5",
                                "flip_horizontally": "yes",
                                "position": "bottom",
                                "width": "150%",
                                "height": {"@base": "120px", "@phone_portrait": "60px"},
                                "bring_to_front": True,
                            },
                            {
                                "shape": "custom",
                                "custom_shape": '<svg viewBox="0 0 10 10"><path d="M0 0h10v10z"/></svg>',
                            },
                        ]
                    }
                },
                "borders": {
                    "radius": "12px",
                    "border": {"all": {"width": "1px", "style": "solid", "color": "#ddd"}},
                    "shadow": [{"x": 0, "y": 2, "blur": 4, "color": "rgba(0,0,0,.1)"}],
                },
            },
        }
    },
    {
        "props": {
            "design": {
                "layout_v2": {
                    "layout": "grid",
                    "g_items_per_row": {"@base": 3, "@phone_portrait": 1},
                    "g_space_between_items": "20px",
                    "advanced": {"item_vertical_alignment": "center", "item_horizontal_alignment": "start"},
                },
                "size": {"height": "viewport"},
                "background": _BG_VIDEO,
            }
        }
    },
    {
        "props": {
            "design": {
                "layout_v2": {
                    "layout": "advanced",
                    "a_display": "grid",
                    "a_g_grid_template": "auto / 1fr 2fr",
                    "a_g_gap": "10px",
                    "a_g_grid_auto_flow": "row dense",
                },
                "background": {
                    "type": "slideshow",
                    "slideshow": [{"image": {"url": "/media/1.jpg"}}, {"image": {"url": "/media/2.jpg"}}],
                    "slideshow_settings": {
                        "slide_duration": "4000ms",
                        "transition_effect": "fade",
                        "effect_duration": "800ms",
                        "ken_burns": "out",
                        "zoom": 1.3,
                        "origin_": "40%",
                        "play_only_once": True,
                    },
                    "overlay": {
                        "type": "gradient",
                        "gradient": "linear-gradient(90deg, red, blue)",
                        "gradient_animation": {"speed": "8s"},
                        "lazy_load": True,
                    },
                },
            }
        }
    },
    {
        "props": {
            "design": {
                "layout": {
                    "align": "center",
                    "vertical_align": "center",
                    "gap": "12px",
                    "horizontal": {"align": "space-between", "vertical_at": "phone_landscape"},
                },
                "background": {
                    "type": "gradient",
                    "gradient": {"value": "linear-gradient(45deg, #fff, #000)", "degree": 120},
                    "gradient_animation": {"scale": "300%", "speed": "5s"},
                    "overlay": {
                        "type": "image",
                        "image": {"url": "/media/o.jpg"},
                        "image_hover": {"url": "/media/o2.jpg"},
                        "image_settings": {
                            "size": "cover",
                            "position": "center top",
                            "unset_image_at": "tablet_portrait",
                        },
                    },
                },
            }
        }
    },
    {
        "props": {
            "design": {
                "layout_v2": {
                    "layout": "advanced",
                    "a_display": "flex",
                    "a_f_flex_direction": {"@base": "row", "@phone_portrait": "column"},
                    "a_f_align_items": "stretch",
                    "a_f_flex_wrap": "wrap",
                    "a_f_gap": "4px",
                    "a_f_text_align": "right",
                },
                "background": {"type": "video", "video": "/media/clip.mp4"},
            }
        }
    },
    # Version 1 props, upgraded.
    {
        "props": {
            "tag": "footer",
            "gap": "28px",
            "padding": {"@base": {"top": "40px"}},
            "width_mode": "full",
            "min_height_section": "60vh",
            "vertical_align": "center",
            "video_url": "/media/v.mp4",
            "video_poster": {"url": "/media/p.jpg"},
            "divider_top": "wave",
            "divider_top_color": "#fff",
            "divider_bottom": "tilt",
            "divider_bottom_flip": True,
            "divider_bottom_height": "80px",
            "background": {"type": "color", "color": "#eee"},
            "border": {"top": "1px", "color": "#ccc"},
        }
    },
]

# Version 1 shape dividers, drawn from the top in a 1200 by 90 box.
_V1_SHAPES = {
    "wave": "M0,40 C150,90 350,0 600,40 C850,80 1050,10 1200,40 L1200,0 L0,0 Z",
    "curve": "M0,0 C300,90 900,90 1200,0 Z",
    "tilt": "M0,0 L1200,0 L1200,60 Z",
    "triangle": "M0,0 L600,80 L1200,0 Z",
    "zigzag": "M0,0 L100,40 L200,0 L300,40 L400,0 L500,40 L600,0 L700,40 L800,0 L900,40 L1000,0 L1100,40 L1200,0 Z",
}


def _v1_divider(p: dict, side: str) -> dict | None:
    shape = p.pop(f"divider_{side}", None)
    color = p.pop(f"divider_{side}_color", None)
    height = p.pop(f"divider_{side}_height", None)
    flip = p.pop(f"divider_{side}_flip", None)
    if shape not in _V1_SHAPES:
        return None
    # Breakdance turns top dividers upside down; the old ones hung from the
    # top, and the bottom ones were the same shape turned half a circle.
    turn = "matrix(1 0 0 -1 0 90)" if side == "top" else "rotate(180 600 45)"
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 90" preserveAspectRatio="none">'
        f'<path fill="currentColor" transform="{turn}" d="{_V1_SHAPES[shape]}"/></svg>'
    )
    out = {
        "shape": "custom",
        "custom_shape": svg,
        "position": side,
        "color": color or "currentColor",
        "height": height or "60px",
    }
    if flip:
        out["flip_horizontally"] = "yes"
    return out


def UPGRADE(p: dict) -> dict:
    """Sections saved before Hyprweb took Breakdance's settings."""
    p = dict(p)
    out: dict = {}
    put = L.putter(out)
    put("settings.advanced.tag", p.pop("tag", None))
    width_mode, container = p.pop("width_mode", None), p.pop("container_width", None)
    if container not in (None, ""):
        put(
            "design.size.width",
            T._map_resp(width_mode, lambda v: "full" if v == "full" else "custom")
            if width_mode not in (None, "")
            else "custom",
        )
        put("design.size.container_width", container)
    else:
        put(
            "design.size.width",
            T._map_resp(width_mode, lambda v: "full" if v == "full" else None)
            if width_mode not in (None, "")
            else None,
        )
    mh = p.pop("min_height_section", None)
    if mh not in (None, ""):
        put("design.size.height", "custom")
        put("design.size.min_height", mh)
    valign = p.pop("vertical_align", None)
    justify = p.pop("justify", None)
    put(
        "design.layout_v2",
        L.layout_v2(
            p.pop("direction", None),
            p.pop("align_items", None),
            valign if valign not in (None, "") else justify,
            p.pop("gap", None),
            p.pop("wrap", None),
            p.pop("text_align", None),
            default_align="stretch",
        ),
    )
    put("design.spacing.padding", p.pop("padding", None))
    bg = L.background(p.pop("background", None)) or {}
    video, poster = p.pop("video_url", None), p.pop("video_poster", None)
    if video:
        bg["type"] = "video"
        bg["video"] = {"url": video}
        if isinstance(poster, dict) and poster.get("url"):
            bg["video_settings"] = {"fallback_image": poster}
    put("design.background", bg)
    dividers = [d for d in (_v1_divider(p, "top"), _v1_divider(p, "bottom")) if d]
    put("design.dividers.shape_dividers_section.dividers", dividers)
    L.borders(p, "design.borders", out, put)
    return L.finish(out, p)

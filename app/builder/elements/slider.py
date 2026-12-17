"""Advanced Slider: Breakdance's Advanced Slider, a Swiper slider whose
slides (Advanced Slide) hold any elements. The Slider design section is the
slider atom (_swiper.css, _swiper.html, static/site/components/slider.js)."""

from .. import tree as T

_VIDEO = {
    "title": "Sample Videos / Dummy Videos For Demo Use",
    "provider": "youtube",
    "url": "https://www.youtube.com/watch?v=EngW7tLk6R8",
    "embedUrl": "https://www.youtube.com/embed/EngW7tLk6R8?feature=oembed",
    "thumbnail": "https://i.ytimg.com/vi/EngW7tLk6R8/hqdefault.jpg",
    "format": "video",
    "type": "oembed",
    "videoId": "EngW7tLk6R8",
    "source": "youtube",
}

ELEMENT = {
    "type": "slider",
    "v": 2,
    "label": "Advanced Slider",
    "category": "advanced",
    "icon": "gallery-horizontal",
    "container": True,
    "children": ["slide"],
    "uses_items": True,
    # Breakdance's three sample slides: a heading, an image beside a
    # heading, and a video.
    "default_children": [
        {
            "type": "slide",
            "props": {"design": {"background": {"layers": {"@base": []}}}},
            "children": [
                {
                    "type": "heading",
                    "props": {"content": {"content": {"text": "Put anything you want in a slide."}}},
                },
            ],
        },
        {
            "type": "slide",
            "props": {},
            "children": [
                {
                    "type": "columns",
                    "children": [
                        {
                            "type": "column",
                            "props": {"design": {"size": {"width": "31.57%"}}},
                            "children": [
                                {"type": "image"},
                            ],
                        },
                        {
                            "type": "column",
                            "props": {
                                "design": {
                                    "size": {"width": "68.43%"},
                                    "layout": {"vertical_align": {"@base": "center"}},
                                }
                            },
                            "children": [
                                {
                                    "type": "heading",
                                    "props": {
                                        "content": {"content": {"text": "Advanced Slider"}},
                                        "design": {"spacing": {"margin_bottom": {"@base": "10px"}}},
                                    },
                                },
                            ],
                        },
                    ],
                },
            ],
        },
        {
            "type": "slide",
            "props": {},
            "children": [
                {
                    "type": "video",
                    "props": {
                        "content": {"video": {"video": _VIDEO}, "youtube": {"loading_method": "lightweight"}},
                        "design": {"container": {"width": {"@base": "600px"}}},
                    },
                },
            ],
        },
    ],
    "fixtures": "FIXTURES",
}

_SLIDE = {
    "type": "slide",
    "props": {},
    "children": [{"type": "text", "props": {"content": {"content": {"text": "A"}}}}],
}
_ICON = {"svg": '<path d="m9 18 6-6-6-6"/>', "kind": "stroke"}
ELEMENT["fixtures"] = [
    {
        "props": {
            "design": {
                "container": {
                    "width": {"@base": "900px", "@phone_portrait": "100%"},
                    "height": "custom",
                    "custom_height": {"@base": "500px", "@tablet_portrait": "360px"},
                },
                "slider": {
                    "settings": {
                        "effect": "coverflow",
                        "coverflow": {"shadow": True, "depth": "120px", "rotate": "10px", "stretch": "4px"},
                        "speed": "600ms",
                        "infinite": "enabled",
                        "center_slides": True,
                        "autoplay": "enabled",
                        "autoplay_settings": {
                            "speed": "4000ms",
                            "stop_on_interaction": True,
                            "pause_on_hover": True,
                        },
                        "advanced": {
                            "swipe_on_scroll": True,
                            "auto_height": True,
                            "between_slides": {"@base": "20px", "@phone_portrait": "10px"},
                            "slides_per_view": {"@base": 3, "@tablet_portrait": 2},
                            "initial_slide": 1,
                            "one_per_view_at": "phone_landscape",
                            "slides_per_group": {"@base": 2},
                            "disable_keyboard_control": True,
                            "play_animations_on": "transition_start",
                        },
                    },
                    "arrows": {
                        "color": "#ff0000",
                        "size": {"@base": "32px", "@phone_portrait": "20px"},
                        "space_to_slides": "10px",
                        "space_to_edge": {"@base": "8px"},
                        "custom_icons": {"next": _ICON, "previous": _ICON},
                    },
                    "pagination": {
                        "type": "bullets",
                        "bullets": {
                            "color": "#00f",
                            "size": {"@base": "12px"},
                            "space_between": "10px",
                            "radius": "2px",
                        },
                        "margin": "16px",
                    },
                },
                "spacing": {
                    "margin_top": "10px",
                    "margin_bottom": {"@base": "30px", "@phone_portrait": "12px"},
                },
            }
        },
        "children": [_SLIDE, _SLIDE],
    },
    {
        "props": {
            "design": {
                "container": {"height": "viewport"},
                "slider": {
                    "arrows": {"overlay": True},
                    "pagination": {
                        "type": "progressbar",
                        "overlay": True,
                        "margin": "6px",
                        "progress_bar": {
                            "background": "#eee",
                            "progress": "#111",
                            "height": "6px",
                            "position": "top",
                        },
                    },
                },
            }
        },
        "children": [_SLIDE],
    },
    {
        "props": {
            "design": {
                "slider": {
                    "arrows": {"disable": True},
                    "pagination": {"type": "progressbar", "progress_bar": {"position": "bottom"}},
                }
            }
        }
    },
    {
        "props": {
            "design": {
                "slider": {
                    "arrows": {"space_to_edge": "4px"},
                    "pagination": {
                        "type": "fraction",
                        "fraction": {"color": "#333", "typography": {"size": "14px"}},
                    },
                }
            }
        }
    },
    {
        "props": {
            "design": {
                "slider": {
                    "settings": {"effect": "fade"},
                    "pagination": {"type": "none"},
                    "arrows": {"size": "24px"},
                }
            }
        }
    },
]


def _num(v, default=None):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _count(v):
    n = _num(v, 1)
    return int(n) if n.is_integer() else n


def _ms(v):
    """Seconds (version 1's autoplay delay) as milliseconds."""
    n = _num(v)
    if n is None:
        return None
    ms = n * 1000
    return f"{int(ms) if float(ms).is_integer() else ms}ms"


def _resp(v, fn):
    if T._responsive(v):
        return {k: fn(x) for k, x in v.items()}
    return fn(v)


# Version 1's values that weren't stored because they were its defaults.
_V1 = {
    "effect": "slide",
    "per_view": 1,
    "slide_gap": "24px",
    "loop": True,
    "autoplay": False,
    "autoplay_delay": 5,
    "pause_on_hover": True,
    "arrows": True,
    "dots": True,
}


def UPGRADE(p: dict) -> dict:
    """Sliders saved before Hyprweb took Breakdance's settings."""
    p = {**_V1, **p}
    out: dict = {}
    put = lambda path, v: T.set_path(out, path, v) if v not in (None, "", {}, []) else None  # noqa: E731
    s = "design.slider.settings."
    put(s + "effect", "fade" if p.pop("effect", None) == "fade" else None)
    put(s + "infinite", "enabled" if p.pop("loop", None) else None)
    autoplay = p.pop("autoplay", None)
    delay, hover = p.pop("autoplay_delay", None), p.pop("pause_on_hover", None)
    if autoplay:
        put(s + "autoplay", "enabled")
        put(s + "autoplay_settings.speed", _ms(delay))
        put(s + "autoplay_settings.pause_on_hover", True if hover else None)
    per_view = p.pop("per_view", None)
    if per_view not in (None, "", 1, "1"):
        put(s + "advanced.slides_per_view", _resp(per_view, _count))
    put(s + "advanced.between_slides", p.pop("slide_gap", None))
    speed = p.pop("transition_speed", None)
    put(s + "speed", speed if speed in (None, "") or not T._responsive(speed) else speed.get("@base"))
    if not p.pop("arrows", None):
        put("design.slider.arrows.disable", True)
    if not p.pop("dots", None):
        put("design.slider.pagination.type", "none")
    put("design.slider.arrows.size", p.pop("arrow_size", None))
    put("design.slider.arrows.color", p.pop("arrow_color", None))
    put("design.slider.arrows.space_to_edge", p.pop("arrow_offset", None))
    put("design.slider.pagination.bullets.size", p.pop("dot_size", None))
    put("design.slider.pagination.bullets.color", p.pop("dot_active_color", None) or p.pop("dot_color", None))
    put("design.slider.pagination.bullets.space_between", p.pop("dot_gap", None))
    put("design.slider.pagination.margin", p.pop("dots_spacing", None))
    h = p.pop("slide_height", None) or p.pop("slide_min_height", None)
    if h not in (None, "", "0px", "0"):
        put("design.container.height", "custom")
        put("design.container.custom_height", h)
    for k in (
        "aria_label",
        "arrow_icon_size",
        "arrow_background",
        "arrow_background:hover",
        "arrow_border",
        "arrow_radius",
        "arrow_shadow",
        "arrow_color:hover",
        "dot_color",
        "dot_color:hover",
        "dot_radius",
        "dots_align",
        "slide_min_height",
    ):
        p.pop(k, None)
    p = T.upgrade_common(p)
    if p.get("settings"):
        out = T.merge(out, {"settings": p.pop("settings")})
    return out

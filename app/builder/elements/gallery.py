"""Gallery: Breakdance's Gallery, images and videos in a grid, masonry,
justified rows or a slider, one gallery or several behind a filter bar,
each opening in the lightbox, a link of its own or the media file."""

from .. import tree as T

_A = {"url": "/media/a.jpg", "alt": 'A "quoted" & alt', "width": 1200, "height": 800}
_B = {"url": "/media/b.jpg", "alt": "", "width": 600, "height": 900}
_IMAGES = [
    {"type": "image", "image": _A, "caption": "First & best"},
    {"type": "image", "image": _B, "custom_url": "/x?a=1&b=2"},
    {"type": "video", "video": {"url": "https://www.youtube.com/watch?v=abcdefghijk&t=3"}, "caption": "Clip"},
    {"type": "video", "video": {"url": "/media/clip.mp4"}},
    {"type": "image", "image": {"url": ""}, "caption": "No image"},
]
_SLIDER = {
    "settings": {
        "effect": "coverflow",
        "coverflow": {"shadow": True, "depth": "100px"},
        "speed": "600ms",
        "infinite": "enabled",
        "autoplay": "enabled",
        "autoplay_settings": {"speed": "4000ms", "pause_on_hover": True},
        "advanced": {
            "slides_per_view": {"@base": 3, "@phone_portrait": 1},
            "between_slides": "10px",
            "one_per_view_at": "phone_landscape",
        },
    },
    "arrows": {
        "color": "#fff",
        "size": "24px",
        "space_to_edge": "10px",
        "space_to_slides": "6px",
        "custom_icons": {"next": {"svg": '<path d="m9 18 6-6-6-6"/>', "kind": "stroke"}},
    },
    "pagination": {
        "type": "bullets",
        "bullets": {"color": "#f00", "size": "10px", "space_between": "8px", "radius": "round"},
        "margin": "12px",
    },
}

ELEMENT = {
    "type": "gallery",
    "v": 2,
    "label": "Gallery",
    "category": "blocks",
    "icon": "layout-grid",
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {"type": "single", "images": _IMAGES, "link": "lightbox", "lazy_load": True}
                },
                "design": {
                    "layout": {
                        "type": "grid",
                        "columns": {"@base": 3, "@phone_portrait": 1},
                        "gap": {"@base": "10px", "@tablet_portrait": "6px"},
                        "aspect_ratio": "75%",
                        "vertical_at": "phone_portrait",
                        "width": "900px",
                    },
                    "images": {
                        "background": "#00000030",
                        "background_hover": "#000",
                        "opacity": 0.9,
                        "opacity_hover": 1,
                        "filters": {
                            "filters": [{"type": "grayscale", "amount": "100%"}],
                            "filters_hover": [{"type": "grayscale", "amount": "0%"}],
                        },
                        "borders": {"radius": "8px"},
                        "shadow": [{"x": 0, "y": 2, "blur": 4, "color": "#0003"}],
                        "hover_animation": "zoom-in",
                        "duration": "400ms",
                    },
                    "captions": {
                        "show_captions": "on_hover",
                        "animation": "slide-up",
                        "duration": "300ms",
                        "position": "stretch",
                        "background": {"value": "linear-gradient(0deg, #000b, #0000)"},
                        "typography": {"color": "#fff", "typography": {"size": "14px"}},
                        "padding": {"padding": {"top": "10px"}},
                        "hide_below": "phone_portrait",
                    },
                    "lightbox": {
                        "background": "#111",
                        "controls": "#999",
                        "controls_hover": "#fff",
                        "thumbnails": True,
                        "thumbnail": "#fff",
                        "thumbnail_active": "#01d2e8",
                        "autoplay": True,
                        "speed": "2500ms",
                        "show_download_button": True,
                    },
                    "spacing": {"margin_top": "20px"},
                },
            }
        },
        {
            "props": {
                "content": {
                    "content": {"type": "single", "images": _IMAGES, "link": "custom_url", "new_tab": True}
                },
                "design": {
                    "layout": {"type": "masonry", "columns": 4, "gap": "8px"},
                    "captions": {"show_captions": "always", "position": "top"},
                },
            }
        },
        {
            "props": {
                "content": {"content": {"type": "single", "images": _IMAGES, "link": "media_file"}},
                "design": {
                    "layout": {
                        "type": "justified",
                        "row_height": {"@base": "220px", "@phone_portrait": "120px"},
                        "gap": "4px",
                    },
                    "images": {"hover_animation": "slide-left"},
                },
            }
        },
        {
            "props": {
                "content": {"content": {"type": "single", "images": _IMAGES[:2], "link": "none"}},
                "design": {
                    "layout": {
                        "type": "slider",
                        "slider": _SLIDER,
                        "slider_images": {
                            "aspect_ratio": "0",
                            "vertical_align": "center",
                            "width": "80%",
                            "height": "300px",
                        },
                    }
                },
            }
        },
        {
            "props": {
                "content": {"content": {"type": "single", "images": _IMAGES[:1]}},
                "design": {
                    "layout": {
                        "type": "slider",
                        "slider": {
                            "arrows": {"overlay": True},
                            "pagination": {
                                "type": "progressbar",
                                "progress_bar": {
                                    "background": "#eee",
                                    "progress": "#333",
                                    "height": "6px",
                                    "position": "top",
                                },
                            },
                        },
                        "slider_images": {"aspect_ratio": "56.25%"},
                    }
                },
            }
        },
        {
            "props": {
                "content": {"content": {"type": "single", "images": _IMAGES[:1]}},
                "design": {
                    "layout": {
                        "type": "slider",
                        "slider": {
                            "arrows": {"disable": True},
                            "pagination": {
                                "type": "fraction",
                                "fraction": {"color": "#333", "typography": {"size": "12px"}},
                            },
                        },
                    }
                },
            }
        },
        {
            "props": {
                "content": {
                    "content": {
                        "type": "multiple",
                        "link": "lightbox",
                        "galleries": [
                            {
                                "title": "Kitchens & baths",
                                "images": _IMAGES[:2],
                                "icon": {"svg": '<path d="M5 12h14"/>', "kind": "stroke"},
                            },
                            {"title": "Gardens", "images": _IMAGES[2:4]},
                        ],
                        "filter_bar": {"all_filter": True, "all_label": "Everything"},
                    }
                },
                "design": {
                    "layout": {"type": "grid", "columns": 2},
                    "filter_bar": {
                        "style": "pills",
                        "position": "flex-start",
                        "space_between": "12px",
                        "space_after": "20px",
                        "pill_radius": "20px",
                        "text": {
                            "typography": {"color": "#555", "typography": {"weight": "600"}},
                            "hover": "#000",
                            "active": "#fff",
                        },
                        "background": {"inactive": "#eee", "hover": "#ddd", "active": "#111"},
                        "padding": {"vertical": "8px", "horizontal": "16px"},
                        "icon": {"size": "14px", "nudge": {"nudge_y": "1px"}, "after_icon": "6px"},
                        "responsive": {
                            "show_as_dropdown": True,
                            "visible_at": "phone_portrait",
                            "dropdown_styles": {"background": "#fff"},
                        },
                    },
                },
            }
        },
        {
            "props": {
                "content": {
                    "content": {"type": "multiple", "galleries": [{"title": "One", "images": _IMAGES[:1]}]}
                },
                "design": {
                    "layout": {"type": "masonry"},
                    "filter_bar": {
                        "vertical": True,
                        "position_vertical": "right",
                        "tabs_width": "200px",
                        "horizontal_at": "tablet_portrait",
                        "style": "bar",
                        "bar": {"separator": "#ccc", "radius": "4px"},
                        "underline": {"active": "#f00", "hover": "#0f0", "width": "3px"},
                        "transition_effect": "200ms",
                        "responsive": {"show_affordance": True, "affordance_color": "#fff"},
                    },
                },
            }
        },
        {"props": {"content": {"content": {"type": "multiple", "galleries": []}}}},
        {
            "props": {
                "content": {"content": {"type": "single", "images": []}},
                "design": {"layout": {"type": "grid", "aspect_ratio": "custom", "custom_height": "250px"}},
            }
        },
    ],
}

_RATIOS = {
    "1 / 1": "100%",
    "1/1": "100%",
    "3 / 2": "66.67%",
    "3/2": "66.67%",
    "4 / 3": "75%",
    "4/3": "75%",
    "16 / 9": "56.25%",
    "16/9": "56.25%",
    "7 / 3": "42.85%",
}


def UPGRADE(p: dict) -> dict:
    """Galleries saved before Hyprweb took Breakdance's settings."""
    p = dict(p)
    out: dict = {}

    def put(path, v):
        if v not in (None, "", {}, []):
            T.set_path(out, path, v)

    items, linked = [], 0
    for item in p.pop("images", None) or []:
        if not isinstance(item, dict):
            continue
        new = {"type": "image", "image": item.get("image") or {}}
        if item.get("caption"):
            new["caption"] = item["caption"]
        if item.get("link"):
            new["custom_url"] = item["link"]
            linked += 1
        items.append(new)
    put("content.content.type", "single")
    put("content.content.images", items)
    lightbox = p.pop("lightbox", True)
    if items and linked == len(items):
        put("content.content.link", "custom_url")
        if any(isinstance(i.get("custom_url"), dict) and i["custom_url"].get("new_tab") for i in items):
            put("content.content.new_tab", True)
    else:
        put("content.content.link", "lightbox" if lightbox else "none")
    put("content.content.lazy_load", True)
    kind = p.pop("layout", None) or "grid"
    put("design.layout.type", kind)
    put("design.layout.columns", p.pop("columns", None) or {"@base": 3, "@phone_landscape": 2})
    put("design.layout.gap", p.pop("gallery_gap", None) or "12px")
    ratio = p.pop("img_ratio", None) or "4 / 3"
    put("design.layout.aspect_ratio", _RATIOS.get(str(ratio).strip(), "75%"))
    put("design.layout.row_height", p.pop("row_height", None) or "220px")
    put("design.captions.show_captions", "always" if p.pop("show_captions", False) else "never")
    hover = p.pop("hover_effect", "zoom")
    put("design.images.hover_animation", "zoom-in" if hover == "zoom" else None)
    put("design.images.borders.radius", p.pop("item_radius", None) or "8px")
    put("design.images.shadow", p.pop("item_shadow", None))
    typo = p.pop("caption_typography", None)
    if isinstance(typo, dict) and not T._responsive(typo):
        typo = dict(typo)
        color = typo.pop("color", None)
        put("design.captions.typography.color", color if color and "muted" not in str(color) else None)
    put("design.captions.typography.typography", typo)
    for k in ("fit", "overlay_color", "caption_align", "caption_gap"):
        p.pop(k, None)
    p = T.upgrade_common(p)
    if p.get("settings"):
        out = T.merge({"settings": p["settings"]}, out)
    return out

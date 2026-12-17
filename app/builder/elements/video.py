"""Video: Breakdance's Video, a YouTube, Vimeo or Dailymotion player or a
video file, with each provider's options."""

from ._upgrade_b import Out, base, start

_YT = {
    "url": "https://www.youtube.com/watch?v=EngW7tLk6R8",
    "provider": "youtube",
    "type": "oembed",
    "videoId": "EngW7tLk6R8",
}

ELEMENT = {
    "type": "video",
    "v": 2,
    # TS Pro: drawn as its block was, styled by the site theme (render.is_theme),
    # and drawn by the server in the canvas too.
    "theme": True,
    "ssr": True,
    "label": "Video",
    "category": "ts_content",
    "order": 20,
    "icon": "square-play",
    "fixtures": [
        {
            "props": {
                "content": {
                    "video": {"video": _YT, "ratio": "75%", "title": 'A "clip"'},
                    "youtube": {
                        "loading_method": "lightweight",
                        "title": "Watch & learn",
                        "background_image": {"url": "/media/cover.jpg"},
                        "logo": {"url": "/media/logo.png"},
                        "loop": True,
                        "mute": True,
                        "start_time": "10s",
                        "end_time": "40s",
                    },
                },
                "design": {
                    "container": {
                        "width": {"@base": "800px", "@phone_portrait": "100%"},
                        "overlay": "rgba(0,0,0,.2)",
                        "borders": {"radius": "12px"},
                    },
                    "spacing": {"margin_top": "8px", "margin_bottom": "16px"},
                },
            }
        },
        {
            "props": {
                "content": {
                    "video": {
                        "video": "https://youtu.be/dQw4w9WgXcQ?si=abc",
                        "ratio": "custom",
                        "custom_width": 4,
                        "custom_height": 5,
                    },
                    "youtube": {
                        "loading_method": "embed",
                        "privacy_mode": True,
                        "autoplay": True,
                        "hide_player_controls": True,
                        "play_inline": True,
                        "suggested_videos": "recommendations",
                    },
                }
            }
        },
        {
            "props": {
                "content": {
                    "video": {"video": {"url": "https://www.youtube.com/shorts/xyz789"}},
                    "youtube": {"loading_method": "lazyload", "modest_branding": True},
                }
            }
        },
        {
            "props": {
                "content": {
                    "video": {"video": "https://vimeo.com/76979871?share=copy"},
                    "vimeo": {
                        "loading_method": "embed",
                        "autoplay": True,
                        "loop": True,
                        "mute": True,
                        "hide_player_controls": True,
                        "start_time": "5s",
                    },
                }
            }
        },
        {
            "props": {
                "content": {
                    "video": {
                        "video": {
                            "url": "https://player.vimeo.com/video/76979871",
                            "provider": "vimeo",
                            "thumbnail": "/media/t.jpg",
                        }
                    },
                    "vimeo": {"loading_method": "lightweight"},
                }
            }
        },
        {
            "props": {
                "content": {
                    "video": {"video": "https://www.dailymotion.com/video/x7tgad0"},
                    "dailymotion": {
                        "loading_method": "embed",
                        "autoplay": True,
                        "mute": True,
                        "start_time": "3s",
                        "controls": {
                            "color": "#ff0000",
                            "hide_logo": True,
                            "hide_video_info": True,
                            "disable_sharing": True,
                        },
                    },
                }
            }
        },
        {
            "props": {
                "content": {
                    "video": {"video": "https://dai.ly/x7tgad0"},
                    "dailymotion": {"controls": {"hide_all_controls": True, "hide_logo": True}},
                }
            }
        },
        {
            "props": {
                "content": {
                    "video": {"video": {"url": "/media/clip.mp4", "type": "video"}},
                    "video_options": {
                        "poster": {"url": "/media/poster.jpg"},
                        "autoplay": True,
                        "controls": True,
                        "loop": True,
                        "muted": True,
                    },
                }
            }
        },
        {
            "props": {
                "content": {
                    "video": {"video": "/media/clip.webm"},
                    "video_options": {"download_button": True},
                }
            }
        },
        {"props": {"content": {"video": {"video": ""}}}},
    ],
}

RATIOS = {"16/9": "56.25%", "16/10": "62.5%", "4/3": "75%", "1/1": "100%", "21/9": "42.85%", "3/2": "66.67%"}


def UPGRADE(p: dict) -> dict:
    """Videos saved before Hyprweb took Breakdance's settings. The old
    "Play in a lightbox" choice has no counterpart: those play in place."""
    rest = start(
        p,
        {
            "source": "youtube",
            "url": "https://www.youtube.com/watch?v=aqz-KE-bpKQ",
            "video_title": "Video",
            "cover": {"url": "", "alt": ""},
            "youtube_thumbnail": True,
            "click_to_load": True,
            "lightbox": False,
            "autoplay": False,
            "muted": False,
            "loop": False,
            "controls": True,
            "video_ratio": "16 / 9",
            "frame_background": "#111418",
        },
    )
    out = Out()
    source = rest.pop("source", None) or "youtube"
    url = rest.pop("url", None)
    if isinstance(url, dict) and "$dyn" in url:
        out.put("content.video.video", url)
    elif isinstance(url, str) and url.strip():
        value = {"url": url.strip()}
        if source in ("youtube", "vimeo"):
            value.update({"provider": source, "type": "oembed"})
        else:
            value["type"] = "video"
        out.put("content.video.video", value)
    title = rest.pop("video_title", None)
    out.put("content.video.title", title)
    ratio = (base(rest.pop("video_ratio", None)) or "").replace(" ", "")
    if ratio in RATIOS:
        out.put("content.video.ratio", RATIOS[ratio])
    elif "/" in ratio:
        w, _, h = ratio.partition("/")
        try:
            out.put("content.video.ratio", "custom")
            out.put("content.video.custom_width", float(w) if "." in w else int(w))
            out.put("content.video.custom_height", float(h) if "." in h else int(h))
        except ValueError:
            pass
    cover = rest.pop("cover", None)
    cover = cover if isinstance(cover, dict) and (cover.get("url") or "$dyn" in cover) else None
    click = rest.pop("click_to_load", None)
    autoplay, muted, loop, controls = (
        rest.pop("autoplay", None),
        rest.pop("muted", None),
        rest.pop("loop", None),
        rest.pop("controls", None),
    )
    rest.pop("youtube_thumbnail", None)
    rest.pop("lightbox", None)
    if source == "youtube":
        y = "content.youtube."
        out.put(y + "loading_method", "lightweight" if click else "embed")
        out.put(y + "background_image", cover if click else None)
        out.put(y + "privacy_mode", True)
        out.put(y + "play_inline", True)
        out.put(y + "autoplay", bool(autoplay) or None)
        out.put(y + "mute", bool(muted or autoplay) or None)
        out.put(y + "loop", bool(loop) or None)
        out.put(y + "hide_player_controls", (not controls) or None)
    elif source == "vimeo":
        vm = "content.vimeo."
        out.put(vm + "loading_method", "lightweight" if click else "embed")
        out.put(vm + "background_image", cover if click else None)
        out.put(vm + "play_inline", True)
        out.put(vm + "autoplay", bool(autoplay) or None)
        out.put(vm + "mute", bool(muted or autoplay) or None)
        out.put(vm + "loop", bool(loop) or None)
        out.put(vm + "hide_player_controls", (not controls) or None)
    else:
        o = "content.video_options."
        out.put(o + "poster", cover)
        out.put(o + "autoplay", bool(autoplay) or None)
        out.put(o + "muted", bool(muted or autoplay) or None)
        out.put(o + "loop", bool(loop) or None)
        out.put(o + "controls", bool(controls) or None)
        out.put(o + "download_button", True)
    bg = rest.pop("frame_background", None)
    out.put("settings.advanced.wrapper.background.color", bg)
    out.put("design.container.borders.radius", rest.pop("frame_radius", None))
    for k in (
        "play_size",
        "play_icon_size",
        "play_background",
        "play_background:hover",
        "play_color",
        "play_radius",
    ):
        rest.pop(k, None)
    return out.finish(rest)

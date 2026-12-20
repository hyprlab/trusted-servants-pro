"""Audio: an audio file in the browser's player, with a title. Hyprweb's
own, set out the way Breakdance sets out its elements."""

from ._upgrade_b import Out, start

ELEMENT = {
    "type": "audio",
    "v": 2,
    "label": "Audio",
    "category": "basic",
    "icon": "audio-lines",
    "fixtures": [
        {
            "props": {
                "content": {
                    "audio": {
                        "url": "/media/ep12.mp3",
                        "title": "Ep & more",
                        "controls": True,
                        "loop": True,
                        "autoplay": True,
                        "muted": True,
                        "preload": "none",
                    }
                },
                "design": {
                    "player": {
                        "width": {"@base": "500px", "@phone_portrait": "100%"},
                        "color_scheme": "dark",
                    },
                    "title": {
                        "typography": {"color": "#111", "typography": {"size": "18px"}},
                        "space_after": "6px",
                    },
                    "spacing": {"margin_top": "8px"},
                },
            }
        },
        {"props": {"content": {"audio": {"url": "/media/a.ogg", "controls": True, "download_button": True}}}},
    ],
}


def UPGRADE(p: dict) -> dict:
    """Audio saved before it took the Breakdance-style settings."""
    rest = start(
        p,
        {
            "url": "",
            "title": "Episode 12: Opening a second shop",
            "controls": True,
            "preload": "metadata",
            "title_gap": "10px",
            "title_typography": {"size": "16px", "weight": "600", "color": "var(--hw-color-heading)"},
        },
    )
    out = Out()
    a = "content.audio."
    out.put(a + "url", rest.pop("url", None))
    out.put(a + "title", rest.pop("title", None))
    out.put(a + "controls", bool(rest.pop("controls", None)) or None)
    out.put(a + "loop", bool(rest.pop("loop", None)) or None)
    out.put(a + "download_button", True)
    out.put(a + "preload", rest.pop("preload", None))
    out.typo("design.title.typography", rest.pop("title_typography", None))
    out.put("design.title.space_after", rest.pop("title_gap", None))
    out.put("design.player.color_scheme", rest.pop("color_scheme", None))
    return out.finish(rest)

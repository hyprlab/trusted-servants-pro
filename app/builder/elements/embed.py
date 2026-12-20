"""Embed: another page (a form, a calendar, a booking widget) in a frame.
Hyprweb's own, set out the way Breakdance sets out its elements."""

from ._upgrade_b import Out, start

ELEMENT = {
    "type": "embed",
    "v": 2,
    "label": "Embed",
    "category": "advanced",
    "icon": "app-window",
    "fixtures": [
        {
            "props": {
                "content": {
                    "embed": {
                        "url": "https://example.com/form?a=1&b=2",
                        "title": 'Booking "form"',
                        "allow_fullscreen": False,
                        "lazy_load": False,
                    }
                },
                "design": {
                    "container": {
                        "width": {"@base": "700px", "@phone_portrait": "100%"},
                        "height": {"@base": "600px", "@phone_portrait": "400px"},
                        "borders": {"radius": "8px"},
                    },
                    "spacing": {"margin_bottom": "24px"},
                },
            }
        },
        {
            "props": {
                "content": {
                    "embed": {"url": "https://example.com/", "allow_fullscreen": True, "lazy_load": True}
                }
            }
        },
    ],
}


def UPGRADE(p: dict) -> dict:
    """Embeds saved before they took the Breakdance-style settings."""
    rest = start(
        p,
        {
            "url": "",
            "embed_title": "Embedded content",
            "embed_height": "450px",
            "fullscreen": True,
            "lazy": True,
        },
    )
    out = Out()
    e = "content.embed."
    out.put(e + "url", rest.pop("url", None))
    out.put(e + "title", rest.pop("embed_title", None))
    out.put(e + "allow_fullscreen", bool(rest.pop("fullscreen", None)) or None)
    out.put(e + "lazy_load", bool(rest.pop("lazy", None)) or None)
    out.put("design.container.height", rest.pop("embed_height", None))
    out.put("design.container.borders.radius", rest.pop("embed_radius", None))
    return out.finish(rest)

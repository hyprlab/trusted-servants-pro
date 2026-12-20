"""Marquee: a Hyprweb element, a line of words or logos that scrolls
sideways without end. Its panel follows Breakdance's (Logo List's
animation, the shared typography and spacing sections)."""

from .. import tree as T

ELEMENT = {
    "type": "marquee",
    "v": 2,
    "label": "Marquee",
    "category": "blocks",
    "icon": "move-horizontal",
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {
                        "items": [
                            {
                                "type": "image",
                                "image": {"url": "/media/logo.svg", "alt": "Acme & Co"},
                                "link": {"type": "url", "url": "https://a.example"},
                            },
                            {"type": "image", "image": {"url": ""}},
                            {
                                "type": "text",
                                "text": 'Hello "there"',
                                "link": {"type": "url", "url": "/x", "new_tab": True},
                            },
                            {"text": "No type"},
                        ]
                    },
                    "animation": {
                        "direction": "to-right",
                        "animation_duration": "20s",
                        "pause_on_hover": False,
                    },
                },
                "design": {
                    "list": {
                        "between_items": {"@base": "48px", "@phone_portrait": "24px"},
                        "fade_edges": True,
                        "fade_width": "10%",
                    },
                    "text": {"color": "#333", "color_hover": "#000", "typography": {"size": "28px"}},
                    "images": {"height": "32px", "grayscale": True},
                    "spacing": {"margin_top": "10px"},
                },
            }
        },
        {"props": {"content": {"content": {"items": []}}}},
    ],
}


def UPGRADE(p: dict) -> dict:
    """Marquees saved before Hyprweb took Breakdance's settings."""
    p = dict(p)
    out: dict = {}

    def put(path, v):
        if v not in (None, "", {}, []):
            T.set_path(out, path, v)

    items = []
    for it in p.pop("marquee_items", None) or []:
        if not isinstance(it, dict):
            continue
        new = {"type": "image" if it.get("kind") == "image" else "text"}
        for k in ("text", "image", "link"):
            if it.get(k) not in (None, "", {}):
                new[k] = it[k]
        items.append(new)
    put("content.content.items", items)
    duration = p.pop("duration", None)
    try:
        seconds = float(duration) if duration not in (None, "") else 30.0
    except (TypeError, ValueError):
        seconds = 30.0
    put("content.animation.animation_duration", f"{int(seconds) if seconds.is_integer() else seconds}s")
    put("content.animation.direction", "to-right" if p.pop("direction", None) == "right" else "to-left")
    put("content.animation.pause_on_hover", True if p.pop("pause_on_hover", True) else None)
    put("design.list.between_items", p.pop("marquee_gap", None) or "48px")
    put("design.list.fade_edges", True if p.pop("fade_edges", True) else None)
    typo = p.pop("item_typography", None)
    if typo is None:
        typo = {"size": "1.5rem", "weight": "700", "color": "var(--hw-color-heading)"}
    if isinstance(typo, dict) and not T._responsive(typo):
        typo = dict(typo)
        put("design.text.color", typo.pop("color", None))
    put("design.text.typography", typo)
    put("design.text.color", p.pop("item_color", None))
    put("design.text.color_hover", p.pop("item_color:hover", None))
    put("design.images.height", p.pop("logo_height", None) or "40px")
    put("design.images.grayscale", True if p.pop("logo_effect", None) == "gray" else None)
    p = T.upgrade_common(p)
    if p.get("settings"):
        out = T.merge({"settings": p["settings"]}, out)
    return out

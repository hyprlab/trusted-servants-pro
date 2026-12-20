"""Social Share Buttons: Breakdance's Social Share Buttons, buttons that share
the page (or an address of your own) on a network, in place or floating at
an edge of the window. static/site/components/share_buttons.js opens each
network's share page. Bluesky, Threads and Copy Link are Hyprweb's, kept
from before it took Breakdance's settings."""

import re

from .. import tree as T

ELEMENT = {
    "type": "share_buttons",
    "v": 2,
    "label": "Social Share Buttons",
    "category": "blocks",
    "icon": "share",
    "fixtures": [
        {
            "props": {
                "content": {
                    "buttons": {
                        "buttons": [
                            {"network": n}
                            for n in (
                                "Facebook",
                                "Twitter",
                                "Pinterest",
                                "LinkedIn",
                                "VK",
                                "Tumblr",
                                "Reddit",
                                "Digg",
                                "StumbleUpon",
                                "Pocket",
                                "WhatsApp",
                                "Xing",
                                "Telegram",
                                "Skype",
                                "Print",
                                "Email",
                                "Bluesky",
                                "Threads",
                            )
                        ]
                        + [{"network": "Copy", "custom_label": 'Copy "this" & that'}],
                        "responsive": {"button_text": "Share it"},
                    },
                    "share": {
                        "url": "custom_url",
                        "custom_url": "https://example.com/a?b=1&c=2",
                        "text": "custom_text",
                        "custom_text": 'Read "this"',
                    },
                },
                "design": {
                    "style": {"display": "icon-text", "style": "outline"},
                    "button": {
                        "icon_size": {"@base": "20px", "@phone_portrait": "16px"},
                        "padding": {"@base": "10px", "@tablet_portrait": "6px"},
                        "colors": {
                            "icon": "#fff",
                            "icon_hover": "#eee",
                            "background": "#123",
                            "background_hover": "#456",
                            "border": "#f00",
                            "border_hover": "#0f0",
                        },
                        "border": {
                            "style": "custom",
                            "radius": {"tl": "4px", "tr": "4px", "br": "8px", "bl": "8px"},
                        },
                    },
                    "position": {"placement": "floating", "floating_position": "left", "alignment": "center"},
                    "typography": {
                        "text": {"color": "#333", "typography": {"size": "15px", "weight": "600"}}
                    },
                    "spacing": {
                        "container": {"margin_top": "10px", "margin_bottom": "20px"},
                        "between_buttons": {"@base": "8px", "@phone_landscape": "4px"},
                    },
                },
            }
        },
        {
            "props": {
                "content": {"buttons": {"buttons": [{"network": "Facebook"}, {"network": "Email"}]}},
                "design": {
                    "style": {"display": "icon"},
                    "button": {"border": {"style": "circle"}},
                    "position": {"placement": "floating", "floating_position": "right"},
                },
            }
        },
        {
            "props": {
                "content": {"buttons": {"buttons": [{"network": "Reddit", "custom_label": "Post"}]}},
                "design": {
                    "style": {"display": "icon-text", "style": "minimal"},
                    "button": {"border": {"style": "circle"}},
                    "position": {"placement": "floating", "floating_position": "top"},
                },
            }
        },
        {
            "props": {
                "content": {"buttons": {"buttons": [{"network": "Pocket"}]}},
                "design": {
                    "style": {"display": "text", "style": "box"},
                    "button": {"border": {"style": "custom", "radius": "6px"}},
                    "position": {"placement": "floating", "floating_position": "bottom"},
                },
            }
        },
        {
            "props": {
                "content": {"buttons": {"buttons": [{"network": "Xing"}]}},
                "design": {"style": {"display": "text", "style": "flat"}},
            }
        },
        {
            "props": {
                "content": {"buttons": {"buttons": [{"network": "Xing"}]}},
                "design": {"style": {"display": "text"}},
            }
        },
        {
            "props": {
                "networks": [
                    {"network": "x", "label": "Share on X"},
                    {"network": "bluesky", "label": "Bluesky"},
                    {"network": "copy", "label": "Copy the link"},
                ],
                "share_url": "/blog/hello?x=1&y=2",
                "share_title": 'Hello "world" & more',
                "display": "labels",
                "colors": "custom",
                "button_color": "#111",
                "button_background:hover": "#f00",
                "button_radius": "4px",
                "buttons_align": "center",
                "button_gap": "12px",
                "margin": {"top": "10px"},
            }
        },
    ],
}

_NETWORKS = {
    "x": "Twitter",
    "facebook": "Facebook",
    "linkedin": "LinkedIn",
    "bluesky": "Bluesky",
    "threads": "Threads",
    "reddit": "Reddit",
    "whatsapp": "WhatsApp",
    "email": "Email",
    "copy": "Copy",
}
# What share buttons started with before they took Breakdance's settings.
_OLD_DEFAULTS = {
    "networks": [
        {"network": "x", "label": "Share on X"},
        {"network": "facebook", "label": "Share on Facebook"},
        {"network": "linkedin", "label": "Share on LinkedIn"},
        {"network": "email", "label": "Share by email"},
        {"network": "copy", "label": "Copy the link"},
    ],
    "display": "icons",
    "colors": "custom",
    "button_size": "40px",
    "button_gap": "8px",
    "icon_size": "18px",
    "button_radius": "999px",
    "button_padding": {"top": "0px", "right": "11px", "bottom": "0px", "left": "11px"},
    "button_color": "var(--hw-color-heading)",
    "button_color:hover": "#ffffff",
    "button_background": "var(--hw-color-alternate)",
    "button_background:hover": "var(--hw-color-primary)",
    "button_typography": {"size": "14px", "weight": "600"},
}
_GONE = ("heading", "copied_text", "heading_gap", "heading_typography", "button_size")


def _base(v):
    return v.get("@base") if T._responsive(v) else v


def UPGRADE(p: dict) -> dict:
    """Share buttons saved before Hyprweb took Breakdance's settings. Their
    heading has no place in Breakdance's element and is left out."""
    p = {**_OLD_DEFAULTS, **p}
    out: dict = {}
    put = lambda path, v: T.set_path(out, path, v) if v not in (None, "", {}, []) else None  # noqa: E731
    buttons = []
    for n in p.pop("networks", None) or []:
        if isinstance(n, dict) and _NETWORKS.get(n.get("network")):
            item = {"network": _NETWORKS[n["network"]]}
            if n.get("label"):
                item["custom_label"] = n["label"]
            buttons.append(item)
    put("content.buttons.buttons", buttons)
    url = p.pop("share_url", None)
    if isinstance(url, dict) and url.get("type") in (None, "url") and not url.get("$dyn"):
        url = url.get("url")
    if isinstance(url, str) and url.strip():
        put("content.share.url", "custom_url")
        put("content.share.custom_url", url.strip())
    else:
        put("content.share.url", "page")
    title = p.pop("share_title", None)
    if isinstance(title, str) and title.strip():
        put("content.share.text", "custom_text")
        put("content.share.custom_text", title)
    else:
        put("content.share.text", "title")
    put("design.style.display", "icon-text" if p.pop("display", None) == "labels" else "icon")
    put("design.style.style", "flat")
    b = "design.button."
    if p.pop("colors", None) != "brand":
        put(b + "colors.icon", p.get("button_color"))
        put(b + "colors.icon_hover", p.get("button_color:hover"))
        put(b + "colors.background", p.get("button_background"))
        put(b + "colors.background_hover", p.get("button_background:hover"))
        put("design.typography.text.color", p.get("button_color"))
    for k in ("button_color", "button_color:hover", "button_background", "button_background:hover"):
        p.pop(k, None)
    put(b + "icon_size", p.pop("icon_size", None))
    pad = p.pop("button_padding", None)
    pad = _base(pad)
    if isinstance(pad, dict):
        pad = pad.get("right") or pad.get("left") or pad.get("top")
    put(b + "padding", pad)
    radius = _base(p.pop("button_radius", None))
    m = re.fullmatch(r"(\d+)px", str(radius or "").strip())
    if m and int(m.group(1)) >= 100:
        put(b + "border.style", "circle")
    elif radius not in (None, "", {}):
        put(b + "border.style", "custom")
        put(b + "border.radius", radius)
    put("design.position.placement", "inplace")
    put("design.position.alignment", _base(p.pop("buttons_align", None)) or "flex-start")
    put("design.spacing.between_buttons", p.pop("button_gap", None))
    put("design.typography.text.typography", p.pop("button_typography", None))
    for k in _GONE:
        p.pop(k, None)
    p = T.upgrade_common(p)
    if p.get("settings"):
        out = T.merge(out, {"settings": p.pop("settings")})
    return out

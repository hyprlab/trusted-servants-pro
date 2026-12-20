"""Icon List: Breakdance's Icon List, a list of items each with an icon,
text and an optional link."""

from markupsafe import escape

from . import _upgrade_c as U

ELEMENT = {
    "type": "icon_list",
    "v": 2,
    "label": "Icon List",
    "category": "blocks",
    "icon": "list-checks",
    "fixtures": "FIXTURES",
}

_PHONE = {"svg": '<path d="M22 16.92v3"/>', "kind": "stroke"}
ELEMENT["fixtures"] = [
    {
        "props": {
            "content": {
                "content": {
                    "list": [
                        {"text": "Call us", "icon": _PHONE, "link": {"type": "phone", "url": "+1 555 0100"}},
                        {
                            "text": "Write <em>to</em> us",
                            "link": {"type": "url", "url": "/contact", "new_tab": True},
                        },
                        {"text": "Visit"},
                    ]
                }
            },
            "design": {
                "icon": {
                    "position": "flex-start",
                    "size": {"@base": "22px", "@phone_portrait": "16px"},
                    "color": "#09f",
                    "color_hover": "#f90",
                    "background": True,
                    "fill": "#eef",
                    "fill_hover": "#ddf",
                    "padding": {"@base": "8px", "@tablet_portrait": "4px"},
                    "radius": "50%",
                    "nudge": {"vertical": {"@base": "2px", "@phone_portrait": "0px"}, "horizontal": "-1px"},
                },
                "layout": {
                    "width": {"@base": "600px", "@phone_portrait": "100%"},
                    "text_indent": "12px",
                    "space_between": {"@base": "20px", "@phone_landscape": "10px"},
                    "stack": "horizontal",
                    "horizontal_align": "space-between",
                    "stack_vertical_at": "tablet_portrait",
                    "alignment_when_vertical": "center",
                },
                "typography": {
                    "color": "#333",
                    "color_hover": "#000",
                    "text_align": "left",
                    "typography": {
                        "@base": {"size": "16px", "weight": "500"},
                        "@phone_portrait": {"size": "14px"},
                    },
                    "typography_hover": {"decoration": "underline"},
                    "effects": {
                        "text_shadow": [{"x": 0, "y": 1, "blur": 2, "color": "#0002"}],
                        "text_shadow_hover": [{"x": 0, "y": 2, "blur": 4, "color": "#0004"}],
                    },
                },
                "spacing": {
                    "margin_top": "10px",
                    "margin_bottom": {"@base": "20px", "@phone_portrait": "8px"},
                },
            },
        }
    },
    {
        "props": {
            "content": {
                "content": {"list": [{"text": "One"}, {"text": "Two", "icon": {"url": "/media/i.svg"}}]}
            },
            "design": {
                "layout": {"stack": "vertical", "alignment_when_vertical": "right"},
                "icon": {"background": True},
            },
        }
    },
    {
        "props": {
            "content": {"content": {"list": []}},
            "design": {"layout": {"stack": "vertical", "alignment_when_vertical": "left"}},
        }
    },
]

# What version 1 rendered when a prop was left alone.
_V1 = {
    "entries": [
        {"text": "Free to start, no card needed"},
        {"text": "Your own domain and email"},
        {"text": "Backups every night"},
    ],
    "default_icon": {"name": "lucide:check", "kind": "stroke", "svg": '<path d="M20 6 9 17l-5-5"/>'},
    "layout": "vertical",
    "gap": "10px",
    "icon_gap": "10px",
    "icon_size": "18px",
    "icon_color": "var(--hw-color-primary)",
}
_ALIGN = {"flex-start": "left", "center": "center", "flex-end": "right"}


def UPGRADE(p: dict) -> dict:
    """Icon lists saved before Hyprweb took Breakdance's settings."""
    p = U.start(p, _V1)
    o = U.Out()
    default_icon = p.pop("default_icon", None)
    entries = []
    for e in p.pop("entries", None) or []:
        if not isinstance(e, dict):
            continue
        ico = e.get("icon")
        if not (isinstance(ico, dict) and (ico.get("svg") or ico.get("url"))):
            ico = default_icon
        item = {"text": str(escape(e.get("text") or ""))}
        if isinstance(ico, dict) and (ico.get("svg") or ico.get("url")):
            item["icon"] = ico
        if e.get("link"):
            item["link"] = e["link"]
        entries.append(item)
    o.put("content.content.list", entries)
    layout = p.pop("layout", None) or "vertical"
    o.put("design.layout.stack", "vertical" if layout == "vertical" else "horizontal")
    align = U.base(p.pop("align", None))
    if layout == "vertical":
        o.put("design.layout.alignment_when_vertical", _ALIGN.get(align or "", "left"))
    else:
        o.put("design.layout.horizontal_align", align or "flex-start")
    o.put("design.layout.space_between", p.pop("gap", None))
    o.put("design.layout.text_indent", p.pop("icon_gap", None))
    o.put("design.icon.size", p.pop("icon_size", None))
    o.put("design.icon.color", p.pop("icon_color", None))
    o.put("design.icon.color_hover", p.pop("icon_color:hover", None))
    o.put("design.icon.position", p.pop("icon_valign", None) or "center")
    if entries and not any(e.get("icon") for e in entries):
        # A list without icons: Breakdance always draws one, so hide it.
        o.put("design.icon.size", "0px")
        o.put("design.layout.text_indent", "0px")
    o.typo("design.typography", p.pop("text_typography", None))
    o.put("design.typography.color", p.pop("text_color", None))
    o.put("design.typography.color_hover", p.pop("text_color:hover", None))
    # Lines between items have no Breakdance counterpart.
    for k in ("dividers", "divider_color", "divider_width"):
        p.pop(k, None)
    return o.finish(p)

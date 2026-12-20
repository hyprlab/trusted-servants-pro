"""Back To Top: Breakdance's Back To Top, a button (scroll progress ring,
icon, or icon and text) that scrolls the page back up, fixed in a corner
when Sticky, and shown always, half way down or near the bottom
(static/site/components/back_to_top.js)."""

from .. import tree as T

ELEMENT = {
    "type": "back_to_top",
    "v": 2,
    "label": "Back To Top",
    "category": "blocks",
    "icon": "arrow-up-to-line",
    "fixtures": [
        {
            "props": {
                "content": {
                    "button": {
                        "type": "text",
                        "text": "Up & away",
                        "icon": {"svg": '<path d="m5 12 7-7 7 7"/>', "kind": "stroke"},
                        "advanced": {"scroll_offset": 40, "scroll_to_selector": "#top"},
                    }
                },
                "design": {
                    "container": {
                        "sticky": True,
                        "vertical_align": "center",
                        "horizontal_align": {"@base": "center", "@phone_portrait": "right"},
                        "hide_at_the_top": True,
                        "show": "half",
                        "animation": "slide-up",
                        "duration": "500ms",
                    },
                    "button": {
                        "background": "#111",
                        "background_hover": "#333",
                        "button_styles": {
                            "typography": {"color": "#fff", "typography": {"size": "14px"}},
                            "padding": {"padding": {"top": "10px", "bottom": "10px"}},
                        },
                        "icon": {
                            "color": "#fff",
                            "color_hover": "#ff0",
                            "size": "16px",
                            "size_hover": "18px",
                            "space_after": "6px",
                        },
                        "borders": {"radius": {"all": "6px"}},
                    },
                    "spacing": {"margin": {"top": "20px", "right": "20px", "bottom": "20px", "left": "20px"}},
                },
            }
        },
        {
            "props": {
                "content": {"button": {"type": "progress"}},
                "design": {
                    "container": {
                        "sticky": True,
                        "vertical_align": "top",
                        "horizontal_align": "left",
                        "show": "near",
                        "animation": "zoom",
                    },
                    "button": {
                        "size": "70px",
                        "progress": {"tracker": "#06c", "background": "#eee", "width": 8, "padding": "4px"},
                    },
                },
            }
        },
        {"props": {"content": {"button": {"type": "icon"}}, "design": {"container": {"sticky": False}}}},
    ],
}

_UP = {"name": "lucide:arrow-up", "svg": '<path d="m5 12 7-7 7 7"/><path d="M12 19V5"/>', "kind": "stroke"}


def UPGRADE(p: dict) -> dict:
    """Back to top buttons saved before Hyprweb took Breakdance's settings:
    a round icon button fixed in a corner, shown after scrolling."""
    p = dict(p)
    out: dict = {}

    def put(path, v):
        if v not in (None, "", {}, []):
            T.set_path(out, path, v)

    put("content.button.type", "icon")
    icon = p.pop("icon", None)
    put(
        "content.button.icon",
        icon if isinstance(icon, dict) and (icon.get("svg") or icon.get("url")) else _UP,
    )
    p.pop("label", None)
    after = p.pop("show_after", 400)
    put("design.container.sticky", True)
    put("design.container.vertical_align", "bottom")
    put("design.container.horizontal_align", p.pop("side", None) or "right")
    try:
        show = "always" if not after or float(after) <= 0 else "half"
    except (TypeError, ValueError):
        show = "half"
    put("design.container.show", show)
    if show != "always":
        put("design.container.animation", "fade")
    put("design.button.size", p.pop("button_size", None) or "48px")
    put("design.button.icon.size", p.pop("icon_size", None) or "20px")
    put("design.button.icon.color", p.pop("icon_color", None) or "#ffffff")
    put("design.button.icon.color_hover", p.pop("icon_color:hover", None))
    bg = p.pop("button_background", None) or {"color": "var(--hw-color-primary)"}
    put("design.button.background", bg.get("color") if isinstance(bg, dict) else bg)
    bgh = p.pop("button_background:hover", None) or {"color": "var(--hw-color-heading)"}
    put("design.button.background_hover", bgh.get("color") if isinstance(bgh, dict) else bgh)
    put("design.button.borders.radius", p.pop("button_radius", None) or "999px")
    put("design.button.borders.border", p.pop("button_border", None))
    put(
        "design.button.borders.shadow",
        p.pop("button_shadow", None)
        or [{"x": 0, "y": 4, "blur": 14, "spread": 0, "color": "rgb(0 0 0 / .18)"}],
    )
    margin = {}
    side = (out.get("design") or {}).get("container", {}).get("horizontal_align", "right")
    margin[side if side in ("left", "right") else "right"] = p.pop("offset_side", None) or "24px"
    margin["bottom"] = p.pop("offset_bottom", None) or "24px"
    put("design.spacing.margin", margin)
    p.pop("btt_z_index", None)
    p = T.upgrade_common(p)
    if p.get("settings"):
        out = T.merge(out, {"settings": p.pop("settings")})
    return out

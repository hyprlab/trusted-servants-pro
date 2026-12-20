"""Image Comparison: Breakdance's Image Comparison, a before and an after
image with a handle to drag (or follow the pointer, or sweep by itself)
between them."""

from .. import tree as T

ELEMENT = {
    "type": "before_after",
    "v": 2,
    "label": "Image Comparison",
    "category": "blocks",
    "icon": "square-split-horizontal",
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {
                        "before": {"url": "/media/a.jpg", "alt": "Old & worn"},
                        "after": {"url": "/media/b.jpg", "alt": "", "width": 800, "height": 600},
                        "labels": {"before": "Then", "after": 'Now "new"'},
                    }
                },
                "design": {
                    "settings": {
                        "initial_position": 0.3,
                        "start_on_hover": True,
                        "auto_animation": True,
                        "animation_speed": 4,
                        "vertical_mode": True,
                    },
                    "separator": {"color": "#ff0000", "width": "3px"},
                    "labels": {
                        "position": "center",
                        "background": "#000",
                        "typography": {"color": "#fff", "typography": {"size": "13px"}},
                        "padding": {"padding": {"top": "4px", "left": "8px"}},
                    },
                    "spacing": {"margin_top": "10px"},
                },
            }
        },
        {
            "props": {
                "content": {"content": {"before": {"url": "/media/a.jpg"}, "after": {"url": "/media/b.jpg"}}},
                "design": {
                    "settings": {"initial_position": 0},
                    "separator": {"hide": True},
                    "labels": {"hide": True, "position": "end"},
                },
            }
        },
        {
            "props": {
                "content": {"content": {"before": {"url": "/media/a.jpg"}, "after": {"url": "/media/b.jpg"}}},
                "design": {"labels": {"position": "end"}, "separator": {"width": "2px"}},
            }
        },
    ],
}


def UPGRADE(p: dict) -> dict:
    """Comparisons saved before Hyprweb took Breakdance's settings."""
    p = dict(p)
    out: dict = {}

    def put(path, v):
        if v not in (None, "", {}, []):
            T.set_path(out, path, v)

    put("content.content.before", p.pop("before", None))
    put("content.content.after", p.pop("after", None))
    put("content.content.labels.before", p.pop("before_label", None))
    put("content.content.labels.after", p.pop("after_label", None))
    start = p.pop("start", 50)
    try:
        put(
            "design.settings.initial_position",
            max(0, min(100, float(start))) / 100 if start not in (None, "") else None,
        )
    except (TypeError, ValueError):
        pass
    if p.pop("orientation", None) == "vertical":
        put("design.settings.vertical_mode", True)
    if p.pop("show_labels", True) is False:
        put("design.labels.hide", True)
    put("design.separator.color", p.pop("handle_color", None))
    put("design.separator.width", p.pop("line_width", None))
    typo = p.pop("label_typography", None)
    if isinstance(typo, dict) and not T._responsive(typo):
        typo = dict(typo)
        put("design.labels.typography.color", typo.pop("color", None))
    put("design.labels.typography.typography", typo)
    put("design.labels.background", p.pop("label_background", None))
    put("design.labels.padding.padding", p.pop("label_padding", None))
    for k in ("knob_size", "knob_icon_color", "knob_radius", "knob_shadow", "label_radius"):
        p.pop(k, None)
    height, radius = p.pop("compare_height", None), p.pop("compare_radius", None)
    p = T.upgrade_common(p)
    put("settings.advanced.wrapper.size.height", height)
    put("settings.advanced.wrapper.borders.radius", radius)
    if p.get("settings"):
        out = T.merge({"settings": p["settings"]}, out)
    return out

"""Steps: numbered, icon or dot markers joined by a line, each with a title
and text (Hyprweb's own, set up the way Breakdance sets up its elements)."""

from markupsafe import escape

from . import _upgrade_c as U

ELEMENT = {
    "type": "steps",
    "v": 2,
    "label": "Steps",
    "category": "blocks",
    "icon": "list-ordered",
    "fixtures": "FIXTURES",
}

_PENCIL = {"name": "lucide:pencil", "kind": "stroke", "svg": '<path d="m15 5 4 4"/>'}
ELEMENT["fixtures"] = [
    {
        "props": {
            "content": {
                "content": {
                    "steps": [
                        {"title": "Plan", "icon": _PENCIL},
                        {"title": "Build", "text": "Two<br>lines"},
                        {"text": "No title"},
                    ],
                    "icon": {"url": "/media/check.svg"},
                    "title_tag": "h4",
                }
            },
            "design": {
                "layout": {
                    "width": {"@base": "900px", "@phone_portrait": "100%"},
                    "stack": "horizontal",
                    "stack_vertical_at": "tablet_portrait",
                    "space_between": {"@base": "40px", "@phone_landscape": "24px"},
                },
                "marker": {
                    "type": "icon",
                    "size": {"@base": "48px", "@phone_portrait": "36px"},
                    "icon_size": "22px",
                    "background": "#123",
                    "background_hover": "#345",
                    "color": "#fff",
                    "color_hover": "#ff0",
                    "borders": {
                        "radius": {"all": "8px"},
                        "border": {"all": {"width": "2px", "color": "#000"}},
                        "shadow": [{"x": 0, "y": 2, "blur": 4, "color": "#0003"}],
                    },
                    "space_after": {"@base": "16px", "@phone_portrait": "10px"},
                },
                "line": {"color": "#ccc", "width": "3px", "style": "dashed"},
                "typography": {
                    "title": {"color": "#111", "typography": {"size": "20px", "weight": "700"}},
                    "text": {
                        "color": {"@base": "#555", "@phone_portrait": "#333"},
                        "effects": {"text_shadow": [{"x": 0, "y": 1, "blur": 1, "color": "#0002"}]},
                    },
                },
                "spacing": {
                    "below_title": {"@base": "8px", "@phone_portrait": "4px"},
                    "container": {"margin_top": "12px", "margin_bottom": "24px"},
                },
            },
        }
    },
    {
        "props": {
            "content": {"content": {"steps": [{"title": "One"}, {"title": "Two"}]}},
            "design": {
                "marker": {
                    "type": "number",
                    "size": "40px",
                    "background": "#09f",
                    "color": "#fff",
                    "typography": {"color": "#fee", "typography": {"size": "18px", "weight": "800"}},
                },
                "layout": {"stack": "vertical"},
            },
        }
    },
    {"props": {"content": {"content": {"steps": []}}, "design": {"marker": {"type": "dot", "size": "12px"}}}},
]

# What version 1 rendered when a prop was left alone.
_V1 = {
    "steps": [
        {"title": "Tell us what you need", "text": "A short call to understand your business and goals."},
        {"title": "We draft the site", "text": "Pages, copy and images, ready for you to review."},
        {"title": "You go live", "text": "We connect your domain and hand over the keys."},
    ],
    "layout": "vertical",
    "marker_style": "number",
    "title_tag": "h3",
    "default_icon": {"name": "lucide:check", "kind": "stroke", "svg": '<path d="M20 6 9 17l-5-5"/>'},
    "step_gap": "32px",
    "marker_gap": "20px",
    "marker_size": "44px",
    "marker_icon_size": "20px",
    "marker_background": "var(--hw-color-primary)",
    "marker_color": "#ffffff",
    "marker_radius": {"tl": "50%", "tr": "50%", "br": "50%", "bl": "50%"},
    "line_color": "var(--hw-color-border)",
    "line_width": "2px",
    "marker_typography": {"size": "17px", "weight": "700", "line_height": "1"},
    "title_typography": {"size": "19px", "line_height": "1.35"},
    "text_typography": {"color": "var(--hw-color-muted)"},
}


def _html(text) -> str:
    """Plain text from version 1 as the HTML the Text field now holds."""
    return str(escape(text or "")).replace("\n", "<br>")


def UPGRADE(p: dict) -> dict:
    """Steps saved before Hyprweb took Breakdance's settings."""
    p = U.start(p, _V1)
    o = U.Out()
    steps = []
    for s in p.pop("steps", None) or []:
        if not isinstance(s, dict):
            continue
        item = {k: _html(s.get(k)) for k in ("title", "text") if s.get(k)}
        if isinstance(s.get("icon"), dict) and (s["icon"].get("svg") or s["icon"].get("url")):
            item["icon"] = s["icon"]
        steps.append(item)
    o.put("content.content.steps", steps)
    o.put("content.content.icon", p.pop("default_icon", None))
    o.put("content.content.title_tag", p.pop("title_tag", None))
    layout = p.pop("layout", None) or "vertical"
    o.put("design.layout.stack", layout)
    if layout == "horizontal":
        # Version 1 stacked a row of steps on phones.
        o.put("design.layout.stack_vertical_at", "phone_landscape")
    o.put("design.layout.space_between", p.pop("step_gap", None))
    o.put("design.marker.type", p.pop("marker_style", None))
    o.put("design.marker.size", p.pop("marker_size", None))
    o.put("design.marker.icon_size", p.pop("marker_icon_size", None))
    o.put("design.marker.background", p.pop("marker_background", None))
    o.put("design.marker.color", p.pop("marker_color", None))
    r = p.pop("marker_radius", None)
    if isinstance(r, dict) and not U.T._responsive(r):
        r = (
            {"all": r["all"]}
            if r.get("all")
            else {k: v for k, v in r.items() if k in ("tl", "tr", "br", "bl")}
        )
    o.put("design.marker.borders.radius", r)
    o.typo("design.marker.typography", p.pop("marker_typography", None))
    o.put("design.marker.space_after", p.pop("marker_gap", None))
    o.put("design.line.color", p.pop("line_color", None))
    o.put("design.line.width", p.pop("line_width", None))
    o.typo("design.typography.title", p.pop("title_typography", None))
    o.typo("design.typography.text", p.pop("text_typography", None))
    o.put("design.spacing.below_title", "6px")
    return o.finish(p)

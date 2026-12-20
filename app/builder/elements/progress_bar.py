"""Progress Bar: Breakdance's Progress Bar, a bar filled to a percent with
its title and the percent inside, optional stripes and a fill on scroll."""

from . import _upgrade_c as U

ELEMENT = {
    "type": "progress_bar",
    "v": 2,
    "label": "Progress Bar",
    "category": "blocks",
    "icon": "chart-no-axes-gantt",
    "inline": {
        "key": "content.progress_bar.title_text",
        "mode": "plain",
        "selector": ".hw-progress-bar__title",
    },
    "fixtures": [
        {
            "props": {
                "content": {
                    "progress_bar": {"progress": 64, "title_text": "Design & build", "hide_percentage": False}
                },
                "design": {
                    "progress_bar": {
                        "background_color": "#123",
                        "border_radius": "8px",
                        "horizontal_padding": {"@base": "20px", "@phone_portrait": "10px"},
                        "vertical_padding": "12px",
                    },
                    "container": {
                        "background_color": {"value": "linear-gradient(90deg, #eee, #ddd)"},
                        "border_radius": {"@base": "8px", "@tablet_portrait": "4px"},
                        "width": {"@base": "480px", "@phone_landscape": "100%"},
                    },
                    "typography": {
                        "title": {
                            "color": "#fff",
                            "typography": {"weight": "600"},
                            "effects": {"text_shadow": [{"x": 0, "y": 1, "blur": 2, "color": "#000"}]},
                        },
                        "percent_counter": {"color": {"@base": "#eee", "@phone_portrait": "#fff"}},
                    },
                    "animation": {
                        "animation_stripes": True,
                        "animation_duration": "600ms",
                        "animate_progress_on_scroll": True,
                        "animate_once": True,
                        "transition_duration": "1500ms",
                    },
                    "spacing": {
                        "wrapper": {"margin_top": "10px", "margin_bottom": {"@base": "20px"}},
                        "after_title": {"@base": "16px", "@phone_portrait": "8px"},
                    },
                },
            }
        },
        {
            "props": {
                "content": {"progress_bar": {"hide_percentage": True}},
                "design": {
                    "progress_bar": {"disable_stripes": True},
                    "container": {"disable_stripes": True},
                    "animation": {"animation_stripes": True, "animate_progress_on_scroll": True},
                },
            }
        },
        {
            "props": {
                "content": {"progress_bar": {"progress": "35", "title_text": ""}},
                "design": {"animation": {"animation_stripes": True}},
            }
        },
    ],
}

# What version 1 rendered when a prop was left alone.
_V1 = {
    "label": "Design",
    "percent": 80,
    "show_percent": True,
    "percent_inside": False,
    "animate": True,
    "bar_height": "10px",
    "track_color": "var(--hw-color-alternate)",
    "fill_background": {"type": "color", "color": "var(--hw-color-primary)"},
    "bar_radius": "999px",
    "label_gap": "8px",
    "label_typography": {"weight": "600", "color": "var(--hw-color-heading)"},
    "percent_typography": {"color": "var(--hw-color-muted)"},
    "inside_color": "#ffffff",
}


def _pct(v):
    try:
        n = int(float(v))
    except (TypeError, ValueError):
        return 0
    return max(0, min(100, n))


def UPGRADE(p: dict) -> dict:
    """Progress bars saved before Hyprweb took Breakdance's settings. The
    title and percent now sit inside the bar, as in Breakdance."""
    p = U.start(p, _V1)
    o = U.Out()
    c = "content.progress_bar."
    o.put(c + "title_text", p.pop("label", None))
    o.put(c + "progress", _pct(p.pop("percent", None)))
    if not p.pop("show_percent", None):
        o.put(c + "hide_percentage", True)
    p.pop("percent_inside", None)
    if p.pop("animate", None):
        o.put("design.animation.animate_progress_on_scroll", True)
        o.put("design.animation.animate_once", True)
        o.put("design.animation.transition_duration", p.pop("fill_speed", None) or "1200ms")
    p.pop("fill_speed", None)
    o.put("design.container.background_color", p.pop("track_color", None))
    fill = p.pop("fill_background", None)
    if isinstance(fill, dict):
        if fill.get("type") == "gradient" and fill.get("gradient"):
            o.put("design.progress_bar.background_color", {"value": fill["gradient"]})
        else:
            o.put("design.progress_bar.background_color", fill.get("color"))
    r = U.radius_value(U.base(p.pop("bar_radius", None)))
    o.put("design.container.border_radius", r)
    o.put("design.progress_bar.border_radius", r)
    o.put("design.container.disable_stripes", True)
    o.put("design.progress_bar.disable_stripes", True)
    p.pop("bar_height", None)
    o.put("design.progress_bar.vertical_padding", "5px")
    o.put("design.progress_bar.horizontal_padding", "12px")
    inside = p.pop("inside_color", None)
    o.typo("design.typography.title", p.pop("label_typography", None))
    o.typo("design.typography.percent_counter", p.pop("percent_typography", None))
    o.put("design.typography.title.color", inside)
    o.put("design.typography.percent_counter.color", inside)
    o.put("design.spacing.after_title", p.pop("label_gap", None))
    p.pop("percent_align", None)
    return o.finish(p)

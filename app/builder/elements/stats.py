"""Stats Grid: Breakdance's Stats Grid, numbers with their icons and
labels in a grid."""

from html import escape

from . import _upgrade_c as U

ELEMENT = {
    "type": "stats",
    "v": 2,
    "label": "Stats Grid",
    "category": "blocks",
    "icon": "chart-bar",
    "fixtures": "FIXTURES",
}

_ICON = {"svg": '<circle cx="12" cy="12" r="10"/>', "kind": "stroke"}
ELEMENT["fixtures"] = [
    {
        "props": {
            "content": {
                "content": {
                    "items": [
                        {"icon": _ICON, "number": "3 <b>k</b>", "text": "Offices"},
                        {"number": "", "text": ""},
                        {"number": "9", "text": "Nine"},
                    ]
                }
            },
            "design": {
                "layout": {
                    "items_per_row": {"@base": 3, "@phone_portrait": 1},
                    "width": {"@base": "800px", "@tablet_portrait": "100%"},
                },
                "items": {
                    "content_alignment": {"@base": "right", "@phone_landscape": "center"},
                    "background": "#f5f5f5",
                    "padding": {"padding": {"top": "10px", "bottom": "10px"}},
                    "borders": {
                        "radius": {"all": "6px"},
                        "border": {"all": {"width": "1px", "color": "#ddd"}},
                        "shadow": [{"x": 0, "y": 2, "blur": 6, "color": "rgba(0,0,0,.1)"}],
                    },
                },
                "icon": {
                    "color": "#fff",
                    "size": "20px",
                    "style": "solid",
                    "corners": "round",
                    "padding": "10px",
                    "background": "#09f",
                },
                "typography": {
                    "number": {"color": "#111", "typography": {"size": "40px", "weight": "800"}},
                    "text": {"color": {"@base": "#666", "@phone_portrait": "#333"}},
                },
                "spacing": {
                    "wrapper": {"margin_top": "20px", "margin_bottom": "20px"},
                    "between_items": "30px",
                    "after_icon": "8px",
                    "after_number": "4px",
                },
            },
        }
    },
    {"props": {"content": {"content": {"items": []}}, "design": {"icon": {"style": "outline"}}}},
]

# What version 1 rendered when a prop was left alone.
_V1 = {
    "stats": [
        {"number": "12k+", "label": "Sites published"},
        {"number": "99.9%", "label": "Uptime last year"},
        {"number": "4.8", "label": "Average review"},
        {"number": "24/7", "label": "Monitoring"},
    ],
    "columns": {"@base": 4, "@tablet_portrait": 2},
    "row_gap": "32px",
    "column_gap": "32px",
    "align": "center",
    "label_gap": "6px",
    "divider_color": "var(--hw-color-border)",
    "number_typography": {
        "@base": {
            "size": "48px",
            "weight": "800",
            "line_height": "1.1",
            "letter_spacing": "-0.02em",
            "color": "var(--hw-color-primary)",
        },
        "@phone_portrait": {"size": "38px"},
    },
    "label_typography": {"size": "15px", "color": "var(--hw-color-muted)"},
}


def UPGRADE(p: dict) -> dict:
    """Stats saved before Hyprweb took Breakdance's settings."""
    p = U.start(p, _V1)
    o = U.Out()
    stats = p.pop("stats", None)
    if isinstance(stats, list):
        # Breakdance shows "34" and "Buses Stoped" for an empty number or
        # text; a space keeps an old item's empty part empty.
        o.put(
            "content.content.items",
            [
                {
                    "number": escape(str(s.get("number") or "")) or " ",
                    "text": escape(str(s.get("label") or "")) or " ",
                }
                for s in stats
                if isinstance(s, dict)
            ],
        )
    cols = p.pop("columns", None)
    o.put("design.layout.items_per_row", cols if not U.empty(cols) else 4)
    gap = p.pop("column_gap", None)
    row_gap = p.pop("row_gap", None)
    o.put("design.spacing.between_items", gap or row_gap)
    o.put("design.items.content_alignment", p.pop("align", None))
    o.put("design.spacing.after_number", p.pop("label_gap", None))
    o.put("design.items.padding.padding", {"top": "0px", "right": "0px", "bottom": "0px", "left": "0px"})
    o.typo("design.typography.number", p.pop("number_typography", None))
    o.typo("design.typography.text", p.pop("label_typography", None))
    css = []
    if row_gap and gap and U.base(row_gap) != U.base(gap) and isinstance(U.base(row_gap), str):
        css.append(f"%%SELECTOR%%{{row-gap:{U.base(row_gap)}}}")
    dcolor = p.pop("divider_color", None)
    if p.pop("dividers", None):
        css.append(
            "%%SELECTOR%% .hw-stats__item + .hw-stats__item{border-left:1px solid "
            f"{dcolor or 'currentColor'};padding-left:24px}}"
        )
    if css:
        o.put("settings.advanced.css", "\n".join(css))
    return o.finish(p)

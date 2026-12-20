"""Star Rating: Breakdance's Star Rating, a row of stars filled to the
rating, with an optional label."""

from . import _upgrade_c as U

ELEMENT = {
    "type": "star_rating",
    "v": 2,
    "label": "Star Rating",
    "category": "blocks",
    "icon": "star",
    "fixtures": "FIXTURES",
}

ELEMENT["fixtures"] = [
    {
        "props": {
            "content": {
                "components": {
                    "stars": "10",
                    "rating": 7.3,
                    "icon_type": "iconmoon",
                    "show_label": True,
                    "label_text": "7.3 / 10",
                }
            },
            "design": {
                "stars": {
                    "size": {"@base": "24px", "@phone_portrait": "16px"},
                    "gap": "2px",
                    "stars_color": "#f80",
                    "unmarked_color": "#ddd",
                },
                "label": {
                    "label_typography": {"color": "#333", "typography": {"size": "14px", "weight": "600"}},
                    "label_position": "before",
                    "vertical_layout": "phone_landscape",
                },
                "spacing": {
                    "wrapper": {"margin_top": "4px", "margin_bottom": "8px"},
                    "label_spacing": {"@base": "10px", "@tablet_portrait": "6px"},
                },
            },
        }
    },
    {
        "props": {
            "content": {
                "components": {
                    "stars": "5",
                    "rating": "3.5",
                    "icon_type": "custom",
                    "custom_icon": {
                        "svg": '<path d="M12 2l3 7h7l-6 4 2 7-6-4-6 4 2-7-6-4h7z"/>',
                        "kind": "stroke",
                    },
                }
            },
            "design": {"label": {"label_position": "after"}},
        }
    },
    {"props": {"content": {"components": {"rating": 0, "stars": "3"}}}},
    {"props": {"content": {"components": {"icon_type": "fontawesome"}}}},
]

# What version 1 rendered when a prop was left alone.
_V1 = {
    "rating": 4.5,
    "max_stars": "5",
    "star_size": "20px",
    "star_gap": "2px",
    "filled_color": "var(--hw-color-accent)",
    "empty_color": "var(--hw-color-border)",
    "label_gap": "8px",
    "label_typography": {"size": "15px", "weight": "600", "color": "var(--hw-color-heading)"},
}
_MARGINS = {"center": ("auto", "auto"), "flex-end": ("auto", None), "flex-start": (None, None)}


def UPGRADE(p: dict) -> dict:
    """Star ratings saved before Hyprweb took Breakdance's settings."""
    p = U.start(p, _V1)
    o = U.Out()
    c = "content.components."
    rating = p.pop("rating", None)
    o.put(c + "rating", rating if not U.empty(rating) else 0)
    o.put(c + "stars", str(p.pop("max_stars", None) or "5"))
    o.put(c + "icon_type", "fontawesome")
    label = p.pop("label", None)
    if label:
        o.put(c + "show_label", True)
        o.put(c + "label_text", label)
        o.put("design.label.vertical_layout", "phone_portrait")
    o.put("design.label.label_position", "before" if p.pop("label_position", None) == "before" else "after")
    o.put("design.stars.size", p.pop("star_size", None))
    o.put("design.stars.gap", p.pop("star_gap", None))
    o.put("design.stars.stars_color", p.pop("filled_color", None))
    o.put("design.stars.unmarked_color", p.pop("empty_color", None))
    o.put("design.spacing.label_spacing", p.pop("label_gap", None))
    o.typo("design.label.label_typography", p.pop("label_typography", None))
    # Breakdance sizes the rating to its content; old alignment becomes
    # automatic side margins.
    align = U.base(p.pop("align", None))
    left, right = _MARGINS.get(align, (None, None))
    if left or right:
        o.put(
            "settings.advanced.wrapper.spacing.margin",
            {k: v for k, v in (("left", left), ("right", right)) if v},
        )
    return o.finish(p)

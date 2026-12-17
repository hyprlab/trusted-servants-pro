"""Pricing Table: Breakdance's Pricing Table, a plan with its price area,
description, features and a button, optionally accented."""

from html import escape

from . import _upgrade_c as U

ELEMENT = {
    "type": "pricing_table",
    "v": 2,
    "label": "Pricing Table",
    "category": "blocks",
    "icon": "circle-dollar-sign",
    "inline": {"key": "content.content.title", "mode": "inline", "selector": ".hw-pricing-table__title"},
    "fixtures": "FIXTURES",
}

_STAR = {"svg": '<path d="M12 2 15 9l7 .5-5.5 4.5 2 7L12 17l-6.5 4 2-7L2 9.5 9 9z"/>', "kind": "stroke"}
_TYPO = {"color": "#123", "typography": {"size": "18px", "weight": "600"}}
ELEMENT["fixtures"] = [
    {
        "props": {
            "content": {
                "content": {
                    "accent": True,
                    "accent_text": "Best value",
                    "icon": _STAR,
                    "title": "Pro <em>plan</em>",
                    "price": {
                        "before_price": "was $99",
                        "amount": "49",
                        "currency_symbol": "€",
                        "per_period": "/mo",
                        "fractional_amount": "99",
                        "badge": "Save 50%",
                    },
                    "description": "For teams.",
                    "features": [{"text": "One"}, {"text": "Two & three", "not_included": True}],
                    "button": {"text": "Buy", "link": {"type": "url", "url": "/buy", "new_tab": True}},
                    "html_tags": {"title": "h3"},
                }
            },
            "design": {
                "container": {
                    "background": "#fff",
                    "width": {"@base": "360px", "@phone_portrait": "100%"},
                    "content_alignment": {"@base": "left", "@tablet_portrait": "right"},
                    "padding": {"padding": {"top": "30px", "bottom": "30px"}},
                    "borders": {
                        "radius": {"all": "10px"},
                        "border": {"all": {"width": "1px", "color": "#eee"}},
                        "shadow": [{"x": 0, "y": 8, "blur": 20, "color": "rgba(0,0,0,.1)"}],
                    },
                },
                "accent": {
                    "padding": {"padding": {"top": "6px", "bottom": "6px", "left": "10px", "right": "10px"}},
                    "color": "#e11",
                    "label_radius": {"all": "99px"},
                    "border_width": "3px",
                    "typography": _TYPO,
                },
                "icon": {"color": "#e11", "size": "40px"},
                "price": {
                    "position": "after-features",
                    "amount": {"period_position": "horizontal", "currency_position": "append"},
                    "badge": {
                        "padding": {"padding": {"top": "4px"}},
                        "color": "#fe0",
                        "border_radius": {"tl": "2px", "br": "6px"},
                        "typography": _TYPO,
                    },
                    "nudge": {
                        "currency_x": "2px",
                        "currency_y": {"@base": "-4px", "@phone_portrait": "0px"},
                        "period_x": "3px",
                        "fraction_y": "-2px",
                    },
                },
                "features": {
                    "force_left_alignment": True,
                    "icons": {
                        "icon_size": {"@base": "14px", "@phone_portrait": "12px"},
                        "included_color": "#0a0",
                        "excluded_color": "#a00",
                        "background": True,
                        "included_icon": "#ff0",
                        "excluded_icon": "#0ff",
                        "padding": "6px",
                        "radius": "50%",
                        "custom_icons": {
                            "included_icon": _STAR,
                            "not_included_icon": {"svg": '<path d="M4 4l16 16"/>', "kind": "stroke"},
                        },
                        "nudge": {"icon_y_nudge": "2px", "icon_x_nudge": "1px"},
                    },
                    "text_indent": "8px",
                    "space_between_items": {"@base": "10px", "@tablet_portrait": "6px"},
                },
                "button": {
                    "style": "custom",
                    "custom": {"background": "#000", "typography": {"color": "#fff"}},
                },
                "typography": {
                    "title": _TYPO,
                    "label": _TYPO,
                    "price": {
                        "before_price": _TYPO,
                        "price": {"typography": {"size": "50px"}},
                        "currency": {"color": "#999"},
                        "fractional_part": {"color": "#888"},
                        "period": {"color": "#777"},
                    },
                    "description": {"color": {"@base": "#444", "@phone_portrait": "#222"}},
                    "features": {"typography": {"size": "15px"}},
                },
                "spacing": {
                    "after_icon": "10px",
                    "after_title": "20px",
                    "after_price_area": "20px",
                    "after_description": "15px",
                    "after_features": "25px",
                    "price_area": {"before_amount": "5px", "amount_period": "6px", "before_badge": "8px"},
                    "wrapper": {"margin_top": "10px", "margin_bottom": "10px"},
                },
            },
        }
    },
    {
        "props": {
            "content": {
                "content": {
                    "title": "Basic",
                    "price": {"amount": "0"},
                    "features": [{"text": "Only", "not_included": False}],
                }
            },
            "design": {
                "container": {"content_alignment": "center"},
                "features": {"icons": {"background": True}},
                "button": {"style": "text"},
            },
        }
    },
]

_CHECK = '<path d="M20 6 9 17l-5-5"/>'
_X = '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>'
# What version 1 rendered when a prop was left alone.
_V1 = {
    "plan": "Standard",
    "description": "For small businesses with a few people editing.",
    "currency": "$",
    "price": "29",
    "period": "/month",
    "features": [
        {"text": "Unlimited pages", "included": True},
        {"text": "Your own domain", "included": True},
        {"text": "Form submissions by email", "included": True},
        {"text": "Priority support", "included": False},
    ],
    "badge": "Popular",
    "highlighted": False,
    "button_text": "Get started",
    "link": {"type": "url", "url": "#"},
    "button_style": "primary",
    "button_size": "md",
    "button_full": True,
    "included_icon": {"name": "lucide:check", "kind": "stroke", "svg": _CHECK},
    "excluded_icon": {"name": "lucide:x", "kind": "stroke", "svg": _X},
    "align": "left",
    "part_gap": "24px",
    "feature_gap": "12px",
    "icon_size": "18px",
    "included_color": "var(--hw-color-primary)",
    "excluded_color": "var(--hw-color-muted)",
    "highlight_color": "var(--hw-color-primary)",
    "badge_background": "var(--hw-color-primary)",
    "badge_color": "#ffffff",
    "badge_radius": {"tl": "999px", "tr": "999px", "br": "999px", "bl": "999px"},
    "badge_padding": {"top": "4px", "right": "12px", "bottom": "4px", "left": "12px"},
    "plan_typography": {"size": "20px", "weight": "700", "color": "var(--hw-color-heading)"},
    "description_typography": {"size": "15px", "color": "var(--hw-color-muted)"},
    "price_typography": {
        "size": "48px",
        "weight": "800",
        "line_height": "1",
        "letter_spacing": "-0.02em",
        "color": "var(--hw-color-heading)",
    },
    "currency_typography": {
        "size": "24px",
        "weight": "700",
        "line_height": "1.2",
        "color": "var(--hw-color-heading)",
    },
    "period_typography": {"size": "16px", "color": "var(--hw-color-muted)"},
    "feature_typography": {"size": "15px"},
    "badge_typography": {
        "size": "12px",
        "weight": "700",
        "transform": "uppercase",
        "letter_spacing": "0.06em",
    },
    "background": {"type": "color", "color": "var(--hw-color-background)"},
    "border": {
        "top": "1px",
        "right": "1px",
        "bottom": "1px",
        "left": "1px",
        "style": "solid",
        "color": "var(--hw-color-border)",
    },
    "radius": {"tl": "16px", "tr": "16px", "br": "16px", "bl": "16px"},
    "padding": {"top": "32px", "right": "32px", "bottom": "32px", "left": "32px"},
}
_BUTTON_STYLES = {
    "primary": "primary",
    "secondary": "secondary",
    "text": "text",
    "custom": "custom",
    "outline": "custom",
}
_SIZES = {"sm": "small", "md": "default", "lg": "large"}


def _text(v):
    """Old plain text as the HTML the new template prints."""
    return escape(str(v)) if isinstance(v, (str, int, float)) and not isinstance(v, bool) else v


def UPGRADE(p: dict) -> dict:
    """Pricing tables saved before Hyprweb took Breakdance's settings."""
    p = U.start(p, _V1)
    o = U.Out()
    c = "content.content."
    o.put(c + "title", _text(p.pop("plan", None)))
    o.put(c + "html_tags.title", "h3")
    desc = p.pop("description", None)
    o.put(c + "description", _text(desc).replace("\n", "<br>") if isinstance(desc, str) else desc)
    o.put(c + "price.currency_symbol", _text(p.pop("currency", None)))
    o.put(c + "price.amount", _text(p.pop("price", None)))
    o.put(c + "price.per_period", _text(p.pop("period", None)))
    o.put("design.price.amount.period_position", "horizontal")
    feats = p.pop("features", None)
    if isinstance(feats, list):
        o.put(
            c + "features",
            [
                {"text": _text(f.get("text") or ""), "not_included": f.get("included") is False}
                for f in feats
                if isinstance(f, dict)
            ],
        )
    highlighted = p.pop("highlighted", None)
    badge = p.pop("badge", None)
    bg, fg = p.pop("badge_background", None), p.pop("badge_color", None)
    radius, padding = p.pop("badge_radius", None), p.pop("badge_padding", None)
    btypo = p.pop("badge_typography", None)
    hcolor = p.pop("highlight_color", None)
    if highlighted:
        o.put(c + "accent", True)
        o.put(c + "accent_text", _text(badge))
        o.put("design.accent.color", hcolor or bg)
        o.put("design.accent.border_width", "2px")
        o.put("design.accent.label_radius", radius)
        o.put("design.accent.padding.padding", padding)
        o.typo("design.accent.typography", btypo)
        o.put("design.accent.typography.color", fg)
    elif badge:
        o.put(c + "price.badge", _text(badge))
        o.put("design.price.badge.color", bg)
        o.put("design.price.badge.border_radius", radius)
        o.put("design.price.badge.padding.padding", padding)
        o.typo("design.price.badge.typography", btypo)
        o.put("design.price.badge.typography.color", fg)
    css = []
    text = p.pop("button_text", None)
    lnk = p.pop("link", None)
    if text:
        o.put(c + "button.text", _text(text))
        o.put(c + "button.link", lnk)
    else:
        css.append("%%SELECTOR%% .hw-pricing-table__cta-button{display:none}")
    style = p.pop("button_style", None) or "primary"
    o.put("design.button.style", _BUTTON_STYLES.get(style, "primary"))
    if style == "outline":
        o.put("design.button.custom.outline", True)
        o.put("design.button.custom.color", "var(--hw-color-headings)")
        o.put("design.button.custom.width", "2px")
    size = _SIZES.get(p.pop("button_size", None) or "")
    if _BUTTON_STYLES.get(style) == "custom" and size:
        o.put("design.button.custom.size.size", size)
    if not p.pop("button_full", None):
        css.append("%%SELECTOR%% .hw-pricing-table__cta-button{width:auto}")
    f = "design.features.icons."
    o.put(f + "custom_icons.included_icon", p.pop("included_icon", None))
    o.put(f + "custom_icons.not_included_icon", p.pop("excluded_icon", None))
    o.put(f + "icon_size", p.pop("icon_size", None))
    o.put(f + "included_color", p.pop("included_color", None))
    o.put(f + "excluded_color", p.pop("excluded_color", None))
    o.put("design.features.space_between_items", p.pop("feature_gap", None))
    o.put("design.container.content_alignment", p.pop("align", None))
    gap = p.pop("part_gap", None)
    for k in ("after_title", "after_price_area", "after_description", "after_features"):
        o.put("design.spacing." + k, gap)
    o.typo("design.typography.title", p.pop("plan_typography", None))
    o.typo("design.typography.description", p.pop("description_typography", None))
    o.typo("design.typography.price.price", p.pop("price_typography", None))
    o.typo("design.typography.price.currency", p.pop("currency_typography", None))
    o.typo("design.typography.price.period", p.pop("period_typography", None))
    o.typo("design.typography.features", p.pop("feature_typography", None))
    if p.pop("excluded_strike", None):
        css.append(
            "%%SELECTOR%% .hw-pricing-table__features-item--not-included .hw-pricing-table__features-text"
            "{text-decoration:line-through}"
        )
    if css:
        o.put("settings.advanced.css", "\n".join(css))
    return o.finish(p)

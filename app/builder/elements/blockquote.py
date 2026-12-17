"""Blockquote: Breakdance's Blockquote, a quote with a quote icon and its
author."""

from ._upgrade_b import Out, start

LUCIDE_QUOTE = {
    "name": "lucide:quote",
    "kind": "stroke",
    "svg": '<path d="M16 3a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2 1 1 0 0 1 1 1v1a2 2 0 0 1-2 2 1 1 0 0 0-1 1v2a1 1 0 '
    '0 0 1 1 6 6 0 0 0 6-6V5a2 2 0 0 0-2-2z"/><path d="M5 3a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2 1 1 0 0 1 1 '
    '1v1a2 2 0 0 1-2 2 1 1 0 0 0-1 1v2a1 1 0 0 0 1 1 6 6 0 0 0 6-6V5a2 2 0 0 0-2-2z"/>',
}

ELEMENT = {
    "type": "blockquote",
    "v": 2,
    "label": "Blockquote",
    "category": "blocks",
    "icon": "text-quote",
    "inline": {"key": "content.content.text", "mode": "inline", "selector": ".hw-blockquote__text"},
    "fixtures": [
        {
            "props": {
                "content": {"content": {"text": "Less, <em>but</em> better & more", "author": "Dieter Rams"}},
                "design": {
                    "container": {
                        "width": {"@base": "600px", "@phone_portrait": "100%"},
                        "min_height": "200px",
                        "background": "#fafafa",
                        "padding": {"padding": {"top": "20px", "left": "30px"}},
                        "borders": {
                            "radius": "8px",
                            "border": {"left": {"width": "3px", "style": "solid", "color": "#000"}},
                        },
                    },
                    "typography": {
                        "text": {"color": "#111", "text_align": "center", "typography": {"size": "28px"}},
                        "author": {"color": "#666", "typography": {"weight": "700"}},
                    },
                    "quotes": {
                        "icon": LUCIDE_QUOTE,
                        "icon_position": "above",
                        "alignment": "center",
                        "size": {"@base": "48px", "@phone_portrait": "32px"},
                        "color": "#f60",
                    },
                    "spacing": {
                        "after_quote": "12px",
                        "before_author": "16px",
                        "wrapper": {"margin_top": "10px", "margin_bottom": "30px"},
                    },
                },
            }
        },
        {
            "props": {
                "content": {"content": {"text": "Inline icon", "author": ""}},
                "design": {
                    "quotes": {"icon": LUCIDE_QUOTE, "icon_position": "inline"},
                    "spacing": {"after_quote": "8px"},
                },
            }
        },
        {"props": {"content": {"content": {"text": ""}}}},
    ],
}

OLD = {
    "quote": "Simple things should be simple, complex things should be possible.",
    "cite": "Alan Kay",
    "quote_style": "border",
    "accent_color": "var(--hw-color-primary)",
    "border_width": "4px",
    "mark_size": "72px",
    "part_gap": "12px",
    "quote_typography": {
        "size": "22px",
        "line_height": "1.5",
        "style": "italic",
        "color": "var(--hw-color-heading)",
    },
    "cite_typography": {"size": "15px", "weight": "600", "style": "normal", "color": "var(--hw-color-muted)"},
    "padding": {"top": "4px", "right": "0", "bottom": "4px", "left": "24px"},
}


def UPGRADE(p: dict) -> dict:
    """Quotes saved before Hyprweb took Breakdance's settings. The line on
    the left becomes the container's left border, the quote mark the quote
    icon above the text."""
    rest = start(p, OLD)
    out = Out()
    out.put("content.content.text", rest.pop("quote", None))
    out.put("content.content.author", rest.pop("cite", None))
    style = rest.pop("quote_style", None) or "border"
    accent = rest.pop("accent_color", None)
    width = rest.pop("border_width", None)
    mark = rest.pop("mark_size", None)
    if style == "border":
        out.put(
            "design.container.borders.border",
            {"left": {"width": width or "4px", "style": "solid", **({"color": accent} if accent else {})}},
        )
    elif style == "mark":
        out.put("design.quotes.icon", LUCIDE_QUOTE)
        out.put("design.quotes.icon_position", "above")
        out.put("design.quotes.size", mark)
        out.put("design.quotes.color", accent)
    align = rest.pop("align", None)
    if align:
        out.put("design.typography.text.text_align", align)
        out.put("design.typography.author.text_align", align)
        out.put("design.quotes.alignment", align)
    out.put("design.spacing.before_author", rest.pop("part_gap", None))
    out.typo("design.typography.text", rest.pop("quote_typography", None))
    out.typo("design.typography.author", rest.pop("cite_typography", None))
    out.put("design.container.padding.padding", rest.pop("padding", None))
    return out.finish(rest)

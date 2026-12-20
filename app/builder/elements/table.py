"""Table: rows of cells written as text, one row per line. Hyprweb's own,
set out the way Breakdance sets out its elements."""

from ._upgrade_b import Out, start

ELEMENT = {
    "type": "table",
    "v": 2,
    "label": "Table",
    "category": "blocks",
    "icon": "table",
    "fixtures": [
        {
            "props": {
                "content": {
                    "table": {
                        "header": False,
                        "caption": "Opening hours",
                        "rows": "\n\nMonday|9–17\r\n\nTuesday | 9–17 | <closed> & more\n  \nWednesday\n",
                    }
                },
                "design": {
                    "table": {
                        "borders": "all",
                        "border_color": "#ccc",
                        "border_width": "2px",
                        "width": {"@base": "80%", "@phone_portrait": "100%"},
                        "row_background": "#fff",
                        "row_background_hover": "#eee",
                        "outer_borders": {"radius": "8px"},
                    },
                    "cells": {
                        "vertical_align": "middle",
                        "typography": {"text_align": "center", "typography": {"size": "14px"}},
                    },
                    "caption": {"typography": {"color": "#666"}, "space_after": "4px"},
                },
            }
        },
        {"props": {"content": {"table": {"rows": ""}}}},
        {
            "props": {
                "content": {"table": {"rows": "Only | a | header", "header": True}},
                "design": {
                    "table": {"borders": "none", "striped": True, "stripe_color": "#fafafa"},
                    "header": {"background": "#000", "typography": {"color": "#fff"}},
                },
            }
        },
    ],
}

OLD = {
    "rows": "Plan | Pages | Price\nStarter | 10 | $9\nStandard | Unlimited | $29\nBusiness | Unlimited | $79",
    "header": True,
    "striped": True,
    "borders": "rows",
    "border_color": "var(--hw-color-border)",
    "border_width": "1px",
    "cell_padding": {"top": "12px", "right": "16px", "bottom": "12px", "left": "16px"},
    "header_background": "var(--hw-color-alternate)",
    "stripe_color": "var(--hw-color-alternate)",
    "header_typography": {"weight": "600", "color": "var(--hw-color-heading)"},
    "cell_typography": {"size": "15px"},
    "min_table_width": "480px",
}


def UPGRADE(p: dict) -> dict:
    """Tables saved before they took the Breakdance-style settings."""
    rest = start(p, OLD)
    out = Out()
    out.put("content.table.rows", rest.pop("rows", None))
    out.put("content.table.header", bool(rest.pop("header", None)) or None)
    out.put("content.table.caption", rest.pop("caption", None))
    t = "design.table."
    out.put(t + "borders", rest.pop("borders", None))
    out.put(t + "border_color", rest.pop("border_color", None))
    out.put(t + "border_width", rest.pop("border_width", None))
    out.put(t + "striped", bool(rest.pop("striped", None)) or None)
    out.put(t + "stripe_color", rest.pop("stripe_color", None))
    out.put(t + "row_background_hover", rest.pop("row_hover", None))
    out.put(t + "min_width", rest.pop("min_table_width", None))
    out.put("design.cells.padding.padding", rest.pop("cell_padding", None))
    align = rest.pop("cell_align", None)
    out.typo("design.header.typography", rest.pop("header_typography", None))
    out.typo("design.cells.typography", rest.pop("cell_typography", None))
    out.typo("design.caption.typography", rest.pop("caption_typography", None))
    if align:
        out.put("design.header.typography.text_align", align)
        out.put("design.cells.typography.text_align", align)
    out.put("design.header.background", rest.pop("header_background", None))
    out.put("design.caption.space_after", "8px")
    return out.finish(rest)

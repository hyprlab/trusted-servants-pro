"""Columns and Column: Breakdance's row of columns, which stack at a chosen
breakpoint, and the columns in it, each a box with its own layout."""

from .. import tree as T
from . import _layout as L

ELEMENTS = [
    {
        "type": "columns",
        "v": 2,
        "label": "Columns",
        "category": "basic",
        "icon": "columns-3",
        "container": True,
        "children": ["column"],
        "default_children": [
            {"type": "column", "props": {"design": {"size": {"width": "50%"}}}, "children": []},
            {"type": "column", "props": {"design": {"size": {"width": "50%"}}}, "children": []},
        ],
        "fixtures": [
            {
                "props": {
                    "design": {
                        "layout": {
                            "stack_vertically": "phone_landscape",
                            "slug_cant_start_with_number_50_width": "tablet_portrait",
                            "reverse_order": "phone_landscape",
                        },
                        "size": {
                            "width": {"@base": "90%", "@phone_portrait": "100%"},
                            "height": "custom",
                            "min_height": "300px",
                        },
                        "spacing": {
                            "column_gap": {"@base": "40px", "@phone_portrait": "16px"},
                            "column_padding": "20px",
                            "container": {"margin_top": "10px", "margin_bottom": "10px"},
                        },
                    }
                },
                "children": [
                    {"type": "column", "props": {"design": {"size": {"width": "30%"}}}},
                    {"type": "column", "props": {"design": {"size": {"width": "70%"}}}},
                ],
            },
            {"props": {"design": {"size": {"height": "full"}}}},
            # Version 1 props, upgraded.
            {
                "props": {
                    "gap": {"@base": "64px", "@tablet_landscape": "40px"},
                    "row_gap": "12px",
                    "align_items": "center",
                    "justify": "space-between",
                    "reverse": {"@phone_landscape": "wrap-reverse"},
                    "max_width": "880px",
                },
                "children": [
                    {
                        "type": "column",
                        "props": {
                            "col_width": {"@base": "50%", "@tablet_portrait": "100%"},
                            "gap": "16px",
                            "justify": "center",
                            "order_col": 2,
                        },
                    }
                ],
            },
        ],
    },
    {
        "type": "column",
        "v": 2,
        "label": "Column",
        "category": "basic",
        "icon": "rectangle-vertical",
        "container": True,
        "parent": ["columns"],
        "hidden": True,
        "fixtures": [
            {
                "props": {
                    "design": {
                        "layout_v2": {"layout": "horizontal", "h_align": "center", "h_gap": "10px"},
                        "background": {
                            "color": "#f7f7f7",
                            "type": "image",
                            "image": {"url": "/media/c.jpg"},
                            "overlay": {
                                "type": "gradient",
                                "gradient": "linear-gradient(180deg, #000, transparent)",
                            },
                        },
                        "size": {"width": "40%", "min_height": {"@base": "300px", "@phone_portrait": "0"}},
                        "order": {"order": {"@base": 1, "@phone_landscape": 2}},
                        "text_colors": {"text": "#fff", "headings": "#fff", "brand": "#ff0"},
                        "borders": {"radius": "10px"},
                        "spacing": {"padding": {"top": "30px", "bottom": "30px"}},
                    }
                }
            },
        ],
    },
]

# Old columns stretched what they held; Breakdance's start it at the left.
_STRETCH = {
    "layout": "advanced",
    "a_display": "flex",
    "a_f_flex_direction": "column",
    "a_f_align_items": "stretch",
}


def _columns_upgrade(p: dict) -> dict:
    """Columns saved before Hyprweb took Breakdance's settings."""
    p = dict(p)
    out: dict = {}
    put = L.putter(out)
    put("design.spacing.column_gap", p.pop("gap", None))
    css = []
    row_gap = p.pop("row_gap", None)
    if row_gap not in (None, ""):
        css.append(
            f"%%SELECTOR%% {{ row-gap: {row_gap if not isinstance(row_gap, (int, float)) else f'{row_gap}px'}; }}"
        )
    align, justify = p.pop("align_items", None), p.pop("justify", None)
    if align not in (None, "", "stretch") or justify not in (None, "", "flex-start"):
        put("settings.advanced.wrapper.layout.display", "flex")
        put("settings.advanced.wrapper.layout.align_items", align if align != "stretch" else None)
        put("settings.advanced.wrapper.layout.justify_content", justify if justify != "flex-start" else None)
    reverse = p.pop("reverse", None)
    if reverse not in (None, ""):
        rev = reverse if T._responsive(reverse) else {"@base": reverse}
        for k, v in rev.items():
            if v == "wrap-reverse":
                put("design.layout.reverse_order", k[1:])
                break
    out_p = L.finish(out, p)
    if css:
        T.set_path(out_p, "settings.advanced.css", "\n".join(css))
    return out_p


def _column_upgrade(p: dict) -> dict:
    """Columns' columns saved before Hyprweb took Breakdance's settings. The
    old width kept its breakpoints, which the new one reads as they are."""
    p = dict(p)
    out: dict = {}
    put = L.putter(out)
    put("design.size.width", p.pop("col_width", None))
    put("design.order.order", p.pop("order_col", None))
    put(
        "design.layout_v2",
        L.layout_v2(
            p.pop("direction", None),
            p.pop("align_items", None),
            p.pop("justify", None),
            p.pop("gap", None),
            p.pop("wrap", None),
            p.pop("text_align", None),
            default_align="stretch",
        )
        or dict(_STRETCH),
    )
    put("design.background", L.background(p.pop("background", None)))
    put("design.spacing.padding", p.pop("padding", None))
    put("design.size.min_height", p.pop("min_height", None))
    L.borders(p, "design.borders", out, put)
    return L.finish(out, p)


UPGRADERS = {"columns": _columns_upgrade, "column": _column_upgrade}

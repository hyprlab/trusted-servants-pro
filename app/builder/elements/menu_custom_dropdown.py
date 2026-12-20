"""Menu Custom Dropdown: a Menu Builder link whose dropdown holds any
elements (Breakdance's Menu Custom Dropdown)."""

from . import _menu as M

ELEMENT = {
    "type": "menu_custom_dropdown",
    "v": 2,
    "label": "Menu Custom Dropdown",
    "category": "site_menu",
    "icon": "panel-top-open",
    "container": True,
    "parent": ["menu"],
    "fixtures": [
        {
            "props": {
                "content": {"content": {"text": "About & team"}},
                "design": {
                    "wrapper": {
                        "background": "#fff",
                        "width": "500px",
                        "padding": {"padding": {"top": "30px", "left": "30px"}},
                        "borders": {"radius": "8px"},
                    },
                    "layout_v2": {
                        "layout": "horizontal",
                        "h_align": "space-between",
                        "h_gap": "20px",
                        "h_vertical_at": "tablet_portrait",
                        "h_alignment_when_vertical": "center",
                    },
                    "advanced": {"disable_desktop_styles_at": "tablet_landscape"},
                },
            },
            "children": [{"type": "spacer", "props": {}}],
        },
        {
            "props": {
                "content": {"content": {"text": "Grid", "link": {"type": "url", "url": "/grid"}}},
                "design": {
                    "layout_v2": {"layout": "grid", "g_items_per_row": 3, "g_space_between_items": "12px"},
                    "layout": {"align": "center", "gap": "8px"},
                },
            }
        },
        {
            "props": {
                "design": {
                    "layout_v2": {
                        "layout": "advanced",
                        "a_display": "flex",
                        "a_f_flex_direction": "row",
                        "a_f_gap": "6px",
                    }
                }
            }
        },
    ],
}


def RENDER(node, p, doc_id, ctx):
    return M.render("menu_custom_dropdown", node, p, doc_id, ctx, container=True)

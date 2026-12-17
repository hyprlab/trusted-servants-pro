"""Menu Custom Area: any elements as a Menu Builder item, optionally opening
a dropdown of links (Breakdance's Menu Custom Area; TS Pro has no global
blocks to open)."""

from . import _menu as M

ELEMENT = {
    "type": "menu_custom_area",
    "v": 2,
    "label": "Menu Custom Area",
    "category": "site_menu",
    "icon": "square-dashed",
    "container": True,
    "parent": ["menu"],
    "fixtures": [
        {
            "props": {
                "content": {"content": {"link": {"type": "url", "url": "/account"}}},
                "design": {
                    "visibility": {"hide_in": "mobile_menu"},
                    "container": {
                        "width": "120px",
                        "min_height": {"@base": "40px", "@phone_portrait": "32px"},
                        "padding": {"padding": {"left": "8px"}},
                        "borders": {"radius": "4px"},
                    },
                    "layout_v2": {"layout": "vertical", "v_align": "center", "v_gap": "4px"},
                    "advanced": {
                        "inherit_link_styles": True,
                        "icons_inherit_link_styles": True,
                        "disable_desktop_styles_at": "tablet_portrait",
                    },
                },
            },
            "children": [{"type": "spacer", "props": {}}],
        },
        {
            "props": {
                "content": {
                    "content": {
                        "enable_dropdown": True,
                        "columns": [
                            {
                                "title": "Help",
                                "links": [{"text": "Support", "url": {"type": "url", "url": "/support"}}],
                            }
                        ],
                        "show_another_section": True,
                        "columns_2": [{"links": [{"text": "Status"}]}],
                    }
                },
                "design": {
                    "visibility": {"hide_in": "desktop_menu"},
                    "dropdown": {
                        "wrapper": {"width": "400px", "background": "#fff"},
                        "links": {"hover_background": "#eee"},
                        "columns": {"gap_between_columns": "20px"},
                        "additional_section": {"background": "#fafafa"},
                    },
                },
            }
        },
    ],
}


def RENDER(node, p, doc_id, ctx):
    return M.render("menu_custom_area", node, p, doc_id, ctx, container=True)

"""Menu Dropdown: a Menu Builder link that opens columns of links, with an
optional second section (Breakdance's Menu Dropdown)."""

from . import _menu as M

_LINK = {"type": "url", "url": "/x"}
_GRAPHIC = {
    "background": "#eee",
    "background_hover": "#ddd",
    "icon": "#333",
    "icon_hover": "#000",
    "image_opacity": 0.8,
    "image_opacity_hover": 1,
    "size": "22px",
    "alignment": "flex-start",
    "translate": {"x": "2px", "y": "-1px"},
    "padding": {"padding": {"top": "4px", "right": "4px"}},
    "radius": "50%",
}
_LINKS = {
    "title": {"color": "#111", "color_hover": "#f00", "typography": {"weight": "700"}},
    "description": {"color": "#666", "typography": {"size": "13px"}},
    "graphic": _GRAPHIC,
    "spacing": {"after_graphic": "12px", "before_description": "2px", "between_links": "6px"},
    "padding": {"padding": {"top": "8px", "bottom": "8px"}},
    "radius": {"tl": "4px", "br": "4px"},
    "hover_background": "#fafafa",
}

ELEMENT = {
    "type": "menu_dropdown",
    "v": 2,
    "label": "Menu Dropdown",
    "category": "site_menu",
    "icon": "chevron-down",
    "parent": ["menu"],
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {
                        "text": "Shop & more",
                        "columns": [
                            {
                                "title": "Clothes",
                                "links": [
                                    {
                                        "text": "Shirts",
                                        "description": "Cotton & linen",
                                        "url": _LINK,
                                        "icon_or_image": "icon",
                                        "icon": {"svg": '<path d="M4 4h16"/>', "kind": "stroke"},
                                        "advanced": {"graphic": {"icon": "#0a0", "size": "18px"}},
                                    },
                                    {
                                        "text": "Hats",
                                        "url": {"type": "url", "url": "/hats", "new_tab": True},
                                        "icon_or_image": "image",
                                        "image": {"url": "/media/hat.png", "alt": "A hat"},
                                    },
                                ],
                            },
                            {"links": [{"text": "Sale"}]},
                        ],
                        "show_another_section": True,
                        "columns_2": [
                            {"title": "Featured", "links": [{"text": "New", "description": "Just in"}]}
                        ],
                    }
                },
                "design": {
                    "wrapper": {
                        "background": "#fff",
                        "width": {"@base": "600px", "@tablet_portrait": "400px"},
                        "padding": {"padding": {"top": "24px", "bottom": "24px"}},
                        "borders": {
                            "radius": "10px",
                            "border": {"all": {"width": "1px", "color": "#ddd"}},
                            "shadow": [{"x": 0, "y": 10, "blur": 30, "color": "#0002"}],
                        },
                    },
                    "links": _LINKS,
                    "columns": {
                        "title": {"color": "#999", "typography": {"transform": "uppercase"}},
                        "space_after_title": "10px",
                        "gap_between_columns": "30px",
                        "stack_vertically": True,
                    },
                    "additional_section": {
                        "links": _LINKS,
                        "columns": {"gap_between_columns": "10px"},
                        "background": "#f6f9fc",
                        "padding": {"padding": {"top": "20px"}},
                        "stack_horizontally": True,
                        "width": "280px",
                    },
                    "advanced": {"disable_desktop_styles_at": "phone_landscape"},
                },
            }
        },
        {
            "props": {
                "content": {
                    "content": {
                        "text": "Docs",
                        "link": {"type": "url", "url": "/docs"},
                        "columns": [{"links": [{"text": "Guide"}]}],
                    }
                },
                "design": {
                    "advanced": {"disable_desktop_styles_at": ""},
                    "links": {"hover_background": "#eee"},
                },
            }
        },
    ],
}


def RENDER(node, p, doc_id, ctx):
    return M.render("menu_dropdown", node, p, doc_id, ctx)

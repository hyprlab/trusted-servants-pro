"""Grid: Breakdance's Grid, a container that lays what it holds out in equal
columns, a number of them per row at each breakpoint."""

TAGS = ["div", "section", "footer", "header", "nav", "aside", "article", "main", "details", "summary"]

ELEMENT = {
    "type": "grid",
    "v": 2,
    "label": "Grid",
    "category": "basic",
    "icon": "layout-grid",
    "container": True,
    "tag_options": TAGS,
    "fixtures": [
        {
            "props": {
                "settings": {"advanced": {"tag": "section"}},
                "design": {
                    "grid": {
                        "items_per_row": {"@base": 3, "@phone_portrait": 1},
                        "space_between_items": {"@base": "24px", "@phone_portrait": "12px"},
                        "advanced": {
                            "item_vertical_alignment": "center",
                            "item_horizontal_alignment": "start",
                            "use_original_item_dimensions": True,
                        },
                    },
                    "background": {
                        "color": "#fafafa",
                        "type": "image",
                        "image": {"url": "/media/g.jpg"},
                        "image_settings": {"repeat": "repeat", "size": "auto"},
                        "overlay": {"color": "rgba(255,255,255,.5)"},
                    },
                    "container": {
                        "width": "1000px",
                        "min_height": "50vh",
                        "padding": {"padding": {"top": "10px", "bottom": "10px"}},
                        "borders": {"border": {"all": {"width": "1px", "style": "solid", "color": "#eee"}}},
                    },
                    "spacing": {"margin_top": "40px"},
                },
            },
            "children": [{"type": "div"}, {"type": "div"}],
        },
        {"props": {"design": {"grid": {"items_per_row": 2}}}},
    ],
}

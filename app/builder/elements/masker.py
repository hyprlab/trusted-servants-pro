"""Masker: Breakdance's Masker, a container whose contents show through a
shape (a mask image)."""

ELEMENT = {
    "type": "masker",
    "v": 2,
    "label": "Masker",
    "category": "blocks",
    "icon": "shapes",
    "container": True,
    "fixtures": [
        {
            "props": {
                "design": {
                    "mask": {
                        "shape": "blob",
                        "size": {"@base": "contain", "@phone_portrait": "cover"},
                        "position": {"@base": {"x": 50, "y": 20}, "@tablet_portrait": {"x": 0, "y": 0}},
                        "repeat": "no-repeat",
                    },
                    "container": {
                        "width": "400px",
                        "height": {"@base": "400px", "@phone_portrait": "240px"},
                        "background": "#123456",
                        "padding": {"padding": {"top": "20px", "left": "10px"}},
                        "borders": {"radius": "12px"},
                    },
                    "layout_v2": {
                        "layout": "horizontal",
                        "h_align": "space-between",
                        "h_vertical_align": "center",
                        "h_gap": "10px",
                        "h_vertical_at": "tablet_portrait",
                        "h_alignment_when_vertical": "center",
                    },
                    "spacing": {"margin_top": "8px"},
                }
            },
            "children": [{"type": "heading", "props": {}}],
        },
        {
            "props": {
                "design": {
                    "mask": {
                        "shape": "custom",
                        "custom_shape": {"url": "/media/m.svg"},
                        "size": "custom",
                        "custom_size": "50%",
                        "repeat": "repeat-x",
                    },
                    "layout": {"align": "center", "vertical_align": "flex-end", "gap": "4px"},
                }
            }
        },
        {
            "props": {
                "design": {
                    "mask": {"shape": "star1"},
                    "layout_v2": {
                        "layout": "grid",
                        "g_items_per_row": {"@base": 3, "@phone_portrait": 1},
                        "g_space_between_items": "12px",
                        "advanced": {"item_vertical_alignment": "center"},
                    },
                }
            }
        },
        {
            "props": {
                "design": {
                    "layout_v2": {
                        "layout": "advanced",
                        "a_display": "grid",
                        "a_g_grid_template": "auto / 1fr 1fr",
                        "a_g_gap": "6px",
                        "a_g_grid_auto_flow": "row dense",
                    }
                }
            }
        },
        {
            "props": {
                "design": {
                    "layout_v2": {
                        "layout": "advanced",
                        "a_display": "flex",
                        "a_f_flex_direction": "row",
                        "a_f_flex_wrap": "wrap",
                        "a_f_gap": "5px",
                        "a_f_text_align": "center",
                    }
                }
            }
        },
        {"props": {"design": {"layout_v2": {"layout": "vertical", "v_align": "flex-end", "v_gap": "20px"}}}},
    ],
}

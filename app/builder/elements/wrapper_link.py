"""Wrapper Link: Breakdance's Wrapper Link, a box that is a link as a whole,
holding other elements, with its own hover colors."""

ELEMENT = {
    "type": "wrapper_link",
    "v": 2,
    "label": "Wrapper Link",
    "category": "advanced",
    "icon": "link",
    "container": True,
    "fixtures": [
        {
            "props": {
                "content": {"content": {"link": {"type": "url", "url": "/pricing", "new_tab": True}}},
                "design": {
                    "layout_v2": {"layout": "horizontal", "h_align": "space-between", "h_gap": "16px"},
                    "background": {"color": "#fff", "color_hover": "#f4f4f4"},
                    "container": {
                        "width": "100%",
                        "min_height": "120px",
                        "borders": {
                            "radius": "8px",
                            "border": {"all": {"width": "1px", "style": "solid", "color": "#ddd"}},
                        },
                        "hover": {
                            "background": "#fafafa",
                            "border_color": "#999",
                            "shadow": [{"x": 0, "y": 8, "blur": 24, "color": "rgba(0,0,0,.15)"}],
                            "transition_duration": "250ms",
                        },
                        "padding": {
                            "padding": {"top": "24px", "right": "24px", "bottom": "24px", "left": "24px"}
                        },
                    },
                    "text_colors": {
                        "headings": "#111",
                        "headings_hover": "#06c",
                        "text": "#555",
                        "text_hover": "#333",
                        "brand": "#06c",
                        "brand_hover": "#039",
                    },
                    "spacing": {"margin_bottom": "20px"},
                },
            }
        },
        {"props": {}},
    ],
}

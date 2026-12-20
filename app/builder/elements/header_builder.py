"""Header Builder: a header's own band, with its sticky, overlay and
hide-on-scroll behaviors (Breakdance's Header Builder;
static/site/components/header_builder.css and .js). Offered only in the
site header's builder (builder_routes.hidden_types)."""

ELEMENT = {
    "type": "header_builder",
    "v": 2,
    "label": "Header Builder",
    "category": "site_header",
    "icon": "app-window",
    "container": True,
    "tag_options": ["header", "section", "div", "footer", "aside", "nav"],
    "fixtures": [
        {
            "props": {
                "design": {
                    "background": {"color": {"@base": "#fff", "@phone_portrait": "#fafafa"}},
                    "borders": {
                        "top": {"width": "2px", "fill": "#f00"},
                        "bottom": {"width": "1px", "fill": "#eee"},
                        "shadow": [{"x": 0, "y": 2, "blur": 10, "color": "#0001"}],
                    },
                    "layout": {"stack_vertically_at": "phone_landscape", "gap": "30px"},
                    "size": {
                        "width": "custom",
                        "custom_width": "1200px",
                        "min_height": {"@base": "80px", "@phone_portrait": "60px"},
                    },
                    "spacing": {"padding": {"top": "10px", "bottom": "10px"}},
                    "sticky": {
                        "enable": True,
                        "position": "top",
                        "page_top_margin": "80px",
                        "offset": "0px",
                        "scroll_behavior": {
                            "hide_after": "400px",
                            "hide_until_scroll": True,
                            "scroll_distance": "200px",
                            "reveal_animation": "fade",
                            "duration": "400ms",
                            "reveal_on_scroll_up": True,
                            "offset_after_scroll": "10px",
                        },
                        "style": {
                            "background": "#111",
                            "min_height": "60px",
                            "borders": {
                                "top": {"width": "3px", "fill": "#0f0"},
                                "shadow": [{"x": 0, "y": 4, "blur": 20, "color": "#0003"}],
                            },
                        },
                        "disable_at": "phone_portrait",
                        "z_index": 500,
                    },
                    "overlay": {"enable": True, "z_index": 400},
                },
                "settings": {"advanced": {"tag": "div"}},
            },
            "children": [{"type": "spacer", "props": {}}],
        },
        {
            "props": {
                "design": {
                    "size": {"width": "full"},
                    "sticky": {"enable": True, "position": "bottom", "page_bottom_margin": "70px"},
                    "overlay": {"enable": True, "keep_style": True},
                    "advanced": {"disable_builder_preview_mode": True},
                }
            }
        },
    ],
}

"""Text Link: Breakdance's Text Link, text that is a link, optionally in a
heading tag."""

ELEMENT = {
    "type": "text_link",
    "v": 2,
    "label": "Text Link",
    "category": "basic",
    "icon": "link",
    "inline": {"key": "content.content.text", "mode": "inline", "selector": ".hw-text-link__text"},
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {
                        "text": "Read <em>more</em> & on",
                        "tag": "h3",
                        "link": {"type": "url", "url": "/about?a=1&b=2", "new_tab": True, "nofollow": True},
                    }
                },
                "design": {
                    "typography": {
                        "color": "#111",
                        "color_hover": "#f60",
                        "text_align": {"@base": "left", "@phone_portrait": "center"},
                        "typography": {"size": "20px", "decoration": "underline"},
                        "typography_hover": {"decoration": "none"},
                        "effects": {
                            "stroke_color": "#000",
                            "stroke_color_hover": "#fff",
                            "stroke_width": "1px",
                            "text_shadow": [{"x": 0, "y": 1, "blur": 2, "color": "#000"}],
                            "text_shadow_hover": [{"x": 0, "y": 2, "blur": 4, "color": "#333"}],
                        },
                    },
                    "lightbox": {
                        "background": "rgba(0,0,0,.9)",
                        "controls": "#fff",
                        "controls_hover": "#ccc",
                    },
                    "spacing": {
                        "margin_top": "6px",
                        "margin_bottom": {"@base": "12px", "@tablet_portrait": "6px"},
                    },
                },
            }
        },
        {"props": {"content": {"content": {"text": ""}}}},
    ],
}

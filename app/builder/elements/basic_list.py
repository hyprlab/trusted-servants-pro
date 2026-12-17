"""Basic List: Breakdance's Basic List, a plain HTML list (ul or ol) with
a choice of marker."""

ELEMENT = {
    "type": "basic_list",
    "v": 2,
    "label": "List",
    "category": "ts_content",
    "order": 18,
    "icon": "list",
    "tag_options": ["ol", "ul"],
    "fixtures": "FIXTURES",
}

ELEMENT["fixtures"] = [
    {
        "props": {
            "content": {
                "content": {
                    "items": [
                        {"text": "Plain"},
                        {
                            "text": "Linked <em>one</em>",
                            "link": {"type": "url", "url": "/x", "new_tab": True},
                        },
                        {},
                    ]
                }
            },
            "design": {
                "list": {
                    "width": "400px",
                    "marker_type": "emoji",
                    "emoji": "\U0001f449",
                    "marker_color": "#f00",
                    "marker_color_hover": "#00f",
                    "below_item": "12px",
                    "padding_inline_start": {"list": "24px", "item": "8px"},
                    "marker_position": "inside",
                },
                "typography": {
                    "color": {"@base": "#333", "@phone_portrait": "#111"},
                    "color_hover": "#000",
                    "text_align": "left",
                    "typography": {"size": "16px", "weight": "500"},
                    "effects": {
                        "text_shadow": [{"x": 0, "y": 1, "blur": 1, "color": "#0003"}],
                        "text_shadow_hover": [{"x": 0, "y": 2, "blur": 2, "color": "#0005"}],
                    },
                },
                "spacing": {
                    "margin_top": "4px",
                    "margin_bottom": {"@base": "20px", "@phone_portrait": "10px"},
                },
            },
            "settings": {"advanced": {"tag": "ol"}},
        }
    },
    {
        "props": {
            "content": {"content": {"items": [{"text": "A"}, {"text": "B"}]}},
            "design": {"list": {"marker_type": "custom", "custom": "upper-roman"}},
        }
    },
    {
        "props": {
            "content": {"content": {"items": [{"text": "A"}]}},
            "design": {"list": {"marker_type": "square", "marker_position": "outside"}},
        }
    },
    {
        "props": {
            "content": {"content": {"items": [{"text": "A"}]}},
            "design": {"list": {"marker_type": "none"}},
        }
    },
]

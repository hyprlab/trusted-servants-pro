"""Image Hover Card: Breakdance's Image Hover Card, an image whose captions,
border and image effect play on hover (the Izmir effects)."""

ELEMENT = {
    "type": "image_hover_card",
    "v": 2,
    "label": "Image Hover Card",
    "category": "blocks",
    "icon": "image-play",
    "fixtures": [
        {
            "props": {
                "content": {
                    "image": {
                        "image": {"url": "/media/a.jpg", "alt": "A", "width": 800, "height": 600},
                        "alt": "Card & more",
                        "lazy_load": True,
                    },
                    "captions": {
                        "captions": [
                            {"text": 'One "first"', "effect": "c4-reveal-up", "delay": "c4-delay-200"},
                            {"text": "Two", "delay": "c4-delay-400"},
                            {"text": "Three"},
                        ],
                        "position": "c4-layout-bottom-left",
                        "tag": "div",
                    },
                    "link": {"link": {"type": "url", "url": "/x?a=1&b=2", "new_tab": True}},
                },
                "design": {
                    "size": {"width": {"@base": "500px", "@phone_portrait": "100%"}},
                    "overlay": {
                        "overlay_color": {"value": "linear-gradient(0deg, #0fa5ac, #5f48a2)"},
                        "opacity": 0.3,
                    },
                    "effects": {
                        "image_effect": "c4-image-pan-down",
                        "border_effect": "c4-border-bottom",
                        "border_width": "2px",
                        "border_color": "#f1f1f1",
                        "transition_duration": "600ms",
                    },
                    "typography": {
                        "color": "#fdfdfd",
                        "typography": {"size": "24px", "weight": "700"},
                        "effects": {"text_shadow": [{"x": 0, "y": 1, "blur": 2, "color": "#000"}]},
                    },
                    "spacing": {"margin_top": "10px"},
                },
            }
        },
        {"props": {"content": {"captions": {"captions": []}}}},
    ],
}

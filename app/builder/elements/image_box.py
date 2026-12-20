"""Image Box: Breakdance's Image Box, an image beside or above a title,
text and a button."""

ELEMENT = {
    "type": "image_box",
    "v": 2,
    "label": "Image Box",
    "category": "blocks",
    "icon": "image",
    "inline": {"key": "content.content.title", "mode": "inline", "selector": ".hw-image-box__title"},
    "fixtures": "FIXTURES",
}

_IMG = {"url": "/media/box.jpg", "alt": "A box", "id": 3, "width": 800, "height": 600}
ELEMENT["fixtures"] = [
    {
        "props": {
            "content": {
                "content": {
                    "image": _IMG,
                    "image_options": {"size": "large", "alt": "Custom alt", "lazy_load": True},
                    "title": "Fast <em>&</em> light",
                    "text": "Body",
                    "title_tag": "h2",
                    "button": {"text": "Go", "link": {"type": "url", "url": "/go"}},
                }
            },
            "design": {
                "container": {
                    "content_position": {"@base": "center", "@phone_portrait": "right"},
                    "width": "420px",
                    "height": {"@base": "300px", "@tablet_portrait": "auto"},
                    "background": "#fafafa",
                    "borders": {
                        "radius": {"all": "8px"},
                        "border": {"all": {"width": "1px", "color": "#ddd"}},
                        "shadow": [{"x": 0, "y": 4, "blur": 10, "color": "rgba(0,0,0,.1)"}],
                    },
                    "padding": {"top": "20px", "bottom": "20px"},
                },
                "image": {
                    "width": {"@base": "40%", "@phone_portrait": "100%"},
                    "height": "200px",
                    "object_fit": "cover",
                    "object_position": {"x": 30, "y": 70},
                    "borders": {
                        "radius": {"tl": "4px", "tr": "4px"},
                        "shadow": [{"x": 0, "y": 1, "blur": 2, "color": "#000"}],
                    },
                    "position": "left",
                    "top_at": "tablet_portrait",
                    "vertical_alignment": "middle",
                },
                "typography": {
                    "title": {"color": "#111", "typography": {"size": "22px", "weight": "700"}},
                    "text": {"color": {"@base": "#555", "@phone_portrait": "#333"}},
                },
                "button": {
                    "style": "custom",
                    "custom": {
                        "background": "#000",
                        "background_hover": "#222",
                        "typography": {"color": "#fff"},
                    },
                },
                "spacing": {
                    "after_image": "24px",
                    "below_title": "6px",
                    "above_button": {"@base": "16px"},
                    "container": {"margin_top": "10px", "margin_bottom": "30px"},
                },
            },
        }
    },
    {
        "props": {
            "content": {"content": {"title": "No image", "text": "Placeholder"}},
            "design": {
                "container": {
                    "content_padding_only": True,
                    "padding": {"top": "12px", "left": "12px"},
                    "content_position": "left",
                },
                "image": {"position": "right", "vertical_alignment": "bottom"},
                "button": {"style": "text"},
            },
        }
    },
]

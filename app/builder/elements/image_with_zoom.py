"""Image With Zoom: Breakdance's Image With Zoom, an image that shows a
magnified view of the part under the pointer."""

ELEMENT = {
    "type": "image_with_zoom",
    "v": 2,
    "label": "Image With Zoom",
    "category": "blocks",
    "icon": "zoom-in",
    "fixtures": [
        {
            "props": {
                "content": {
                    "controls": {
                        "image": {"url": "/media/a.jpg", "alt": "A & b", "width": 1200, "height": 800},
                        "alt": 'Custom "alt"',
                        "lazy_load": True,
                    }
                },
                "design": {
                    "container": {
                        "width": {"@base": "500px", "@phone_portrait": "100%"},
                        "borders": {
                            "radius": "5px",
                            "shadow": [{"x": 0, "y": 4, "blur": 8, "color": "rgba(0,0,0,.3)"}],
                        },
                    },
                    "effect": {"zoom_scale": 2.5, "cursor": "crosshair"},
                    "spacing": {"margin_top": "20px"},
                },
            }
        },
        {
            "props": {
                "content": {"controls": {"image": {"url": "/media/b.jpg"}}},
                "design": {"effect": {"cursor": "default"}},
            }
        },
    ],
}

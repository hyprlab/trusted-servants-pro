"""Overlapped Images: Breakdance's Overlapped Images, images laid over each
other in a box, each pinned to a corner or a point of its own."""

ELEMENT = {
    "type": "overlapped_images",
    "v": 2,
    "label": "Overlapped Images",
    "category": "blocks",
    "icon": "layers-2",
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {
                        "lazy_load": True,
                        "images": [
                            {
                                "image": {"url": "/media/a.jpg", "alt": "A", "width": 800, "height": 600},
                                "alt": "First & one",
                                "width": {"@base": "60%", "@phone_portrait": "80%"},
                                "height": "70%",
                                "position": "top-left",
                            },
                            {"image": {"url": "/media/b.jpg"}, "width": "50%", "position": "bottom-right"},
                            {
                                "image": {"url": "/media/c.jpg"},
                                "position": "custom",
                                "custom_position": {
                                    "@base": {"x": 30, "y": 40},
                                    "@tablet_portrait": {"x": 0, "y": 10},
                                },
                            },
                            {"image": {"url": ""}, "position": "top-right"},
                        ],
                    }
                },
                "design": {
                    "size": {"width": "600px", "height": {"@base": "500px", "@phone_portrait": "300px"}},
                    "misc": {"allow_overflow": True, "default_image_width": "40%"},
                    "spacing": {"margin_bottom": "40px"},
                },
            }
        },
        {"props": {"content": {"content": {"images": []}}}},
    ],
}

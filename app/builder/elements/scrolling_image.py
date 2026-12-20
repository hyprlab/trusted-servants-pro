"""Scrolling Image: Breakdance's Scrolling Image, a tall image in a short
box that scrolls to its bottom while the pointer is over it."""

ARROW = {
    "name": "circle-arrow-down",
    "kind": "stroke",
    "svg": '<circle cx="12" cy="12" r="10"/><path d="M12 8v8"/><path d="m8 12 4 4 4-4"/>',
}

ELEMENT = {
    "type": "scrolling_image",
    "v": 2,
    "label": "Scrolling Image",
    "category": "blocks",
    "icon": "scroll",
    "inline": {
        "key": "content.content.caption",
        "mode": "plain",
        "selector": ".hw-scrolling-image__caption span",
    },
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {
                        "image": {"url": "/media/long.jpg", "alt": "Page"},
                        "caption": "Hover & see",
                        "icon": ARROW,
                        "link": {"type": "url", "url": "/x?a=1&b=2", "new_tab": True},
                    }
                },
                "design": {
                    "image": {
                        "width": {"@base": "350px", "@phone_portrait": "100%"},
                        "height": "400px",
                        "duration": "3000ms",
                        "borders": {
                            "radius": "8px",
                            "shadow": [{"x": 4, "y": 4, "blur": 0, "color": "#e4e4e4"}],
                        },
                    },
                    "icon": {
                        "color": "#fff",
                        "size": {"@base": "55px", "@tablet_portrait": "40px"},
                        "hover_offset": "10px",
                    },
                    "caption": {
                        "position": "flex-start",
                        "full_width": True,
                        "background": {"value": "linear-gradient(0deg, #000, transparent)"},
                        "typography": {
                            "color": "#fff",
                            "text_align": "left",
                            "typography": {"size": "14px", "weight": "600"},
                        },
                        "spacing": {
                            "margin": {"top": "4px", "bottom": "4px"},
                            "padding": {"top": "10px", "left": "10px"},
                        },
                    },
                    "spacing": {"margin_top": "12px"},
                },
            }
        },
        {"props": {"content": {"content": {"caption": "", "icon": {}}}}},
    ],
}

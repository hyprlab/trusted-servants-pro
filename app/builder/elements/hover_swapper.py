"""Hover Swapper: Breakdance's Hover Swapper, two elements where the second
takes the first's place while the pointer is over it."""

ELEMENT = {
    "type": "hover_swapper",
    "v": 2,
    "label": "Hover Swapper",
    "category": "blocks",
    "icon": "replace",
    "container": True,
    "default_children": [{"type": "image", "props": {}}, {"type": "image", "props": {}}],
    "fixtures": [
        {
            "props": {
                "design": {
                    "effect": {"effect": "slide-up", "duration": "600ms"},
                    "spacing": {
                        "margin_top": "10px",
                        "margin_bottom": {"@base": "30px", "@phone_portrait": "12px"},
                    },
                }
            },
            "children": [{"type": "heading", "props": {}}, {"type": "heading", "props": {}}],
        },
        {"props": {"design": {"effect": {"effect": "slide-right", "duration": 0}}}},
    ],
}

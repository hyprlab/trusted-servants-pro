"""Tooltip: Breakdance's Tooltip, a container whose children show a rich
text tooltip on hover and focus. Breakdance uses Tippy.js; Hyprweb places
the tooltip with its own script (static/site/components/tooltip.js), with
the same twelve placements, offset and arrow."""

ELEMENT = {
    "type": "tooltip",
    "v": 2,
    "label": "Tooltip",
    "category": "blocks",
    "icon": "message-square-more",
    "container": True,
    "fixtures": [
        {
            "props": {
                "content": {
                    "tooltip": {
                        "text": '<h3>Title</h3><p>Some <a href="/x">text</a> & more</p>',
                        "in_builder_preview": True,
                    }
                },
                "design": {
                    "tooltip": {
                        "placement": "right-start",
                        "offset": 0,
                        "background": "#222",
                        "radius": "6px",
                        "typography": {
                            "default": {"color": "#eee", "typography": {"size": "14px"}},
                            "headings": {"color": "#fff", "typography": {"size": "18px"}},
                            "paragraphs": {"color": "#ddd"},
                            "links": {"color": "#9cf", "color_hover": "#fff"},
                            "space_after": "6px",
                        },
                        "padding": {
                            "padding": {"top": "8px", "right": "12px", "bottom": "8px", "left": "12px"}
                        },
                        "arrow": {"size": "14px", "offset_x": "2px", "offset_y": "-1px"},
                    },
                    "spacing": {"margin_top": "4px", "margin_bottom": {"@base": "8px"}},
                },
            },
            "children": [{"type": "text", "props": {"text": "Hover me"}}],
        },
        {
            "props": {
                "content": {"tooltip": {"text": "Plain"}},
                "design": {"tooltip": {"placement": "top", "arrow": {"disable": True}}},
            },
            "children": [],
        },
        {"props": {}, "children": []},
    ],
}

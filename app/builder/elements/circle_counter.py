"""Circle Counter: Breakdance's Circle Counter, a ring that fills to a
value out of a maximum when it scrolls into view, the number inside or
below it."""

ELEMENT = {
    "type": "circle_counter",
    "v": 2,
    "label": "Circle Counter",
    "category": "blocks",
    "icon": "circle-gauge",
    "fixtures": [
        {
            "props": {
                "content": {"counter": {"value": 42, "max_value": 50, "prefix": "<", "suffix": "%"}},
                "design": {
                    "size": {"size": 300, "padding": 0, "progress_bar": 30, "background_bar": 12},
                    "style": {
                        "value_position": "outside",
                        "space_above": "16px",
                        "line_cap": "butt",
                        "background": "#fafafa",
                        "background_bar": "#ddd",
                        "bar_style": "color",
                        "color": {"progress_bar": "var(--hw-color-brand)"},
                        "gradient": {"start": "#f00", "end": "#00f"},
                    },
                    "typography": {
                        "value": {
                            "color": "#333",
                            "typography": {"@base": {"size": "48px"}, "@phone_portrait": {"size": "32px"}},
                        },
                        "prefix": {"color": {"@base": "#999", "@tablet_portrait": "#666"}},
                        "suffix": {"typography": {"size": "20px", "weight": "400"}},
                    },
                    "spacing": {
                        "margin_top": {"@base": "20px", "@phone_portrait": "10px"},
                        "margin_bottom": "30px",
                    },
                },
            }
        },
        {
            "props": {
                "content": {"counter": {"value": 0, "max_value": 10}},
                "design": {
                    "style": {
                        "value_position": "inside",
                        "bar_style": "gradient",
                        "gradient": {"start": "#0a0", "end": "#0aa"},
                    }
                },
            }
        },
    ],
}

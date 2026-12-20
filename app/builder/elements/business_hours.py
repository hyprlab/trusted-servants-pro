"""Business Hours: Breakdance's Business Hours, a table of days and times
with striped and accented rows."""

ELEMENT = {
    "type": "business_hours",
    "v": 2,
    "label": "Business Hours",
    "category": "blocks",
    "icon": "clock",
    "fixtures": "FIXTURES",
}

ELEMENT["fixtures"] = [
    {
        "props": {
            "content": {
                "content": {
                    "days": [
                        {"day": "Monday", "time": "9 - 5"},
                        {"day": "Tuesday", "time": "9 - 5"},
                        {"day": "Sunday", "time": "Closed", "accent_style": True},
                    ]
                }
            },
            "design": {
                "rows": {
                    "background_a": "#f2f5f7",
                    "background_b": "#fff",
                    "background_accent": "#fee",
                    "padding": {
                        "padding": {
                            "@base": {"top": "12px", "bottom": "12px"},
                            "@phone_portrait": {"top": "8px", "bottom": "8px"},
                        }
                    },
                    "border": True,
                    "border_color": "#ddd",
                },
                "typography": {
                    "day": {"color": "#333", "typography": {"weight": "600"}},
                    "time": {
                        "color": {"@base": "#555", "@phone_portrait": "#222"},
                        "typography": {"size": "14px"},
                    },
                    "day_b": "#444",
                    "time_b": "#666",
                    "day_accent": {"color": "#b51717", "typography": {"weight": "700"}},
                    "time_accent": {"color": "#b51717"},
                },
                "container": {
                    "width": {"@base": "360px", "@phone_portrait": "100%"},
                    "background": "#fafafa",
                    "borders": {
                        "radius": {"all": "6px"},
                        "border": {"all": {"width": "1px", "color": "#ccc"}},
                        "shadow": [{"x": 0, "y": 2, "blur": 6, "color": "#0002"}],
                    },
                    "shadow": [{"x": 0, "y": 4, "blur": 12, "color": "#0003"}],
                    "padding": {
                        "padding": {"top": "10px", "right": "10px", "bottom": "10px", "left": "10px"}
                    },
                },
                "spacing": {
                    "margin_top": "10px",
                    "margin_bottom": {"@base": "20px", "@tablet_portrait": "12px"},
                },
            },
        }
    },
    {
        "props": {
            "content": {
                "content": {"days": [{"day": "Mon", "time": "Open"}, {"day": "Tue", "time": "Open"}]}
            },
            "design": {"rows": {"border": True}},
        }
    },
]

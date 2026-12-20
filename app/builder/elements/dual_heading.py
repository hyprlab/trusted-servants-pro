"""Dual Heading: Breakdance's Dual Heading, a heading of words in two
styles, either of which can be annotated by hand (components/dual_heading.js)."""

ELEMENT = {
    "type": "dual_heading",
    "v": 2,
    "label": "Dual Heading",
    "category": "blocks",
    "icon": "heading",
    "fixtures": "FIXTURES",
}

_EFFECT = {
    "type": "bracket",
    "color": "#f00",
    "duration": 1500,
    "stroke_width": 2,
    "multiline": True,
    "iterations": 2,
    "rtl": True,
    "brackets": {"left": True, "right": True, "top": False, "bottom": False},
}
ELEMENT["fixtures"] = [
    {
        "props": {
            "content": {
                "content": {
                    "tag": "h2",
                    "words": [
                        {"text": "We <em>build</em>"},
                        {"text": "fast", "secondary_style": True},
                        {"text": "sites & more"},
                    ],
                }
            },
            "design": {
                "size": {"width": {"@base": "600px", "@phone_portrait": "100%"}},
                "both": {
                    "color": "#111",
                    "text_align": {"@base": "center", "@phone_portrait": "left"},
                    "typography": {"size": "48px", "weight": "800"},
                    "effects": {"text_shadow": [{"x": 0, "y": 2, "blur": 4, "color": "rgba(0,0,0,.2)"}]},
                },
                "primary": {
                    "typography": {"color": "#333", "typography": {"weight": "400"}},
                    "annotate": True,
                    "effect": _EFFECT,
                },
                "secondary": {
                    "typography": {
                        "color": {"@base": "#e00", "@tablet_portrait": "#a00"},
                        "effects": {
                            "fill": "gradient",
                            "gradient": {"value": "linear-gradient(90deg, red, blue)"},
                        },
                    },
                    "annotate": True,
                    "effect": {"type": "circle", "color": "#00f"},
                },
                "spacing": {
                    "margin_top": "10px",
                    "margin_bottom": {"@base": "30px", "@phone_portrait": "15px"},
                },
            },
        }
    },
    {
        "props": {
            "content": {
                "content": {"words": [{"text": "Only"}, {"text": "secondary", "secondary_style": True}]}
            },
            "design": {"secondary": {"annotate": True}},
        }
    },
    {"props": {"content": {"content": {"words": [{"text": "Plain"}]}}}},
]

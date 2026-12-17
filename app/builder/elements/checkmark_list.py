"""Checkmark List: Breakdance's Checkmark List, items marked as included
(a check) or not (a cross)."""

ELEMENT = {
    "type": "checkmark_list",
    "v": 2,
    "label": "Checkmark List",
    "category": "blocks",
    "icon": "list-todo",
    "fixtures": "FIXTURES",
}

_STAR = {"svg": '<path d="M12 2l3 7h7l-5.5 4 2 7L12 16l-6.5 4 2-7L2 9h7z"/>', "kind": "fill"}
ELEMENT["fixtures"] = [
    {
        "props": {
            "content": {
                "content": {
                    "list": [
                        {"text": "Yes <strong>please</strong>", "icon": "yes"},
                        {"text": "No thanks", "icon": "no"},
                        {},
                    ],
                    "positive_icon": _STAR,
                    "negative_icon": {"url": "/media/no.svg"},
                }
            },
            "design": {
                "icon": {
                    "size": {"@base": "24px", "@phone_portrait": "18px"},
                    "positive_color": "#0a0",
                    "negative_color": "#a00",
                    "advanced": {
                        "positive_nudge": {"@base": "2px", "@tablet_portrait": "1px"},
                        "negative_nudge": "-1px",
                    },
                },
                "layout": {
                    "width": {"@base": "500px", "@phone_portrait": "100%"},
                    "text_indent": {"@base": "10px", "@phone_landscape": "6px"},
                    "space_between_items": "20px",
                    "alignment_when_vertical": "center",
                    "horizontal": True,
                    "alignment": "space-between",
                    "force_vertical_stacking": "phone_landscape",
                },
                "typography": {
                    "color": "#222",
                    "text_align": {"@base": "left", "@phone_portrait": "center"},
                    "typography": {"size": "15px", "weight": "600"},
                    "effects": {"stroke_width": "1px", "stroke_color": "#f00"},
                },
                "spacing": {
                    "margin_top": "5px",
                    "margin_bottom": {"@base": "15px", "@tablet_landscape": "10px"},
                },
            },
        }
    },
    {
        "props": {
            "content": {"content": {"list": [{"text": "In", "icon": "yes"}, {"text": "Out", "icon": "no"}]}},
            "design": {
                "icon": {
                    "background": True,
                    "icon_color": "#fff",
                    "positive_color": "#0DA532",
                    "negative_color": "#D4351E",
                    "padding": {"@base": "6px", "@phone_portrait": "3px"},
                    "radius": "50%",
                },
                "layout": {"alignment_when_vertical": "right"},
            },
        }
    },
]

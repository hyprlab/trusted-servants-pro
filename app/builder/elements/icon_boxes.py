"""Icon Boxes: Breakdance's Icon Boxes, a grid of icon, title and text
boxes from one list."""

ELEMENT = {
    "type": "icon_boxes",
    "v": 2,
    "label": "Icon Boxes",
    "category": "blocks",
    "icon": "layout-grid",
    "fixtures": "FIXTURES",
}

_ICON = {"svg": '<path d="M20 6 9 17l-5-5"/>', "kind": "stroke"}
_BOXES = [{"icon": _ICON, "title": "One <b>&</b> two", "text": "First"}, {"title": "No icon", "text": ""}]
ELEMENT["fixtures"] = [
    {
        "props": {
            "content": {"content": {"icon_boxes": _BOXES}},
            "design": {
                "icon": {
                    "color": "#333",
                    "color_hover": "#f00",
                    "size": {"@base": "32px", "@phone_portrait": "20px"},
                    "position": {"@base": "left", "@phone_landscape": "top"},
                    "space_after": "16px",
                    "style": "solid",
                    "background_color": "#eee",
                    "background_color_hover": "#ddd",
                    "radius": "8px",
                    "padding": {"@base": "12px", "@tablet_portrait": "8px"},
                },
                "title": {
                    "typography": {"color": "#111", "typography": {"size": "20px", "weight": "700"}},
                    "space_after": "8px",
                },
                "text": {"typography": {"color": {"@base": "#555", "@phone_portrait": "#777"}}},
                "box": {
                    "boxes_per_row": {"@base": 4, "@tablet_portrait": 2, "@phone_portrait": 1},
                    "box_spacing": {
                        "spacing": "24px",
                        "vertical_spacing": {"@base": "32px", "@phone_portrait": "16px"},
                    },
                    "content_alignment": {"@base": "center", "@phone_portrait": "left"},
                    "background_color": "#fff",
                    "background_color_hover": "#fafafa",
                    "padding": "20px",
                    "radius": "6px",
                    "shadow": "0 2px 8px rgba(0,0,0,.1)",
                    "shadow_hover": "0 4px 16px rgba(0,0,0,.2)",
                },
                "spacing": {
                    "spacing": {"before": "10px", "after": {"@base": "40px", "@phone_portrait": "20px"}}
                },
            },
        }
    },
    {
        "props": {
            "content": {"content": {"icon_boxes": _BOXES[:1]}},
            "design": {
                "icon": {"style": "outline", "color": "#09f", "color_hover": "#06c", "position": "right"},
                "box": {"content_alignment": "right"},
            },
        }
    },
    {"props": {"design": {"icon": {"style": "outline"}}}},
]

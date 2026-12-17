"""Notification Bar: Breakdance's Notification Bar, a message with a title,
description, link and icon in one of five colors (tip, info, success,
warning, alert) and two styles; its close button hides it
(static/site/components/notification_bar.js)."""

ELEMENT = {
    "type": "notification_bar",
    "v": 2,
    "label": "Notification Bar",
    "category": "blocks",
    "icon": "megaphone",
    "inline": {"key": "content.content.title", "mode": "plain", "selector": ".hw-notification-bar__title"},
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {
                        "type": "warning",
                        "style": "style2",
                        "title": "Heads up & more",
                        "description": "Read <this>.",
                        "link_text": "Details",
                        "link": {"type": "url", "url": "/d", "new_tab": True},
                        "icon": {"svg": '<circle cx="12" cy="12" r="10"/>', "kind": "stroke"},
                        "show_close_button": True,
                    }
                },
                "design": {
                    "box": {
                        "width": {"@base": "600px", "@phone_portrait": "100%"},
                        "background": "#fffbe6",
                        "accent": "#b58100",
                        "border": {"border_width": {"@base": "3px"}, "border_radius": "10px"},
                        "padding": {
                            "padding": {"top": "24px", "right": "24px", "bottom": "24px", "left": "24px"}
                        },
                    },
                    "typography": {
                        "title": {
                            "color": "#222",
                            "typography": {"size": "20px"},
                            "effects": {"text_shadow": [{"x": 1, "y": 1, "blur": 0, "color": "#0002"}]},
                        },
                        "description": {"color": "#444"},
                        "link": {"color": "#06c", "color_hover": "#039", "typography": {"weight": "700"}},
                    },
                    "icon": {"size": {"@base": "40px"}, "color": "#b58100"},
                    "spacing": {"margin_top": "10px", "margin_bottom": "10px"},
                },
            }
        },
        {"props": {"content": {"content": {"type": "nope", "title": "", "description": ""}}}},
    ],
}

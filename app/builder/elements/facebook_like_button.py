"""Facebook Like Button: Breakdance's Facebook Like Button, Facebook's Like (or Recommend) button
for this page or another address."""

_SPACING = {"margin_top": "10px", "margin_bottom": {"@base": "20px", "@phone_portrait": "8px"}}

ELEMENT = {
    "type": "facebook_like_button",
    "v": 2,
    "label": "Facebook Like Button",
    "category": "blocks",
    "icon": "thumbs-up",
    "fixtures": [
        {
            "props": {
                "content": {
                    "button": {
                        "action_type": "recommend",
                        "share_button": True,
                        "url_to_like": "custom_url",
                        "custom_url": "https://example.com/?a=1&b=2",
                    }
                },
                "design": {
                    "style": {"layout": "box_count", "theme": "dark"},
                    "size": {"size": "large"},
                    "spacing": _SPACING,
                },
            }
        },
        {"props": {"design": {"style": {"layout": "button_count"}}}},
        {"props": {"design": {"style": {"layout": "button"}}}},
    ],
}

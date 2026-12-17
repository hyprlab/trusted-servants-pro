"""Facebook Share Button: Breakdance's Facebook Share Button, Facebook's Share button for this page
or another address."""

_SPACING = {"margin_top": "10px", "margin_bottom": {"@base": "20px", "@phone_portrait": "8px"}}

ELEMENT = {
    "type": "facebook_share_button",
    "v": 2,
    "label": "Facebook Share Button",
    "category": "blocks",
    "icon": "share",
    "fixtures": [
        {
            "props": {
                "content": {
                    "button": {"url_to_like": "custom_url", "custom_url": "https://example.com/?a=1&b=2"}
                },
                "design": {"style": {"layout": "box_count"}, "size": {"size": "large"}, "spacing": _SPACING},
            }
        },
        {"props": {"design": {"style": {"layout": "button_count"}}}},
    ],
}

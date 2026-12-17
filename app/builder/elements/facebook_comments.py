"""Facebook Comments: Breakdance's Facebook Comments, Facebook's comments plugin for this page or
another address."""

_SPACING = {"margin_top": "10px", "margin_bottom": {"@base": "20px", "@phone_portrait": "8px"}}

ELEMENT = {
    "type": "facebook_comments",
    "v": 2,
    "label": "Facebook Comments",
    "category": "blocks",
    "icon": "message-square",
    "fixtures": [
        {
            "props": {
                "content": {
                    "comments": {
                        "count": 12,
                        "sort_by": "time",
                        "comment_on": "custom_url",
                        "custom_url": "https://example.com/a?b=1&c=2",
                    }
                },
                "design": {
                    "size": {"width": {"@base": "800px", "@phone_portrait": "300px"}},
                    "spacing": _SPACING,
                },
            }
        },
        {"props": {"content": {"comments": {"comment_on": "custom_url"}}}},
    ],
}

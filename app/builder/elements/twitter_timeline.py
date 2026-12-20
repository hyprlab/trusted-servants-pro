"""Twitter Timeline: Breakdance's Twitter Timeline, the latest posts of an X account."""

_SPACING = {"margin_top": "10px", "margin_bottom": {"@base": "20px", "@phone_portrait": "8px"}}

ELEMENT = {
    "type": "twitter_timeline",
    "v": 2,
    "label": "Twitter Timeline",
    "category": "blocks",
    "icon": "layout-list",
    "fixtures": [
        {
            "props": {
                "content": {"timeline": {"username": "nasa", "limit_tweets": True, "tweet_count": 5}},
                "design": {
                    "style": {
                        "theme": "dark",
                        "no_background": True,
                        "no_header": True,
                        "no_footer": True,
                        "no_border": True,
                        "no_scrollbar": True,
                    },
                    "size": {"width": "400px", "height": "600px"},
                    "spacing": _SPACING,
                },
            }
        },
        {"props": {"design": {"style": {"no_footer": True}}}},
    ],
}

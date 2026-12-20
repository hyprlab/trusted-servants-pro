"""Twitter Button: Breakdance's Twitter Button, X's Share (Tweet), Follow, Mention or Hashtag
button."""

_SPACING = {"margin_top": "10px", "margin_bottom": {"@base": "20px", "@phone_portrait": "8px"}}

ELEMENT = {
    "type": "twitter_button",
    "v": 2,
    "label": "Twitter Button",
    "category": "blocks",
    "icon": "twitter",
    "fixtures": [
        {
            "props": {
                "content": {
                    "button": {
                        "type": "share",
                        "via_username": "nasa",
                        "text_to_tweet": 'Look "here" & there',
                        "url_to_tweet": "custom",
                        "custom_url": "https://example.com/?a=1&b=2",
                    }
                },
                "design": {"size": {"size": "large"}, "spacing": _SPACING},
            }
        },
        {
            "props": {
                "content": {
                    "button": {
                        "type": "follow",
                        "follow_user": "nasa",
                        "show_count": True,
                        "show_screen_name": True,
                    }
                }
            }
        },
        {"props": {"content": {"button": {"type": "follow"}}}},
        {"props": {"content": {"button": {"type": "mention", "mention_user": "nasa"}}}},
        {"props": {"content": {"button": {"type": "mention"}}}},
        {"props": {"content": {"button": {"type": "hashtag", "hashtag": "space"}}}},
    ],
}

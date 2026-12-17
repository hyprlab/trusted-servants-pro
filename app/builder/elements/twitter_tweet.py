"""Twitter Embed Tweet: Breakdance's Twitter Embed Tweet, one post from X as X shows it."""

_SPACING = {"margin_top": "10px", "margin_bottom": {"@base": "20px", "@phone_portrait": "8px"}}

ELEMENT = {
    "type": "twitter_tweet",
    "v": 2,
    "label": "Twitter Embed Tweet",
    "category": "blocks",
    "icon": "message-circle",
    "fixtures": [
        {
            "props": {
                "content": {
                    "tweet": {
                        "tweet_url": "https://x.com/NASA/status/1488994801584414721?a=1&b=2",
                        "hide_conversation": True,
                        "hide_media": True,
                    }
                },
                "design": {"style": {"theme": "dark"}, "size": {"width": "400px"}, "spacing": _SPACING},
            }
        },
    ],
}

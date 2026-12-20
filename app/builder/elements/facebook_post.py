"""Facebook Post: Breakdance's Facebook Post, one public Facebook post."""

_SPACING = {"margin_top": "10px", "margin_bottom": {"@base": "20px", "@phone_portrait": "8px"}}

ELEMENT = {
    "type": "facebook_post",
    "v": 2,
    "label": "Facebook Post",
    "category": "blocks",
    "icon": "newspaper",
    "fixtures": [
        {
            "props": {
                "content": {
                    "post": {"post_url": "https://www.facebook.com/x/posts/1?a=1&b=2", "show_full_post": True}
                },
                "design": {"size": {"width": "500px"}, "spacing": _SPACING},
            }
        },
    ],
}

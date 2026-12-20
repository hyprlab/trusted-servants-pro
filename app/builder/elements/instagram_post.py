"""Instagram Post: Breakdance's Instagram Post, one public Instagram post as Instagram shows it."""

_SPACING = {"margin_top": "10px", "margin_bottom": {"@base": "20px", "@phone_portrait": "8px"}}

ELEMENT = {
    "type": "instagram_post",
    "v": 2,
    "label": "Instagram Post",
    "category": "blocks",
    "icon": "instagram",
    "fixtures": [
        {
            "props": {
                "content": {"post": {"post_url": "https://www.instagram.com/p/CTVIfBvLRXX/?a=1&b=2"}},
                "design": {
                    "post": {"width": {"@base": "500px", "@phone_portrait": "100%"}, "hide_caption": True},
                    "spacing": _SPACING,
                },
            }
        },
    ],
}

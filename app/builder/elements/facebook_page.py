"""Facebook Page Plugin: Breakdance's Facebook Page Plugin, a Facebook Page's timeline, messages
and events."""

_SPACING = {"margin_top": "10px", "margin_bottom": {"@base": "20px", "@phone_portrait": "8px"}}

ELEMENT = {
    "type": "facebook_page",
    "v": 2,
    "label": "Facebook Page Plugin",
    "category": "blocks",
    "icon": "facebook",
    "fixtures": [
        {
            "props": {
                "content": {
                    "page": {
                        "page_url": "https://www.facebook.com/example?a=1&b=2",
                        "messages": True,
                        "events": True,
                        "small_header": True,
                        "hide_cover_photo": True,
                        "profile_photos": True,
                        "cta_button": True,
                    }
                },
                "design": {"size": {"width": 400, "height": 700}, "spacing": _SPACING},
            }
        },
        {"props": {"content": {"page": {"events": True}}}},
    ],
}

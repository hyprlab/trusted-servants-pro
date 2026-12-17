"""Facebook Video: Breakdance's Facebook Video, a public video from Facebook in Facebook's own
player."""

_SPACING = {"margin_top": "10px", "margin_bottom": {"@base": "20px", "@phone_portrait": "8px"}}

ELEMENT = {
    "type": "facebook_video",
    "v": 2,
    "label": "Facebook Video",
    "category": "blocks",
    "icon": "square-play",
    "fixtures": [
        {
            "props": {
                "content": {
                    "video": {
                        "video_url": "https://www.facebook.com/x/videos/1/?a=1&b=2",
                        "show_full_post": True,
                        "allow_fullscreen": True,
                        "autoplay": True,
                        "captions": True,
                    }
                },
                "design": {"size": {"width": "700px"}, "spacing": _SPACING},
            }
        },
    ],
}

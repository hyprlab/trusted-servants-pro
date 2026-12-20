"""Fancy Container: Breakdance's Fancy Container, a Div with the full fancy
background (video and slideshow too)."""

TAGS = ["div", "footer", "header", "nav", "aside"]

ELEMENT = {
    "type": "fancy_container",
    "v": 2,
    "label": "Fancy Container",
    "category": "advanced",
    "icon": "frame",
    "container": True,
    "tag_options": TAGS,
    "fixtures": [
        {
            "props": {
                "settings": {"advanced": {"tag": "aside"}},
                "design": {
                    "layout_v2": {"layout": "vertical", "v_align": "flex-end", "v_gap": "8px"},
                    "background": {
                        "type": "slideshow",
                        "slideshow": [{"image": {"url": "/media/1.jpg"}}, {"image": {"url": "/media/2.jpg"}}],
                        "slideshow_settings": {
                            "transition_effect": "slide",
                            "slide_direction": "vertical",
                            "slide_duration": "2000ms",
                        },
                        "overlay": {"color": "rgba(0,0,0,.5)"},
                    },
                    "container": {
                        "width": "480px",
                        "height": {"@base": "360px", "@phone_portrait": "240px"},
                        "padding": {"padding": {"top": "32px", "left": "32px"}},
                        "borders": {"radius": "16px"},
                    },
                    "text_colors": {"text": "#fff", "headings": "#fff", "link": "#ff0"},
                    "spacing": {"margin_top": "16px"},
                },
            }
        },
        {
            "props": {
                "design": {
                    "background": {
                        "type": "video",
                        "video": {"url": "https://vimeo.com/76979871"},
                        "video_settings": {"zoom": "130%"},
                    }
                }
            }
        },
    ],
}

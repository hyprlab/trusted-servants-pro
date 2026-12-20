"""Lottie Animation: Breakdance's Lottie Animation, a Lottie (JSON)
animation played when it scrolls into view, on click, on hover or at once.
The player (lottie-web, static/vendor/) loads only on pages that have one."""

ELEMENT = {
    "type": "lottie",
    "v": 2,
    # TS Pro: drawn as its block was, styled by the site theme (render.is_theme),
    # and drawn by the server in the canvas too.
    "theme": True,
    "ssr": True,
    "label": "Lottie Animation",
    "category": "ts_content",
    "order": 21,
    "icon": "sparkles",
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {
                        "asset_url": "/media/anim.json?a=1&b=2",
                        "animation_speed": 1.5,
                        "trigger": "hover",
                        "hover_area": "parent",
                        "on_hover_out": "reverse",
                        "loop_animation": True,
                        "times_to_loop": 3,
                        "frames": [10, 90],
                    }
                },
                "design": {
                    "wrapper": {
                        "background_color": "#7e53e0",
                        "width": {"@base": "400px", "@phone_portrait": "100%"},
                    },
                    "borders": {"radius": "12px", "border": {"all": {"width": "1px", "color": "#ccc"}}},
                    "spacing": {"margin_bottom": "24px"},
                },
            }
        },
        {
            "props": {
                "content": {
                    "content": {
                        "asset_url": "https://example.com/a.json",
                        "trigger": "click",
                        "reverse_on_finish": True,
                        "frames": 50,
                    }
                }
            }
        },
    ],
}

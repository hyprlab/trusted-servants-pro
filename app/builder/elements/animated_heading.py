"""Animated Heading: Breakdance's Animated Heading, a heading whose middle
words are typed out or rotate one after another."""

from . import _upgrade_c as U

ELEMENT = {
    "type": "animated_heading",
    "v": 2,
    "label": "Animated Heading",
    "category": "blocks",
    "icon": "text-cursor-input",
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {
                        "before_text": "We make it",
                        "after_text": "& more <b>",
                        "tag": "h1",
                        "changing_text": [{"text": " fast "}, {"text": ""}, {"text": "simple & yours"}],
                    }
                },
                "design": {
                    "effect": {
                        "type": "rotating",
                        "rotating": {
                            "duration": "1s",
                            "delay": "300ms",
                            "easing_in": "easeOutBack",
                            "easing_out": "easeInBounce",
                            "transform_origin": {"x": 20, "y": 80},
                            "effect": "slideUp",
                            "background": "#fe0",
                            "spacing": {
                                "padding": {
                                    "@base": {"top": "4px", "left": "8px"},
                                    "@phone_portrait": {"top": "2px", "left": "4px"},
                                }
                            },
                        },
                    },
                    "size": {"width": {"@base": "800px", "@tablet_portrait": "100%"}},
                    "typography": {
                        "color": "#111",
                        "text_align": {"@base": "left", "@phone_portrait": "center"},
                        "typography": {"size": "48px", "weight": "800"},
                        "effects": {"stroke_width": "1px", "stroke_color": "#000"},
                    },
                    "spacing": {
                        "margin_top": "10px",
                        "margin_bottom": {"@base": "30px", "@phone_portrait": "15px"},
                    },
                },
            }
        },
        {
            "props": {
                "content": {
                    "content": {
                        "before_text": "Built for",
                        "changing_text": [{"text": "teams"}, {"text": "you"}],
                    }
                },
                "design": {
                    "effect": {
                        "type": "typing",
                        "typing": {
                            "type_speed": "80ms",
                            "start_delay": "0.5s",
                            "back_speed": "40ms",
                            "back_delay": "1500ms",
                            "shuffle": True,
                            "disable_loop": True,
                            "cursor": "_",
                            "cursor_style": {"color": "#f00", "typography": {"weight": "300"}},
                            "typography": {
                                "color": {"@base": "#06c", "@phone_portrait": "#039"},
                                "typography": {"style": "italic"},
                            },
                            "background": "#eef",
                            "spacing": {"padding": {"left": "6px", "right": "6px"}},
                        },
                    }
                },
            }
        },
        {
            "props": {
                "content": {"content": {"changing_text": [{"text": "a"}]}},
                "design": {"effect": {"type": "typing", "typing": {"hide_cursor": True}}},
            }
        },
        {"props": {"design": {"effect": {"rotating": {"effect": "zoomOut", "easing_in": "linear"}}}}},
    ],
}

# What version 1 rendered when a prop was left alone.
_V1 = {
    "tag": "h2",
    "before": "We build websites that are",
    "words": "fast\nsimple\nyours",
    "after": "",
    "animation": "typing",
    "word_time": 2500,
    "highlight_color": "var(--hw-color-primary)",
}


def UPGRADE(p: dict) -> dict:
    """Animated headings saved before Hyprweb took Breakdance's settings."""
    p = U.start(p, _V1)
    o = U.Out()
    c = "content.content."
    o.put(c + "before_text", p.pop("before", None))
    o.put(c + "after_text", p.pop("after", None))
    o.put(c + "tag", p.pop("tag", None))
    words = [w.strip() for w in str(p.pop("words", None) or "").splitlines() if w.strip()]
    o.put(c + "changing_text", [{"text": w} for w in words])
    anim = p.pop("animation", None) or "typing"
    try:
        word_time = int(float(p.pop("word_time", None) or 2500))
    except (TypeError, ValueError):
        word_time = 2500
    color = p.pop("highlight_color", None)
    htypo = p.pop("highlight_typography", None)
    bg = p.pop("highlight_background", None)
    bg = bg.get("color") if isinstance(bg, dict) else bg
    pad = p.pop("highlight_padding", None)
    p.pop("highlight_radius", None)
    if anim == "typing":
        e = "design.effect.typing."
        o.put("design.effect.type", "typing")
        o.put(e + "back_delay", f"{word_time}ms")
        o.put(e + "type_speed", "60ms")
        o.put(e + "back_speed", "30ms")
        o.typo(e + "typography", htypo)
        o.put(e + "typography.color", color)
    else:
        e = "design.effect.rotating."
        o.put("design.effect.type", "rotating")
        o.put(e + "effect", "slideUp" if anim == "slide-up" else "zoomIn")
        o.put(e + "duration", "450ms")
        o.put(e + "delay", f"{max(0, word_time - 900)}ms")
    o.put(e + "background", bg)
    o.put(e + "spacing.padding", pad)
    # The heading's own typography and alignment (version 1 kept them at
    # "typography" and "align", which the shared sections would take).
    typo = p.pop("typography", None)
    o.typo("design.typography", typo)
    o.put("design.typography.text_align", p.pop("align", None))
    return o.finish(p)

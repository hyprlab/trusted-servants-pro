"""Simple Counter: Breakdance's Simple Counter, a number that counts up
when it scrolls into view, with a prefix, suffix and title."""

from . import _upgrade_c as U

ELEMENT = {
    "type": "counter",
    "v": 2,
    "label": "Simple Counter",
    "category": "blocks",
    "icon": "hash",
    "inline": {"key": "content.counter.title", "mode": "plain", "selector": ".hw-simple-counter__title"},
    "fixtures": [
        {
            "props": {
                "content": {
                    "counter": {
                        "title": "Clients & partners",
                        "prefix": "$",
                        "suffix": "k+",
                        "start": 10,
                        "end": 99.5,
                        "duration": "1500ms",
                        "ease_count": True,
                        "format_number": True,
                        "separator": "space",
                        "html_tags": {"title": "h4", "number": "h2"},
                    }
                },
                "design": {
                    "wrapper": {
                        "content_alignment": {"@base": "left", "@phone_portrait": "center"},
                        "background": "#123",
                        "width": {"@base": "400px", "@tablet_portrait": "100%"},
                        "padding": {"padding": {"top": "20px", "left": "10px"}},
                        "borders": {
                            "radius": {"all": "10px"},
                            "border": {"all": {"width": "2px", "color": "#f00"}},
                            "shadow": [{"x": 0, "y": 2, "blur": 8, "color": "#0003"}],
                        },
                    },
                    "typography": {
                        "number": {
                            "color": "#fff",
                            "typography": {"@base": {"size": "48px"}, "@phone_portrait": {"size": "32px"}},
                        },
                        "prefix": {"color": "#ff0", "typography": {"size": "24px"}},
                        "suffix": {"color": {"@base": "#0ff", "@phone_portrait": "#0f0"}},
                        "title": {"color": "#eee", "typography": {"weight": "600"}},
                    },
                    "spacing": {
                        "below_number": "12px",
                        "around_number": {"@base": "4px", "@phone_portrait": "2px"},
                        "wrapper": {"margin_top": "20px", "margin_bottom": "20px"},
                    },
                },
            }
        },
        {"props": {"content": {"counter": {"end": 0, "format_number": True}}}},
        {
            "props": {
                "content": {"counter": {"end": 1250000, "format_number": True, "separator": "comma"}},
                "design": {"wrapper": {"background": {"value": "linear-gradient(red, blue)"}}},
            }
        },
    ],
}

# What version 1 rendered when a prop was left alone.
_V1 = {
    "start": 0,
    "end": 1250,
    "duration": 2000,
    "decimals": 0,
    "separator": ",",
    "prefix": "",
    "suffix": "+",
    "label": "Happy customers",
    "align": "center",
    "number_typography": {
        "size": "3rem",
        "weight": "800",
        "line_height": "1.1",
        "color": "var(--hw-color-heading)",
    },
    "label_typography": {"size": "1rem", "color": "var(--hw-color-muted)"},
    "label_gap": "6px",
}
_SEPARATORS = {",": "comma", ".": "dot", " ": "space"}


def UPGRADE(p: dict) -> dict:
    """Counters saved before Hyprweb took Breakdance's settings."""
    p = U.start(p, _V1)
    o = U.Out()
    c = "content.counter."
    o.put(c + "start", p.pop("start", None))
    o.put(c + "end", p.pop("end", None))
    d = p.pop("duration", None)
    if not U.empty(d):
        o.put(c + "duration", f"{d}ms" if isinstance(d, (int, float)) else d)
    p.pop("decimals", None)
    sep = _SEPARATORS.get(p.pop("separator", None) or "")
    if sep:
        o.put(c + "format_number", True)
        o.put(c + "separator", sep)
    o.put(c + "prefix", p.pop("prefix", None))
    o.put(c + "suffix", p.pop("suffix", None))
    o.put(c + "title", p.pop("label", None))
    # Version 1 drew the number in a div, eased.
    o.put(c + "html_tags.number", "div")
    o.put(c + "ease_count", True)
    o.put("design.wrapper.content_alignment", p.pop("align", None))
    o.typo("design.typography.number", p.pop("number_typography", None))
    pre = p.pop("prefix_typography", None)
    o.typo("design.typography.prefix", pre)
    o.typo("design.typography.suffix", pre)
    o.typo("design.typography.title", p.pop("label_typography", None))
    o.put("design.spacing.below_number", p.pop("label_gap", None))
    return o.finish(p)

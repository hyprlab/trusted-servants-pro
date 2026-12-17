"""Countdown Timer: Breakdance's Countdown Timer, to a fixed date or an
evergreen time after the first visit, as plain, donut or flip digits, with
a message or a redirect when it ends."""

import re

from . import _upgrade_c as U

ELEMENT = {
    "type": "countdown",
    "v": 2,
    "label": "Countdown Timer",
    "category": "blocks",
    "icon": "timer",
    "fixtures": [
        {
            "props": {
                "content": {
                    "timer": {
                        "timer_type": "fixed",
                        "timezone": "Europe/Paris",
                        "year": "2031",
                        "month": "Mar",
                        "days": 9,
                        "hours": 14,
                        "minutes": 5,
                        "seconds": 30,
                        "time_units": {
                            "days": {"singular": "Jour", "plural": "Jours"},
                            "seconds": {"hide": True},
                        },
                    },
                    "expire": {
                        "expire_type": "message",
                        "hide_timer_when_expired": True,
                        "message": "<strong>Over</strong> & done",
                        "show_message_preview": True,
                    },
                },
                "design": {
                    "timer": {
                        "align": "center",
                        "labels": {"label_position": "inside", "above_label": "6px"},
                        "divider": {"type": "line", "color": "#999", "width": "3px", "height": "60%"},
                    },
                    "digits": {
                        "space_between": "24px",
                        "default": {
                            "background": "#222",
                            "border": "custom",
                            "padding": "18px",
                            "radius": "4px",
                            "size": "90px",
                        },
                    },
                    "typography": {
                        "digits": {
                            "color": "#fff",
                            "typography": {"@base": {"size": "64px"}, "@phone_portrait": {"size": "40px"}},
                        },
                        "labels": {"color": {"@base": "#ccc", "@phone_portrait": "#eee"}},
                        "expired_message": {"color": "#a00", "typography": {"weight": "700"}},
                    },
                    "spacing": {
                        "container": {"margin_top": "10px", "margin_bottom": {"@base": "40px"}},
                        "expired_message": {"padding": {"top": "8px", "bottom": "8px"}},
                    },
                },
            }
        },
        {
            "props": {
                "content": {
                    "timer": {"timer_type": "evergreen", "days": 1, "hours": 2, "minutes": 30},
                    "expire": {"expire_type": "redirect", "redirect": "https://example.com/?a=1&b=2"},
                },
                "design": {
                    "timer": {"labels": {"label_position": "outside"}},
                    "digits": {
                        "style": "donut",
                        "donut": {
                            "size": "160px",
                            "background": "#fff",
                            "line": "#f60",
                            "line_width": "8px",
                            "line_cap": "square",
                        },
                    },
                },
            }
        },
        {
            "props": {
                "content": {"expire": {"expire_type": "message", "message": "Done"}},
                "design": {
                    "timer": {"divider": {"type": "colon", "color": "#f00", "size": "10px"}},
                    "digits": {
                        "style": "flip",
                        "flip": {
                            "size": "20px",
                            "background": "#111",
                            "shadow": [{"x": 0, "y": 4, "blur": 8, "color": "rgba(0,0,0,.5)"}],
                        },
                    },
                },
            }
        },
        {
            "props": {
                "design": {
                    "timer": {"divider": {"type": "colon"}},
                    "digits": {"default": {"border": "circle", "size": "4em"}},
                }
            }
        },
    ],
}

# What version 1 rendered when a prop was left alone.
_V1 = {
    "mode": "date",
    "target": "",
    "evergreen_minutes": 60,
    "show_days": True,
    "show_hours": True,
    "show_minutes": True,
    "show_seconds": True,
    "label_days": "Days",
    "label_hours": "Hours",
    "label_minutes": "Minutes",
    "label_seconds": "Seconds",
    "when_done": "message",
    "done_message": "This offer has ended.",
    "units_align": "center",
    "unit_gap": {"@base": "12px", "@phone_portrait": "8px"},
    "box_background": {"type": "color", "color": "var(--hw-color-alternate)"},
    "box_padding": {"top": "16px", "right": "10px", "bottom": "14px", "left": "10px"},
    "box_radius": "10px",
    "box_min_width": {"@base": "88px", "@phone_portrait": "68px"},
    "number_typography": {
        "@base": {
            "size": "2.25rem",
            "weight": "700",
            "line_height": "1.1",
            "color": "var(--hw-color-heading)",
        },
        "@phone_portrait": {"size": "1.75rem"},
    },
    "label_typography": {
        "size": "12px",
        "transform": "uppercase",
        "letter_spacing": "0.06em",
        "color": "var(--hw-color-muted)",
    },
    "message_typography": {"size": "1.125rem", "weight": "600", "color": "var(--hw-color-heading)"},
}
_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
_ALIGN = {"flex-start", "center", "flex-end"}
_SINGULAR = {"days": "Day", "hours": "Hour", "minutes": "Minute", "seconds": "Second"}


def UPGRADE(p: dict) -> dict:
    """Countdowns saved before Hyprweb took Breakdance's settings."""
    p = U.start(p, _V1)
    o = U.Out()
    t = "content.timer."
    mode = p.pop("mode", None)
    target = str(p.pop("target", None) or "")
    minutes = p.pop("evergreen_minutes", None)
    if mode == "evergreen":
        o.put(t + "timer_type", "evergreen")
        try:
            total = max(0, int(float(minutes)))
        except (TypeError, ValueError):
            total = 60
        o.put(t + "days", total // 1440)
        o.put(t + "hours", total % 1440 // 60)
        o.put(t + "minutes", total % 60)
        o.put(t + "seconds", 0)
    else:
        o.put(t + "timer_type", "fixed")
        o.put(t + "timezone", "local")
        m = re.match(r"(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?)?", target)
        if m:
            o.put(t + "year", m.group(1))
            o.put(t + "month", _MONTHS[max(0, min(11, int(m.group(2)) - 1))])
            o.put(t + "days", int(m.group(3)))
            o.put(t + "hours", int(m.group(4) or 0))
            o.put(t + "minutes", int(m.group(5) or 0))
            o.put(t + "seconds", int(m.group(6) or 0))
    for unit in ("days", "hours", "minutes", "seconds"):
        if not p.pop(f"show_{unit}", None):
            o.put(f"{t}time_units.{unit}.hide", True)
        label = p.pop(f"label_{unit}", None)
        o.put(f"{t}time_units.{unit}.plural", label)
        if label:
            o.put(
                f"{t}time_units.{unit}.singular", _SINGULAR[unit] if label == _V1[f"label_{unit}"] else label
            )
    done = p.pop("when_done", None)
    msg = p.pop("done_message", None)
    if done == "message":
        o.put("content.expire.expire_type", "message")
        o.put("content.expire.hide_timer_when_expired", True)
        o.put("content.expire.message", str(msg or "").replace("\n", "<br>"))
    elif done == "hide":
        o.put("content.expire.expire_type", "message")
        o.put("content.expire.hide_timer_when_expired", True)
    else:
        o.put("content.expire.expire_type", "redirect")
    align = U.base(p.pop("units_align", None))
    o.put("design.timer.align", align if align in _ALIGN else None)
    o.put("design.digits.space_between", U.base(p.pop("unit_gap", None)))
    bg = p.pop("box_background", None)
    o.put("design.digits.default.background", bg.get("color") if isinstance(bg, dict) else bg)
    pad = U.base(p.pop("box_padding", None))
    if isinstance(pad, dict):
        o.put("design.digits.default.padding", pad.get("top"))
    r = U.radius_value(U.base(p.pop("box_radius", None)))
    if not U.empty(r):
        o.put("design.digits.default.border", "custom")
        o.put("design.digits.default.radius", r)
    for k in ("box_min_width", "box_border", "box_shadow", "message_background"):
        p.pop(k, None)
    o.typo("design.typography.digits", p.pop("number_typography", None))
    o.typo("design.typography.labels", p.pop("label_typography", None))
    o.typo("design.typography.expired_message", p.pop("message_typography", None))
    return o.finish(p)

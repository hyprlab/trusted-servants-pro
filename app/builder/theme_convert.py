# SPDX-License-Identifier: AGPL-3.0-or-later
"""TS Pro's Text, Heading, Image, Button, Icon, Video and Lottie blocks as
the builder's own elements of those names.

Each of those blocks has an element of the same name from Hyprweb, adapted
to draw the markup the block drew (``"theme": True`` in its definition, see
``render.is_theme``), so the site theme styles it the same. A block's data
becomes that element's settings here: inline styles become its design
settings (compiled to CSS that outranks the theme as they did), a color's
dark-mode twin rides with the color ({"value", "dark"}), per-device values
become breakpoint values, and design tokens (``token:<key>``) become the
CSS variables they stood for.

``legacy.load`` runs this on every such block as a page or popup is read,
whether it comes from the old list of sections or from a tree saved with
the old element (``ts_heading``...).
"""

from __future__ import annotations

import copy
import html

# Old block type -> builder element.
CONVERTED = {
    "paragraph": "text",
    "heading": "heading",
    "image": "image",
    "button": "button",
    "icon": "icon",
    "video": "video",
    "lottie": "lottie",
}

DEVICES = ("tablet", "phone")

# The image block's shadow choices, as the builder's shadow layers.
_SHADOWS = {
    "sm": [(0, 1, 2, "rgba(0, 0, 0, 0.06)"), (0, 1, 3, "rgba(0, 0, 0, 0.10)")],
    "md": [(0, 4, 6, "rgba(0, 0, 0, 0.08)"), (0, 2, 4, "rgba(0, 0, 0, 0.06)")],
    "lg": [(0, 10, 15, "rgba(0, 0, 0, 0.10)"), (0, 4, 6, "rgba(0, 0, 0, 0.08)")],
    "xl": [(0, 20, 25, "rgba(0, 0, 0, 0.15)"), (0, 10, 10, "rgba(0, 0, 0, 0.06)")],
}


def css_color(v) -> str:
    """A block's color as CSS: a design token is its variable."""
    s = str(v or "").strip()
    if s.startswith("token:"):
        key = s[6:]
        return "var(--fe-" + key.replace("_", "-") + ")" if key else ""
    return s


def _filled(v) -> bool:
    return v not in (None, "", [], {})


def _put(props: dict, path: str, value) -> None:
    cur = props
    parts = path.split(".")
    for part in parts[:-1]:
        cur = cur.setdefault(part, {})
    cur[parts[-1]] = value


class _Block:
    """A block's data with its per-device layers: ``get`` gives a field's
    value at each device that sets it, as a breakpoint value."""

    def __init__(self, data: dict):
        self.data = data
        layers = data.get("responsive")
        self.layers = {
            d: layers[d] for d in DEVICES if isinstance(layers, dict) and isinstance(layers.get(d), dict)
        }

    def at(self, key):
        """{"base": v, "tablet": v, "phone": v}, for those that set it."""
        out = {}
        if key in self.data:
            out["base"] = self.data[key]
        for d in DEVICES:
            if key in self.layers.get(d, {}):
                out[d] = self.layers[d][key]
        return out

    def put(self, props: dict, path: str, key: str, conv=lambda v: v) -> None:
        """The field at ``path``, converted, at each device it is set for
        (``conv`` gets the value and the device). A value that converts to
        nothing is left out."""
        out = {}
        for bp, v in self.at(key).items():
            c = conv(v, bp)
            if _filled(c):
                out["@" + bp] = c
        if not out:
            return
        _put(props, path, out["@base"] if list(out) == ["@base"] else out)


def _typography(b: _Block, props: dict, section: str) -> None:
    """The typography fields every text block has (pp_typo_style)."""
    b.put(props, f"{section}.typography.family", "font_family", lambda v, bp: str(v or "").strip())
    b.put(props, f"{section}.typography.size", "font_size", lambda v, bp: str(v or "").strip())
    b.put(props, f"{section}.typography.weight", "font_weight", lambda v, bp: str(v or "").strip())
    b.put(props, f"{section}.typography.line_height", "line_height", lambda v, bp: str(v or "").strip())
    b.put(props, f"{section}.text_align", "align", lambda v, bp: str(v or "").strip())
    _color(b, props, f"{section}.color", "color", "color_dark")


def _color(b: _Block, props: dict, path: str, key: str, dark_key: str | None = None) -> None:
    """A color and its dark-mode twin (shared by every device, as before)."""
    dark = css_color(b.data.get(dark_key)) if dark_key else ""
    mode = b.data.get(key + "_dark_mode") if dark_key else None

    def conv(v, bp):
        light = css_color(v)
        if dark and bp == "base":
            out = {"value": light, "dark": dark}
            if mode in ("auto", "manual"):
                out["dark_mode"] = mode
            return out
        return light

    if dark and key not in b.data:
        # Only a dark color: the block set none for light mode.
        b.data = dict(b.data, **{key: ""})
    b.put(props, path, key, conv)


def _markdown(md) -> str:
    from flask import current_app

    return str(current_app.jinja_env.filters["markdown_block"](md or ""))


def _paragraph(b: _Block) -> dict:
    props = {"content": {"content": {"text": _markdown(b.data.get("md"))}}}
    _typography(b, props, "design.typography")
    return props


def _heading(b: _Block) -> dict:
    lvl = b.data.get("level") or 3
    try:
        lvl = int(lvl)
    except (TypeError, ValueError):
        lvl = 3
    tag = f"h{lvl}" if 1 <= lvl <= 6 else "h3"
    props = {
        "content": {"content": {"text": html.escape(str(b.data.get("text") or ""), quote=False), "tags": tag}}
    }
    _typography(b, props, "design.typography")
    return props


def _int(v) -> int:
    try:
        return int(v or 0)
    except (TypeError, ValueError):
        return 0


def _pct(v) -> str:
    """A maximum width in percent, as the block drew it (100 is none)."""
    try:
        n = int(v or 100)
    except (TypeError, ValueError):
        n = 100
    return f"{n}%"


def _max_width(v, bp) -> str:
    """A maximum width in percent: none at 100 on its own, and 100% on a
    device, where it undoes a larger device's."""
    pct = _pct(v)
    return "" if pct == "100%" and bp == "base" else pct


def _length(v) -> str:
    """A width as the css_length filter read it: a number with a unit (a
    bare number is px), else nothing."""
    import re

    m = re.match(r"^(\d+(?:\.\d+)?)(px|rem|em|%|vw|vh|ch)?$", str(v if v is not None else "").strip(), re.I)
    return m.group(1) + (m.group(2) or "px").lower() if m else ""


def _image(b: _Block) -> dict:
    d = b.data
    media = {"url": str(d.get("src") or "")}
    alt = str(d.get("alt") or "")
    image = {"from": "media_library", "media": media, "alt": "custom", "custom_alt": alt}
    if d.get("caption"):
        image["caption"] = str(d["caption"])
    props = {"content": {"image": image}}
    b.put(props, "design.image.align", "align", lambda v, bp: v if v in ("left", "center", "right") else "")
    b.put(props, "design.image.width", "width", lambda v, bp: _length(v))
    b.put(props, "design.image.max_width", "max_width_pct", _max_width)
    base_radius = _int(d.get("border_radius"))

    def radius(v, bp):
        # Corners ride --img-radius; a device without them undoes a larger one's.
        n = _int(v)
        return f"{n}px" if n > 0 else ("0px" if bp != "base" and base_radius > 0 else "")

    b.put(props, "design.borders.radius", "border_radius", radius)
    shadow = _SHADOWS.get(str(d.get("shadow") or ""))
    if shadow:
        _put(
            props,
            "design.borders.shadow",
            [{"x": x, "y": y, "blur": bl, "spread": 0, "color": c} for x, y, bl, c in shadow],
        )
    b.put(props, "design.caption.color", "caption_color", lambda v, bp: css_color(v))
    b.put(props, "design.caption.size", "caption_size", lambda v, bp: str(v or "").strip())
    return props


def _button(b: _Block) -> dict:
    d = b.data
    link = {"type": "url", "url": str(d.get("url") or "")}
    if d.get("new_tab"):
        link["new_tab"] = True
    props = {
        "content": {"content": {"text": html.escape(str(d.get("label") or ""), quote=False), "link": link}}
    }
    style = d.get("style") or "primary"
    style = style if style in ("primary", "secondary") else "custom"
    button = {
        "style": style,
        "align": d.get("align") if d.get("align") in ("left", "center", "right") else "left",
    }
    if style == "custom":
        custom = {}
        for key, field in (
            ("background", "bg"),
            ("background_hover", "hover_bg"),
            ("text", "text_color"),
            ("text_hover", "hover_text"),
            ("border", "border"),
            ("border_hover", "hover_border"),
            ("shadow", "shadow"),
        ):
            if d.get(field):
                custom[key] = css_color(d[field])
        if custom:
            button["custom"] = custom
    props["design"] = {"button": button}
    return props


def _icon(b: _Block) -> dict:
    d = b.data
    content = {"icon": str(d.get("name") or "")}
    if d.get("url"):
        content["link"] = {
            "type": "url",
            "url": str(d["url"]),
            **({"new_tab": True} if d.get("new_tab") else {}),
        }
    props = {"content": {"content": content}}
    align = d.get("align") or "center"
    _put(props, "design.icon.align", align if align in ("left", "center", "right") else "center")

    def size(v):
        try:
            return f"{int(v)}px" if v and int(v) else ""
        except (TypeError, ValueError):
            return ""

    b.put(props, "design.icon.size", "size", lambda v, bp: size(v))
    _color(b, props, "design.icon.color", "color", "color_dark")
    return props


def _video(b: _Block) -> dict:
    d = b.data
    options = {"controls": True}
    if d.get("poster"):
        options["poster"] = {"url": str(d["poster"])}
    return {"content": {"video": {"video": str(d.get("src") or "")}, "video_options": options}}


def _lottie(b: _Block) -> dict:
    d = b.data
    if d.get("playback") == "hover":
        trigger = "hover"
    else:
        trigger = "load" if d.get("autoplay", True) else "none"
    content = {
        "asset_url": str(d.get("src") or ""),
        "trigger": trigger,
        "loop_animation": bool(d.get("loop")),
        "animation_speed": d.get("speed") if d.get("speed") is not None else 1,
        "renderer": d.get("renderer") or "svg",
    }
    if d.get("alt"):
        content["alt"] = str(d["alt"])
    if trigger == "hover" and not d.get("autoplay", True):
        # Played on hover either way; kept so the block's markup is as it was.
        content["autoplay"] = False
    props = {"content": {"content": content}}
    b.put(props, "design.wrapper.align", "align", lambda v, bp: v if v in ("left", "right") else "center")
    b.put(props, "design.wrapper.width", "width", lambda v, bp: _length(v))
    b.put(props, "design.wrapper.max_width", "max_width_pct", _max_width)
    b.put(props, "design.wrapper.background_color", "bg_color", lambda v, bp: css_color(v))
    return props


_CONVERTERS = {
    "paragraph": _paragraph,
    "heading": _heading,
    "image": _image,
    "button": _button,
    "icon": _icon,
    "video": _video,
    "lottie": _lottie,
}


def convert(block_type: str, data: dict, own: dict | None = None) -> tuple[str, dict]:
    """The element type and props a block of ``block_type`` becomes. ``own``
    is what the element kept of the builder's own (Settings tab, name)."""
    data = copy.deepcopy(data) if isinstance(data, dict) else {}
    props = _CONVERTERS[block_type](_Block(data))
    for k, v in (own or {}).items():
        props[k] = copy.deepcopy(v)
    return CONVERTED[block_type], props

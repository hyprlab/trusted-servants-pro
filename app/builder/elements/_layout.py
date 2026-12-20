"""Upgrades shared by the layout elements (Section, Div, Column, Card...):
version 1 flex settings, backgrounds and borders read into Breakdance's
LayoutV2, fancy background and borders sections."""

from __future__ import annotations

from .. import tree as T

_AXIS = ("flex-start", "center", "flex-end")
_TEXT_FOR = {"flex-start": "left", "center": "center", "flex-end": "right"}


def _plain(v) -> bool:
    return not T._responsive(v)


def _blank(v) -> bool:
    return v in (None, "", {}, [])


def layout_v2(
    direction=None, align=None, justify=None, gap=None, wrap=None, text_align=None, default_align="flex-start"
) -> dict | None:
    """Version 1 flex settings as a LayoutV2 section: Vertical or Horizontal
    when they say the same, else Advanced (flex), which holds them all.
    ``default_align`` is what the old element's items did when unset."""
    if all(_blank(v) for v in (direction, align, justify, gap, wrap, text_align)):
        return None
    d = direction if not _blank(direction) else "column"
    a = align if not _blank(align) else default_align
    no_wrap = _blank(wrap) or wrap == "nowrap"
    if (
        d == "column"
        and _plain(a)
        and a in _AXIS
        and _plain(justify)
        and (_blank(justify) or justify in _AXIS)
        and no_wrap
        and _plain(text_align)
        and (text_align or "left") == _TEXT_FOR[a]
    ):
        out = {"layout": "vertical", "v_align": a, "v_vertical_align": justify, "v_gap": gap}
        return {k: v for k, v in out.items() if not _blank(v)}
    row_at = None
    if T._responsive(d) and set(d) <= {"@base"} | {"@" + b for b in _BPS} and d.get("@base") == "row":
        later = [(k, v) for k, v in d.items() if k != "@base"]
        if len(later) == 1 and later[0][1] == "column":
            row_at = later[0][0][1:]
    if (
        (d == "row" or row_at)
        and _blank(text_align)
        and no_wrap
        and _plain(justify)
        and (_blank(justify) or justify in _AXIS + ("space-around", "space-between"))
    ):
        a_base = a.get("@base") if T._responsive(a) else a
        a_vert = a.get("@" + row_at, a_base) if (row_at and T._responsive(a)) else a_base
        extra = set(a) - {"@base", "@" + str(row_at)} if T._responsive(a) else set()
        if a_base in _AXIS and not extra and (not row_at or a_vert in _AXIS):
            out = {"layout": "horizontal", "h_align": justify, "h_vertical_align": a_base, "h_gap": gap}
            if row_at:
                out["h_vertical_at"] = row_at
                out["h_alignment_when_vertical"] = a_vert
            return {k: v for k, v in out.items() if not _blank(v)}
    out = {
        "layout": "advanced",
        "a_display": "flex",
        "a_f_flex_direction": d,
        "a_f_align_items": a,
        "a_f_justify_content": justify,
        "a_f_flex_wrap": wrap,
        "a_f_gap": gap,
        "a_f_text_align": text_align,
    }
    return {k: v for k, v in out.items() if not _blank(v)}


_BPS = ("tablet_landscape", "tablet_portrait", "phone_landscape", "phone_portrait")

_POSITIONS = {
    "center": "center center",
    "top": "center top",
    "bottom": "center bottom",
    "left": "left center",
    "right": "right center",
    "top center": "center top",
    "bottom center": "center bottom",
    "center left": "left center",
    "center right": "right center",
    "top left": "left top",
    "top right": "right top",
    "bottom left": "left bottom",
    "bottom right": "right bottom",
}


def _position(pos, settings: dict) -> None:
    if _blank(pos):
        return
    s = str(pos).strip()
    if s in _POSITIONS.values():
        settings["position"] = s
    elif s in _POSITIONS:
        settings["position"] = _POSITIONS[s]
    else:
        parts = s.split()
        if len(parts) == 2 and all(p.endswith("%") for p in parts):
            try:
                x, y = (float(p[:-1]) for p in parts)
            except ValueError:
                return
            settings["position"] = "custom"
            settings["custom_position"] = {
                "x": int(x) if x.is_integer() else x,
                "y": int(y) if y.is_integer() else y,
            }


def background(v) -> dict | None:
    """A version 1 background ({type, color, gradient, image, size...,
    overlay}) as Breakdance's (fancy) background section."""
    if T._responsive(v):
        v = v.get("@base")
    if not isinstance(v, dict):
        return None
    out: dict = {}
    if not _blank(v.get("color")):
        out["color"] = v["color"]
    kind = v.get("type") or "color"
    img = v.get("image")
    url = img.get("url") if isinstance(img, dict) else img
    if kind == "gradient" and not _blank(v.get("gradient")):
        out["type"] = "gradient"
        out["gradient"] = v["gradient"]
    elif kind == "image" and not _blank(url):
        out["type"] = "image"
        out["image"] = img if isinstance(img, dict) else {"url": img}
        settings: dict = {}
        for k in ("size", "repeat", "attachment"):
            if not _blank(v.get(k)):
                settings[k] = v[k]
        _position(v.get("position"), settings)
        if settings:
            out["image_settings"] = settings
    overlay: dict = {}
    if kind == "image" and not _blank(url) and not _blank(v.get("gradient")):
        overlay.update({"type": "gradient", "gradient": v["gradient"]})
    if not _blank(v.get("overlay")):
        overlay["color"] = v["overlay"]
        if not _blank(v.get("overlay_opacity")):
            overlay["opacity"] = v["overlay_opacity"]
    if overlay:
        out["overlay"] = overlay
    return out or None


def borders(p: dict, prefix: str, out: dict, put) -> None:
    """Version 1 border, radius and shadow (and their hover values) into a
    Borders preset section at ``prefix``; hover values go to the Wrapper
    Hover, where Breakdance keeps them."""
    b = p.pop("border", None)
    put(prefix + ".border", T._map_resp(b, T._v1_border) if b is not None else None)
    put(prefix + ".radius", p.pop("radius", None))
    put(prefix + ".shadow", p.pop("shadow", None))
    bh = p.pop("border:hover", None)
    put(
        "settings.advanced.wrapper_hover.borders.border",
        T._map_resp(bh, T._v1_border) if bh is not None else None,
    )
    put("settings.advanced.wrapper_hover.effects.box_shadow", p.pop("shadow:hover", None))


def putter(out: dict):
    def put(path, v):
        if not _blank(v):
            T.set_path(out, path, v)

    return put


def finish(out: dict, p: dict) -> dict:
    """``p``'s shared sections (upgrade_common) merged under ``out``."""
    rest = T.upgrade_common(p)
    if rest.get("settings"):
        out = T.merge({"settings": rest["settings"]}, out)
    return out

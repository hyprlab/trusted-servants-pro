"""Helpers for the content blocks' UPGRADE functions: version 1 props
(flat keys, their defaults merged in at render) into version 2 paths."""

from __future__ import annotations

from .. import tree as T


def base(v):
    """A responsive value's desktop value (or the first one set)."""
    if T._responsive(v):
        if v.get("@base") not in (None, ""):
            return v["@base"]
        return next((x for x in v.values() if x not in (None, "")), None)
    return v


def empty(v) -> bool:
    return v is None or v == "" or v == {} or v == []


class Out:
    """The props being built: put(path, value) skips empty values."""

    def __init__(self):
        self.p: dict = {}

    def put(self, path: str, v):
        if not empty(v):
            T.set_path(self.p, path, v)

    def typo(self, path: str, v, hover=None):
        """An old typography value ({color, size...}, maybe per breakpoint)
        as a typography section: color beside the typography."""
        if empty(v):
            return
        color, typo = split_typo(v)
        self.put(path + ".color", color)
        self.put(path + ".typography", typo)
        if hover:
            hcolor, htypo = split_typo(hover)
            self.put(path + ".color_hover", hcolor)
            self.put(path + ".typography_hover", htypo)

    def finish(self, rest: dict) -> dict:
        """The shared sections the old element had, under Settings."""
        rest = T.upgrade_common(rest)
        if rest.get("settings"):
            self.p = T.merge(self.p, {"settings": rest["settings"]})
        return self.p


def split_typo(v):
    """(color, typography without color) from an old typography value."""
    if T._responsive(v):
        colors = {k: x.get("color") for k, x in v.items() if isinstance(x, dict) and x.get("color")}
        typo = {k: {a: b for a, b in x.items() if a != "color"} for k, x in v.items() if isinstance(x, dict)}
        typo = {k: x for k, x in typo.items() if x}
        color = colors.get("@base") if set(colors) <= {"@base"} else colors
        return color or None, typo or None
    if not isinstance(v, dict):
        return None, None
    return v.get("color"), {a: b for a, b in v.items() if a != "color"} or None


def start(p: dict, defaults: dict) -> dict:
    """The old props over the old defaults, as version 1 rendered them."""
    out = dict(defaults)
    out.update(p or {})
    return out


def radius_value(v):
    """An old radius ({tl, tr...} or a length) as one length."""
    if isinstance(v, dict) and not T._responsive(v):
        if v.get("all") not in (None, ""):
            return v["all"]
        return next((x for x in (v.get(k) for k in ("tl", "tr", "br", "bl")) if x not in (None, "")), None)
    return v

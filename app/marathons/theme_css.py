# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon themes' colors for what can't use their stylesheets, such as
email: the custom properties of base.css and themes/<key>.css, worked out to
plain hex. The stylesheets stay the only place a theme's colors are written."""

import re
from functools import lru_cache
from pathlib import Path

from ..colors import mix

_CSS = Path(__file__).resolve().parent.parent / "static" / "marathons" / "css"
_BLOCK = {
    False: re.compile(r"(?:^|\n):root\s*\{([^}]*)\}"),
    True: re.compile(r'(?:^|\n)html\[data-theme="dark"\]\s*\{([^}]*)\}'),
}
_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_PROP = re.compile(r"(--[\w-]+)\s*:\s*([^;]+)")
_VAR = re.compile(r"var\((--[\w-]+)\)")
_MIX = re.compile(r"color-mix\(in (oklab|srgb),\s*(#\w+)(?:\s+(\d+)%)?,\s*(#\w+)(?:\s+(\d+)%)?\)")


def _mixed(found):
    space, first, share, second, rest = found.groups()
    share = float(share) if share else 100 - float(rest or 50)
    return mix(first, share, second, space)


@lru_cache(maxsize=32)
def _properties(key, dark):
    """The properties as written, each file's light ones under its dark ones."""
    sheets = [_COMMENT.sub("", (_CSS / name).read_text()) for name in ("base.css", f"themes/{key}.css")]
    found = {}
    for shade in (False, True) if dark else (False,):
        for sheet in sheets:
            for block in _BLOCK[shade].findall(sheet):
                found.update({name: value.strip() for name, value in _PROP.findall(block)})
    return found


def reader(key, *, dark, brand, accent, on_brand, on_accent):
    """A function that gives a property of the theme, such as ``--mx-bg``."""
    known = {
        **_properties(key, dark),
        "--mx-brand": brand,
        "--mx-accent": accent,
        "--mx-on-brand": on_brand,
        "--mx-on-accent": on_accent,
    }

    def read(name):
        value, before = known[name], ""
        while value != before:
            before = value
            value = _MIX.sub(_mixed, _VAR.sub(lambda m: known[m.group(1)], value))
        return value

    return read

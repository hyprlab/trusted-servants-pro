# SPDX-License-Identifier: AGPL-3.0-or-later
"""The browser's map of the Marathon website's scripts. Static files are
cached for a month under their address. A page's own scripts carry the build in
theirs, but a script imports another by its bare name, so without the map an
update would run beside old copies of what it imports."""

from functools import lru_cache
from pathlib import Path

from flask import url_for

STATIC = Path(__file__).resolve().parent.parent / "static"
SHARED = "js/site/back.js"  # the Fellowship website has it too


@lru_cache(maxsize=1)
def _files():
    files = [*(STATIC / "marathons/js").rglob("*.js"), STATIC / SHARED]
    return [p.relative_to(STATIC).as_posix() for p in sorted(files)]


def import_map(build):
    # url_for adds a version of its own to static addresses; an import has none.
    return {
        "imports": {
            url_for("static", filename=name).split("?")[0]: url_for("static", filename=name, v=build)
            for name in _files()
        }
    }

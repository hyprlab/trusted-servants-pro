# SPDX-License-Identifier: AGPL-3.0-or-later
"""The pattern-tile motif library (vendored from Pattern Monster) and the
inline SVG a pattern background renders with.
"""

import json as _json_patterns
from pathlib import Path as _Path
from secrets import token_hex as _token_hex

from markupsafe import Markup as _Markup

from .catalog import normalize_float

# ── Pattern-tile motif library ──────────────────────────────────
# Vendored from Pattern Monster (https://pattern.monster), MIT licensed
# — see dynbg_patterns.LICENSE.md, and scripts/import_pattern_monster.py
# to refresh. 330 seamless SVG patterns; each has a tile size, a render
# mode and one raw `<path d='…'/>` per ink colour:
#
#   mode 'fill'        → path is filled
#   mode 'stroke'      → path is stroked at the admin's line weight
#   mode 'stroke-join' → stroked, with round caps and joins
#
# The paths carry GEOMETRY ONLY: each is drawn in `currentColor`, which
# the ink group around it sets from the surface's palette var, so the
# colors follow the light/dark swap for free.

with open(_Path(__file__).resolve().parent.parent / "dynbg_patterns.json", encoding="utf-8") as _fh:
    _PATTERN_DATA = _json_patterns.load(_fh)
PATTERNS = _PATTERN_DATA["patterns"]
PATTERNS_SOURCE = _PATTERN_DATA.get("_source", "")
PATTERN_BY_KEY = {p["key"]: p for p in PATTERNS}
PATTERN_KEYS = [p["key"] for p in PATTERNS]

# ── Tile corrections ────────────────────────────────────────────────
# A motif built from N copies of one shape stacked at a fixed pitch
# only tiles cleanly when its declared tile length is a whole number of
# those pitches. `waves-15` isn't: its two ribbons are the same wave
# 9.6675 apart, but the tile is 30 tall, so the wrap leaves a
# 20.335 gap where every other gap is 9.6675 — a slack band once per
# tile that reads as a break line between tiles. (This is upstream's
# geometry, not an import error: pattern.monster renders it the same
# way at its default spacing.)
#
# The fix is to tile at the motif's OWN pitch — 2 x 9.6675 — and let the
# parts that now cross the shorter boundary re-enter from the other
# side, which is what `wrap_y` asks the renderers to do. Every other
# stacked motif in the catalogue (waves-1/2/3, chevron-1/3,
# straight-lines, stars-and-lines-1, checkerboard) already divides
# evenly and is left alone; motifs whose layers are DIFFERENT shapes
# (stars-and-lines-2 and friends) have an uneven rhythm by design.
#
# Derivation, should the catalogue ever be re-imported: for each motif
# whose layer paths are identical bar one constant offset, check
# `tile_length / offset` is a whole number. waves-15 was the only one
# of 330 that failed.
PATTERN_TILE_FIXES = {"waves-15": {"h": 19.335}}
for _slug, _fix in PATTERN_TILE_FIXES.items():
    _entry = PATTERN_BY_KEY.get(_slug)
    if not _entry:
        continue
    # `wrap_*` travels on the entry (and so into /dynbg/patterns.json),
    # so the picker's client-side preview builds the same tile the
    # server does without a second copy of this table.
    if "h" in _fix:
        _entry["h"] = _entry["wrap_y"] = _fix["h"]
    if "w" in _fix:
        _entry["w"] = _entry["wrap_x"] = _fix["w"]
# How many wrapped copies to emit either side of the tile. Two covers a
# shape up to twice the corrected tile length; anything outside the
# viewBox is clipped by the SVG viewport, so spare copies cost nothing.
PATTERN_WRAP_REPS = 2
# Attributes injected into each raw path per render mode. `{w}` is the
# line-weight knob; the ink group around the path sets the color.
PATTERN_MODE_ATTRS = {
    "fill": " fill='currentColor' stroke='none'",
    "stroke": " fill='none' stroke='currentColor' stroke-width='{w}'",
    "stroke-join": (
        " fill='none' stroke='currentColor' stroke-width='{w}' stroke-linecap='round' stroke-linejoin='round'"
    ),
}


def pattern_groups():
    """Catalogue grouped by its first tag, for the picker's <select>."""
    groups = {}
    for p in PATTERNS:
        g = (p.get("tags") or ["other"])[0].title()
        groups.setdefault(g, []).append({"value": p["key"], "label": p["name"]})
    return [{"label": g, "options": groups[g]} for g in sorted(groups)]


def normalize_pattern(key):
    """Coerce a pattern choice to a known motif key, or 'random'."""
    key = (key or "").strip()
    return key if key in PATTERN_BY_KEY or key == "random" else "random"


def _wrapped(node, wrap_x, wrap_y):
    """A motif whose tile was corrected (PATTERN_TILE_FIXES) is shorter
    than it was drawn for: one copy per wrap step, so what leaves one edge
    re-enters the other. The tile clips the rest."""
    if not (wrap_x or wrap_y):
        return node
    return "".join(
        f"<g transform='translate({k * wrap_x:g},{k * wrap_y:g})'>{node}</g>"
        for k in range(-PATTERN_WRAP_REPS, PATTERN_WRAP_REPS + 1)
    )


def pattern_svg(pattern_key, weight=2, scale=1, angle=0, rng=None):
    """The motif as one inline ``<svg>`` that fills its surface: a
    ``<pattern>`` holding every ink layer, painted over a single rect.

    ``pattern_key`` may be 'random', in which case a motif is chosen
    fresh per render. Layer N is drawn in ``--_db-inkN`` (dynbg.css), so
    the markup carries no color of its own. js/admin/dynbg-preview.js
    (previewPatternSvg) builds the same markup for the picker.

    KEEP THIS ONE ELEMENT THE SIZE OF ITS BOX. It replaced a CSS mask per
    ink layer, each on a square of twice the surface's longer edge (so a
    rotated motif still covered it). On a long page that was up to four
    masked layers of 10,000px and more a side, and browsers froze drawing
    them. Here the rotation is in the tile's own transform, which needs no
    spare area, and the browser draws the tile once and repeats it. It
    must not go back to CSS tiles either (`background-repeat`): a tile of
    a fractional size leaves hairlines between copies.
    """
    key = normalize_pattern(pattern_key)
    if key == "random":
        import random as _random

        key = (rng or _random).choice(PATTERN_KEYS)
    entry = PATTERN_BY_KEY[key]
    # The knobs' own bounds, so a tampered value can't blow the tile up.
    attrs = PATTERN_MODE_ATTRS[entry["mode"]].replace("{w}", f"{normalize_float(weight, 0.5, 14, 2):g}")
    sc = normalize_float(scale, 0.25, 8, 1)
    deg = normalize_float(angle, 0, 360, 0)
    inks = "".join(
        f"<g class='fe-dynbg-ink fe-dynbg-ink-{n}'>"
        + _wrapped(body.replace("/>", attrs + "/>", 1), entry.get("wrap_x", 0), entry.get("wrap_y", 0))
        + "</g>"
        for n, body in enumerate(entry["layers"], start=1)
    )
    # Several surfaces can share a page, and url(#id) finds the first.
    uid = "dbp-" + _token_hex(4)
    return _Markup(  # noqa: S704 - the library's own paths and clamped numbers
        "<svg class='fe-dynbg-pattern' aria-hidden='true' focusable='false'>"
        f"<defs><pattern id='{uid}' patternUnits='userSpaceOnUse' width='{entry['w']}' height='{entry['h']}'"
        f" patternTransform='rotate({deg:g}) scale({sc:g})'>{inks}</pattern></defs>"
        f"<rect width='100%' height='100%' fill='url(#{uid})'/></svg>"
    )

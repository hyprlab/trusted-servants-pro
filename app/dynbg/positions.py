# SPDX-License-Identifier: AGPL-3.0-or-later
"""Randomized layer positions: rolling them, validating stored ones, and the
inline style they render as.
"""

import re as _re

from ..chance import chance
from .catalog import VALID_KEYS


def random_positions(dynbg_key):
    """Return a dict of CSS-variable strings → values that randomise
    the position-shaped properties of a single dynbg preset. Each
    value is server-rendered fresh on every request, so the same
    surface's blobs / mesh / bands spawn at different coordinates
    each page load.

    Deliberately limited to LAYOUT. Randomising the motion itself
    (per-layer vectors, tempos, shape morphs) was tried and reverted:
    it forced the recipes into per-frame repaints, which is far too
    expensive for a decorative backdrop. The movement stays in
    transform-only keyframes that the compositor can handle.

    Returns an empty dict for presets without meaningfully-randomis-
    able positions (dotted-grid, diagonal-lines) so the consumer can
    safely call this for any key.
    """
    _random = chance()

    out = {}
    # A classic recipe is the same shape as the preset it mirrors, so it
    # randomises through the same var family.
    if dynbg_key.endswith("-classic"):
        dynbg_key = dynbg_key[: -len("-classic")]
    if dynbg_key == "aurora-blobs":
        # Each blob: (top|bottom, left|right, size). Randomise the
        # corner anchor + offset + size so the trio looks fresh.
        for slot in ("a", "b", "c"):
            top = _random.randint(-30, 60)  # %, can go off-screen
            left = _random.randint(-30, 60)
            sz = _random.randint(220, 460)  # px
            out[f"--fe-dynbg-blob-{slot}-top"] = f"{top}%"
            out[f"--fe-dynbg-blob-{slot}-left"] = f"{left}%"
            out[f"--fe-dynbg-blob-{slot}-bottom"] = "auto"
            out[f"--fe-dynbg-blob-{slot}-right"] = "auto"
            out[f"--fe-dynbg-blob-{slot}-size"] = f"{sz}px"
    elif dynbg_key == "mesh-gradient":
        # Conic-gradient origin + starting angle for each mesh layer.
        for slot, default_angle in (("a", 0), ("b", 180), ("c", 90)):
            x = _random.randint(15, 85)
            y = _random.randint(15, 85)
            ang = _random.randint(0, 360)
            out[f"--fe-dynbg-mesh-{slot}-x"] = f"{x}%"
            out[f"--fe-dynbg-mesh-{slot}-y"] = f"{y}%"
            out[f"--fe-dynbg-mesh-{slot}-angle"] = f"{ang}deg"
    elif dynbg_key == "aurora-bands":
        # Two bands; each gets a fresh sweep angle.
        for slot in ("a", "b"):
            out[f"--fe-dynbg-band-{slot}-angle"] = f"{_random.randint(40, 160)}deg"
    return out


# A stored layout is written by the admin picker and read straight into
# an inline `style` attribute, so every key must be one of ours and every
# value has to look like the lengths/angles the randomiser emits.
_POSITION_VALUE_RE = _re.compile(r"^(?:-?\d{1,4}(?:\.\d{1,2})?(?:%|px|deg)|auto)$")


def normalize_positions(raw):
    """Sanitise a stored position-var dict: drop anything that isn't a
    var this module's randomiser can emit, and anything whose value
    isn't a plain length / angle / ``auto``. Returns ``{}`` for junk, so
    a malformed config renders the preset's hand-tuned defaults rather
    than failing."""
    if not isinstance(raw, dict):
        return {}
    allowed = set(POSITION_VARS)
    out = {}
    for k, v in raw.items():
        if not isinstance(k, str) or k not in allowed:
            continue
        val = str(v).strip()
        if _POSITION_VALUE_RE.match(val):
            out[k] = val
    return dict(sorted(out.items()))


def positions_to_css_vars(positions):
    """Format a dict of position vars into an inline-style string. Sister
    helper to ``colors_to_css_vars``. Returns empty string for an empty
    dict so consumers can safely concatenate."""
    if not positions:
        return ""
    return " ".join(f"{k}: {v};" for k, v in positions.items())


# Every var the randomiser can emit, across all presets. The per-mode
# swap block in dynbg.css (see "Per-mode positions swap" there) is
# generated from this list; deriving it from random_positions() rather
# than hand-listing means a new randomised var can't be forgotten.
POSITION_VARS = sorted({var for key in VALID_KEYS for var in random_positions(key)})

# SPDX-License-Identifier: AGPL-3.0-or-later
"""Catalog of dynamically-generated frontend backgrounds.

A "dynbg" (dynamic background) is a CSS-driven, optionally-animated
backdrop that any frontend surface (page, container block, hero,
section card, etc.) can opt into instead of a solid colour, gradient,
or uploaded image. Each preset:

  * renders as a `<div class="fe-dynbg fe-dynbg-<key>">` with a fixed
    set of inner spans the partial owns, so the consumer just stamps
    one tag and CSS does the rest;
  * relies on per-theme design tokens (`--fe-accent`, `--fe-color-bg`)
    so the same key produces a brand-coloured backdrop on every site
    without per-install tweaking;
  * has a dark-mode rule so the recipe stays legible when the visitor
    flips the theme toggle;
  * uses *only* CSS — no JS dependency. Animations are paused under
    `prefers-reduced-motion: reduce`.

Adding a new preset is two changes:

  1. Append an entry to ``CATALOG`` in catalog.py.
  2. Add the matching ``.fe-dynbg-<key>`` rule (and dark-mode twin)
     to ``app/static/css/frontend.css``.

The picker UI (``_dynbg_picker.html`` macro) reads ``CATALOG`` on
each render, so a new preset shows up everywhere the picker is
embedded the moment the CSS is wired up.

  catalog.py    presets, overlays, key lookups and the small normalizers
  patterns.py   the pattern-tile motif library and its mask layers
  knobs.py      preset capabilities, preset and overlay knobs, noise grain
  colors.py     stored-color validation and the pastel wash
  positions.py  randomized layer positions
  modes.py      per-mode (light and dark) tone settings
  config.py     encoding, decoding and versioning a stored config
  render.py     the CSS variables, palettes and thumbnails a page stamps

The names below are the ones the rest of the app reads from app.dynbg.
"""

from .catalog import (
    ANIMATED_KEYS,
    CATALOG,
    OVERLAYS,
    normalize,
    normalize_float,
    normalize_overlay,
    normalize_scope,
)
from .colors import normalize_colors
from .config import CONFIG_VERSION, decode_config, encode_config, render_key
from .knobs import (
    NOISE_INTENSITY_DEFAULT,
    NOISE_INTENSITY_MAX,
    NOISE_INTENSITY_MIN,
    NOISE_SIZE_DEFAULT,
    NOISE_SIZE_MAX,
    NOISE_SIZE_MIN,
    OVERLAY_KNOBS,
    PRESET_CAPS,
    knobs_to_css_vars,
    noise_grain_data_url,
)
from .modes import normalize_modes, tone_default
from .patterns import PATTERN_MODE_ATTRS, PATTERNS, PATTERNS_SOURCE, pattern_mask_layers
from .render import colors_to_css_vars, resolve_colors, resolve_positions_css, thumb_style

__all__ = [
    "ANIMATED_KEYS",
    "CATALOG",
    "CONFIG_VERSION",
    "NOISE_INTENSITY_DEFAULT",
    "NOISE_INTENSITY_MAX",
    "NOISE_INTENSITY_MIN",
    "NOISE_SIZE_DEFAULT",
    "NOISE_SIZE_MAX",
    "NOISE_SIZE_MIN",
    "OVERLAYS",
    "OVERLAY_KNOBS",
    "PATTERNS",
    "PATTERNS_SOURCE",
    "PATTERN_MODE_ATTRS",
    "PRESET_CAPS",
    "colors_to_css_vars",
    "decode_config",
    "encode_config",
    "knobs_to_css_vars",
    "noise_grain_data_url",
    "normalize",
    "normalize_colors",
    "normalize_float",
    "normalize_modes",
    "normalize_overlay",
    "normalize_scope",
    "pattern_mask_layers",
    "render_key",
    "resolve_colors",
    "resolve_positions_css",
    "thumb_style",
    "tone_default",
]

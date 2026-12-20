# SPDX-License-Identifier: AGPL-3.0-or-later
"""The presets and overlays an admin can pick, the helpers that look them
up, and the small normalizers that reject unknown keys and clamp numbers.
"""

CATALOG = [
    {
        "key": "aurora-blobs",
        "name": "Aurora blobs",
        "description": (
            "Three brand-tinted blurred circles drifting on a soft "
            "tinted backdrop. Calm, premium feel. Best for hero / "
            "page-level backgrounds."
        ),
    },
    {
        "key": "mesh-gradient",
        "name": "Mesh gradient",
        "description": (
            "Static multi-stop mesh of brand colours layered with "
            "conic gradients. No motion — quiet but interesting."
        ),
    },
    {
        "key": "pattern-tile",
        "name": "Pattern tile",
        "description": (
            "A seamless geometric pattern over a solid or gradient "
            "backdrop. Pick a motif or let it spawn a random one each "
            "load, then dial in scale, line weight and rotation."
        ),
    },
    # ── Kept for continuity ─────────────────────────────────────
    # Two kinds of entry live below the divider in the picker, and
    # neither is a first choice for new work:
    #
    #   * the pre-per-mode-rework versions of the soft presets, kept as
    #     their own catalog entries so an install designed against them
    #     can reproduce its original look surface by surface instead of
    #     being migrated wholesale;
    #   * presets on their way out (dotted grid, diagonal lines), kept
    #     so the surfaces already using them keep rendering.
    #
    # Both carry `legacy: True`, which is a PICKER-GROUPING flag only —
    # it has no bearing on render_key's classic fallback, which keys off
    # the `-classic` suffix. `badge` labels the card ("Classic" unless
    # the entry says otherwise).
    #
    # The rework pulled the hard-coded pale layer opacities out of the
    # soft recipes (they were what kept every palette washed out, and
    # they made the new Saturation / Brightness / Colour-fill sliders
    # no-ops) and retired the `pastel_light` treatment. Existing
    # surfaces keep their saved key and therefore render with the new,
    # fuller recipe — which is the right default, but it does change
    # designs that were tuned against the old pale render. These three
    # entries ARE the old CSS, verbatim, under their own keys.
    #
    # `legacy: True` groups them behind a divider in the picker with a
    # "Classic" badge; everything else (per-mode colours, tone, fill,
    # overlays, randomisation) works on them exactly as it does on the
    # current presets.
    {
        "key": "aurora-blobs-classic",
        "name": "Aurora blobs (classic)",
        "legacy": True,
        "description": (
            "The original Aurora blobs recipe — same drifting circles "
            "at their old pale opacity, with the pre-rework fixed "
            "tempo. For designs built before the tone sliders landed."
        ),
    },
    {
        "key": "mesh-gradient-classic",
        "name": "Mesh gradient (classic)",
        "legacy": True,
        "description": (
            "The original Mesh gradient recipe — the same conic mesh "
            "at its old washed-out opacity. For designs built before "
            "the tone sliders landed."
        ),
    },
    {
        "key": "aurora-bands",
        "name": "Aurora bands (classic)",
        "legacy": True,
        "description": (
            "Wide angled colour bands sweeping across the surface "
            "with a slow drift. Reads as soft northern lights. "
            "Retired in the rework and restored here, under its "
            "original key, so surfaces that still point at it render "
            "again."
        ),
    },
    {
        "key": "dotted-grid",
        "name": "Dotted grid",
        "legacy": True,
        "badge": "Retiring",
        "description": (
            "Subtle dot pattern on a flat backdrop. Adds texture "
            "without competing with content. Being phased out — the "
            "Pattern tile preset covers the same ground with a far "
            "wider motif library."
        ),
    },
    {
        "key": "diagonal-lines",
        "name": "Diagonal lines",
        "legacy": True,
        "badge": "Retiring",
        "description": (
            "Soft diagonal stripe pattern. Quiet structural texture "
            "for cards and section bands. Being phased out — the "
            "Pattern tile preset covers the same ground with a far "
            "wider motif library."
        ),
    },
]


VALID_KEYS = {entry["key"] for entry in CATALOG}


# ── Overlays ────────────────────────────────────────────────────
# Independent visual layer that paints ABOVE the base dynbg (and
# above content, with `pointer-events: none`) to add a tactile
# texture / mood pass over the whole surface. Inspired by the
# Hyprlab project's fixed-position fractal-noise grain — the
# subtle 3% noise overlay that gave that site its premium feel.
# Overlays compose with any base dynbg (or none — an admin can run
# a solid colour with just an overlay on top).
OVERLAYS = [
    {
        "key": "noise-grain",
        "name": "Noise grain",
        "description": (
            "Subtle SVG fractal-noise sandpaper texture across the "
            "whole surface. The Hyprlab-recipe overlay — sits at "
            "~3% opacity so content stays crisp."
        ),
    },
    {
        "key": "scanlines",
        "name": "Scanlines",
        "description": (
            "Faint 2px horizontal scanline pattern at ~1.5% alpha. "
            "CRT / film-still vibe; pairs well with bold heros."
        ),
    },
    {
        "key": "linen",
        "name": "Linen weave",
        "description": (
            "Crossed two-direction stripe pattern reading as a soft "
            "fabric weave. Adds material warmth without competing "
            "with photography or typography."
        ),
    },
    {
        "key": "vignette",
        "name": "Vignette",
        "description": (
            "Radial darken from the corners — focuses the eye on "
            "centred content. Strong on heros, subtle on cards."
        ),
    },
    {
        "key": "crosshatch",
        "name": "Crosshatch",
        "description": (
            "Two-direction diagonal lines forming an editorial "
            "crosshatch. Ink-on-paper feel for long-form pages."
        ),
    },
    {
        "key": "dot-weave",
        "name": "Dot weave",
        "description": (
            "Tiny dotted lattice with a soft falloff. Reads as halftone newsprint at a quiet 4% intensity."
        ),
    },
]


VALID_OVERLAY_KEYS = {entry["key"] for entry in OVERLAYS}


def by_key(key):
    """Return the catalog entry for ``key`` or None when unknown."""
    if not key:
        return None
    for entry in CATALOG:
        if entry["key"] == key:
            return entry
    return None


def overlay_by_key(key):
    """Return the overlay catalog entry for ``key`` or None."""
    if not key:
        return None
    for entry in OVERLAYS:
        if entry["key"] == key:
            return entry
    return None


def normalize(key):
    """Coerce a possibly-tampered request value to a known key or None.

    Any value not in ``VALID_KEYS`` collapses to None so the caller
    can render "no dynamic background" instead of crashing.
    """
    if not key:
        return None
    key = str(key).strip()
    return key if key in VALID_KEYS else None


def normalize_overlay(key):
    """Same gate as ``normalize`` but for the OVERLAYS catalog."""
    if not key:
        return None
    key = str(key).strip()
    return key if key in VALID_OVERLAY_KEYS else None


VALID_OVERLAY_SCOPES = {"all", "bg"}

# Subset of CATALOG keys whose CSS recipes include keyframe
# animations. Drives the "Disable animation" toggle in the modal —
# the picker only shows the toggle when the active preset is one of
# these, so admins never see a useless control on static presets.
ANIMATED_KEYS = {"aurora-blobs", "aurora-blobs-classic", "aurora-bands"}


def normalize_scope(value):
    """Coerce overlay scope to 'all' (above content — Hyprlab-style)
    or 'bg' (between base dynbg and content). Default is None which
    consumers treat as 'all'."""
    if not value:
        return None
    v = str(value).strip().lower()
    return v if v in VALID_OVERLAY_SCOPES else None


def normalize_float(value, lo, hi, default=None):
    """Clamp a string/number to [lo, hi] or fall back to default."""
    if value is None or value == "":
        return default
    try:
        f = float(value)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, f))

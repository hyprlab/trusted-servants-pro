# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the picker's Options tab offers: each preset's capabilities and
slider knobs, the overlay size and intensity knobs, and the noise-grain
image the noise overlay's knobs feed.
"""

from .catalog import normalize_float
from .patterns import pattern_groups

# ── Per-preset capability spec ──────────────────────────────────
# Drives which Options-tab controls the picker modal shows for the
# active background ("don't show settings that won't apply"), and
# declares each preset's tunable knobs. The modal reads this via the
# ``dynbg_preset_caps`` Jinja global (stamped as JSON on the modal),
# so adding a knob here surfaces it in the UI with no template edit.
#
#   colors              — number of custom-colour slots that matter
#                         (0 hides the colour fieldset entirely).
#   color_labels        — optional per-slot labels. When present they
#                         replace the generic "Colour 1/2/3" headings,
#                         so e.g. the pattern presets read "Dots" /
#                         "Background" instead. The renderer maps slot
#                         N → --fe-dynbg-cN regardless of label.
#   randomize_positions — show the "randomize positions" toggle.
#   randomize_default   — when an admin first PICKS this preset, default
#                         the randomize-colours toggle on. False for the
#                         pattern presets (dots/lines), whose whole point
#                         is a deliberate fg/bg pair the admin sets.
#   animate             — show the "freeze movement" toggle (and the
#                         preset's CSS actually animates).
#   soft                — True for the blurred-layer recipes whose base
#                         the per-mode Colour fill slider
#                         (--fe-dynbg-fill) paints. Dots / lines set
#                         their own background colour slot instead.
#   knobs               — ordered list of numeric sliders unique to
#                         this preset. Each: key (stored under
#                         cfg['knobs'][key] + stamped as the css_var),
#                         label, min/max/step, default, unit, and the
#                         CSS custom property it feeds.
PRESET_CAPS = {
    "aurora-blobs": {
        "soft": True,
        "colors": 3,
        "randomize_positions": True,
        "randomize_default": True,
        "animate": True,
        "knobs": [
            # Drift speed as a % of the recipe's hand-tuned tempo; the
            # CSS divides each layer's keyframe duration by this (0-1+
            # fraction), so 200% = twice as fast, 25% = a slow crawl.
            {
                "key": "speed",
                "label": "Speed",
                "min": 25,
                "max": 300,
                "step": 5,
                "default": 100,
                "unit": "%",
                "css_var": "--fe-dynbg-speed",
            },
        ],
    },
    "mesh-gradient": {
        "soft": True,
        "colors": 3,
        "randomize_positions": True,
        "randomize_default": True,
        "animate": False,
        "knobs": [],
    },
    "pattern-tile": {
        # Four ink slots (a few Pattern Monster tiles use all four;
        # simpler motifs hide the unused ones) plus the backdrop pair.
        # `tone` opts the preset out of the Saturation / Brightness
        # sliders — these colours are picked literally, not tinted.
        "colors": 6,
        "tone": False,
        "color_labels": ["Pattern 1", "Pattern 2", "Pattern 3", "Pattern 4", "Background", "Gradient end"],
        "randomize_positions": False,
        "randomize_default": False,
        "animate": False,
        "knobs": [
            # Enumerated knobs render as a <select>; "random" re-rolls
            # the motif on every page load. Options are grouped by the
            # catalogue's own tags so 330 entries stay navigable.
            # ``random_value`` tells the picker this knob has a
            # randomise state worth its own checkbox + Roll button
            # (as colours and positions have), instead of burying it as
            # one entry in a 330-item <select> where "is this pinned or
            # is it shuffling?" is impossible to read at a glance.
            {
                "key": "pattern",
                "label": "Pattern",
                "kind": "select",
                "default": "random",
                "random_value": "random",
                "random_label": "Pattern",
                "options": [{"value": "random", "label": "Random each load"}],
                "groups": pattern_groups(),
            },
            # Scale is a multiplier on the tile's native size (as on
            # pattern.monster), since tiles aren't square.
            # No `css_var`: the scale is baked into the mask image's
            # <pattern> (see pattern_mask_layers) rather than applied
            # with `mask-size`, because the CSS tiling it used to drive
            # is what produced the hairline seams.
            {
                "key": "scale",
                "label": "Scale",
                "min": 0.25,
                "max": 8,
                "step": 0.25,
                "default": 1,
                "unit": "x",
            },
            {
                "key": "weight",
                "label": "Line weight",
                "min": 0.5,
                "max": 14,
                "step": 0.5,
                "default": 2,
                "unit": "px",
            },
            {
                "key": "angle",
                "label": "Rotation",
                "min": 0,
                "max": 180,
                "step": 5,
                "default": 0,
                "unit": "deg",
                "css_var": "--fe-dynbg-pat-angle",
            },
            # Opacity, backdrop mode and gradient direction are PER MODE
            # (see normalize_mode / the picker's mode columns), not here.
        ],
    },
    "dotted-grid": {
        "colors": 2,
        "color_labels": ["Dots", "Background"],
        "randomize_positions": False,
        "randomize_default": False,
        "animate": False,
        "knobs": [
            {
                "key": "dot_size",
                "label": "Dot size",
                "min": 1,
                "max": 5,
                "step": 0.5,
                "default": 1,
                "unit": "px",
                "css_var": "--fe-dynbg-dot-size",
            },
            {
                "key": "dot_gap",
                "label": "Spacing",
                "min": 8,
                "max": 48,
                "step": 2,
                "default": 18,
                "unit": "px",
                "css_var": "--fe-dynbg-dot-gap",
            },
            {
                "key": "dot_angle",
                "label": "Rotation",
                "min": 0,
                "max": 360,
                "step": 5,
                "default": 0,
                "unit": "deg",
                "css_var": "--fe-dynbg-dot-angle",
            },
            {
                "key": "dot_opacity",
                "label": "Opacity",
                "min": 5,
                "max": 100,
                "step": 5,
                "default": 50,
                "unit": "%",
                "css_var": "--fe-dynbg-dot-opacity",
            },
        ],
    },
    "diagonal-lines": {
        "colors": 2,
        "color_labels": ["Lines", "Background"],
        "randomize_positions": False,
        "randomize_default": False,
        "animate": False,
        "knobs": [
            {
                "key": "line_angle",
                "label": "Angle",
                "min": 0,
                "max": 180,
                "step": 5,
                "default": 135,
                "unit": "deg",
                "css_var": "--fe-dynbg-line-angle",
            },
            {
                "key": "line_gap",
                "label": "Spacing",
                "min": 6,
                "max": 40,
                "step": 2,
                "default": 14,
                "unit": "px",
                "css_var": "--fe-dynbg-line-gap",
            },
            {
                "key": "line_opacity",
                "label": "Opacity",
                "min": 3,
                "max": 100,
                "step": 1,
                "default": 7,
                "unit": "%",
                "css_var": "--fe-dynbg-line-opacity",
            },
            {
                "key": "line_thickness",
                "label": "Thickness",
                "min": 1,
                "max": 6,
                "step": 0.5,
                "default": 1,
                "unit": "px",
                "css_var": "--fe-dynbg-line-thickness",
            },
        ],
    },
    # Classic recipes — same capabilities as the presets they mirror,
    # minus knobs those recipes never had (the speed slider is new, and
    # the old blob keyframes drift by fixed px). `soft` still opts them
    # into the Colour-fill slider: fill defaults to 0, so leaving it
    # alone reproduces the old render exactly, and dialling it up is a
    # purely additive escape hatch.
    "aurora-blobs-classic": {
        "soft": True,
        "pastel": True,
        "colors": 3,
        "randomize_positions": True,
        "randomize_default": True,
        "animate": True,
        "knobs": [],
    },
    "mesh-gradient-classic": {
        "soft": True,
        "pastel": True,
        "colors": 3,
        "randomize_positions": True,
        "randomize_default": True,
        "animate": False,
        "knobs": [],
    },
    "aurora-bands": {
        "soft": True,
        "pastel": True,
        "colors": 2,
        "randomize_positions": True,
        "randomize_default": True,
        "animate": True,
        "knobs": [],
    },
}

# Flattened lookup: {preset_key: {knob_key: spec}} for O(1) validation.
KNOB_SPECS = {pk: {k["key"]: k for k in caps["knobs"]} for pk, caps in PRESET_CAPS.items()}


def preset_caps(key):
    """Return the capability dict for a preset key, or a safe empty
    shape (no colours, no knobs) for unknown / blank keys so callers
    can read fields without guards."""
    return PRESET_CAPS.get(key, {"colors": 0, "randomize_positions": False, "animate": False, "knobs": []})


def normalize_knobs(preset_key, raw):
    """Validate a raw {knob_key: value} mapping against ``preset_key``'s
    spec. Drops unknown keys and any value equal to the knob's default
    (so a vanilla config stores nothing). Numeric values are clamped to
    the knob's [min, max]; ``kind: "select"`` knobs are checked against
    their declared options. Returns a dict (possibly empty)."""
    specs = KNOB_SPECS.get(preset_key) or {}
    if not specs or not isinstance(raw, dict):
        return {}
    out = {}
    for k, spec in specs.items():
        if k not in raw:
            continue
        if spec.get("kind") == "select":
            val = raw.get(k) or ""
            val = val.strip() if isinstance(val, str) else ""
            allowed = {o["value"] for o in spec.get("options", [])}
            for g in spec.get("groups", []):
                allowed |= {o["value"] for o in g.get("options", [])}
            if val in allowed and val != spec.get("default"):
                out[k] = val
            continue
        v = normalize_float(raw.get(k), spec["min"], spec["max"], None)
        if v is None:
            continue
        # Drop values that round-trip to the default (keep JSON tiny).
        if abs(v - spec["default"]) < 1e-9:
            continue
        # Integer-valued knobs (step is a whole number) store as int.
        out[k] = int(round(v)) if float(spec["step"]).is_integer() and v == int(v) else round(v, 3)
    return out


def knobs_to_css_vars(preset_key, knobs):
    """Stamp a preset's knob values as their CSS custom properties for
    inline ``style`` use, appending the unit. Returns '' when empty.
    Only emits vars for knobs the preset actually declares."""
    specs = KNOB_SPECS.get(preset_key) or {}
    if not specs or not knobs:
        return ""

    def _num(v):
        # Render whole numbers without a trailing `.0` (3.0 → "3") so
        # the stamped CSS reads cleanly; keep the fraction otherwise.
        f = float(v)
        return str(int(f)) if f == int(f) else str(round(f, 3))

    parts = []
    for k, spec in specs.items():
        if k not in knobs:
            continue
        unit = spec.get("unit", "")
        val = knobs[k]
        # Not every knob feeds CSS — the pattern line weight is baked
        # into the mask URL instead, so it declares no css_var.
        if not spec.get("css_var") and spec.get("kind") != "select":
            continue
        if spec.get("kind") == "select":
            # A select only stamps CSS when the chosen option declares
            # some (e.g. "gradient" supplies the second gradient stop);
            # otherwise the value is consumed elsewhere, like the
            # pattern choice that drives the mask URL.
            opt = next((o for o in spec.get("options", []) if o["value"] == val), None)
            if opt and opt.get("css") and spec.get("css_var"):
                parts.append(f"{spec['css_var']}: {opt['css']};")
            continue
        if unit == "deg":
            parts.append(f"{spec['css_var']}: {_num(val)}deg;")
        elif unit == "px":
            parts.append(f"{spec['css_var']}: {_num(val)}px;")
        elif unit == "%":
            # Stamp as a 0-1 fraction so recipes can use it directly as
            # an opacity / alpha without a calc() divide.
            parts.append(f"{spec['css_var']}: {round(float(val) / 100.0, 4)};")
        else:
            parts.append(f"{spec['css_var']}: {_num(val)};")
    return " ".join(parts)


# Noise-grain admin-tunable ranges. baseFrequency on `<feTurbulence>`
# controls grain SIZE — lower values produce bigger particles, higher
# values produce finer ones. Intensity is the SVG-encoded rect alpha;
# tuned together with baseFrequency, the duo covers everything from
# heavy film grain (size 0.4, intensity 0.06) to barely-there sand
# (size 1.5, intensity 0.02). Defaults match the Hyprlab recipe.
NOISE_SIZE_DEFAULT = 0.9
NOISE_SIZE_MIN, NOISE_SIZE_MAX = 0.1, 2.0
NOISE_INTENSITY_DEFAULT = 0.03
NOISE_INTENSITY_MIN, NOISE_INTENSITY_MAX = 0.005, 0.5

# Persisted overlay size/intensity clamp — a UNION range wide enough to
# hold both the noise-grain ranges above AND the pattern-overlay ranges
# below, so a single pair of stored fields (overlay_size /
# overlay_intensity) round-trips for any overlay. The modal sets the
# per-overlay slider bounds from OVERLAY_KNOBS; decode only needs to
# not reject a valid value.
OVERLAY_SIZE_MIN, OVERLAY_SIZE_MAX = 0.1, 3.0
OVERLAY_INTENSITY_MIN, OVERLAY_INTENSITY_MAX = 0.0, 1.0

# Per-overlay Size + Intensity knob specs. EVERY overlay exposes both
# sliders now (the admin asked for size+intensity on all textures), but
# the meaning differs by overlay family:
#   • noise-grain — size = feTurbulence baseFrequency (lower = bigger
#     particles), intensity = the SVG rect's alpha. Baked into a data-
#     URL at render (the SVG can't read CSS vars).
#   • every other (pattern) overlay — size = a pattern-scale multiplier
#     stamped as `--fe-dynbg-ov-scale` (×1 = the recipe's hand-tuned
#     dimensions), intensity = layer opacity stamped as
#     `--fe-dynbg-ov-opacity`. Defaults of 1.0/1.0 reproduce the
#     original look so existing saves render unchanged.
OVERLAY_KNOBS = {
    "noise-grain": {
        "size": {
            "min": NOISE_SIZE_MIN,
            "max": NOISE_SIZE_MAX,
            "step": 0.05,
            "default": NOISE_SIZE_DEFAULT,
            "label": "Grain size",
            "lo": "coarse",
            "hi": "fine",
        },
        "intensity": {
            "min": NOISE_INTENSITY_MIN,
            "max": NOISE_INTENSITY_MAX,
            "step": 0.005,
            "default": NOISE_INTENSITY_DEFAULT,
            "label": "Intensity",
            "lo": "whisper",
            "hi": "heavy",
        },
    },
}
# Pattern overlays all share the same scale + opacity knob shape.
for _ov in ("scanlines", "linen", "vignette", "crosshatch", "dot-weave"):
    OVERLAY_KNOBS[_ov] = {
        "size": {
            "min": 0.25,
            "max": 3.0,
            "step": 0.05,
            "default": 1.0,
            "label": "Scale",
            "lo": "tight",
            "hi": "wide",
        },
        "intensity": {
            "min": 0.0,
            "max": 1.0,
            "step": 0.05,
            "default": 1.0,
            "label": "Intensity",
            "lo": "faint",
            "hi": "bold",
        },
    }


def overlay_knobs(key):
    """Return the Size/Intensity knob spec dict for an overlay key, or
    None for unknown/blank. Drives the modal's per-overlay sliders."""
    return OVERLAY_KNOBS.get(key)


def noise_grain_data_url(size=None, intensity=None):
    """Generate the noise-grain SVG as a data-URL with admin-chosen
    grain size + intensity baked in. baseFrequency on `feTurbulence`
    is the size knob (lower = bigger particles); the rect's opacity
    is the intensity knob.

    Returns the bare URL string suitable for inline
    ``style="background-image: url('...')"``. Caller adds the
    surrounding url() / quote chars as needed.
    """
    sz = normalize_float(size, OVERLAY_SIZE_MIN, OVERLAY_SIZE_MAX, NOISE_SIZE_DEFAULT)
    op = normalize_float(intensity, OVERLAY_INTENSITY_MIN, OVERLAY_INTENSITY_MAX, NOISE_INTENSITY_DEFAULT)
    # All apostrophes inside the SVG are URL-encoded as %27 so they
    # don't conflict with the surrounding `url('...')` wrapper when
    # the data-URL is stamped as an inline `style="background-image:
    # url('...')"`. Without this, after HTML-decoding the apostrophes
    # inside e.g. `viewBox='0 0 256 256'` close the url() string
    # early and the browser drops the rest as invalid CSS — making
    # the noise grain silently vanish whenever a custom size or
    # intensity bakes a fresh URL.
    return (
        "data:image/svg+xml;utf8,"
        "%3Csvg viewBox=%270 0 256 256%27 xmlns=%27http://www.w3.org/2000/svg%27%3E"
        "%3Cfilter id=%27noise%27%3E"
        f"%3CfeTurbulence type=%27fractalNoise%27 baseFrequency=%27{sz}%27 "
        "numOctaves=%274%27 stitchTiles=%27stitch%27/%3E"
        "%3C/filter%3E"
        f"%3Crect width=%27100%25%27 height=%27100%25%27 filter=%27url(%23noise)%27 opacity=%27{op}%27/%3E"
        "%3C/svg%3E"
    )

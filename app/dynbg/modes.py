# SPDX-License-Identifier: AGPL-3.0-or-later
"""The per-mode (light and dark) tone settings: their defaults and the
normalizers every stored mode block passes through.
"""

from .catalog import normalize_float, normalize_overlay, normalize_scope
from .colors import normalize_colors, normalize_pastel_strength
from .knobs import (
    NOISE_INTENSITY_DEFAULT,
    NOISE_SIZE_DEFAULT,
    OVERLAY_INTENSITY_MAX,
    OVERLAY_INTENSITY_MIN,
    OVERLAY_KNOBS,
    OVERLAY_SIZE_MAX,
    OVERLAY_SIZE_MIN,
)
from .positions import normalize_positions

MODES = ("light", "dark")
TONE_DEFAULT = 100  # saturation sits at "full vivid" unless dialled back
FILL_DEFAULT = 0  # colour fill: 0 = page white/black shows through the recipe
BRIGHT_DEFAULT = 100  # brightness: 100 = colours as picked; <100 darker, >100 lighter
PASTEL_DEFAULT = 0  # light-mode pastel wash: 0 = colours as picked
# Where a RANDOMISED / rolled palette sits on the HSL lightness axis.
# This is the only tone key whose default differs per mode, and it has
# to: the generator used to roll one mid-lightness band (0.45-0.65) for
# both modes, so a dark-mode surface with "random colours" on came back
# with the same bright palette light mode got and stopped reading as
# dark at all. Dark mode is therefore limited to deep shades by
# default; light mode keeps the band it always had. The slider in the
# picker moves the centre, so an admin who WANTS bright darks can still
# have them — they just have to say so.
RND_LIGHT_DEFAULTS = {"light": 55, "dark": 26}
RND_LIGHT_SPREAD = 10  # ± lightness points either side of the centre
RND_LIGHT_MIN = 3  # never roll pure black / pure white
RND_LIGHT_MAX_L = 97
TONE_DEFAULTS = {
    "sat": TONE_DEFAULT,
    "bright": BRIGHT_DEFAULT,
    "fill": FILL_DEFAULT,
    "pastel": PASTEL_DEFAULT,
    "rnd_light": RND_LIGHT_DEFAULTS["light"],
}
# Pattern-tile per-mode defaults (see normalize_mode).
PAT_DEFAULTS = {"pat_opacity": 100, "pat_bg": "solid", "pat_bg_angle": 135}


TONE_MAX = {"sat": 100, "bright": 200, "fill": 100, "pastel": 100, "rnd_light": 100}


def tone_default(key, mode="light"):
    """Default value for one tone slider in ``mode``. Everything except
    ``rnd_light`` shares a single default across both modes."""
    if key == "rnd_light":
        return RND_LIGHT_DEFAULTS.get(mode, RND_LIGHT_DEFAULTS["light"])
    return TONE_DEFAULTS.get(key, TONE_DEFAULT)


def _tone_int(v, hi=100):
    """Coerce one slider value to an int 0-``hi``, or None when absent /
    unparseable (None = use the key's default)."""
    if v is None or v == "" or isinstance(v, bool):
        return None
    try:
        n = int(round(float(v)))
    except (TypeError, ValueError):
        return None
    return max(0, min(hi, n))


def normalize_mode(raw, fill_defaults=True, mode="light"):
    """Normalise ONE mode's block of the per-mode config::

        {"colors": [...], "randomize_colors": bool, "randomize_positions": bool,
         "sat": 0-100, "bright": 0-200, "fill": 0-100, "rnd_light": 0-100,
         "overlay": key|None, "overlay_scope": 'all'|'bg'|None,
         "overlay_size": float|None, "overlay_intensity": float|None}

    ``sat`` sets every palette colour's HSL saturation for the mode
    (hue + lightness preserved); ``bright`` (default 100) scales its
    lightness — below 100 toward black, above 100 toward white;
    ``fill`` (default 0)
    paints the recipe's BASE with the palette via ``--fe-dynbg-fill``
    so at 100 none of the page's white / black shows through;
    ``rnd_light`` caps how light a RANDOMISED palette comes out (see
    RND_LIGHT_DEFAULTS — this is the one key whose default depends on
    ``mode``, hence the argument); the
    overlay quartet is the mode's own texture pass. With ``fill_defaults`` every key is
    present (sat → 100, fill → 0) so consumers can index
    without guards; without it only explicitly-set, non-default values
    survive (the storage shape).
    """
    raw = raw if isinstance(raw, dict) else {}
    out = {}
    cols = normalize_colors(raw.get("colors") or [])
    while cols and cols[-1] is None:
        cols.pop()
    # A slot left blank keeps its place: each one is a part of the recipe.
    if fill_defaults or cols:
        out["colors"] = cols
    rc = bool(raw.get("randomize_colors"))
    if fill_defaults or rc:
        out["randomize_colors"] = rc
    rp = bool(raw.get("randomize_positions"))
    if fill_defaults or rp:
        out["randomize_positions"] = rp
    # A layout the admin rolled and kept (the picker's "Roll positions"
    # button). It is the positional twin of the colour slots: concrete
    # stored values, used when this mode is NOT randomising. A mode that
    # randomises re-rolls per request and ignores anything stored here.
    pos = normalize_positions(raw.get("positions"))
    if pos:
        out["positions"] = pos
    elif fill_defaults:
        out["positions"] = {}
    for k in TONE_DEFAULTS:
        dflt = tone_default(k, mode)
        n = _tone_int(raw.get(k), TONE_MAX.get(k, 100))
        if fill_defaults:
            out[k] = dflt if n is None else n
        elif n is not None and n != dflt:
            out[k] = n
    # Pattern-tile per-mode settings: the motif's opacity and the
    # backdrop (solid vs gradient, and the gradient's direction). These
    # are per mode so light can sit on a flat cream while dark runs a
    # gradient, without touching the shared motif choice.
    po = _tone_int(raw.get("pat_opacity"), 100)
    pb = raw.get("pat_bg") if raw.get("pat_bg") in ("solid", "gradient") else None
    pa = _tone_int(raw.get("pat_bg_angle"), 355)
    if fill_defaults:
        out["pat_opacity"] = PAT_DEFAULTS["pat_opacity"] if po is None else po
        out["pat_bg"] = pb or PAT_DEFAULTS["pat_bg"]
        out["pat_bg_angle"] = PAT_DEFAULTS["pat_bg_angle"] if pa is None else pa
    else:
        if po is not None and po != PAT_DEFAULTS["pat_opacity"]:
            out["pat_opacity"] = po
        if pb and pb != PAT_DEFAULTS["pat_bg"]:
            out["pat_bg"] = pb
        if pa is not None and pa != PAT_DEFAULTS["pat_bg_angle"]:
            out["pat_bg_angle"] = pa
    ov = normalize_overlay(raw.get("overlay"))
    sc = normalize_scope(raw.get("overlay_scope"))
    _ovk = OVERLAY_KNOBS.get(ov) if ov else None
    _sz_def = _ovk["size"]["default"] if _ovk else NOISE_SIZE_DEFAULT
    _int_def = _ovk["intensity"]["default"] if _ovk else NOISE_INTENSITY_DEFAULT
    ns = normalize_float(raw.get("overlay_size"), OVERLAY_SIZE_MIN, OVERLAY_SIZE_MAX, None)
    ni = normalize_float(raw.get("overlay_intensity"), OVERLAY_INTENSITY_MIN, OVERLAY_INTENSITY_MAX, None)
    if fill_defaults:
        out["overlay"] = ov
        out["overlay_scope"] = sc if ov else None
        out["overlay_size"] = ns if ov else None
        out["overlay_intensity"] = ni if ov else None
    elif ov:
        out["overlay"] = ov
        if sc and sc != "all":
            out["overlay_scope"] = sc
        if ns is not None and abs(ns - _sz_def) > 1e-6:
            out["overlay_size"] = round(ns, 3)
        if ni is not None and abs(ni - _int_def) > 1e-6:
            out["overlay_intensity"] = round(ni, 4)
    return out


def _legacy_mode_from(data):
    """Build a mode block from the pre-per-mode top-level fields
    (``colors`` / ``randomize_colors`` / ``overlay*`` / ``tone``) so
    configs saved before the light/dark split keep rendering — both
    modes inherit the same palette + texture; tone was already
    per-mode."""
    data = data if isinstance(data, dict) else {}
    legacy = bool(data.get("randomize"))
    base = {
        "colors": data.get("colors") or [],
        "randomize_colors": bool(data.get("randomize_colors")) or legacy,
        "randomize_positions": bool(data.get("randomize_positions")) or legacy,
        "overlay": data.get("overlay"),
        "overlay_scope": data.get("overlay_scope"),
        "overlay_size": data.get("overlay_size"),
        "overlay_intensity": data.get("overlay_intensity"),
    }
    tone = data.get("tone") if isinstance(data.get("tone"), dict) else {}
    # `pastel_light` was exactly that — LIGHT mode only — so it expands
    # into the light block and dark keeps the colours as picked.
    pastel = normalize_pastel_strength(data.get("pastel_light"), 0)
    out = {}
    for mode in MODES:
        sub = tone.get(mode) if isinstance(tone.get(mode), dict) else {}
        out[mode] = dict(
            base, sat=sub.get("sat"), bright=sub.get("bright"), pastel=(pastel if mode == "light" else 0)
        )
    return out


def normalize_modes(raw, fill_defaults=True, legacy=None):
    """Normalise the ``modes`` block ({"light": {...}, "dark": {...}}).
    Accepts a JSON string or dict. When ``raw`` carries neither mode
    and ``legacy`` (a top-level config dict) is given, both modes are
    derived from the legacy fields. Without ``fill_defaults`` empty
    mode blocks are dropped entirely (storage shape)."""
    import json as _json

    if isinstance(raw, str):
        try:
            raw = _json.loads(raw) if raw.strip() else {}
        except (ValueError, TypeError):
            raw = {}
    if not isinstance(raw, dict):
        raw = {}
    if not any(isinstance(raw.get(m), dict) for m in MODES) and legacy is not None:
        raw = _legacy_mode_from(legacy)
    elif isinstance(legacy, dict) and (legacy.get("randomize_positions") or legacy.get("randomize")):
        # Transitional shape: per-mode blocks present but positions
        # randomising still recorded at the top level. Apply it to any
        # mode that doesn't say otherwise so those saves keep shuffling.
        raw = {m: dict(raw.get(m) or {}) for m in MODES}
        for m in MODES:
            raw[m].setdefault("randomize_positions", True)
    # Transitional: the pattern preset's opacity / backdrop were briefly
    # shared knobs. Fold them into any mode that doesn't set its own so
    # those saves keep rendering as they did.
    kn = legacy.get("knobs") if isinstance(legacy, dict) else None
    if isinstance(kn, dict) and any(k in kn for k in ("opacity", "bg_mode", "bg_angle")):
        raw = {m: dict(raw.get(m) or {}) for m in MODES}
        for m in MODES:
            if "opacity" in kn:
                raw[m].setdefault("pat_opacity", kn["opacity"])
            if "bg_mode" in kn:
                raw[m].setdefault("pat_bg", kn["bg_mode"])
            if "bg_angle" in kn:
                raw[m].setdefault("pat_bg_angle", kn["bg_angle"])
    out = {}
    for mode in MODES:
        block = normalize_mode(raw.get(mode), fill_defaults=fill_defaults, mode=mode)
        if fill_defaults or block:
            out[mode] = block
    return out

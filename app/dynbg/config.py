# SPDX-License-Identifier: AGPL-3.0-or-later
"""Encoding and decoding a stored background config, its version, and the
classic-recipe fallback for configs saved before the light/dark rework.
"""

from .catalog import VALID_KEYS, normalize
from .knobs import normalize_knobs
from .modes import MODES, normalize_modes

# ── Config version + the classic-recipe fallback ────────────────
# Every config written since the light/dark rework carries `v`. A saved
# selection WITHOUT it (and without a per-mode block, which only the
# rework could have written) was configured against the old recipes, so
# it renders with the classic twin of whatever preset it names — the
# site keeps the look it was designed with, and nobody has to re-pick a
# background to stop their pages changing under them.
#
# Moving to the new recipe is then a deliberate act: open the picker on
# that surface (it shows the classic card as the current one) and choose
# the modern preset. The first save through the picker stamps `v`, at
# which point the fallback stops applying to that surface for good.
CONFIG_VERSION = 2

# Presets that have a classic twin, {modern key: classic key}.
CLASSIC_TWIN = {key[: -len("-classic")]: key for key in VALID_KEYS if key.endswith("-classic")}


def is_legacy_config(raw):
    """True when a stored dynbg config predates the light/dark rework.

    Takes the RAW stored value — a JSON string, the dict a template
    assembles from per-template settings leaves, or None. (A *decoded*
    config always carries a filled-in ``modes`` block, so it can't be
    sniffed; decode_config therefore exposes the answer as ``legacy``.)

    Nothing saved is also legacy: a surface that names a preset but has
    never been written by the new picker can only have been set by the
    old one.
    """
    import json as _json

    if isinstance(raw, str):
        raw = raw.strip()
        if not raw:
            return True
        try:
            raw = _json.loads(raw)
        except (ValueError, TypeError):
            return True
    if not isinstance(raw, dict):
        return True
    if raw.get("v"):
        return False
    modes = raw.get("modes")
    if isinstance(modes, str):
        try:
            modes = _json.loads(modes) if modes.strip() else None
        except (ValueError, TypeError):
            modes = None
    return not (isinstance(modes, dict) and any(modes.get(m) for m in MODES))


def render_key(key, raw_config=None):
    """The preset a saved selection actually renders with.

    Same key back, except that a pre-rework config on a preset with a
    classic twin resolves to that twin. One call at the render choke
    point (frontend/_dynbg_apply.html) and one in the picker macro keeps
    the public page and the admin chip showing the same thing.
    """
    key = normalize(key)
    if not key:
        return None
    twin = CLASSIC_TWIN.get(key)
    if twin and is_legacy_config(raw_config):
        return twin
    return key


def encode_config(
    overlay_key=None,
    colors=None,
    scope=None,
    noise_size=None,
    noise_intensity=None,
    randomize_colors=False,
    randomize_positions=False,
    animate=True,
    randomize=None,
    tone=None,
    modes=None,
    knobs=None,
    preset_key=None,
):
    """Return a JSON-serialisable dict shape for a surface's dynbg
    config column. Drops empty / default fields so a fresh install
    stores ``{}`` rather than a fat default record.

    Shape::

        {"animate": false, "knobs": {...},
         "modes": {"light": {colors, randomize_colors, randomize_positions, sat, fill,
                             overlay, overlay_scope, overlay_size,
                             overlay_intensity},
                   "dark":  {...}}}

    Everything colour / position / texture related is per mode (light
    and dark are fully independent). The preset itself, animation and
    the per-preset pattern knobs are shared.

    ``modes`` (dict or JSON string) is the canonical input. The legacy
    single-mode kwargs (``overlay_key`` / ``colors`` / ``scope`` /
    ``noise_*`` / ``randomize_colors`` / ``tone``) are still accepted
    for older callers and expand into BOTH modes when ``modes`` is not
    supplied. The legacy ``randomize`` kwarg implies both
    ``randomize_colors`` and ``randomize_positions``.
    """
    cleaned = {}
    if randomize:  # legacy single flag → expands to both
        randomize_colors = True
        randomize_positions = True
    # Per-preset knobs (validated + default-dropped against the spec).
    nk = normalize_knobs(preset_key, knobs)
    if nk:
        cleaned["knobs"] = nk
    # Opt-OUT semantics: only persist when the admin explicitly
    # disables animation. Animated presets default to running their
    # keyframe animations, so a fresh install with no `animate` key
    # behaves exactly as before.
    if animate is False:
        cleaned["animate"] = False
    legacy = {
        "overlay": overlay_key,
        "colors": colors,
        "overlay_scope": scope,
        "overlay_size": noise_size,
        "overlay_intensity": noise_intensity,
        "randomize_colors": randomize_colors,
        "tone": tone,
        "randomize_positions": randomize_positions,
    }
    nm = normalize_modes(modes, fill_defaults=False, legacy=legacy)
    if nm:
        cleaned["modes"] = nm
    # Stamp the version LAST and unconditionally: it's what tells a
    # later render that this surface was configured against the current
    # recipes, so it has to survive even when everything else about the
    # config is default (a preset picked with every option left alone
    # still writes `{"v": 2}`, not `{}`).
    cleaned["v"] = CONFIG_VERSION
    return cleaned


def decode_config(raw):
    """Parse a stored JSON config string back into a normalised config
    dict. Tolerant of None / blanks / malformed JSON — always returns
    a dict with every expected key so callers can `.get()` without
    extra guards.

    ``modes`` carries the per-mode blocks with every key filled (see
    normalize_mode). Configs saved before the light/dark split (flat
    ``colors`` / ``overlay*`` / ``randomize_colors`` / ``tone``) are
    expanded into both modes on the fly, so nothing needs migrating.

    A few LEGACY ALIASES are kept at the top level for templates that
    only need an "is anything configured?" answer: ``overlay`` is the
    first non-empty overlay across modes, ``colors`` /
    ``randomize_colors`` / ``overlay_*`` mirror the LIGHT mode, and
    ``randomize_positions`` / ``randomize`` are true when either mode
    randomises."""
    import json as _json

    blank_modes = normalize_modes(None)
    blank = {
        "randomize_positions": False,
        "randomize_colors": False,
        "randomize": False,
        "animate": True,
        "knobs": {},
        "modes": blank_modes,
        "colors": [],
        "overlay": None,
        "overlay_scope": None,
        "overlay_size": None,
        "overlay_intensity": None,
    }
    if not raw:
        return blank
    try:
        data = _json.loads(raw) if isinstance(raw, str) else raw
    except (ValueError, TypeError):
        return blank
    if not isinstance(data, dict):
        return blank
    # Animation flag — opt-out semantics. An explicit `animate: false`
    # in the saved JSON means "freeze the preset's motion"; a missing
    # field defaults to True so existing configs keep animating.
    animate = data.get("animate")
    animate = False if animate is False else True
    modes = normalize_modes(data.get("modes"), legacy=data)
    light = modes["light"]
    any_rc = any(modes[m]["randomize_colors"] for m in MODES)
    any_rp = any(modes[m]["randomize_positions"] for m in MODES)
    return {
        "randomize_positions": any_rp,  # legacy alias — true when either mode randomises
        "randomize_colors": light["randomize_colors"],
        "randomize": any_rc or any_rp,  # legacy alias — true when anything randomises
        "animate": animate,
        # Per-preset knob values. Left un-scoped here (we don't know the
        # preset key at decode time) — the raw dict is passed through and
        # consumers scope it via knobs_to_css_vars(preset_key, knobs),
        # which only emits vars for knobs that preset declares.
        "knobs": (data.get("knobs") if isinstance(data.get("knobs"), dict) else {}),
        "modes": modes,
        "colors": list(light["colors"]),
        "overlay": light["overlay"] or modes["dark"]["overlay"],
        "overlay_scope": light["overlay_scope"],
        "overlay_size": light["overlay_size"],
        "overlay_intensity": light["overlay_intensity"],
    }

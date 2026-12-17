# SPDX-License-Identifier: AGPL-3.0-or-later
"""Helpers the web frontend admin screens share: the dynamic background
form fields, hero option sets and width modes."""


def _dynbg_config_from_form(form, config_field):
    """Extract the full dynbg config (overlay + 3 colours + scope +
    noise size/intensity + randomize) from a form submission and
    return the JSON string to persist in the matching `<config_field>`
    column.

    The shared dynbg picker macro emits these hidden inputs alongside
    its base-key input:
      <config_field>__overlay
      <config_field>__c1 / __c2 / __c3
      <config_field>__scope
      <config_field>__noise_size
      <config_field>__noise_intensity
      <config_field>__randomize_colors
      <config_field>__randomize_positions
    Each value flows through ``dynbg.encode_config`` (catalog +
    regex + numeric range gates). Returns None when nothing was set
    so the column stores NULL rather than an empty `{}` blob.
    """
    import json as _json

    from .. import dynbg as _dynbg

    # The base-key field is the config_field minus the `_config_json`
    # suffix (e.g. bg_dynbg_config_json → bg_dynamic_key). Used to scope
    # per-preset knob validation. Falls back to a couple of known names.
    _preset_key = (
        form.get("bg_dynamic_key")
        or form.get(config_field.replace("_dynbg_config_json", "_dynamic_key"))
        or None
    )
    # Per-preset knobs arrive as one JSON blob (dot size/gap, line
    # angle/thickness, …). Parse defensively — a tampered / malformed
    # value collapses to {} and encode_config drops it.
    _knobs_raw = form.get(f"{config_field}__knobs")
    try:
        _knobs = _json.loads(_knobs_raw) if _knobs_raw else None
        if not isinstance(_knobs, dict):
            _knobs = None
    except (ValueError, TypeError):
        _knobs = None
    cfg = _dynbg.encode_config(
        # Per-mode block (light/dark colours, randomise-colours,
        # saturation, intensity, texture) arrives as one JSON blob like
        # knobs; encode_config normalises + default-drops it.
        modes=form.get(f"{config_field}__modes"),
        randomize_positions=form.get(f"{config_field}__randomize_positions") == "1",
        # Animation is opt-out — only the explicit "1" disables motion.
        # encode_config drops the field entirely when animate=True so
        # the JSON stays minimal for the common case.
        animate=False if form.get(f"{config_field}__animate_off") == "1" else True,
        # Per-preset knobs, validated + default-dropped against the
        # active preset's spec inside encode_config.
        knobs=_knobs,
        preset_key=_preset_key,
        # Legacy single-mode inputs still accepted on the off-chance an
        # older form posts them — encode_config expands them into both
        # modes when no `__modes` blob is present.
        overlay_key=form.get(f"{config_field}__overlay"),
        colors=[form.get(f"{config_field}__c{i}") for i in (1, 2, 3)],
        scope=form.get(f"{config_field}__scope"),
        noise_size=form.get(f"{config_field}__noise_size"),
        noise_intensity=form.get(f"{config_field}__noise_intensity"),
        randomize_colors=form.get(f"{config_field}__randomize_colors") == "1",
        randomize=form.get(f"{config_field}__randomize") == "1" or None,
    )
    return _json.dumps(cfg) if cfg else None


_HERO_BG_STYLES = {"frosty", "solid", "gradient", "image", "sinewave", "video", "dynamic"}
_HERO_VIDEO_SPEEDS = {50, 100, 150, 200, 300}
_HERO_HEADING_FONTS = {"fraunces", "inter"}
_HERO_IMAGE_MODES = {"cover", "tile"}
_HERO_BUTTON_STYLES = {"primary", "ghost"}
_HERO_PARTICLE_EFFECTS = (
    "off",
    "network",
    "stars",
    "fireflies",
    "bubbles",
    "snow",
    "waves",
    "orbits",
    "rain",
)


def _clamp_int(raw, lo, hi, default):
    try:
        n = int(raw)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, n))

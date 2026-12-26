# SPDX-License-Identifier: AGPL-3.0-or-later
"""Turning a stored config into what a page stamps: the color and position
CSS variables, random palettes, and the picker's thumbnails.
"""

from ..chance import chance
from .catalog import VALID_KEYS
from .colors import _PASTEL_HEX_RE, MAX_COLOR_SLOTS, PASTEL_FALLBACKS, pastelize
from .config import decode_config
from .knobs import PRESET_CAPS
from .modes import (
    BRIGHT_DEFAULT,
    FILL_DEFAULT,
    MODES,
    PASTEL_DEFAULT,
    RND_LIGHT_DEFAULTS,
    RND_LIGHT_MAX_L,
    RND_LIGHT_MIN,
    RND_LIGHT_SPREAD,
    TONE_DEFAULT,
    normalize_modes,
    tone_default,
)
from .positions import normalize_positions, positions_to_css_vars, random_positions


def saturate_hex(hex_str, sat, bright=BRIGHT_DEFAULT):
    """Return ``hex_str`` with its HSL saturation set to ``sat`` (0-100)
    and its lightness scaled by ``bright`` (0-200; 100 = untouched,
    below 100 lerps toward black, above 100 toward white), hue
    untouched. Greys (no hue) stay grey but still take the brightness.
    Returns None on invalid input; output is ``#rrggbb``."""
    import colorsys

    if not isinstance(hex_str, str) or not _PASTEL_HEX_RE.match(hex_str):
        return None
    h = hex_str.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) == 8:
        h = h[:6]
    try:
        r = int(h[0:2], 16) / 255.0
        g = int(h[2:4], 16) / 255.0
        b = int(h[4:6], 16) / 255.0
    except ValueError:
        return None
    hue, light, src_s = colorsys.rgb_to_hls(r, g, b)
    bt = max(0, min(200, int(bright if bright is not None else BRIGHT_DEFAULT))) / 100.0
    if bt < 1.0:
        light = light * bt
    elif bt > 1.0:
        light = light + (1.0 - light) * (bt - 1.0)
    target = src_s if src_s < 0.02 else max(0, min(100, int(sat))) / 100.0
    nr, ng, nb = colorsys.hls_to_rgb(hue, light, target)
    return f"#{int(round(nr * 255)):02x}{int(round(ng * 255)):02x}{int(round(nb * 255)):02x}"


def _toned(color, block):
    """A picked colour as its mode displays it. Pastel first, then
    saturation / brightness: the wash is what the colour WAS in the old
    build, and sat/bright are the current sliders acting on it."""
    ps = block.get("pastel", PASTEL_DEFAULT)
    if ps:
        color = pastelize(color, ps) or color
    sat, bright = block.get("sat", TONE_DEFAULT), block.get("bright", BRIGHT_DEFAULT)
    return saturate_hex(color, sat, bright) or color


def _slot_vars(per, modes, tone):
    """The palette: each slot's canonical var (the light pick) and its
    per-mode companions, up to the last slot either mode fills. A blank
    one in between takes the recipe's own color. ``tone`` off leaves the
    colours as picked."""
    parts = []
    for i in range(max(len(per[m]) for m in MODES)):
        if i < len(per["light"]):
            parts.append(f"--fe-dynbg-c{i + 1}: {per['light'][i] or 'initial'};")
        for mode in MODES:
            v = (per[mode][i] if i < len(per[mode]) else None) or "initial"
            if tone and v != "initial":
                v = _toned(v, modes[mode])
            parts.append(f"--fe-dynbg-c{i + 1}-{mode}: {v};")
    return parts


def _pastel_fallback_vars(mode, block):
    """Neutral tints for a pastel mode that never picked colours. It would
    otherwise fall through to the recipe's brand defaults, which don't
    read the palette vars at all, and the wash would mean nothing."""
    ps = block.get("pastel", PASTEL_DEFAULT)
    if not ps:
        return []
    return [
        f"--fe-dynbg-c{i}-{mode}: {pastelize(pale, ps) or pale};"
        for i, pale in enumerate(PASTEL_FALLBACKS, start=1)
    ]


def _pattern_vars(mode, block):
    """Pattern-tile per-mode settings, only when they differ from the
    recipe's own fallbacks (which ARE the defaults), so a surface on
    another preset carries nothing extra."""
    pat = []
    if block.get("pat_opacity", 100) != 100:
        pat.append(f"--fe-dynbg-pat-opacity-{mode}: {block['pat_opacity'] / 100.0:g};")
    if block.get("pat_bg", "solid") == "gradient":
        pat.append(f"--fe-dynbg-pat-bg2-{mode}: var(--fe-dynbg-c6, var(--fe-dynbg-c5, #e2e8f0));")
    if block.get("pat_bg_angle", 135) != 135:
        pat.append(f"--fe-dynbg-pat-bg-angle-{mode}: {block['pat_bg_angle']}deg;")
    # The marker is what the swap rules key off.
    return [f"--fe-dynbg-pat-{mode}: 1;", *pat] if pat else []


def colors_to_css_vars(colors, cfg=None, key=None):
    """Stamp a surface's dynbg custom properties for inline ``style`` use.

    ``colors`` is the result of ``resolve_colors(cfg)`` — a
    ``{"light": [...], "dark": [...]}`` dict (a plain list is also
    accepted and used for both modes). For each palette slot present
    in EITHER mode we emit ``--fe-dynbg-cN-light`` / ``-dark`` carrying
    that mode's colour with its tone applied, or as picked when the
    preset ``key`` opts out of tone (``tone: False``); a mode that leaves the slot empty gets
    ``initial`` so the swap rule in dynbg.css resets the canonical
    ``--fe-dynbg-cN`` and the recipe falls back to its brand default in
    that mode. The canonical vars are ALSO stamped with the light palette
    for consumers that read them before the swap applies. The per-mode
    base colour-fill amount goes out as ``--fe-dynbg-fill-light`` /
    ``-dark``, emitted even with an empty palette so it still applies to
    brand-fallback paints.

    Returns a string like ``--fe-dynbg-c1: #abc; …`` (no trailing
    semicolon trick — caller concatenates as needed).
    """
    cfg = cfg if isinstance(cfg, dict) else {}
    modes = cfg.get("modes")
    if not (isinstance(modes, dict) and all(isinstance(modes.get(m), dict) for m in MODES)):
        modes = normalize_modes(modes, legacy=cfg)
    by_mode = colors if isinstance(colors, dict) else dict.fromkeys(MODES, colors)
    per = {m: list(by_mode.get(m) or []) for m in MODES}
    tone = PRESET_CAPS.get(key, {}).get("tone", True)
    parts = _slot_vars(per, modes, tone)
    for mode in MODES:
        if tone and not any(per[mode]):
            parts.extend(_pastel_fallback_vars(mode, modes[mode]))
    for mode in MODES:
        parts.append(f"--fe-dynbg-fill-{mode}: {modes[mode].get('fill', FILL_DEFAULT) / 100.0:g};")
        parts.extend(_pattern_vars(mode, modes[mode]))
    return " ".join(parts)


def random_color_seed(n=3):
    """Roll the mode-independent half of a random palette: ``n``
    ``(hue, saturation, lightness_t)`` triples, where ``lightness_t``
    is a 0-1 position WITHIN whatever lightness band the consumer
    asks for.

    Split out from ``random_colors`` so light mode and dark mode can
    share one roll — same hues, same relative shading — while each
    lands the palette in its own lightness band.
    """
    _random = chance()

    return [
        (
            _random.random(),
            0.55 + _random.random() * 0.35,  # 0.55–0.90 saturation
            _random.random(),
        )
        for _ in range(n)
    ]


def random_colors(n=3, lightness=None, seed=None):
    """Return a list of ``n`` random vibrant hex colours.

    Uses HSL with random hue + capped-medium saturation so the palette
    stays brand-friendly (no muddy browns or eye-searing neons).
    ``lightness`` (0-100, default ``RND_LIGHT_DEFAULTS['light']``) is
    the CENTRE of the lightness band the colours are drawn from; the
    band is ±``RND_LIGHT_SPREAD`` points around it, clamped away from
    pure black / white. That is what keeps a dark-mode surface dark:
    the mode's ``rnd_light`` slider feeds straight in here, so the
    randomiser can't hand back a wall of mid-bright colour.

    Pass ``seed`` (from ``random_color_seed``) to re-shade an existing
    roll at a different lightness; otherwise a fresh one is rolled, so
    the same surface looks different every page load when the admin
    has `randomize` turned on.
    """
    import colorsys as _colorsys

    lt = RND_LIGHT_DEFAULTS["light"] if lightness is None else max(0, min(100, int(lightness)))
    lo = max(RND_LIGHT_MIN, lt - RND_LIGHT_SPREAD) / 100.0
    hi = min(RND_LIGHT_MAX_L, lt + RND_LIGHT_SPREAD) / 100.0
    pairs = seed or random_color_seed(n)
    out = []
    for i in range(n):
        h, s, t = pairs[i % len(pairs)]
        l = lo + t * (hi - lo)
        r, g, b = _colorsys.hls_to_rgb(h, l, s)
        out.append(f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}")
    return out


def thumb_style(dynbg_key):
    """Return an inline-style string that seeds a preset thumbnail with a
    FRESH random palette + random positions, so every catalog thumbnail
    (and the modal's live preview when it falls back to a preset's own
    look) reads as a distinct, lively sample rather than the identical
    brand-default render.

    Combines a 3-colour ``random_colors`` palette (stamped as
    ``--fe-dynbg-cN``) with ``random_positions(key)`` for the presets
    that have movable parts (blobs / mesh / bands). Static presets
    (dotted-grid, diagonal-lines) still get a random palette so their
    tint differs tile-to-tile. Returns '' for an unknown / blank key.

    Server-rendered, so each page load reshuffles the picker — matching
    the "randomly selected colors and positions" behaviour the admin
    asked for without any client-side colour math.
    """
    if not dynbg_key or dynbg_key not in VALID_KEYS:
        return ""
    parts = []
    for i, c in enumerate(random_colors(MAX_COLOR_SLOTS), start=1):
        parts.append(f"--fe-dynbg-c{i}: {c};")
    pos = positions_to_css_vars(random_positions(dynbg_key))
    style = " ".join(parts)
    if pos:
        style = (style + " " + pos).strip()
    return style


def resolve_colors(cfg):
    """Return the per-mode palettes to stamp on a surface's dynbg-host
    as ``{"light": [...], "dark": [...]}``, a blank slot as None. A mode with
    ``randomize_colors`` on ignores its saved colours and takes a fresh
    random palette for this render (one roll shared by both modes when
    both randomise, so the light/dark switch keeps the same hues —
    each mode shades that roll into its own ``rnd_light`` band, which
    is what stops dark mode getting light mode's brightness).
    Feed the result straight into ``colors_to_css_vars``."""
    if isinstance(cfg, str) or cfg is None:
        cfg = decode_config(cfg)
    modes = cfg.get("modes") if isinstance(cfg, dict) else None
    if not (isinstance(modes, dict) and all(isinstance(modes.get(m), dict) for m in MODES)):
        modes = normalize_modes(modes, legacy=cfg)
    seed = None
    out = {}
    for mode in MODES:
        block = modes[mode]
        if block.get("randomize_colors"):
            if seed is None:
                seed = random_color_seed(MAX_COLOR_SLOTS)
            # `modes` may be the storage shape here (defaults omitted),
            # so fall back to this MODE's default rather than the
            # dict-wide one — otherwise dark mode rolls light's band.
            lt = block.get("rnd_light")
            if lt is None:
                lt = tone_default("rnd_light", mode)
            out[mode] = random_colors(MAX_COLOR_SLOTS, lt, seed)
        else:
            out[mode] = list(block.get("colors") or [])
    return out


def resolve_positions_css(cfg, dynbg_key):
    """One-call helper for templates: returns the inline CSS-vars
    string for a dynbg's positional state, per mode. Each mode with
    ``randomize_positions`` on gets the preset's positional vars
    stamped with a ``-light`` / ``-dark`` suffix plus a
    ``--fe-dynbg-pos-<mode>: 1`` marker; the swap rules in dynbg.css
    rebind the canonical vars from the suffixed ones when that mode is
    active (a mode without the marker keeps the preset's hand-tuned
    defaults). One roll is shared when both modes randomise so the
    light/dark switch keeps the same layout. Empty string when neither
    mode randomises OR the preset has nothing positional to randomise.
    Read from the host element's ``style="..."``.
    """
    if isinstance(cfg, str) or cfg is None:
        cfg = decode_config(cfg)
    modes = cfg.get("modes") if isinstance(cfg, dict) else None
    if not (isinstance(modes, dict) and all(isinstance(modes.get(m), dict) for m in MODES)):
        modes = normalize_modes(modes, legacy=cfg)
    rolled = None
    usable = None
    parts = []
    for mode in MODES:
        if modes[mode].get("randomize_positions"):
            if rolled is None:
                rolled = random_positions(dynbg_key or "")
            mode_vars = rolled
        else:
            # A kept layout. Filter against this preset's own var family
            # so a layout rolled for one preset can't leak into another
            # after the admin switches the surface's background.
            mode_vars = normalize_positions(modes[mode].get("positions"))
            if mode_vars:
                if usable is None:
                    usable = set(random_positions(dynbg_key or ""))
                mode_vars = {k: v for k, v in mode_vars.items() if k in usable}
        if not mode_vars:
            continue
        parts.append(f"--fe-dynbg-pos-{mode}: 1;")
        parts.extend(f"{k}-{mode}: {v};" for k, v in mode_vars.items())
    return " ".join(parts)

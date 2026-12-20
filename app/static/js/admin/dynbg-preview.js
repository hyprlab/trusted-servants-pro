// SPDX-License-Identifier: AGPL-3.0-or-later
// Dynamic-background picker, part 2 of 3: the live preview (sample
// palettes, shades, patterns, positions, noise) and each mode's settings
// (scope, colors, read and write).
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
(function dynbgPickerHandler () {
  const dyn = window.tspAdmin.dynbg;
  const {
    RND_LIGHT_DEFAULTS, RND_LIGHT_MIN, RND_LIGHT_SPREAD, RND_LIGHT_MAX_L, SLOTS, toneVal, $,
    syncOptionVisibility, selectedKey, presetFamily, capFor, tonedHex, $$, selectedOverlay,
    patVarParts, knobVarParts, entryByKey, getAnimateOff, overlayNameByKey, m$$, m$,
    overlayKnobSpec, syncColorSlotsVisibility, TONE_KEYS, toneDefault, patVal, MODES,
    setToneVal, setPatVal, setSelectedOverlay, toneMax, usesTone,
  } = dyn;

  // JS port of dynbg.random_color_seed — the mode-independent half of
  // a random palette: hue, saturation, and a 0-1 position within
  // whatever lightness band the mode asks for. Rolled once so light and
  // dark show the SAME hues, each shaded into its own band.
  function previewRandomSeed (n) {
    const out = [];
    for (let i = 0; i < n; i++) {
      out.push([Math.random(), 0.55 + Math.random() * 0.35, Math.random()]);
    }
    return out;
  }
  // JS port of dynbg.random_colors — shade a seed into the lightness
  // band centred on `lightness` (0-100). Returns #rrggbb (not hsl()) so
  // saturateHex can retune the palette — the tone sliders must visibly
  // act on random colours too, exactly as the server does via
  // resolve_colors → saturate_hex.
  function previewShadeSeed (seed, lightness) {
    const lt = Math.max(0, Math.min(100, isFinite(+lightness) ? (lightness | 0) : RND_LIGHT_DEFAULTS.light));
    const lo = Math.max(RND_LIGHT_MIN, lt - RND_LIGHT_SPREAD) / 100;
    const hi = Math.min(RND_LIGHT_MAX_L, lt + RND_LIGHT_SPREAD) / 100;
    return seed.map(([h, s, t]) => {
      const l = lo + t * (hi - lo);
      const q = l < 0.5 ? l * (1 + s) : l + s - l * s;
      const pp = 2 * l - q;
      const ch = tt => {
        if (tt < 0) tt += 1; if (tt > 1) tt -= 1;
        if (tt < 1 / 6) return pp + (q - pp) * 6 * tt;
        if (tt < 1 / 2) return q;
        if (tt < 2 / 3) return pp + (q - pp) * (2 / 3 - tt) * 6;
        return pp;
      };
      const hx = v => ('0' + Math.round(v * 255).toString(16)).slice(-2);
      return '#' + hx(ch(h + 1 / 3)) + hx(ch(h)) + hx(ch(h - 1 / 3));
    });
  }
  // The random roll is held stable for the life of a modal open
  // (reshuffled when "random colours" is switched on) so dragging the
  // tone / knob sliders shows their effect on ONE palette instead
  // of re-rolling the colours on every tick. Shading happens per call,
  // so the Shade-lightness slider repaints live off the same roll.
  dyn._previewRandSeed = null;
  function previewRandSeed () {
    if (!dyn._previewRandSeed) dyn._previewRandSeed = previewRandomSeed(SLOTS.length);
    return dyn._previewRandSeed;
  }
  function previewRandPalette (mode) {
    return previewShadeSeed(previewRandSeed(), toneVal(mode || 'light', 'rnd_light'));
  }
  // ── Shade lightness over a FIXED palette ───────────────────────
  // While "random colours" is off the same rnd_light slider acts on the
  // chips directly. It shifts each one's HSL lightness by the distance
  // the slider has travelled since the palette was last rolled or typed
  // — not to an absolute value — so a hand-mixed palette keeps its
  // internal contrast, and returning the slider returns the colours.
  // (Setting every chip to one lightness would flatten the palette and
  // there'd be no way back.)
  const _shadeBase = { light: null, dark: null };
  function captureShadeBase (mode) {
    _shadeBase[mode] = { colors: getColors(mode), at: toneVal(mode, 'rnd_light') };
  }
  // hex (#rgb / #rrggbb, with or without alpha) → same hue + saturation,
  // lightness nudged by `delta` (-1..1) and clamped away from pure
  // black / white. Alpha rides along untouched. null on bad input.
  function shiftLightness (hex, delta) {
    if (typeof hex !== 'string') return null;
    let h = hex.trim().replace('#', '');
    let alpha = '';
    if (h.length === 4) { alpha = h[3] + h[3]; h = h.slice(0, 3); }
    else if (h.length === 8) { alpha = h.slice(6); h = h.slice(0, 6); }
    if (h.length === 3) h = h.split('').map(c => c + c).join('');
    if (!/^[0-9a-fA-F]{6}$/.test(h)) return null;
    const r = parseInt(h.slice(0, 2), 16) / 255,
          g = parseInt(h.slice(2, 4), 16) / 255,
          b = parseInt(h.slice(4, 6), 16) / 255;
    const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
    const li = (mx + mn) / 2;
    let hue = 0, sat = 0;
    if (d) {
      sat = li > 0.5 ? d / (2 - mx - mn) : d / (mx + mn);
      if (mx === r) hue = ((g - b) / d + (g < b ? 6 : 0)) / 6;
      else if (mx === g) hue = ((b - r) / d + 2) / 6;
      else hue = ((r - g) / d + 4) / 6;
    }
    const l2 = Math.max(RND_LIGHT_MIN / 100, Math.min(RND_LIGHT_MAX_L / 100, li + delta));
    const q = l2 < 0.5 ? l2 * (1 + sat) : l2 + sat - l2 * sat;
    const pp = 2 * l2 - q;
    const ch = tt => {
      if (tt < 0) tt += 1; if (tt > 1) tt -= 1;
      if (tt < 1 / 6) return pp + (q - pp) * 6 * tt;
      if (tt < 1 / 2) return q;
      if (tt < 2 / 3) return pp + (q - pp) * (2 / 3 - tt) * 6;
      return pp;
    };
    const hx = v => ('0' + Math.round(v * 255).toString(16)).slice(-2);
    return '#' + hx(ch(hue + 1 / 3)) + hx(ch(hue)) + hx(ch(hue - 1 / 3)) + alpha;
  }
  // Re-stamp the chips from the captured base at the slider's current
  // distance from it. No-op while the column randomises (the chips are
  // hidden and unused then) or before a base exists.
  function applyShade (mode) {
    const base = _shadeBase[mode];
    if (!base || getRandomizeColors(mode)) return;
    const delta = (toneVal(mode, 'rnd_light') - base.at) / 100;
    base.colors.forEach((c, i) => {
      if (!c) return;
      setColor(mode, i + 1, shiftLightness(c, delta) || c);
    });
  }
  // JS port of dynbg.random_positions — fresh coordinates / sizes for
  // the preset's movable parts, so the preview can show what "random
  // positions" will do. Held stable per open (keyed by preset) and
  // re-rolled by the Shuffle-preview button.
  // Motif library (vendored from Pattern Monster, MIT). It's ~1MB, so
  // it's fetched from /dynbg/patterns.json the first time a preview
  // needs it rather than stamped into every admin page. Until it
  // lands, patterns() returns [] and the preview repaints once it has.
  let _patternModeAttrs = null;
  dyn._patterns = null;
  dyn._patternsLoading = null;
  function patterns () {
    if (dyn._patterns) return dyn._patterns;
    if (!dyn._patternsLoading) {
      const el = $('[data-dynbg-patterns-url]');
      const url = el ? el.dataset.dynbgPatternsUrl : '';
      dyn._patternsLoading = (url ? fetch(url, { credentials: 'same-origin' }).then(r => r.json()) : Promise.resolve({}))
        .then(d => {
          dyn._patterns = (d && d.patterns) || [];
          _patternModeAttrs = (d && d.mode_attrs) || {};
          syncOptionVisibility(selectedKey());
          updatePreview();
        })
        .catch(() => { dyn._patterns = []; });
    }
    return [];
  }
  // Held stable between repaints so dragging a slider doesn't re-roll
  // a "random" motif on every frame; cleared on shuffle / re-pick.
  dyn._previewPattern = null;
  // Resolve the selected motif, holding a "random" pick steady between
  // repaints so dragging a slider doesn't re-roll it every frame.
  function previewPatternEntry (patternKey) {
    const lib = patterns();
    if (!lib.length) return null;
    const exact = lib.find(p => p.key === patternKey);
    if (exact) return exact;
    if (!dyn._previewPattern || !lib.some(p => p.key === dyn._previewPattern)) {
      dyn._previewPattern = lib[Math.floor(Math.random() * lib.length)].key;
    }
    return lib.find(p => p.key === dyn._previewPattern) || null;
  }
  // How many ink slots the current motif actually uses (4 for
  // "random", since any motif may spawn).
  function patternInkCount () {
    const chosen = dyn._knobState && dyn._knobState.pattern;
    if (!chosen || chosen === 'random') return 4;
    const e = (patterns() || []).find(p => p.key === chosen);
    return e ? (e.layers || []).length : 4;
  }
  // Does the chosen motif take a line weight at all? Filled motifs
  // ignore it, so the slider hides for them.
  function patternUsesWeight () {
    const chosen = dyn._knobState && dyn._knobState.pattern;
    if (!chosen || chosen === 'random') return true;
    const e = (patterns() || []).find(p => p.key === chosen);
    return !e || e.mode !== 'fill';
  }
  // Mirrors dynbg.pattern_mask_layers — one mask URL per ink layer,
  // plus the tile size for mask-size. Attributes are injected per the
  // motif's render mode exactly as the server does.
  function previewPatternLayers (patternKey, weight, scale) {
    const entry = previewPatternEntry(patternKey);
    if (!entry) return { urls: [], w: 0, h: 0 };
    const w = Math.max(0.5, Math.min(14, parseFloat(weight)));
    const wv = isFinite(w) ? (w === Math.round(w) ? String(Math.round(w)) : String(w)) : '2';
    // Scale rides inside the image now (see dynbg.pattern_mask_layers),
    // because the CSS tiling that used to apply it is what seamed.
    const sc0 = parseFloat(scale);
    const sc = isFinite(sc0) ? Math.max(0.25, Math.min(8, sc0)) : 1;
    const attrs = ((_patternModeAttrs || {})[entry.mode] || '').split('{w}').join(wv);
    // Mirrors dynbg.pattern_mask_layers' wrap step: a motif whose tile
    // was corrected to its own pitch (PATTERN_TILE_FIXES — the entry
    // carries `wrap_x` / `wrap_y` through /dynbg/patterns.json) is now
    // shorter than it was drawn for, so each layer is emitted once per
    // wrap step and what leaves one edge re-enters the other.
    const wx = entry.wrap_x || 0, wy = entry.wrap_y || 0;
    const REPS = 2;
    const urls = (entry.layers || []).map(body => {
      // Attributes go on before the copies, so every copy carries them.
      let node = body.replace('/>', attrs + '/>');
      if (wx || wy) {
        let acc = '';
        for (let k = -REPS; k <= REPS; k++) {
          acc += "<g transform='translate(" + (k * wx) + "," + (k * wy) + ")'>" + node + "</g>";
        }
        node = acc;
      }
      const svg = "<svg xmlns='http://www.w3.org/2000/svg' width='100%' height='100%'>"
        + "<defs><pattern id='p' patternUnits='userSpaceOnUse' width='" + entry.w
        + "' height='" + entry.h + "' patternTransform='scale(" + sc + ")'>"
        + node + "</pattern></defs>"
        + "<rect width='100%' height='100%' fill='url(#p)'/></svg>";
      const enc = svg.replace(/%/g, '%25').replace(/#/g, '%23')
        .replace(/</g, '%3C').replace(/>/g, '%3E')
        .replace(/"/g, '%22').replace(/'/g, '%27');
      return "data:image/svg+xml;utf8," + enc;
    });
    return { urls, w: entry.w, h: entry.h, key: entry.key };
  }
  function previewRandomPositions (key) {
    const ri = (lo, hi) => lo + Math.floor(Math.random() * (hi - lo + 1));
    const out = {};
    // A `*-classic` recipe is the same shape as the preset it mirrors,
    // so it randomises through the same vars (mirrors the server-side
    // branch in dynbg.random_positions).
    key = presetFamily(key);
    if (key === 'aurora-blobs') {
      ['a', 'b', 'c'].forEach(slot => {
        out['--fe-dynbg-blob-' + slot + '-top'] = ri(-30, 60) + '%';
        out['--fe-dynbg-blob-' + slot + '-left'] = ri(-30, 60) + '%';
        out['--fe-dynbg-blob-' + slot + '-bottom'] = 'auto';
        out['--fe-dynbg-blob-' + slot + '-right'] = 'auto';
        out['--fe-dynbg-blob-' + slot + '-size'] = ri(220, 460) + 'px';
      });
    } else if (key === 'mesh-gradient') {
      ['a', 'b', 'c'].forEach(slot => {
        out['--fe-dynbg-mesh-' + slot + '-x'] = ri(15, 85) + '%';
        out['--fe-dynbg-mesh-' + slot + '-y'] = ri(15, 85) + '%';
        out['--fe-dynbg-mesh-' + slot + '-angle'] = ri(0, 360) + 'deg';
      });
    } else if (key === 'aurora-bands') {
      ['a', 'b'].forEach(slot => {
        out['--fe-dynbg-band-' + slot + '-angle'] = ri(40, 160) + 'deg';
      });
    }
    return out;
  }
  // A layout the admin rolled and kept, per mode. Unlike the sample
  // palette / layout above (preview-only, re-rolled per open) this is
  // real config: it rides along in the mode block as `positions` and the
  // server stamps it for any mode that isn't randomising.
  const _modePositions = { light: null, dark: null };
  function getKeptPositions (mode) {
    const p = _modePositions[mode];
    return (p && Object.keys(p).length) ? p : null;
  }
  function setKeptPositions (mode, pos) {
    _modePositions[mode] = (pos && Object.keys(pos).length) ? pos : null;
  }
  let _previewRandPositionsKey = '';
  dyn._previewRandPositions = null;
  function previewRandPositions (key) {
    if (!dyn._previewRandPositions || _previewRandPositionsKey !== key) {
      dyn._previewRandPositions = previewRandomPositions(key);
      _previewRandPositionsKey = key;
    }
    return dyn._previewRandPositions;
  }
  // ── Per-concern actions ────────────────────────────────────────
  // Each of these touches exactly one thing. The old combined
  // "Shuffle preview" re-rolled the sample palette AND the sample
  // layout AND rewrote the fixed colour slots, so shuffling to see a
  // different layout silently threw away hand-picked colours.
  //
  // Randomising → shuffle the SAMPLE (preview-only; every page load
  // rolls its own anyway). Fixed → roll a value and KEEP it.
  function shuffleSamplePalette () {
    dyn._previewRandSeed = null;
    updatePreview();
  }
  function shuffleSampleLayout () {
    dyn._previewRandPositions = null;
    updatePreview();
  }
  // "Roll colours" (Colours fieldset, shown while the column is NOT
  // randomising): roll a palette and write it into the slots, so what
  // the preview shows is what every visitor gets.
  function rollColors (mode) {
    dyn._previewRandSeed = null;
    seedColorsFromSample(mode);
    updatePreview();
  }
  function seedColorsFromSample (mode) {
    const seed = previewRandPalette(mode);
    const n = Math.min(SLOTS.length, capFor(selectedKey()).colors || 3);
    for (let slot = 1; slot <= n; slot++) {
      const c = seed[slot - 1] || '';
      setColor(mode, slot, c ? tonedHex(mode, c) : '');
    }
    // The freshly-rolled palette IS the new base, at the shade it was
    // rolled at — so the slider reads 0 distance and nudges from here.
    captureShadeBase(mode);
  }
  // JS port of dynbg.saturate_hex — rewrites a #rrggbb's HSL
  // saturation to `sat` (0-100) and scales its lightness by `bright`
  // (0-200, 100 = untouched; <100 toward black, >100 toward white),
  // keeping hue, so the live preview equals the saved render. Greys
  // stay grey. Returns #rrggbb or null on bad input.
  function saturateHex (hex, sat, bright) {
    if (typeof hex !== 'string') return null;
    let h = hex.replace('#', '');
    if (h.length === 3) h = h.split('').map(c => c + c).join('');
    if (h.length === 8) h = h.slice(0, 6);
    if (!/^[0-9a-fA-F]{6}$/.test(h)) return null;
    const target = Math.max(0, Math.min(100, sat | 0)) / 100;
    const r = parseInt(h.slice(0, 2), 16) / 255,
          g = parseInt(h.slice(2, 4), 16) / 255,
          b = parseInt(h.slice(4, 6), 16) / 255;
    const mx = Math.max(r, g, b), mn = Math.min(r, g, b);
    let hue = 0, srcS = 0; const li = (mx + mn) / 2;
    const d = mx - mn;
    if (d) {
      srcS = li > 0.5 ? d / (2 - mx - mn) : d / (mx + mn);
      if (mx === r) hue = ((g - b) / d + (g < b ? 6 : 0)) / 6;
      else if (mx === g) hue = ((b - r) / d + 2) / 6;
      else hue = ((r - g) / d + 4) / 6;
    }
    let li2 = li;
    const bt = Math.max(0, Math.min(200, (bright == null || !isFinite(+bright)) ? 100 : (bright | 0))) / 100;
    if (bt < 1) li2 = li * bt; else if (bt > 1) li2 = li + (1 - li) * (bt - 1);
    const tgt = srcS < 0.02 ? srcS : target;
    const hue2rgb = (p, q, tt) => {
      if (tt < 0) tt += 1; if (tt > 1) tt -= 1;
      if (tt < 1 / 6) return p + (q - p) * 6 * tt;
      if (tt < 1 / 2) return q;
      if (tt < 2 / 3) return p + (q - p) * (2 / 3 - tt) * 6;
      return p;
    };
    let nr, ng, nb;
    if (tgt === 0) { nr = ng = nb = li2; }
    else {
      const q = li2 < 0.5 ? li2 * (1 + tgt) : li2 + tgt - li2 * tgt;
      const p = 2 * li2 - q;
      nr = hue2rgb(p, q, hue + 1 / 3);
      ng = hue2rgb(p, q, hue);
      nb = hue2rgb(p, q, hue - 1 / 3);
    }
    const x = v => ('0' + Math.round(v * 255).toString(16)).slice(-2);
    return '#' + x(nr) + x(ng) + x(nb);
  }
  function previewNoiseUrl (size, intensity) {
    const sz = (size === '' || size == null || isNaN(parseFloat(size))) ? 0.9 : parseFloat(size);
    const op = (intensity === '' || intensity == null || isNaN(parseFloat(intensity))) ? 0.03 : parseFloat(intensity);
    // Mirrors dynbg.noise_grain_data_url (apostrophes URL-encoded so
    // the data-URL survives inside url('...')).
    return "data:image/svg+xml;utf8," +
      "%3Csvg viewBox=%270 0 256 256%27 xmlns=%27http://www.w3.org/2000/svg%27%3E" +
      "%3Cfilter id=%27noise%27%3E" +
      "%3CfeTurbulence type=%27fractalNoise%27 baseFrequency=%27" + sz + "%27 " +
      "numOctaves=%274%27 stitchTiles=%27stitch%27/%3E" +
      "%3C/filter%3E" +
      "%3Crect width=%27100%25%27 height=%27100%25%27 filter=%27url(%23noise)%27 opacity=%27" + op + "%27/%3E" +
      "%3C/svg%3E";
  }
  // Paint the split preview: the light pane gets the Light-mode tone,
  // the dark pane (wrapped in .fe-megamenu-force-dark so the recipes'
  // dark rules fire) gets the Dark-mode tone. Each host is stamped
  // directly with the resolved per-mode colour + opacity vars, so no
  // theme swap rule is needed inside the admin shell.
  function updatePreview () {
    $$('[data-dynbg-preview]').forEach(host => {
      const mode = host.dataset.dynbgPreviewMode || 'light';
      const colors = getRandomizeColors(mode) ? previewRandPalette(mode) : getColors(mode);
      updatePreviewHost(host, mode, colors);
    });
  }
  function updatePreviewHost (host, mode, colors) {
    const key = selectedKey();
    const overlay = selectedOverlay(mode);
    // Strip prior injected layers (keep the empty placeholder + badge).
    host.querySelectorAll('.fe-dynbg, .fe-dynbg-overlay').forEach(e => e.remove());
    host.classList.remove('fe-dynbg-no-anim');
    host.removeAttribute('style');
    const badge = host.querySelector('[data-dynbg-preview-badge]');
    if (!key && !overlay) {
      host.removeAttribute('data-has-bg');
      if (badge) badge.textContent = '';
      return;
    }
    host.setAttribute('data-has-bg', '');
    // Colour vars: randomised palette when that toggle is on, else the
    // admin's custom slots (blank slots fall through to brand tokens),
    // re-saturated per this pane's mode. Base colour fill follows the
    // mode's Colour fill slider.
    const parts = [];
    (colors || []).forEach((c, i) => {
      if (!c) return;
      parts.push('--fe-dynbg-c' + (i + 1) + ': ' + tonedHex(mode, c) + ';');
    });
    parts.push('--fe-dynbg-fill: ' + (toneVal(mode, 'fill') / 100) + ';');
    if (key === 'pattern-tile') parts.push(...patVarParts(mode));
    // Random positions: stamp a sample layout so the pane shows the
    // preset's movable parts somewhere other than the hand-tuned default.
    if (key && getRandomizePositions(mode)) {
      const pos = previewRandPositions(key);
      Object.keys(pos).forEach(k => parts.push(k + ': ' + pos[k] + ';'));
    } else if (key && getKeptPositions(mode)) {
      // Mirrors dynbg.resolve_positions_css: only vars this preset can
      // actually use, so a layout kept under another preset doesn't
      // leak in after the admin switches backgrounds.
      const kept = getKeptPositions(mode);
      const usable = previewRandomPositions(key);
      Object.keys(kept).forEach(k => {
        if (k in usable) parts.push(k + ': ' + kept[k] + ';');
      });
    }
    // Per-preset knob vars (motion speed, dot size/gap, line angle, …).
    if (key) parts.push(...knobVarParts(key, dyn._knobState));
    if (parts.length) host.setAttribute('style', parts.join(' '));
    // Base preset recipe (clone the chosen card's .fe-dynbg markup).
    if (key) {
      const entry = entryByKey(key);
      if (entry && entry.thumbHtml) {
        const tmp = document.createElement('div');
        tmp.innerHTML = entry.thumbHtml.trim();
        const node = tmp.querySelector('.fe-dynbg');
        if (node) {
          // The cloned thumb carries its own randomised inline vars;
          // strip them so the host's (tone-aware) vars win.
          node.removeAttribute('style');
          // The pattern preset's layers depend on the CHOSEN motif, so
          // rebuild them rather than reusing whatever the catalog thumb
          // was server-rendered with.
          if (key === 'pattern-tile') {
            node.innerHTML = '';
            const pat = previewPatternLayers(dyn._knobState.pattern,
                                             dyn._knobState.weight != null ? dyn._knobState.weight : 2,
                                             dyn._knobState.scale != null ? dyn._knobState.scale : 1);
            if (pat.w) {
              host.style.setProperty('--fe-dynbg-pat-w', pat.w + 'px');
              host.style.setProperty('--fe-dynbg-pat-h', pat.h + 'px');
            }
            pat.urls.forEach((u, i) => {
              const sp = document.createElement('span');
              sp.className = 'fe-dynbg-pattern';
              sp.style.setProperty('--_db-pat-url', "url('" + u + "')");
              sp.style.setProperty('--_db-pat-ink', 'var(--_db-ink' + (i + 1) + ')');
              node.appendChild(sp);
            });
          }
          host.insertBefore(node, host.firstChild);
        }
      }
      if (getAnimateOff()) host.classList.add('fe-dynbg-no-anim');
    }
    // This mode's texture overlay layer (+scope, +live size/intensity).
    if (overlay) {
      const ov = document.createElement('div');
      ov.className = 'fe-dynbg-overlay fe-dynbg-overlay-' + overlay;
      if (getSelectedScope(mode) === 'bg') ov.classList.add('fe-dynbg-overlay--bg-only');
      const ovSize = getNoiseSize(mode);   // raw slider string ('' when default)
      const ovInt = getNoiseIntensity(mode);
      if (overlay === 'noise-grain') {
        ov.style.backgroundImage = "url('" + previewNoiseUrl(ovSize, ovInt) + "')";
      } else {
        // Pattern overlays consume scale + opacity CSS vars.
        if (ovSize !== '') ov.style.setProperty('--fe-dynbg-ov-scale', ovSize);
        if (ovInt !== '') ov.style.setProperty('--fe-dynbg-ov-opacity', ovInt);
      }
      host.appendChild(ov);
    }
    if (badge) {
      const entry = key ? entryByKey(key) : null;
      let label = entry ? entry.name : 'Overlay only';
      if (overlay) label += ' + ' + overlayNameByKey(overlay);
      badge.textContent = label;
    }
  }

  // ── Scope toggle (per mode) ────────────────────────────────────
  function setSelectedScope (mode, scope) {
    const value = scope === 'bg' ? 'bg' : 'all';
    m$$(mode, '[data-dynbg-mode-scope]').forEach(r => { r.checked = (r.dataset.dynbgModeScope === value); });
  }
  function getSelectedScope (mode) {
    const bg = m$(mode, '[data-dynbg-mode-scope="bg"]');
    return bg && bg.checked ? 'bg' : 'all';
  }

  // ── Overlay Size / Intensity knobs (per mode) ──────────────────
  // Defaults match dynbg.NOISE_*_DEFAULT — the modal's slider html
  // already initialises them with the same values, so leaving them
  // at default means we omit the values from the saved config (they
  // round-trip through dynbg.encode_config which strips defaults).
  const NOISE_DEFAULTS = { size: 0.9, intensity: 0.03 };
  function setNoiseSize (mode, v) {
    const el = m$(mode, '[data-dynbg-mode-ovsize]');
    const out = m$(mode, '[data-dynbg-mode-ovsize-out]');
    const numeric = (v === '' || v == null || isNaN(parseFloat(v)))
      ? NOISE_DEFAULTS.size : parseFloat(v);
    if (el) el.value = numeric;
    if (out) out.textContent = numeric;
  }
  function setNoiseIntensity (mode, v) {
    const el = m$(mode, '[data-dynbg-mode-ovint]');
    const out = m$(mode, '[data-dynbg-mode-ovint-out]');
    const numeric = (v === '' || v == null || isNaN(parseFloat(v)))
      ? NOISE_DEFAULTS.intensity : parseFloat(v);
    if (el) el.value = numeric;
    if (out) out.textContent = numeric.toFixed(3);
  }
  // Default-drop the overlay Size / Intensity against the ACTIVE
  // overlay's own default (noise-grain vs pattern overlays differ), so
  // a slider left at the default persists nothing. '' = use default.
  function activeOverlayDefaults (mode) {
    const spec = overlayKnobSpec()[selectedOverlay(mode)];
    return spec
      ? { size: spec.size.default, intensity: spec.intensity.default }
      : { size: NOISE_DEFAULTS.size, intensity: NOISE_DEFAULTS.intensity };
  }
  function getNoiseSize (mode) {
    const el = m$(mode, '[data-dynbg-mode-ovsize]');
    if (!el) return '';
    const v = parseFloat(el.value);
    if (isNaN(v) || Math.abs(v - activeOverlayDefaults(mode).size) < 1e-6) return '';
    return String(v);
  }
  function getNoiseIntensity (mode) {
    const el = m$(mode, '[data-dynbg-mode-ovint]');
    if (!el) return '';
    const v = parseFloat(el.value);
    if (isNaN(v) || Math.abs(v - activeOverlayDefaults(mode).intensity) < 1e-6) return '';
    return String(v);
  }

  // ── Randomize toggles (per mode) ───────────────────────────────
  // Colours re-tint that mode's palette per render; positions spawn
  // the preset's movable parts at fresh coordinates per render.
  function setRandomizeColors (mode, on) {
    const el = m$(mode, '[data-dynbg-mode-randomize-colors]');
    if (el) el.checked = !!on;
    syncColorSlotsVisibility(mode);
  }
  function getRandomizeColors (mode) {
    const el = m$(mode, '[data-dynbg-mode-randomize-colors]');
    return el && el.checked ? '1' : '';
  }
  function setRandomizePositions (mode, on) {
    const el = m$(mode, '[data-dynbg-mode-randomize-positions]');
    if (el) el.checked = !!on;
    syncColorSlotsVisibility(mode);
  }
  function getRandomizePositions (mode) {
    const el = m$(mode, '[data-dynbg-mode-randomize-positions]');
    return el && el.checked ? '1' : '';
  }

  // ── Colour inputs (per mode) ───────────────────────────────────
  // Each slot has a paired <input type=color> + <input type=text>.
  // The text input is the source-of-truth — admins can type a hex
  // (with or without alpha) or leave it blank to fall back to the
  // brand default. Setting either input syncs the other.
  //
  // Native <input type=color> can't be empty, so an UNSET slot is
  // shown by toggling the ∅ overlay (`.dynbg-modal-color-null`) over
  // the swatch instead of seeding the misleading brand-blue.
  // markChipUnset() keeps that overlay in sync.
  function markChipUnset (mode, slot, unset) {
    const nul = m$(mode, '[data-dynbg-mode-color-null="' + slot + '"]');
    if (nul) nul.classList.toggle('is-shown', !!unset);
  }
  function setColor (mode, slot, hex) {
    const colorEl = m$(mode, '[data-dynbg-mode-color="' + slot + '"]');
    const textEl  = m$(mode, '[data-dynbg-mode-color-text="' + slot + '"]');
    if (textEl) textEl.value = hex || '';
    const m = (hex || '').match(/^#([0-9a-fA-F]{6})$/);
    if (colorEl) {
      // When set, mirror the hex onto the native swatch; when unset,
      // leave a neutral grey under the ∅ overlay (never brand-blue).
      colorEl.value = m ? hex : '#cccccc';
    }
    markChipUnset(mode, slot, !m);
  }
  function getColor (mode, slot) {
    const textEl = m$(mode, '[data-dynbg-mode-color-text="' + slot + '"]');
    const v = textEl ? textEl.value.trim() : '';
    return /^#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$/.test(v) ? v : '';
  }
  function getColors (mode) { return SLOTS.map(slot => getColor(mode, slot)); }

  // ── Whole-mode read / write ────────────────────────────────────
  // The trigger contract carries the per-mode state as ONE JSON blob
  // (`modes`), mirroring dynbg.normalize_modes(fill_defaults=False):
  // only non-default keys are present, empty mode blocks are dropped,
  // '' when nothing at all is configured.
  function readTone (mode) {
    const out = {};
    // Hidden sliders are left out, so one preset's tone isn't saved onto
    // another that can't show it. `rnd_light` shapes the roll, not the
    // display, and stays.
    const keys = usesTone() ? TONE_KEYS : ['rnd_light'];
    keys.forEach(k => { const v = toneVal(mode, k); if (v !== toneDefault(k, mode)) out[k] = v; });
    return out;
  }
  function readPattern (mode) {
    const out = {};
    if (patVal(mode, 'opacity') !== 100) out.pat_opacity = patVal(mode, 'opacity');
    if (patVal(mode, 'bg') === 'gradient') out.pat_bg = 'gradient';
    if (patVal(mode, 'bg_angle') !== 135) out.pat_bg_angle = patVal(mode, 'bg_angle');
    return out;
  }
  function readOverlay (mode) {
    const ov = selectedOverlay(mode);
    if (!ov) return {};
    const out = { overlay: ov };
    if (getSelectedScope(mode) === 'bg') out.overlay_scope = 'bg';
    const sz = getNoiseSize(mode); if (sz !== '') out.overlay_size = parseFloat(sz);
    const it = getNoiseIntensity(mode); if (it !== '') out.overlay_intensity = parseFloat(it);
    return out;
  }
  function readMode (mode) {
    const out = {};
    const cols = getColors(mode);
    while (cols.length && !cols[cols.length - 1]) cols.pop();
    if (cols.some(Boolean)) out.colors = cols;
    if (getRandomizeColors(mode)) out.randomize_colors = true;
    if (getRandomizePositions(mode)) out.randomize_positions = true;
    const kept = getKeptPositions(mode);
    if (kept) out.positions = kept;
    return Object.assign(out, readTone(mode), readPattern(mode), readOverlay(mode));
  }
  function getModesStr () {
    const out = {};
    MODES.forEach(mode => { const b = readMode(mode); if (Object.keys(b).length) out[mode] = b; });
    return Object.keys(out).length ? JSON.stringify(out) : '';
  }
  function parseModes (raw) {
    let t = raw;
    if (typeof t === 'string') { try { t = t ? JSON.parse(t) : {}; } catch (_) { t = {}; } }
    return (t && typeof t === 'object') ? t : {};
  }
  function writeMode (mode, block) {
    const b = (block && typeof block === 'object') ? block : {};
    const cols = Array.isArray(b.colors) ? b.colors : [];
    SLOTS.forEach(slot => setColor(mode, slot, cols[slot - 1] || ''));
    setRandomizeColors(mode, !!b.randomize_colors);
    setRandomizePositions(mode, !!b.randomize_positions);
    setKeptPositions(mode, (b.positions && typeof b.positions === 'object') ? b.positions : null);
    TONE_KEYS.forEach(k => setToneVal(mode, k, b[k]));
    setPatVal(mode, 'opacity', b.pat_opacity != null ? b.pat_opacity : 100);
    setPatVal(mode, 'bg', b.pat_bg || 'solid');
    setPatVal(mode, 'bg_angle', b.pat_bg_angle != null ? b.pat_bg_angle : 135);
    setSelectedOverlay(mode, b.overlay || '');
    setSelectedScope(mode, b.overlay_scope || 'all');
    // setSelectedOverlay configured the slider bounds; now seed the
    // saved values within those bounds ('' → overlay default).
    setNoiseSize(mode, b.overlay_size != null ? b.overlay_size : '');
    setNoiseIntensity(mode, b.overlay_intensity != null ? b.overlay_intensity : '');
    // Base the Shade-lightness nudge on the palette as saved, read
    // AFTER the tone sliders land so `at` is the value it was saved at.
    captureShadeBase(mode);
  }
  function setModes (raw) {
    const t = parseModes(raw);
    MODES.forEach(mode => writeMode(mode, t[mode]));
  }
  // Compact a modes object/JSON to the storage shape (non-default
  // keys only) — used when a trigger is applied from block data.
  function compactModes (raw) {
    const t = parseModes(raw);
    const out = {};
    MODES.forEach(mode => {
      const b = (t[mode] && typeof t[mode] === 'object') ? t[mode] : {};
      const keep = {};
      const cols = (Array.isArray(b.colors) ? b.colors : []).slice(0, SLOTS.length).map(c => (typeof c === 'string' && /^#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$/.test(c.trim())) ? c.trim() : '');
      while (cols.length && !cols[cols.length - 1]) cols.pop();
      if (cols.some(Boolean)) keep.colors = cols;
      if (b.randomize_colors) keep.randomize_colors = true;
      if (b.randomize_positions) keep.randomize_positions = true;
      if (b.positions && typeof b.positions === 'object' && Object.keys(b.positions).length) {
        keep.positions = b.positions;
      }
      TONE_KEYS.forEach(k => {
        const n = parseInt(b[k], 10);
        if (isFinite(n) && n !== toneDefault(k, mode)) keep[k] = Math.max(0, Math.min(toneMax(k), n));
      });
      const po = parseInt(b.pat_opacity, 10);
      if (isFinite(po) && po !== 100) keep.pat_opacity = Math.max(0, Math.min(100, po));
      if (b.pat_bg === 'gradient') keep.pat_bg = 'gradient';
      const pa = parseInt(b.pat_bg_angle, 10);
      if (isFinite(pa) && pa !== 135) keep.pat_bg_angle = Math.max(0, Math.min(355, pa));
      if (b.overlay) {
        keep.overlay = String(b.overlay);
        if (b.overlay_scope === 'bg') keep.overlay_scope = 'bg';
        if (b.overlay_size != null && b.overlay_size !== '' && isFinite(parseFloat(b.overlay_size))) keep.overlay_size = parseFloat(b.overlay_size);
        if (b.overlay_intensity != null && b.overlay_intensity !== '' && isFinite(parseFloat(b.overlay_intensity))) keep.overlay_intensity = parseFloat(b.overlay_intensity);
      }
      if (Object.keys(keep).length) out[mode] = keep;
    });
    return Object.keys(out).length ? JSON.stringify(out) : '';
  }
  // Resolve a config's per-mode block for seeding a trigger: the
  // `modes` object when present (with a transitional top-level
  // `randomize_positions` folded into any mode that doesn't set it),
  // else the legacy flat fields expanded into both modes, else null.
  function modesFromConfig (cfg) {
    cfg = cfg || {};
    if (cfg.modes && typeof cfg.modes === 'object') {
      const out = {};
      MODES.forEach(mode => {
        const b = Object.assign({}, (cfg.modes[mode] && typeof cfg.modes[mode] === 'object') ? cfg.modes[mode] : {});
        if ((cfg.randomize_positions || cfg.randomize) && b.randomize_positions == null) b.randomize_positions = true;
        out[mode] = b;
      });
      return out;
    }
    if (cfg.overlay || (cfg.colors || []).some(Boolean) || cfg.randomize_colors
        || cfg.randomize_positions || cfg.randomize || cfg.tone) {
      return legacyToModes(cfg);
    }
    return null;
  }
  // Legacy flat block / trigger data (single palette + overlay +
  // tone) → a modes object with both modes populated. Lets container
  // blocks and hero configs saved before the light/dark split open
  // in the picker unchanged.
  function legacyToModes (d) {
    d = d || {};
    const tone = (d.tone && typeof d.tone === 'object') ? d.tone : {};
    const base = {
      colors: d.colors || [], randomize_colors: !!(d.randomize_colors || d.randomize),
      randomize_positions: !!(d.randomize_positions || d.randomize),
      overlay: d.overlay || '', overlay_scope: d.overlay_scope || '',
      overlay_size: d.overlay_size, overlay_intensity: d.overlay_intensity,
    };
    const out = {};
    MODES.forEach(mode => {
      const t = (tone[mode] && typeof tone[mode] === 'object') ? tone[mode] : {};
      out[mode] = Object.assign({}, base, { sat: t.sat, bright: t.bright, fill: t.fill });
    });
    return out;
  }

  // ── Tab switching ──────────────────────────────────────────────
  function setActiveTab (key) {
    $$('[data-dynbg-modal-tab]').forEach(t => {
      const on = t.dataset.dynbgModalTab === key;
      t.classList.toggle('is-active', on);
      t.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    $$('[data-dynbg-modal-tab-wrap]').forEach(w => {
      w.classList.toggle('is-active', w.dataset.dynbgModalTabWrap === key);
    });
    $$('[data-dynbg-modal-panel]').forEach(p => {
      p.classList.toggle('is-active', p.dataset.dynbgModalPanel === key);
    });
  }


  Object.assign(dyn, {
    previewShadeSeed, previewRandSeed, captureShadeBase, applyShade, patterns, patternInkCount,
    patternUsesWeight, previewPatternLayers, previewRandomPositions, getKeptPositions,
    setKeptPositions, previewRandPositions, shuffleSamplePalette, shuffleSampleLayout,
    rollColors, seedColorsFromSample, saturateHex, updatePreview, setSelectedScope,
    setNoiseSize, setNoiseIntensity, activeOverlayDefaults, setRandomizeColors,
    getRandomizeColors, setRandomizePositions, getRandomizePositions, markChipUnset, setColor,
    getColors, getModesStr, parseModes, setModes, compactModes, modesFromConfig, legacyToModes,
    setActiveTab,
  });
})();

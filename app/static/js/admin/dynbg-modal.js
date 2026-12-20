// SPDX-License-Identifier: AGPL-3.0-or-later
// Dynamic-background picker, part 3 of 3: painting trigger chips, wiring
// the modal, opening it from a trigger, and the window.dynbg* helpers.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
(function dynbgPickerHandler () {
  const dyn = window.tspAdmin.dynbg;
  const {
    previewShadeSeed, previewRandSeed, RND_LIGHT_DEFAULTS, SLOTS, knobVarNames, knobVarParts,
    compactModes, parseModes, entryByKey, MODES, overlayNameByKey, getModal, getModesStr,
    getAnimateOff, getKnobs, $, updatePreview, m$, getColors, seedColorsFromSample,
    captureShadeBase, syncColorSlotsVisibility, getKeptPositions, selectedKey, setKeptPositions,
    previewRandPositions, shuffleSamplePalette, shuffleSampleLayout, rollColors,
    previewRandomPositions, syncPosRowActions, m$$, markChipUnset, setColor,
    activeOverlayDefaults, setNoiseSize, setNoiseIntensity, setSelectedScope, toneSliders,
    applyShade, syncToneOuts, syncPatOuts, setSelectedKey, capFor, setRandomizeColors,
    setRandomizePositions, setSelectedOverlay, $$, setActiveTab, resetKnobs, setAnimateOff,
    setModes, saturateHex, legacyToModes, modesFromConfig, renderKeyFor, CONFIG_VERSION,
    patterns, previewPatternLayers,
  } = dyn;

  // The trigger currently bound to the modal. Reset on close.
  let activeTrigger = null;
  // Modal-internal listeners (Save / Clear / X / backdrop / cards /
  // tabs / colours) bind on first open so the modal element is
  // guaranteed to be in the DOM by then.
  let wired = false;

  // Paint a trigger chip's thumbnail from a saved config, so the chip
  // shows the background the block actually has rather than the
  // catalogue card's random sample. Stamps the light-mode palette and
  // the preset's knob vars on the thumb; for the pattern preset it also
  // rebuilds the layers for the chosen motif and shrinks the tile so a
  // few repeats fit a 64px chip. Used by every trigger renderer.
  function decorateThumb (thumbEl, key, modesObj, knobsObj) {
    if (!thumbEl || !key) return;
    const light = (modesObj && modesObj.light && typeof modesObj.light === 'object') ? modesObj.light : {};
    ['--fe-dynbg-pat-opacity', '--fe-dynbg-pat-bg2', '--fe-dynbg-pat-bg-angle'].forEach(v => thumbEl.style.removeProperty(v));
    if (key === 'pattern-tile') {
      if (light.pat_opacity != null && light.pat_opacity !== 100) thumbEl.style.setProperty('--fe-dynbg-pat-opacity', String(light.pat_opacity / 100));
      if (light.pat_bg === 'gradient') thumbEl.style.setProperty('--fe-dynbg-pat-bg2', 'var(--fe-dynbg-c6, var(--fe-dynbg-c5, #e2e8f0))');
      if (light.pat_bg_angle != null && light.pat_bg_angle !== 135) thumbEl.style.setProperty('--fe-dynbg-pat-bg-angle', light.pat_bg_angle + 'deg');
    }
    // Randomised colours get a sample palette (as the previews do) so
    // the chip shows *a* real rendering rather than brand fallbacks.
    const cols = light.randomize_colors
      ? previewShadeSeed(previewRandSeed(), light.rnd_light != null ? light.rnd_light : RND_LIGHT_DEFAULTS.light)
      : (Array.isArray(light.colors) ? light.colors : []);
    SLOTS.forEach(i => {
      if (cols[i - 1]) thumbEl.style.setProperty('--fe-dynbg-c' + i, cols[i - 1]);
      else thumbEl.style.removeProperty('--fe-dynbg-c' + i);
    });
    knobVarNames(key).forEach(v => thumbEl.style.removeProperty(v));
    knobVarParts(key, knobsObj || {}).forEach(decl => {
      const i = decl.indexOf(':');
      if (i > 0) thumbEl.style.setProperty(decl.slice(0, i).trim(), decl.slice(i + 1).replace(/;$/, '').trim());
    });
    thumbEl.style.removeProperty('--fe-dynbg-pat-scale');
    if (key !== 'pattern-tile') return;
    const rec = thumbEl.querySelector('.fe-dynbg');
    if (!rec) return;
    const kn = knobsObj || {};
    const token = (thumbEl.__dynbgThumbToken = (thumbEl.__dynbgThumbToken || 0) + 1);
    // Chip-fit: show roughly two repeats of the tile whatever its native
    // size, so the motif is recognisable at 64x44. This is a scale, and
    // scale now lives inside the mask image, so the tile is resolved
    // first (a 'random' pick isn't known until then) and the layers are
    // rebuilt at the fitting scale — two string builds, no network.
    const wgt = kn.weight != null ? kn.weight : 2;
    window.dynbgPatternLayers(kn.pattern || 'random', wgt, 1)
      .then(probe => {
        const fit = probe.w ? Math.min(1, 26 / Math.max(probe.w, probe.h)) : 1;
        return fit === 1 ? probe
          : window.dynbgPatternLayers(probe.key || kn.pattern || 'random', wgt, fit);
      })
      .then(pat => {
      if (thumbEl.__dynbgThumbToken !== token || !rec.isConnected) return;  // superseded
      rec.innerHTML = '';
      if (pat.w) {
        rec.style.setProperty('--fe-dynbg-pat-w', pat.w + 'px');
        rec.style.setProperty('--fe-dynbg-pat-h', pat.h + 'px');
      }
      pat.urls.forEach((u, i) => {
        const sp = document.createElement('span');
        sp.className = 'fe-dynbg-pattern';
        sp.style.setProperty('--_db-pat-url', "url('" + u + "')");
        sp.style.setProperty('--_db-pat-ink', 'var(--_db-ink' + (i + 1) + ')');
        rec.appendChild(sp);
      });
    });
  }

  // ── Trigger sync ───────────────────────────────────────────────
  function applyToTrigger (trigger, payload) {
    if (!trigger) return;
    const key       = payload.key       || '';
    const animateOff      = payload.animateOff ? '1' : '';
    // Per-preset knobs as a JSON string ('' when none). Accept either a
    // pre-serialised string or an object.
    let knobsStr = '';
    if (payload.knobs) {
      if (typeof payload.knobs === 'string') knobsStr = payload.knobs;
      else if (typeof payload.knobs === 'object' && Object.keys(payload.knobs).length) {
        knobsStr = JSON.stringify(payload.knobs);
      }
    }
    // Per-mode block (object or JSON) → compact storage JSON ('' when
    // nothing is configured in either mode).
    const modesStr = compactModes(payload.modes);
    const modesObj = parseModes(modesStr);
    const inputBy = (camel) => {
      const sel = trigger.dataset[camel];
      return sel ? document.querySelector(sel) : null;
    };
    const baseInput      = inputBy('dynbgTriggerInput');
    const modesIn        = inputBy('dynbgTriggerModesInput');
    const animateOffIn   = inputBy('dynbgTriggerAnimateOffInput');
    const knobsIn        = inputBy('dynbgTriggerKnobsInput');
    if (baseInput)      baseInput.value      = key;
    if (modesIn)        modesIn.value        = modesStr;
    if (animateOffIn)   animateOffIn.value   = animateOff;
    if (knobsIn)        knobsIn.value        = knobsStr;
    trigger.dataset.dynbgCurrent = key;
    trigger.dataset.dynbgModes = modesStr;
    trigger.dataset.dynbgAnimateOff = animateOff;
    trigger.dataset.dynbgKnobs = knobsStr;
    paintTrigger(trigger, key, modesObj, knobsStr, !!animateOff);
    // Notify consumers (block editor uses change events to mark the
    // form dirty / re-serialise the block JSON). Fire on every input
    // we touched so listeners pick up the consolidated change.
    [baseInput, modesIn, animateOffIn, knobsIn].forEach(el => {
      if (el) el.dispatchEvent(new Event('change', { bubbles: true }));
    });
  }

  // Paint a trigger's VISIBLE parts — name, status line, thumbnail —
  // from a resolved config. Split out of applyToTrigger so a
  // server-rendered trigger can be hydrated on load without touching
  // its hidden inputs or firing change events (see hydrateTriggers).
  function paintTrigger (trigger, key, modesObj, knobsStr, animateOff) {
    const entry = entryByKey(key);
    const nameEl = trigger.querySelector('[data-dynbg-trigger-name]');
    const statusEl = trigger.querySelector('[data-dynbg-trigger-status]');
    const thumbEl = trigger.querySelector('[data-dynbg-trigger-thumb]');
    if (nameEl) nameEl.textContent = entry ? entry.name : 'Choose…';
    if (statusEl) {
      let bits = [];
      if (entry) bits.push('Click to change or clear');
      else bits.push('No dynamic background — click to add');
      const extras = [];
      // One summary per mode, e.g. "light: random colours / Linen
      // overlay / 70% sat" — only modes with something configured.
      MODES.forEach(mode => {
        const b = modesObj[mode] || {};
        const mb = [];
        if (b.randomize_colors) mb.push('random colours');
        else if (Array.isArray(b.colors) && b.colors.filter(Boolean).length) {
          const n = b.colors.filter(Boolean).length;
          mb.push(n + ' colour' + (n === 1 ? '' : 's'));
        }
        if (b.randomize_positions) mb.push('random positions');
        else if (b.positions && Object.keys(b.positions).length) mb.push('kept layout');
        if (b.overlay) mb.push(overlayNameByKey(b.overlay) + ' overlay');
        if (b.sat != null) mb.push(b.sat + '% sat');
        if (b.bright != null) mb.push(b.bright + '% bright');
        // Present only when it differs from THIS mode's default (the
        // blob is the storage shape), so the chip stays quiet on the
        // dark-mode limiter everyone gets.
        if (b.rnd_light != null) mb.push(b.rnd_light + '% shade');
        if (b.fill != null) mb.push(b.fill + '% fill');
        if (b.pat_opacity != null) mb.push(b.pat_opacity + '% opacity');
        if (b.pat_bg === 'gradient') mb.push('gradient');
        if (mb.length) extras.push(mode + ': ' + mb.join(' / '));
      });
      if (animateOff) extras.push('static');
      if (extras.length) bits.push('· ' + extras.join(', '));
      statusEl.textContent = bits.join(' ');
    }
    if (thumbEl) {
      thumbEl.innerHTML = entry
        ? entry.thumbHtml
        : '<span class="fe-dynbg-trigger-thumb-none" aria-hidden="true">∅</span>';
      let knobsObj = {};
      try { knobsObj = knobsStr ? JSON.parse(knobsStr) : {}; } catch (_) { knobsObj = {}; }
      decorateThumb(thumbEl, key, modesObj, knobsObj);
    }
  }

  // Hydrate every server-rendered trigger on the page.
  //
  // The Jinja macro (_dynbg_picker.html) can only emit the preset's
  // BARE recipe — it has no palette maths, no motif resolution and no
  // access to the catalogue's sample thumbnails — so a trigger rendered
  // by a normal page load showed a washed-out brand-default chip (and,
  // for a randomised palette, nothing at all) until the admin opened
  // the picker once. The chips the page builder draws in JS
  // (block_editor/) have always gone through decorateThumb and
  // therefore looked right, which is exactly the mismatch this closes:
  // same painter, same result, wherever the trigger came from.
  //
  // Deliberately does NOT write the hidden inputs or fire change
  // events — this is a repaint of what the server already rendered, and
  // a stray `change` here would mark every form on the page dirty.
  function hydrateTriggers (root) {
    const scope = root && root.querySelectorAll ? root : document;
    scope.querySelectorAll('[data-dynbg-trigger]').forEach(trigger => {
      const key = trigger.dataset.dynbgCurrent || '';
      if (!key) return;
      paintTrigger(trigger, key,
                   parseModes(trigger.dataset.dynbgModes || ''),
                   trigger.dataset.dynbgKnobs || '',
                   trigger.dataset.dynbgAnimateOff === '1');
    });
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => hydrateTriggers());
  } else {
    hydrateTriggers();
  }

  function closeSelf () {
    const modal = getModal();
    if (!modal) return;
    modal.classList.remove('open');
    modal.setAttribute('aria-hidden', 'true');
    document.body.style.overflow = '';
    activeTrigger = null;
  }

  function wireModalOnce () {
    if (wired) return;
    const modal = getModal();
    if (!modal) return;
    wired = true;
    const saveBtn = modal.querySelector('#dynbg-picker-modal-save');
    const clearBtn = modal.querySelector('#dynbg-picker-modal-clear');
    if (saveBtn) saveBtn.addEventListener('click', () => {
      const baseCard = modal.querySelector('[data-dynbg-modal-card].active');
      const key = baseCard ? baseCard.dataset.dynbgKey || '' : '';
      applyToTrigger(activeTrigger, {
        key,
        modes: getModesStr(),
        animateOff: !!getAnimateOff(),
        knobs: getKnobs(key),
      });
      closeSelf();
    });
    if (clearBtn) clearBtn.addEventListener('click', () => {
      applyToTrigger(activeTrigger, {
        key: '', modes: '', animateOff: false, knobs: {},
      });
      closeSelf();
    });
    // Shared toggles repaint the live preview.
    const animEl = $('#dynbg-picker-modal-animate-off');
    if (animEl) animEl.addEventListener('change', updatePreview);
    // Per-mode column wiring.
    MODES.forEach(mode => {
      const rc = m$(mode, '[data-dynbg-mode-randomize-colors]');
      if (rc) rc.addEventListener('change', () => {
        if (rc.checked) {
          // Re-roll the sample palette each time random colours is
          // switched ON so the admin sees a fresh shuffle; the slot
          // inputs hide while it's on.
          dyn._previewRandSeed = null;
        } else if (!getColors(mode).some(Boolean)) {
          // Switched OFF with nothing in the slots: seed them with the
          // palette the preview was just showing, so the admin starts
          // mixing from the colours they liked rather than from blank /
          // brand defaults. Seeded AS DISPLAYED (sample re-saturated by
          // this mode's Saturation) so the preview doesn't shift —
          // saturateHex sets an absolute saturation, so re-applying it
          // to these values is a no-op.
          //
          // Slots that ALREADY hold colours are left alone: ticking a
          // randomise box and unticking it is not an instruction to
          // throw away a hand-picked palette. Use "Roll colours" to
          // overwrite them deliberately.
          seedColorsFromSample(mode);
        } else {
          captureShadeBase(mode);
        }
        syncColorSlotsVisibility(mode);
        updatePreview();
      });
      const rp = m$(mode, '[data-dynbg-mode-randomize-positions]');
      if (rp) rp.addEventListener('change', () => {
        if (rp.checked) dyn._previewRandPositions = null;
        // Switching randomise OFF leaves the preview on the layout it
        // was just showing, so the admin keeps the one they liked
        // rather than snapping back to the preset's default.
        else if (!getKeptPositions(mode) && selectedKey()) {
          setKeptPositions(mode, previewRandPositions(selectedKey()));
        }
        syncColorSlotsVisibility(mode);
        updatePreview();
      });
      const colShuffle = m$(mode, '[data-dynbg-mode-colors-shuffle]');
      if (colShuffle) colShuffle.addEventListener('click', () => shuffleSamplePalette());
      const posShuffle = m$(mode, '[data-dynbg-mode-pos-shuffle]');
      if (posShuffle) posShuffle.addEventListener('click', () => shuffleSampleLayout());
      // "Roll colours" lives inside the Colours fieldset (on screen only
      // while this column is NOT randomising colours), so the admin can
      // audition palettes and keep the one they like as fixed slots.
      const roll = m$(mode, '[data-dynbg-mode-roll]');
      if (roll) roll.addEventListener('click', () => rollColors(mode));
      // Roll / reset a KEPT layout. Rolling writes concrete position
      // vars into this mode's config (the positional equivalent of
      // writing hexes into the colour slots), so what the preview shows
      // is what every visitor gets — not a fresh roll per page load.
      const posRoll = m$(mode, '[data-dynbg-mode-pos-roll]');
      if (posRoll) posRoll.addEventListener('click', () => {
        const key = selectedKey();
        if (!key) return;
        setKeptPositions(mode, previewRandomPositions(key));
        syncPosRowActions(mode);
        updatePreview();
      });
      const posReset = m$(mode, '[data-dynbg-mode-pos-reset]');
      if (posReset) posReset.addEventListener('click', () => {
        setKeptPositions(mode, null);
        syncPosRowActions(mode);
        updatePreview();
      });
      m$$(mode, '[data-dynbg-mode-scope]').forEach(r => r.addEventListener('change', updatePreview));
      // Colour input pairs — text input is canonical; <input type=color>
      // syncs on change. Per-slot Clear button blanks both inputs.
      SLOTS.forEach(slot => {
        const colorEl = m$(mode, '[data-dynbg-mode-color="' + slot + '"]');
        const textEl  = m$(mode, '[data-dynbg-mode-color-text="' + slot + '"]');
        const clearEl = m$(mode, '[data-dynbg-mode-color-clear="' + slot + '"]');
        if (colorEl) colorEl.addEventListener('input', () => {
          if (textEl) textEl.value = colorEl.value;
          markChipUnset(mode, slot, false);
          captureShadeBase(mode);
          updatePreview();
        });
        if (textEl) textEl.addEventListener('input', () => {
          const m = textEl.value.match(/^#([0-9a-fA-F]{6})$/);
          if (m && colorEl) colorEl.value = textEl.value;
          markChipUnset(mode, slot, !m);
          captureShadeBase(mode);
          updatePreview();
        });
        if (clearEl) clearEl.addEventListener('click', () => {
          setColor(mode, slot, '');
          captureShadeBase(mode);
          updatePreview();
        });
      });
      // Overlay Size / Intensity live readout + reset.
      const sizeEl = m$(mode, '[data-dynbg-mode-ovsize]');
      const sizeOut = m$(mode, '[data-dynbg-mode-ovsize-out]');
      if (sizeEl && sizeOut) sizeEl.addEventListener('input', () => { sizeOut.textContent = sizeEl.value; updatePreview(); });
      const intEl = m$(mode, '[data-dynbg-mode-ovint]');
      const intOut = m$(mode, '[data-dynbg-mode-ovint-out]');
      if (intEl && intOut) intEl.addEventListener('input', () => { intOut.textContent = parseFloat(intEl.value).toFixed(3); updatePreview(); });
      const ovReset = m$(mode, '[data-dynbg-mode-ovreset]');
      if (ovReset) ovReset.addEventListener('click', () => {
        const def = activeOverlayDefaults(mode);
        setNoiseSize(mode, def.size); setNoiseIntensity(mode, def.intensity);
        setSelectedScope(mode, 'all');
        updatePreview();
      });
      // Tone sliders — live numeric readout + repaint. `rnd_light` has
      // a twin in the other fieldset (see toneSliders) and, while the
      // column isn't randomising, drives the chips themselves.
      m$$(mode, '[data-dynbg-mode-tone]').forEach(el => {
        el.addEventListener('input', () => {
          const key = el.dataset.dynbgModeTone;
          toneSliders(mode, key).forEach(t => { if (t !== el) t.value = el.value; });
          if (key === 'rnd_light') applyShade(mode);
          syncToneOuts();
          updatePreview();
        });
      });
      // Pattern settings (opacity / backdrop / direction).
      m$$(mode, '[data-dynbg-mode-pat]').forEach(el => {
        el.addEventListener(el.tagName === 'SELECT' ? 'change' : 'input', () => { syncPatOuts(mode); updatePreview(); });
      });
    });
    // Card click -> mark active immediately on whichever grid the
    // click landed in. Delegated on the modal so we don't need to
    // re-bind if the catalogs ever change.
    //
    // A MANUAL background pick (vs the open-handler's programmatic
    // seed) defaults the randomize toggles ON for the dimensions that
    // apply to the chosen preset — admins asked for new backgrounds to
    // start randomised. We only flip a toggle ON (never off) and only
    // when switching to a DIFFERENT key, so re-clicking the current
    // card or opening a saved config never clobbers an explicit choice.
    modal.addEventListener('click', e => {
      const baseCard = e.target.closest('[data-dynbg-modal-card]');
      if (baseCard) {
        const newKey = baseCard.dataset.dynbgKey || '';
        const changed = newKey !== selectedKey();
        setSelectedKey(newKey);
        if (changed && newKey) {
          const cap = capFor(newKey);
          // Only auto-randomise presets that opt in (randomize_default).
          // The pattern presets (dots/lines) opt OUT — their point is a
          // deliberate fg/bg colour pair, which a random palette would
          // immediately override (the very bug this refactor fixes).
          MODES.forEach(mode => {
            if (cap.randomize_default) {
              if ((cap.colors || 0) >= 1) setRandomizeColors(mode, true);
              if (cap.randomize_positions) setRandomizePositions(mode, true);
            } else {
              setRandomizeColors(mode, false);
              setRandomizePositions(mode, false);
            }
          });
          updatePreview();
        }
      }
      const overlayCard = e.target.closest('[data-dynbg-mode-overlay-card]');
      if (overlayCard) {
        const col = overlayCard.closest('[data-dynbg-mode]');
        if (col) setSelectedOverlay(col.dataset.dynbgMode, overlayCard.dataset.dynbgOverlayKey || '', true);
      }
    });
    // Tab switching — the whole wrapper half is the click target,
    // except the help chip (which opens its tooltip instead).
    $$('[data-dynbg-modal-tab-wrap]').forEach(w => {
      w.addEventListener('click', e => {
        if (e.target.closest('.heading-help')) return;
        setActiveTab(w.dataset.dynbgModalTabWrap);
      });
    });
    // Per-preset knobs reset → spec defaults.
    const knobsReset = $('#dynbg-picker-modal-knobs-reset');
    if (knobsReset) knobsReset.addEventListener('click', () => resetKnobs(selectedKey()));
    // Close affordances — backdrop + X.
    modal.querySelectorAll('[data-close]').forEach(el => {
      el.addEventListener('click', closeSelf);
    });
  }

  // Trigger -> open. Delegated so triggers added later in the page
  // lifecycle (e.g. by the block editor) still pair up automatically.
  document.addEventListener('click', e => {
    const trigger = e.target.closest('[data-dynbg-trigger]');
    if (!trigger) return;
    const modal = getModal();
    if (!modal) return;  // template missing the global modal — no-op
    e.preventDefault();
    wireModalOnce();
    activeTrigger = trigger;
    // Seed the per-preset knob values BEFORE setSelectedKey so its
    // renderKnobs() call builds the sliders at the saved values. Parsed
    // from the trigger's `data-dynbg-knobs` JSON blob.
    try {
      const raw = trigger.dataset.dynbgKnobs || '';
      dyn._pendingKnobs = raw ? JSON.parse(raw) : null;
      if (dyn._pendingKnobs && typeof dyn._pendingKnobs !== 'object') dyn._pendingKnobs = null;
    } catch (_) { dyn._pendingKnobs = null; }
    setSelectedKey(trigger.dataset.dynbgCurrent || '');
    setAnimateOff(trigger.dataset.dynbgAnimateOff === '1');
    dyn._previewRandSeed = null;       // fresh sample palette / layout per open
    dyn._previewRandPositions = null;
    setModes(trigger.dataset.dynbgModes || '');
    setActiveTab('background');
    updatePreview();
    modal.classList.add('open');
    modal.setAttribute('aria-hidden', 'false');
    document.body.style.overflow = 'hidden';
  });

  // Esc closes whichever modal is currently open.
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape') return;
    const modal = getModal();
    if (modal && modal.classList.contains('open')) {
      e.preventDefault();
      closeSelf();
    }
  });

  // Surface `applyToTrigger` so consumers that don't go through the
  // picker modal (e.g. the per-page hero edit modal repopulating
  // its trigger from a block's persisted data on open) can update
  // a trigger's hidden inputs + visual state without duplicating
  // the lookup logic for the catalog entry + thumbnail HTML.
  window.applyDynbgTrigger = applyToTrigger;
  // Same for the saturation port so out-of-modal live previews (hero
  // modal) retune colours exactly like the picker preview + server.
  window.dynbgSaturateHex = saturateHex;
  // Legacy flat data → per-mode object, for consumers seeding a
  // trigger from pre-split block data.
  window.dynbgLegacyToModes = legacyToModes;
  window.dynbgModesFromConfig = modesFromConfig;
  window.dynbgDecorateThumb = decorateThumb;
  // Repaint server-rendered trigger chips inside a subtree that arrived
  // after load (an AJAX-loaded settings pane, say).
  window.dynbgHydrateTriggers = hydrateTriggers;
  // Classic-recipe fallback for consumers that build their own triggers
  // (the page builder's block editor) — keeps their chip showing the
  // same recipe the public page renders.
  window.dynbgRenderKey = renderKeyFor;
  window.dynbgConfigVersion = CONFIG_VERSION;
  // Per-preset knob CSS vars, for previews rendered outside this modal.
  window.dynbgKnobVars = knobVarParts;
  window.dynbgKnobVarNames = knobVarNames;
  // Pattern-tile layers for a SAVED config (hero modal preview). The
  // catalogue is lazy-loaded, so this resolves once it's available.
  // A 'random' choice is resolved fresh here, matching what a page
  // render would do.
  // Catalogue entry for a motif key (null while the library is still
  // loading, or for 'random'), so callers can size against its tile.
  window.dynbgPatternEntry = function (patternKey) {
    const lib = dyn._patterns || [];
    return lib.find(p => p.key === patternKey) || null;
  };
  window.dynbgPatternLayers = function (patternKey, weight, scale) {
    const build = () => {
      const lib = patterns();
      let entry = lib.find(p => p.key === patternKey) || null;
      if (!entry && lib.length) entry = lib[Math.floor(Math.random() * lib.length)];
      if (!entry) return { urls: [], w: 0, h: 0 };
      return previewPatternLayers(entry.key, weight, scale);
    };
    if (dyn._patterns) return Promise.resolve(build());
    patterns();  // kicks off the fetch
    return (dyn._patternsLoading || Promise.resolve()).then(build);
  };
})();

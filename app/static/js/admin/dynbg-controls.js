// SPDX-License-Identifier: AGPL-3.0-or-later
// Dynamic-background picker, part 1 of 3: the modal's lookups, the
// preset grid, per-preset knobs, tone, texture and overlay controls.
// The parts share their helpers and state through window.tspAdmin.dynbg.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).

// ── Dynamic-background picker (shared admin modal) ─────────────────
//
// One global modal lives in base.html (`#dynbg-picker-modal`). Any
// admin form that wants a dynbg control drops in the
// `dynbg_trigger(...)` macro, which renders a hidden input + a
// trigger button. The handler below pairs trigger clicks with the
// modal: it copies the trigger's current selection into the modal's
// radios on open, then writes the chosen key back to the trigger's
// hidden input on Save (and updates the trigger's preview thumbnail
// + name so the form reflects the new state without a reload).
//
// One trigger is "active" at a time — the handler stashes a ref to
// the trigger in modal-scoped state on open and consumes it on Save
// / Clear / Cancel. Multiple triggers on the same page work without
// any extra wiring; each trigger carries `data-dynbg-trigger-input`
// pointing at its own hidden input, so the modal always knows which
// field to update.
(function dynbgPickerHandler () {
  const dyn = window.tspAdmin.dynbg = {};
  // Defined in a file that loads after this one: looked up when called.
  const updatePreview = (...args) => dyn.updatePreview(...args);
  const patternInkCount = (...args) => dyn.patternInkCount(...args);
  const patternUsesWeight = (...args) => dyn.patternUsesWeight(...args);
  const getRandomizeColors = (...args) => dyn.getRandomizeColors(...args);
  const getRandomizePositions = (...args) => dyn.getRandomizePositions(...args);
  const getKeptPositions = (...args) => dyn.getKeptPositions(...args);
  const saturateHex = (...args) => dyn.saturateHex(...args);
  const activeOverlayDefaults = (...args) => dyn.activeOverlayDefaults(...args);
  const setNoiseSize = (...args) => dyn.setNoiseSize(...args);
  const setNoiseIntensity = (...args) => dyn.setNoiseIntensity(...args);

  // Lazy DOM lookup. The modal markup lives near the bottom of
  // <body> — AFTER the admin <script> tags — so caching at
  // script-load time would resolve to null. Every reference is
  // re-fetched inside the click handlers so the IIFE is order-
  // independent.
  function getModal () { return document.getElementById('dynbg-picker-modal'); }
  function $$  (sel)  { const m = getModal(); return m ? m.querySelectorAll(sel) : []; }
  function $   (sel)  { const m = getModal(); return m ? m.querySelector(sel) : null; }

  // ── Background grid ────────────────────────────────────────────
  // Knob values pending for the NEXT setSelectedKey render — set by the
  // open handler from the trigger's saved knobs, consumed once so a
  // later manual card click rebuilds knobs at their defaults.
  dyn._pendingKnobs = null;
  function setSelectedKey (key) {
    $$('[data-dynbg-modal-card]').forEach(card => {
      const isMatch = (card.dataset.dynbgKey || '') === (key || '');
      card.classList.toggle('active', isMatch);
      const radio = card.querySelector('input[type="radio"]');
      if (radio) radio.checked = isMatch;
    });
    // Show the Freeze-movement toggle only when the active preset
    // actually animates. Static presets (dotted-grid, diagonal-lines)
    // hide the row entirely.
    syncAnimRowVisibility(key || '');
    // Per-preset capability gate: hide controls that don't apply, and
    // (re)build this preset's knob sliders.
    syncOptionVisibility(key || '');
    renderKnobs(key || '', dyn._pendingKnobs);
    dyn._pendingKnobs = null;
    updatePreview();
  }
  // Currently-selected base preset key (the active card, '' for None).
  function selectedKey () {
    const c = $('[data-dynbg-modal-card].active');
    return c ? (c.dataset.dynbgKey || '') : '';
  }
  // ── Per-mode column helpers ────────────────────────────────────
  // Everything colour / tone / texture related lives twice in the
  // Options tab — once per mode column (`[data-dynbg-mode="light"]` /
  // `"dark"`). These helpers scope a lookup to one column.
  const MODES = ['light', 'dark'];
  // Palette width, mirroring dynbg.MAX_COLOR_SLOTS. Most presets show
  // 1-3; the pattern preset uses all five (three inks + backdrop pair).
  const SLOTS = [1, 2, 3, 4, 5, 6];
  // The `*-classic` catalog entries are the pre-rework recipes kept
  // under their own keys (see the classic entries in
  // app/dynbg/catalog.py). They render the same inner shape as the preset they
  // mirror, so anything keyed off the SHAPE — random positions, the
  // knob-row legend — resolves through the family, while anything keyed
  // off the ENTRY (caps, catalog lookups, saved values) keeps the real
  // key. Mirrors the same suffix strip in dynbg.random_positions.
  function presetFamily (key) {
    return String(key || '').replace(/-classic$/, '');
  }
  function modeCol (mode) { return $('[data-dynbg-mode="' + mode + '"]'); }
  function m$ (mode, sel) { const c = modeCol(mode); return c ? c.querySelector(sel) : null; }
  function m$$ (mode, sel) { const c = modeCol(mode); return c ? c.querySelectorAll(sel) : []; }
  // Currently-selected overlay key for a mode ('' for None).
  function selectedOverlay (mode) {
    const c = m$(mode, '[data-dynbg-mode-overlay-card].active');
    return c ? (c.dataset.dynbgOverlayKey || '') : '';
  }
  // ── Classic-recipe fallback (JS twin of dynbg.render_key) ──────
  // A saved config with no version stamp and no per-mode block was
  // written before the light/dark rework, so it renders with the
  // `-classic` twin of whatever preset it names. Kept in step with the
  // Python side by construction: the twin only counts if the catalog
  // (rendered from dynbg.CATALOG) actually has a card for it.
  const CONFIG_VERSION = 2;
  function isLegacyConfig (raw) {
    if (!raw) return true;
    let o = raw;
    if (typeof o === 'string') {
      try { o = JSON.parse(o); } catch (_) { return true; }
    }
    if (!o || typeof o !== 'object') return true;
    // Accept both the config shape (`v` / `modes`) and the block-data
    // shape (`bg_dynbg_v` / `bg_dynbg_modes`) — same two facts, two
    // storage layouts.
    if (o.v || o.bg_dynbg_v) return false;
    let modes = o.modes || o.bg_dynbg_modes;
    if (typeof modes === 'string') {
      try { modes = JSON.parse(modes); } catch (_) { modes = null; }
    }
    return !(modes && typeof modes === 'object' && (modes.light || modes.dark));
  }
  function renderKeyFor (key, rawCfg) {
    key = String(key || '');
    if (!key) return '';
    const twin = key + '-classic';
    if (!document.querySelector('[data-dynbg-key="' + CSS.escape(twin) + '"]')) return key;
    return isLegacyConfig(rawCfg) ? twin : key;
  }

  function entryByKey (key) {
    if (!key) return null;
    const card = $('[data-dynbg-key="' + CSS.escape(key) + '"]');
    if (!card) return null;
    const name = card.querySelector('.fe-dynbg-picker-name');
    const thumb = card.querySelector('.fe-dynbg-picker-thumb');
    return {
      key,
      name: name ? name.textContent.trim() : key,
      thumbHtml: thumb ? thumb.innerHTML : '',
    };
  }

  // ── Per-preset capability spec + knob engine ───────────────────
  // The Options panel stamps two JSON blobs: the per-preset caps
  // (which controls apply to each background + each preset's knob
  // sliders) and the per-overlay Size/Intensity spec. Parsed once.
  let _caps = null, _ovKnobSpec = null;
  function caps () {
    if (_caps) return _caps;
    const p = $('[data-dynbg-modal-panel="options"]');
    try { _caps = p ? JSON.parse(p.dataset.dynbgPresetCaps || '{}') : {}; }
    catch (_) { _caps = {}; }
    return _caps;
  }
  function overlayKnobSpec () {
    if (_ovKnobSpec) return _ovKnobSpec;
    const p = $('[data-dynbg-modal-panel="options"]');
    try { _ovKnobSpec = p ? JSON.parse(p.dataset.dynbgOverlayKnobs || '{}') : {}; }
    catch (_) { _ovKnobSpec = {}; }
    return _ovKnobSpec;
  }
  function capFor (key) {
    return caps()[key] || { colors: 0, randomize_positions: false, animate: false, knobs: [] };
  }

  // Live per-preset knob VALUES for the active preset, keyed by knob
  // key. Rebuilt by renderKnobs() on selection; read by getKnobs().
  dyn._knobState = {};
  // Map a preset's knob VALUES onto its CSS custom properties, using the
  // same unit rules as dynbg.knobs_to_css_vars on the server (so a live
  // preview paints exactly what the saved render will). Returns an array
  // of "--var: value;" strings — shared by the picker's own preview and,
  // via window.dynbgKnobVars, by out-of-modal previews (the hero modal).
  function knobVarParts (key, values) {
    const spec = (capFor(key).knobs) || [];
    const out = [];
    spec.forEach(k => {
      if (!k.css_var) return;
      const v = values ? values[k.key] : null;
      if (v == null) return;
      // Enumerated knobs stamp whatever CSS their chosen option
      // declares (e.g. "gradient" supplies the second gradient stop).
      if (k.kind === 'select') {
        const opt = (k.options || []).find(o => o.value === v);
        if (opt && opt.css) out.push(k.css_var + ': ' + opt.css + ';');
        return;
      }
      if (isNaN(v)) return;
      if (k.unit === 'deg') out.push(k.css_var + ': ' + v + 'deg;');
      else if (k.unit === 'px') out.push(k.css_var + ': ' + v + 'px;');
      else if (k.unit === '%') out.push(k.css_var + ': ' + (v / 100) + ';');
      else out.push(k.css_var + ': ' + v + ';');
    });
    return out;
  }
  // All CSS custom properties a preset's knobs can stamp — lets a
  // consumer clear stale vars before re-applying.
  function knobVarNames (key) {
    return ((capFor(key).knobs) || []).map(k => k.css_var).filter(Boolean);
  }

  // Build a help chip matching _help_chip.html's `chip()` macro, for the
  // knob rows this file renders in JS. The Lucide `info` glyph is only
  // available server-side, so the button is cloned from a chip the
  // template already rendered into this modal; without one (shouldn't
  // happen — the tab strip has one) we fall back to the prose inline.
  function makeChip (label, html) {
    const proto = $('.heading-help .help-btn');
    if (!proto) return null;
    const wrap = document.createElement('span');
    wrap.className = 'heading-help field-help';
    const btn = proto.cloneNode(true);
    btn.setAttribute('aria-label', 'About ' + label);
    const tip = document.createElement('span');
    tip.className = 'help-tooltip';
    tip.setAttribute('role', 'tooltip');
    tip.innerHTML = html;
    wrap.appendChild(btn);
    wrap.appendChild(tip);
    return wrap;
  }
  // Rebuild the per-preset knob sliders for `key` from its spec, seeding
  // each from `values` (saved) or the spec default. Hides the fieldset
  // when the preset declares no knobs.
  function renderKnobs (key, values) {
    const row = $('#dynbg-picker-modal-knobs-row');
    const host = $('#dynbg-picker-modal-knobs');
    const legend = $('[data-dynbg-knobs-legend]');
    if (!row || !host) return;
    const spec = (capFor(key).knobs) || [];
    host.innerHTML = '';
    dyn._knobState = {};
    if (!spec.length) { row.hidden = true; return; }
    row.hidden = false;
    if (legend) legend.textContent = (key === 'dotted-grid') ? 'Dot pattern'
      : (key === 'diagonal-lines') ? 'Line pattern'
      : (presetFamily(key) === 'aurora-blobs') ? 'Motion'
      : 'Pattern';
    spec.forEach(k => {
      // Enumerated knob (motif choice, background fill) → <select>.
      if (k.kind === 'select') {
        const sv = (values && k.key in values) ? String(values[k.key]) : k.default;
        const known = (k.options || []).some(o => o.value === sv)
          || (k.groups || []).some(g => (g.options || []).some(o => o.value === sv));
        dyn._knobState[k.key] = known ? sv : k.default;
        // Knobs that declare `random_value` (the pattern motif) get the
        // same shape every other randomisable control in this modal
        // has: a checkbox for "shuffles per page load", and underneath
        // it one button that does the single useful thing for the
        // state you're in — preview another sample while randomising,
        // roll-and-keep while pinned. Burying "Random each load" as
        // entry #1 of a 330-option <select> made a pinned motif and a
        // shuffling one look identical.
        const rnd = k.random_value || '';
        const box = document.createElement('div');
        box.className = 'dynbg-modal-knob-group';
        box.dataset.dynbgKnob = k.key;
        // Every concrete (non-random) value the select offers — the
        // roll pool. Read off the spec, so no catalogue fetch needed.
        const pool = [];
        (k.options || []).forEach(o => { if (o.value !== rnd) pool.push(o.value); });
        (k.groups || []).forEach(g => (g.options || []).forEach(o => {
          if (o.value !== rnd) pool.push(o.value);
        }));
        const wrap = document.createElement('label');
        wrap.className = 'dynbg-modal-slider-row dynbg-modal-select-row';
        if (!rnd) wrap.dataset.dynbgKnob = k.key;
        const head = document.createElement('span');
        head.className = 'dynbg-modal-slider-label';
        head.textContent = k.label;
        const sel = document.createElement('select');
        const addOpt = (parent, o) => {
          // With a checkbox owning the randomise state, the "random"
          // entry would be a second, contradictable control for it.
          if (rnd && o.value === rnd) return;
          const opt = document.createElement('option');
          opt.value = o.value; opt.textContent = o.label;
          if (o.value === dyn._knobState[k.key]) opt.selected = true;
          parent.appendChild(opt);
        };
        (k.options || []).forEach(o => addOpt(sel, o));
        // Grouped options (the 330-entry pattern catalogue by tag).
        (k.groups || []).forEach(g => {
          const og = document.createElement('optgroup');
          og.label = g.label;
          (g.options || []).forEach(o => addOpt(og, o));
          sel.appendChild(og);
        });
        sel.addEventListener('change', () => {
          dyn._knobState[k.key] = sel.value;
          // A fresh "random" pick should actually re-roll, not reuse
          // whatever motif the last repaint happened to land on.
          dyn._previewPattern = null;
          syncOptionVisibility(selectedKey());
          updatePreview();
        });
        wrap.appendChild(head);
        wrap.appendChild(sel);
        if (!rnd) { host.appendChild(wrap); return; }

        const rndLabel = document.createElement('label');
        rndLabel.className = 'check dynbg-modal-randomize';
        const rndBox = document.createElement('input');
        rndBox.type = 'checkbox';
        rndBox.checked = dyn._knobState[k.key] === rnd;
        const rndText = document.createElement('span');
        const what = (k.random_label || k.label).toLowerCase();
        rndText.innerHTML = '<b>Randomize ' + what + '</b>';
        // Same treatment the template gives every other label in this
        // modal: the name on the row, the explanation one click away.
        const rndChip = makeChip('Randomize ' + what,
          'A different ' + what + ' on every page load. Off = the one chosen below, on every visit.');
        if (rndChip) rndText.appendChild(rndChip);
        else rndText.innerHTML += ' <span class="muted smaller">— a different ' + what
          + ' on every page load. Off = the one chosen below, on every visit.</span>';
        rndLabel.appendChild(rndBox);
        rndLabel.appendChild(rndText);

        const actions = document.createElement('div');
        actions.className = 'dynbg-modal-roll-row';
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'btn btn-sm dynbg-modal-roll';
        const note = document.createElement('span');
        note.className = 'muted smaller';
        actions.appendChild(btn);
        actions.appendChild(note);

        const syncRnd = () => {
          const on = dyn._knobState[k.key] === rnd;
          rndBox.checked = on;
          wrap.hidden = on;
          btn.textContent = on ? 'Shuffle sample' : 'Roll';
          note.textContent = on
            ? 'Preview another of the ones visitors will get.'
            : 'Pick one at random and keep it.';
        };
        rndBox.addEventListener('change', () => {
          if (rndBox.checked) {
            dyn._knobState[k.key] = rnd;
            dyn._previewPattern = null;
          } else {
            // Switching randomise OFF keeps whatever the preview was
            // just showing (mirrors the colour / position toggles), so
            // the admin pins the one they liked rather than snapping to
            // the top of an alphabetical list.
            dyn._knobState[k.key] = dyn._previewPattern
              || (pool.length ? pool[Math.floor(Math.random() * pool.length)] : sel.value);
            sel.value = dyn._knobState[k.key];
          }
          syncRnd();
          syncOptionVisibility(selectedKey());
          updatePreview();
        });
        btn.addEventListener('click', () => {
          if (dyn._knobState[k.key] === rnd) {
            dyn._previewPattern = null;          // re-roll the sample only
          } else if (pool.length) {
            let next = dyn._knobState[k.key];
            for (let i = 0; i < 8 && next === dyn._knobState[k.key]; i++) {
              next = pool[Math.floor(Math.random() * pool.length)];
            }
            dyn._knobState[k.key] = next;
            sel.value = next;
          }
          syncRnd();
          syncOptionVisibility(selectedKey());
          updatePreview();
        });
        syncRnd();
        box.appendChild(rndLabel);
        box.appendChild(wrap);
        box.appendChild(actions);
        host.appendChild(box);
        return;
      }
      const saved = values && (k.key in values) ? Number(values[k.key]) : null;
      const val = (saved != null && !isNaN(saved)) ? saved : k.default;
      dyn._knobState[k.key] = val;
      const label = document.createElement('label');
      label.className = 'dynbg-modal-slider-row';
      label.dataset.dynbgKnob = k.key;
      const headRow = document.createElement('span');
      headRow.className = 'dynbg-modal-slider-label';
      const out = document.createElement('output');
      out.textContent = val;
      headRow.textContent = k.label + ' ';
      headRow.appendChild(out);
      if (k.unit === 'deg') headRow.appendChild(document.createTextNode('°'));
      else if (k.unit === '%') headRow.appendChild(document.createTextNode('%'));
      else if (k.unit === 'px') headRow.appendChild(document.createTextNode('px'));
      const input = document.createElement('input');
      input.type = 'range';
      input.min = k.min; input.max = k.max; input.step = k.step; input.value = val;
      input.addEventListener('input', () => {
        const v = parseFloat(input.value);
        dyn._knobState[k.key] = v;
        out.textContent = v;
        updatePreview();
      });
      label.appendChild(headRow);
      label.appendChild(input);
      host.appendChild(label);
    });
  }
  // Current per-preset knob values, dropping any equal to the spec
  // default so the saved JSON stays minimal. Returns {} when none.
  function getKnobs (key) {
    const spec = (capFor(key).knobs) || [];
    const out = {};
    spec.forEach(k => {
      const v = dyn._knobState[k.key];
      if (v == null) return;
      if (k.kind === 'select') {
        if (v !== k.default) out[k.key] = v;
        return;
      }
      if (isNaN(v)) return;
      if (Math.abs(v - k.default) < 1e-9) return;
      out[k.key] = v;
    });
    return out;
  }
  // Reset every knob slider to its spec default + repaint.
  function resetKnobs (key) {
    renderKnobs(key, {});
    updatePreview();
  }

  // Show/hide each Options control per the active preset's caps so we
  // never show settings that don't apply. Called from setSelectedKey.
  function syncOptionVisibility (key) {
    const cap = capFor(key);
    const hasBg = !!key;
    const setHidden = (sel, hide) => { const e = $(sel); if (e) e.hidden = hide; };
    const labels = cap.color_labels || null;
    // Per-mode columns: colours + tone need a preset with colours;
    // the positions toggle only for presets with movable parts.
    // Texture overlays apply to any surface (even with no base preset).
    MODES.forEach(mode => {
      const randRow = m$(mode, '[data-dynbg-mode-randomize-row]');
      if (randRow) randRow.hidden = !hasBg || ((cap.colors || 0) < 1 && !cap.randomize_positions);
      const rcLabel = m$(mode, '[data-dynbg-mode-randomize-colors-label]');
      if (rcLabel) rcLabel.hidden = (cap.colors || 0) < 1;
      const rpLabel = m$(mode, '[data-dynbg-mode-randomize-positions-label]');
      if (rpLabel) rpLabel.hidden = !cap.randomize_positions;
      // Shade lightness shapes what the colour roller produces, so it
      // shows wherever this preset has colour slots at all — it feeds
      // "Roll colours" as well as the per-page-load shuffle.
      const rndLightRow = m$(mode, '[data-dynbg-mode-rndlight-row]');
      if (rndLightRow) rndLightRow.hidden = (cap.colors || 0) < 1;
      const colorsRow = m$(mode, '[data-dynbg-mode-colors-row]');
      if (colorsRow) colorsRow.hidden = !hasBg || (cap.colors || 0) < 1;
      SLOTS.forEach(slot => {
        const rowEl = m$(mode, '[data-dynbg-mode-color-slot="' + slot + '"]');
        // Ink slots beyond the chosen motif's layer count don't apply.
        const spare = key === 'pattern-tile' && slot <= 4 && slot > patternInkCount();
        if (rowEl) rowEl.hidden = (cap.colors || 0) < slot || spare;
        // Per-preset colour labels (e.g. "Dots" / "Background" for the
        // pattern presets) replace the generic "Colour N" heading.
        const labelEl = m$(mode, '[data-dynbg-mode-color-label="' + slot + '"]');
        if (labelEl) labelEl.textContent = (labels && labels[slot - 1]) ? labels[slot - 1] : ('Colour ' + slot);
      });
      const blurb = m$(mode, '[data-dynbg-mode-colors-blurb]');
      if (blurb) {
        blurb.textContent = labels
          ? ('Set the ' + labels[0].toLowerCase() + ' colour and the ' + labels[1].toLowerCase()
             + ' colour. Leave a slot blank to fall through to the site default.')
          : 'Leave a slot blank to fall through to the brand accent. Colour 1 is the primary glow, 2 the secondary accent, 3 the tertiary highlight.';
      }
      // Presets can opt out of tone entirely (the pattern preset's
      // colours are picked literally, so tinting them is noise).
      const toneRow = m$(mode, '[data-dynbg-mode-tone-row]');
      if (toneRow) toneRow.hidden = !hasBg || (cap.colors || 0) < 1 || cap.tone === false;
      // Colour fill only for the soft blurred-layer recipes — dots /
      // lines set their own background colour slot instead.
      const fillField = m$(mode, '[data-dynbg-mode-tone-soft]');
      if (fillField) fillField.hidden = !cap.soft;
      // Pastel wash is the classic recipes' own control — the modern
      // presets express the same idea through Saturation / Brightness.
      const pastelField = m$(mode, '[data-dynbg-mode-tone-pastel]');
      if (pastelField) pastelField.hidden = !cap.pastel;
      const patRow = m$(mode, '[data-dynbg-mode-pat-row]');
      if (patRow) patRow.hidden = key !== 'pattern-tile';
      // The backdrop pair now lives inside the (always-present) Colours
      // fieldset, so it needs the preset gate the Pattern fieldset used
      // to give it for free.
      const colorsBg = m$(mode, '[data-dynbg-mode-colors-bg]');
      if (colorsBg) colorsBg.hidden = key !== 'pattern-tile';
      syncColorSlotsVisibility(mode);
    });
    // Line weight only applies to stroked motifs.
    if (key === 'pattern-tile') {
      const wrow = $('[data-dynbg-knob="weight"]');
      if (wrow) wrow.hidden = !patternUsesWeight();
    }
  }
  // "Random colours" on → the whole Colours fieldset is irrelevant;
  // hide it. The Shuffle-preview button shows while anything in the
  // column randomises.
  function syncColorSlotsVisibility (mode) {
    const row = m$(mode, '[data-dynbg-mode-colors-row]');
    const cap = capFor(selectedKey());
    if (row) row.hidden = !selectedKey() || (cap.colors || 0) < 1 || !!getRandomizeColors(mode);
    // The sample-palette shuffle belongs to the Colours toggle and is
    // only meaningful while that toggle is on.
    const colActions = m$(mode, '[data-dynbg-mode-colors-row-actions]');
    if (colActions) {
      colActions.hidden = !selectedKey() || (cap.colors || 0) < 1 || !getRandomizeColors(mode);
    }
    // Shade lightness is one value with two homes, and only one of them
    // is ever the live control: with Colours ON it limits the generator,
    // so the copy in the Randomize fieldset is editable and the Colours
    // fieldset (its twin included) is hidden; with Colours OFF the twin
    // under the chips drives them, and this one greys out rather than
    // vanishing — it still shows the value, it just isn't where you set
    // it. Two enabled sliders for one number would be the real trap.
    const rndLightRow = m$(mode, '[data-dynbg-mode-rndlight-row]');
    if (rndLightRow) {
      const live = !!getRandomizeColors(mode);
      rndLightRow.classList.toggle('is-disabled', !live);
      const input = rndLightRow.querySelector('input[type="range"]');
      if (input) input.disabled = !live;
    }
    syncPosRowActions(mode);
  }
  // The Positions row keeps its place; only the button inside it swaps,
  // because randomising and fixing are genuinely different actions.
  // Randomising → shuffle the sample the preview shows. Fixed → roll a
  // layout and keep it (Reset appears once one is being kept).
  function syncPosRowActions (mode) {
    const row = m$(mode, '[data-dynbg-mode-pos-row-actions]');
    if (!row) return;
    const cap = capFor(selectedKey());
    const supported = !!selectedKey() && !!cap.randomize_positions;
    const randomising = !!getRandomizePositions(mode);
    const kept = !!getKeptPositions(mode);
    row.hidden = !supported;
    const show = (sel, on) => { const el = m$(mode, sel); if (el) el.hidden = !on; };
    show('[data-dynbg-mode-pos-shuffle]', supported && randomising);
    show('[data-dynbg-mode-pos-shuffle-note]', supported && randomising);
    show('[data-dynbg-mode-pos-roll]', supported && !randomising);
    show('[data-dynbg-mode-pos-reset]', supported && !randomising && kept);
    show('[data-dynbg-mode-pos-note]', supported && !randomising && kept);
  }

  // ── Animation toggle ───────────────────────────────────────────
  // Only a subset of presets actually animate (aurora-blobs /
  // only). The toggle row is `hidden` for the others so the
  // admin never sees a useless checkbox. The `data-dynbg-animated-
  // keys` attribute on the row carries the comma-separated key set
  // so this JS doesn't need its own copy of the catalog.
  function getAnimatedKeys () {
    const row = $('#dynbg-picker-modal-anim-row');
    if (!row) return [];
    return (row.dataset.dynbgAnimatedKeys || '').split(',').filter(Boolean);
  }
  function syncAnimRowVisibility (activeKey) {
    const row = $('#dynbg-picker-modal-anim-row');
    if (!row) return;
    row.hidden = !getAnimatedKeys().includes(activeKey || '');
  }
  function setAnimateOff (on) {
    const el = $('#dynbg-picker-modal-animate-off');
    if (el) el.checked = !!on;
  }
  function getAnimateOff () {
    const el = $('#dynbg-picker-modal-animate-off');
    return el && el.checked ? '1' : '';
  }
  // Tone: Saturation + Colour fill sliders per mode column (0-100).
  // Sat defaults to 100 (full vivid); fill defaults to 0 (page white /
  // black shows through the recipe's base). Mirrors dynbg.TONE_DEFAULTS.
  const TONE_DEFAULT = 100;
  // `rnd_light` is the centre of the lightness band the RANDOM palette
  // is rolled from, and it is the one tone key whose default differs
  // per mode: dark mode is capped at deep shades so "random colours"
  // can't hand a dark section a light-mode-bright palette. Mirrors
  // dynbg.RND_LIGHT_DEFAULTS / RND_LIGHT_SPREAD.
  const RND_LIGHT_DEFAULTS = { light: 55, dark: 26 };
  const RND_LIGHT_SPREAD = 10, RND_LIGHT_MIN = 3, RND_LIGHT_MAX_L = 97;
  const TONE_DEFAULTS = { sat: 100, bright: 100, fill: 0, pastel: 0, rnd_light: RND_LIGHT_DEFAULTS.light };
  const TONE_MAX = { sat: 100, bright: 200, fill: 100, pastel: 100, rnd_light: 100 };
  const TONE_KEYS = Object.keys(TONE_DEFAULTS);
  function toneDefault (key, mode) {
    if (key === 'rnd_light') return RND_LIGHT_DEFAULTS[mode] != null ? RND_LIGHT_DEFAULTS[mode] : RND_LIGHT_DEFAULTS.light;
    return TONE_DEFAULTS[key] != null ? TONE_DEFAULTS[key] : TONE_DEFAULT;
  }
  function toneMax (key) { return TONE_MAX[key] != null ? TONE_MAX[key] : 100; }
  function toneSlider (mode, key) { return m$(mode, '[data-dynbg-mode-tone="' + key + '"]'); }
  // A tone key may be rendered TWICE in one column — `rnd_light` appears
  // in the Randomize fieldset (where it limits the generator) and again
  // under the colour chips (where it dims a fixed palette), because
  // which one is the live control depends on the randomise toggle. They
  // are one value, so every write goes to all of them.
  function toneSliders (mode, key) { return m$$(mode, '[data-dynbg-mode-tone="' + key + '"]'); }
  function toneVal (mode, key) {
    const el = toneSlider(mode, key);
    if (!el) return toneDefault(key, mode);
    const n = parseInt(el.value, 10);
    return isFinite(n) ? Math.max(0, Math.min(toneMax(key), n)) : toneDefault(key, mode);
  }
  function setToneVal (mode, key, v) {
    const els = toneSliders(mode, key);
    if (!els.length) return;
    const n = parseInt(v, 10);
    const val = String(isFinite(n) ? Math.max(0, Math.min(toneMax(key), n)) : toneDefault(key, mode));
    els.forEach(el => { el.value = val; });
    syncToneOuts();
  }
  // Colour as the mode displays it: saturation + brightness applied.
  // JS port of dynbg.pastelize — same lerp toward the pastel band, so
  // the modal preview and the server render agree colour for colour.
  function pastelizeHex (hex, strength) {
    const st = Math.max(0, Math.min(100, strength | 0));
    if (!st || !hex) return hex;
    const m = String(hex).trim().replace(/^#/, '');
    const full = m.length === 3 ? m.split('').map(c => c + c).join('') : m.slice(0, 6);
    if (!/^[0-9a-fA-F]{6}$/.test(full)) return hex;
    const r = parseInt(full.slice(0, 2), 16) / 255,
          g = parseInt(full.slice(2, 4), 16) / 255,
          b = parseInt(full.slice(4, 6), 16) / 255;
    const max = Math.max(r, g, b), min = Math.min(r, g, b);
    const l = (max + min) / 2;
    let h = 0, s = 0;
    if (max !== min) {
      const d = max - min;
      s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
      h = max === r ? ((g - b) / d + (g < b ? 6 : 0))
        : max === g ? ((b - r) / d + 2) : ((r - g) / d + 4);
      h /= 6;
    }
    const t = st / 100;
    const legacyS = Math.min(s, 0.339);
    const legacyL = Math.max(0.69, Math.min(0.75, l * 0.24 + 0.53));
    const ns = s * (1 - t) + (legacyS * 0.5) * t;
    const nl = l * (1 - t) + (legacyL + (1 - legacyL) * 0.5) * t;
    const hue2rgb = (p, q, tt) => {
      if (tt < 0) tt += 1;
      if (tt > 1) tt -= 1;
      if (tt < 1 / 6) return p + (q - p) * 6 * tt;
      if (tt < 1 / 2) return q;
      if (tt < 2 / 3) return p + (q - p) * (2 / 3 - tt) * 6;
      return p;
    };
    const q = nl < 0.5 ? nl * (1 + ns) : nl + ns - nl * ns, p = 2 * nl - q;
    const out = [hue2rgb(p, q, h + 1 / 3), hue2rgb(p, q, h), hue2rgb(p, q, h - 1 / 3)]
      .map(v => Math.round(v * 255).toString(16).padStart(2, '0')).join('');
    return '#' + out;
  }
  // A preset that opts out of tone (`tone: false`, the pattern preset)
  // shows its colours as picked: its sliders are hidden, so whatever they
  // still hold belongs to the preset chosen before it.
  function usesTone () { return capFor(selectedKey()).tone !== false; }
  function tonedHex (mode, hex) {
    if (!usesTone()) return hex;
    const ps = toneVal(mode, 'pastel');
    const base = ps ? (pastelizeHex(hex, ps) || hex) : hex;
    return saturateHex(base, toneVal(mode, 'sat'), toneVal(mode, 'bright')) || base;
  }
  // Pattern-tile per-mode settings (opacity / backdrop / direction).
  const PAT_DEFAULTS = { opacity: 100, bg: 'solid', bg_angle: 135 };
  function patEl (mode, key) { return m$(mode, '[data-dynbg-mode-pat="' + key + '"]'); }
  function patVal (mode, key) {
    const el = patEl(mode, key);
    if (!el) return PAT_DEFAULTS[key];
    if (key === 'bg') return el.value === 'gradient' ? 'gradient' : 'solid';
    const n = parseInt(el.value, 10);
    return isFinite(n) ? n : PAT_DEFAULTS[key];
  }
  function setPatVal (mode, key, v) {
    const el = patEl(mode, key);
    if (!el) return;
    if (key === 'bg') el.value = (v === 'gradient') ? 'gradient' : 'solid';
    else { const n = parseInt(v, 10); el.value = String(isFinite(n) ? n : PAT_DEFAULTS[key]); }
    syncPatOuts(mode);
  }
  function syncPatOuts (mode) {
    const cols = mode ? [mode] : MODES;
    cols.forEach(m => {
      ['opacity', 'bg_angle'].forEach(k => {
        const el = patEl(m, k); const out = el && el.parentElement && el.parentElement.querySelector('output');
        if (out) out.textContent = el.value;
      });
      const angleField = m$(m, '[data-dynbg-mode-pat-angle]');
      if (angleField) angleField.hidden = patVal(m, 'bg') !== 'gradient';
    });
  }
  // CSS vars for one mode's pattern settings — the preview panes stamp
  // these directly; the server stamps the -light/-dark pair.
  function patVarParts (mode) {
    const out = [];
    const op = patVal(mode, 'opacity');
    if (op !== 100) out.push('--fe-dynbg-pat-opacity: ' + (op / 100) + ';');
    if (patVal(mode, 'bg') === 'gradient') out.push('--fe-dynbg-pat-bg2: var(--fe-dynbg-c6, var(--fe-dynbg-c5, #e2e8f0));');
    const ang = patVal(mode, 'bg_angle');
    if (ang !== 135) out.push('--fe-dynbg-pat-bg-angle: ' + ang + 'deg;');
    return out;
  }
  function syncToneOuts () {
    $$('[data-dynbg-mode-tone]').forEach(el => {
      const out = el.parentElement && el.parentElement.querySelector('output');
      if (out) out.textContent = el.value;
    });
  }

  // ── Overlay grid ───────────────────────────────────────────────
  // `snap` (manual card click) resets Size / Intensity to the NEW
  // overlay's defaults so values left over from a previous overlay
  // aren't silently persisted as custom; the programmatic seed path
  // (writeMode) leaves them for the saved values to land on.
  function setSelectedOverlay (mode, key, snap) {
    const changed = key !== selectedOverlay(mode);
    m$$(mode, '[data-dynbg-mode-overlay-card]').forEach(card => {
      const isMatch = (card.dataset.dynbgOverlayKey || '') === (key || '');
      card.classList.toggle('active', isMatch);
      const radio = card.querySelector('input[type="radio"]');
      if (radio) radio.checked = isMatch;
    });
    // Texture Size/Intensity + scope apply to EVERY overlay. Show the
    // subgroup whenever an overlay is active and set the sliders'
    // bounds / labels / defaults from that overlay's spec.
    applyOverlayKnobBounds(mode, key);
    if (snap && changed) {
      const def = activeOverlayDefaults(mode);
      setNoiseSize(mode, def.size); setNoiseIntensity(mode, def.intensity);
    }
    updatePreview();
  }

  // Configure a mode's overlay Size/Intensity sliders for `key` from
  // the per-overlay spec (different overlays have different ranges +
  // the noise overlay labels them Grain size / Intensity vs Scale /
  // Intensity for patterns). Hides the subgroup when no overlay.
  function applyOverlayKnobBounds (mode, key) {
    const sub = m$(mode, '[data-dynbg-mode-overlay-knobs]');
    if (!sub) return;
    const spec = overlayKnobSpec()[key];
    if (!key || !spec) { sub.hidden = true; return; }
    sub.hidden = false;
    const sizeEl = m$(mode, '[data-dynbg-mode-ovsize]');
    const intEl = m$(mode, '[data-dynbg-mode-ovint]');
    const sizeLab = m$(mode, '[data-dynbg-mode-ovsize-label]');
    const intLab = m$(mode, '[data-dynbg-mode-ovint-label]');
    const sizeHint = m$(mode, '[data-dynbg-mode-ovsize-hint]');
    const intHint = m$(mode, '[data-dynbg-mode-ovint-hint]');
    const sizeOut = m$(mode, '[data-dynbg-mode-ovsize-out]');
    const intOut = m$(mode, '[data-dynbg-mode-ovint-out]');
    if (sizeEl && spec.size) {
      sizeEl.min = spec.size.min; sizeEl.max = spec.size.max; sizeEl.step = spec.size.step;
      // Keep the current value if it's in-range, else snap to default.
      const cur = parseFloat(sizeEl.value);
      if (isNaN(cur) || cur < spec.size.min || cur > spec.size.max) sizeEl.value = spec.size.default;
      if (sizeOut) sizeOut.textContent = sizeEl.value;
    }
    if (intEl && spec.intensity) {
      intEl.min = spec.intensity.min; intEl.max = spec.intensity.max; intEl.step = spec.intensity.step;
      const cur = parseFloat(intEl.value);
      if (isNaN(cur) || cur < spec.intensity.min || cur > spec.intensity.max) intEl.value = spec.intensity.default;
      if (intOut) intOut.textContent = intEl.value;
    }
    if (sizeLab && spec.size) sizeLab.textContent = spec.size.label || 'Size';
    if (intLab && spec.intensity) intLab.textContent = spec.intensity.label || 'Intensity';
    if (sizeHint && spec.size) sizeHint.textContent = spec.size.min + ' = ' + (spec.size.lo || '') + ' · ' + spec.size.max + ' = ' + (spec.size.hi || '');
    if (intHint && spec.intensity) intHint.textContent = spec.intensity.min + ' = ' + (spec.intensity.lo || '') + ' · ' + spec.intensity.max + ' = ' + (spec.intensity.hi || '');
  }

  // ── Live preview (above the tabs) ──────────────────────────────
  // Rebuilds the preview surface from the modal's CURRENT state on
  // every change: base preset markup (cloned from the chosen card's
  // recipe), custom / randomised colours stamped as --fe-dynbg-cN,
  // an optional texture overlay (+scope), the freeze-animation flag,
  // and a live noise data-URL when the noise-grain knobs are tuned.
  // The recipes load in the admin via css/dynbg.css, so this paints
  // the genuine effect rather than a static image.
  function overlayNameByKey (key) {
    if (!key) return '';
    const c = $('[data-dynbg-mode-overlay-card][data-dynbg-overlay-key="' + CSS.escape(key) + '"]');
    const n = c && c.querySelector('.fe-dynbg-picker-name');
    return n ? n.textContent.trim() : key;
  }

  Object.assign(dyn, {
    getModal, $$, $, setSelectedKey, selectedKey, MODES, SLOTS, presetFamily, m$, m$$,
    selectedOverlay, CONFIG_VERSION, renderKeyFor, entryByKey, overlayKnobSpec, capFor,
    knobVarParts, knobVarNames, getKnobs, resetKnobs, syncOptionVisibility,
    syncColorSlotsVisibility, syncPosRowActions, setAnimateOff, getAnimateOff,
    RND_LIGHT_DEFAULTS, RND_LIGHT_MIN, RND_LIGHT_SPREAD, RND_LIGHT_MAX_L, TONE_KEYS,
    toneDefault, toneMax, toneSliders, toneVal, setToneVal, usesTone, tonedHex, patVal, setPatVal,
    syncPatOuts, patVarParts, syncToneOuts, setSelectedOverlay, overlayNameByKey,
  });
})();

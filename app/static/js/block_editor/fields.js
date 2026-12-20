// SPDX-License-Identifier: AGPL-3.0-or-later
/* Block editor: the settings fields that need the editor itself: the
   textarea helper, the dynamic background trigger, the color picker
   with its dark-mode choice and the typography panel. */
(function () {
  const { el, _resolveSwatchHex, deriveDarkMode, segmented, colorField, iconEl, withHelp } = window.BlockEditorParts;

  window.BlockEditorParts.fields = function (m) {
    const { opts, notifyChange } = m;

    function ta(value, oninput, opts2) {
      return el('textarea', Object.assign({
        rows: (opts2 && opts2.rows) || 4,
        placeholder: (opts2 && opts2.placeholder) || '',
        oninput: (e) => oninput(e.target.value),
      }, opts2 && opts2.attrs || {}), [value || '']);
    }

    // ── Reusable colour picker with dark-mode mode toggle ──────────
    // Produces a 3-row block: light-mode swatch + hex + clear; mode
    // toggle [Same | Auto | Manual]; manual dark-mode swatch + hex +
    // clear (only visible when mode === 'manual'); a small "auto-
    // derived: #abcdef" preview chip (only visible when mode === 'auto').
    //
    // opts = {
    //   value:     string  (current light hex, '' = inherit),
    //   valueDark: string  (manual dark hex, '' = none — only used for 'manual' mode),
    //   mode:      'same' | 'auto' | 'manual',
    //   placeholder: string  (placeholder text for the light hex input),
    //   onChange:  (light, dark, mode) => void
    //                  Called on every change. `dark` is computed from
    //                  the current mode: '' for 'same', the auto-derived
    //                  hex for 'auto', or the picked hex for 'manual'.
    // }
    // Dynamic-background trigger — builds a button that opens the
    // global dynbg picker modal (shared with every other backend
    // surface that supports dynamic backgrounds). Returns a wrapper
    // element containing five hidden inputs (base key + overlay +
    // three custom colours) plus the trigger button. The hidden
    // inputs exist purely so the global modal handler can read/write
    // the selected values the same way it does on regular forms; we
    // listen to their `change` events to fire the caller's onChange
    // callback with the consolidated state.
    //
    // Signature accepts an opts object so callers can pre-populate
    // every dimension at once. Backwards-compatible: a string first
    // arg is treated as the base key for legacy call sites.
    let _dynbgTriggerSeq = 0;
    function dynbgTrigger(opts, legacyOnChange) {
      // Legacy positional form: `dynbgTrigger('key', cb)`.
      if (typeof opts === 'string' || opts == null) {
        opts = { key: opts || '', onChange: legacyOnChange };
      }
      const currentKey = opts.key || '';
      // Per-mode block (light/dark colours, randomise-colours,
      // saturation, intensity, texture) travels as ONE JSON blob like
      // knobs ('' = nothing configured → full vivid, brand colours).
      // Callers may pass `modes` (object / JSON) or the legacy flat
      // fields (`overlay`, `colors`, `scope`, `noiseSize`,
      // `noiseIntensity`, `randomizeColors`, `tone`), which expand
      // into both modes via the picker's helper.
      let currentModes = '';
      if (opts.modes && typeof opts.modes === 'object' && Object.keys(opts.modes).length) {
        currentModes = JSON.stringify(opts.modes);
      } else if (typeof opts.modes === 'string' && opts.modes) {
        currentModes = opts.modes;
      } else if (opts.overlay || (opts.colors || []).some(Boolean) || opts.randomizeColors
                 || opts.randomizePositions || opts.tone) {
        const legacy = window.dynbgLegacyToModes ? window.dynbgLegacyToModes({
          overlay: opts.overlay, colors: opts.colors, overlay_scope: opts.scope,
          overlay_size: opts.noiseSize, overlay_intensity: opts.noiseIntensity,
          randomize_colors: opts.randomizeColors, randomize_positions: opts.randomizePositions,
          tone: opts.tone,
        }) : null;
        if (legacy) currentModes = JSON.stringify(legacy);
      }
      const currentAnimateOff         = opts.animateOff ? '1' : '';
      // Per-preset knobs travel as one JSON blob (matches the macro's
      // `__knobs` hidden input contract). '' = no overrides.
      const currentKnobs = (opts.knobs && typeof opts.knobs === 'object'
        && Object.keys(opts.knobs).length) ? JSON.stringify(opts.knobs) : '';
      const onChange = opts.onChange || (() => {});

      const id = 'be-dynbg-trigger-' + (++_dynbgTriggerSeq);
      const wrap = el('div', { class: 'fe-dynbg-trigger-wrap' });
      const baseInput = el('input', {
        type: 'hidden', id: id + '-input', value: currentKey,
      });
      const modesInput              = el('input', { type: 'hidden', id: id + '-modes',              value: currentModes });
      const animateOffInput         = el('input', { type: 'hidden', id: id + '-animate-off',        value: currentAnimateOff });
      const knobsInput              = el('input', { type: 'hidden', id: id + '-knobs',             value: currentKnobs });

      // Resolve the catalog row matching the current key by reading
      // the global modal's grid — that's the same source of truth as
      // every other admin surface, and it means new presets light up
      // here the moment they're added to the catalog.
      function entryFor(key) {
        if (!key) return null;
        const card = document.querySelector(
          '#dynbg-picker-modal-grid [data-dynbg-key="' + CSS.escape(key) + '"]');
        if (!card) return null;
        const name = card.querySelector('.fe-dynbg-picker-name');
        const thumb = card.querySelector('.fe-dynbg-picker-thumb');
        return {
          key,
          name: name ? name.textContent.trim() : key,
          thumbHtml: thumb ? thumb.innerHTML : '',
        };
      }
      function renderThumb(thumbEl, entry, modesStr, knobsStr) {
        if (entry) {
          thumbEl.innerHTML = entry.thumbHtml;
          // Paint it from the block's own config (palette, motif,
          // knobs) rather than leaving the catalogue's random sample.
          if (window.dynbgDecorateThumb) {
            let m = {}, k = {};
            try { m = modesStr ? JSON.parse(modesStr) : {}; } catch (_) { m = {}; }
            try { k = knobsStr ? JSON.parse(knobsStr) : {}; } catch (_) { k = {}; }
            window.dynbgDecorateThumb(thumbEl, entry.key, m, k);
          }
        } else {
          const placeholder = el('span', {
            class: 'fe-dynbg-trigger-thumb-none',
            'aria-hidden': 'true',
          }, ['∅']);
          thumbEl.innerHTML = '';
          thumbEl.appendChild(placeholder);
        }
      }
      function statusText(entry, modesStr, animateOff) {
        const bits = [];
        bits.push(entry ? 'Click to change or clear' : 'No dynamic background — click to add');
        const extras = [];
        let modes = {};
        try { modes = modesStr ? JSON.parse(modesStr) : {}; } catch (_) { modes = {}; }
        ['light', 'dark'].forEach(mode => {
          const b = (modes && modes[mode]) || {};
          const mb = [];
          if (b.randomize_colors) mb.push('random colours');
          else if (Array.isArray(b.colors) && b.colors.filter(Boolean).length) {
            const n = b.colors.filter(Boolean).length;
            mb.push(n + ' colour' + (n === 1 ? '' : 's'));
          }
          if (b.randomize_positions) mb.push('random positions');
          if (b.overlay) {
            // Pull the overlay's name from the modal's overlay strip so
            // the status reads "Noise grain overlay".
            const overlayCard = document.querySelector(
              '#dynbg-picker-modal [data-dynbg-mode-overlay-card][data-dynbg-overlay-key="' + CSS.escape(b.overlay) + '"]');
            const overlayNameEl = overlayCard && overlayCard.querySelector('.fe-dynbg-picker-name');
            mb.push((overlayNameEl ? overlayNameEl.textContent.trim() : b.overlay) + ' overlay');
          }
          if (b.sat != null) mb.push(b.sat + '% sat');
          if (b.bright != null) mb.push(b.bright + '% bright');
          // Random-palette lightness; present only when the admin moved
          // it off this mode's default (dark's is the deep-shade cap).
          if (b.rnd_light != null) mb.push(b.rnd_light + '% shade');
          if (b.fill != null) mb.push(b.fill + '% fill');
          if (mb.length) extras.push(mode + ': ' + mb.join(' / '));
        });
        if (animateOff) extras.push('static');
        if (extras.length) bits.push('· ' + extras.join(', '));
        return bits.join(' ');
      }

      const entry = entryFor(currentKey);
      const thumbEl = el('span', { class: 'fe-dynbg-trigger-thumb' });
      renderThumb(thumbEl, entry, currentModes, currentKnobs);
      const nameEl = el('span', { class: 'fe-dynbg-trigger-name' },
        [entry ? entry.name : 'Choose…']);
      const statusEl = el('span',
        { class: 'fe-dynbg-trigger-status muted smaller' },
        [statusText(entry, currentModes, !!currentAnimateOff)]);
      const textEl = el('span', { class: 'fe-dynbg-trigger-text' }, [nameEl, statusEl]);
      const caret = el('span', { class: 'fe-dynbg-trigger-caret', 'aria-hidden': 'true' });
      caret.textContent = '›';
      const btn = el('button', {
        type: 'button', class: 'fe-dynbg-trigger', id,
        'data-dynbg-trigger': '',
        'data-dynbg-trigger-input':                     '#' + id + '-input',
        'data-dynbg-trigger-modes-input':               '#' + id + '-modes',
        'data-dynbg-trigger-animate-off-input':         '#' + id + '-animate-off',
        'data-dynbg-trigger-knobs-input':               '#' + id + '-knobs',
        'data-dynbg-current': currentKey,
        'data-dynbg-modes': currentModes,
        'data-dynbg-animate-off': currentAnimateOff,
        'data-dynbg-knobs': currentKnobs,
      }, [thumbEl, textEl, caret]);

      // The global modal handler dispatches `change` events on every
      // hidden input after Save / Clear. We consolidate them into a
      // single callback fire so the block editor only re-serialises
      // once per modal save, not nine times.
      let scheduled = false;
      function notifyConsolidated() {
        if (scheduled) return;
        scheduled = true;
        // Microtask drain — by the time this fires, every input the
        // modal updated has already dispatched its change event.
        Promise.resolve().then(() => {
          scheduled = false;
          const k  = baseInput.value || '';
          const md = modesInput.value || '';
          const ao  = animateOffInput.value === '1';
          const kn  = knobsInput.value || '';
          btn.setAttribute('data-dynbg-current', k);
          btn.setAttribute('data-dynbg-modes', md);
          btn.setAttribute('data-dynbg-animate-off',         ao ? '1' : '');
          btn.setAttribute('data-dynbg-knobs',               kn);
          const newEntry = entryFor(k);
          renderThumb(thumbEl, newEntry, md, kn);
          nameEl.textContent = newEntry ? newEntry.name : 'Choose…';
          statusEl.textContent = statusText(newEntry, md, ao);
          onChange({
            key: k,
            modes: md,
            animateOff: ao,
            knobs: kn,
          });
        });
      }
      const allInputs = [baseInput, modesInput, animateOffInput, knobsInput];
      allInputs.forEach(inp => inp.addEventListener('change', notifyConsolidated));
      allInputs.forEach(i => wrap.appendChild(i));
      wrap.appendChild(btn);
      return wrap;
    }

    // Colour with a dark-mode choice: Same (one colour for both),
    // Auto (a dark variant derived from the light colour) or Custom
    // (a second colour). `onChange(light, dark, mode)`; mode stays
    // 'same' | 'auto' | 'manual' in the stored data.
    function colorPickerWithDarkMode(opts) {
      const onChange = opts.onChange || (() => {});
      let curLight = opts.value || '';
      let curManualDark = opts.valueDark || '';
      let curMode = ['same', 'auto', 'manual'].includes(opts.mode) ? opts.mode : 'same';

      function autoDark() {
        return deriveDarkMode(_resolveSwatchHex(curLight) || '');
      }
      function commitNotify() {
        const dark = curMode === 'manual' ? curManualDark
          : (curMode === 'auto' ? autoDark() : '');
        onChange(curLight, dark, curMode);
      }

      const wrap = el('div', { class: 'be-color-dm' });
      const light = colorField({
        value: curLight, placeholder: opts.placeholder || 'Default',
        onChange: v => { curLight = v; updateAuto(); commitNotify(); },
      });
      wrap.appendChild(light);

      const autoChip = el('span', { class: 'be-color-dm-auto' }, []);
      const modeSeg = segmented([['same', 'Same'], ['auto', 'Auto'], ['manual', 'Custom']],
        curMode, m => {
          curMode = m;
          darkField.hidden = m !== 'manual';
          updateAuto();
          commitNotify();
        }, 'be-seg-sm');
      wrap.appendChild(el('div', { class: 'be-color-dm-row' }, [
        el('span', { class: 'be-color-dm-label', title: 'Colour in dark mode' },
           [iconEl('moon'), 'Dark mode']),
        modeSeg, autoChip,
      ]));

      const darkField = colorField({
        value: curManualDark, placeholder: 'Pick a dark-mode colour',
        onChange: v => { curManualDark = v; commitNotify(); },
      });
      darkField.classList.add('be-color-dm-custom');
      darkField.hidden = curMode !== 'manual';
      wrap.appendChild(darkField);

      function updateAuto() {
        autoChip.hidden = curMode !== 'auto';
        autoChip.innerHTML = '';
        if (curMode !== 'auto') return;
        const v = autoDark();
        autoChip.appendChild(el('span', { class: 'be-color-dm-auto-swatch',
          style: v ? 'background:' + v : null }));
        autoChip.appendChild(document.createTextNode(v || 'Set a colour first'));
      }
      updateAuto();
      return wrap;
    }

    // Shared typography editor — collapsible panel of Family / Size /
    // Weight / Color / Alignment / Line height that mutates `d` in
    // place and notifies on change. Used by heading / paragraph / list
    // blocks. Each control commits to `d[key]` directly so the parent
    // editor's serialise picks up the override on next save.
    function renderTypographyPanel(d) {
      // Open unless the host asks for it folded (`typographyFolded`:
      // the Zoom Tech editor, where a long page of open panels buries
      // the text).
      const panel = el('details', Object.assign({ class: 'be-container-panel be-typo-panel' },
                                                opts.typographyFolded ? {} : { open: 'open' }), [
        el('summary', {}, ['Typography']),
      ]);
      const body = el('div', { class: 'be-container-panel-body' });

      function row(label, control, hint) {
        const r = el('div', { class: 'be-container-row' });
        r.appendChild(el('span', { class: 'be-container-row-lbl' }, withHelp(label, hint)));
        r.appendChild(control);
        return r;
      }
      // Font family — window.tspFonts comes from the page edit
      // template (frontend_fonts()); "Theme default" leaves it unset.
      const fonts = (window.tspFonts || []);
      const fontSel = el('select', {
        onchange: e => { d.font_family = e.target.value; notifyChange(); }
      }, [
        el('option', { value: '', selected: !d.font_family ? 'selected' : null }, ['Theme default']),
        ...fonts.map(f => el('option', {
          value: f.stack || f.key,
          selected: d.font_family === (f.stack || f.key) ? 'selected' : null,
        }, [f.name])),
      ]);
      body.appendChild(row('Font', fontSel));

      // Size + line height: free CSS values; blank inherits.
      function cssInput(key, placeholder) {
        return el('input', { type: 'text', value: d[key] || '', placeholder,
          oninput: e => { d[key] = e.target.value.trim(); notifyChange(); } });
      }
      body.appendChild(row('Size', cssInput('font_size', 'Default, e.g. 1.25rem or 20px')));
      body.appendChild(row('Line height', cssInput('line_height', 'Default, e.g. 1.5')));

      body.appendChild(row('Weight', segmented([
        ['', 'Auto', 'Theme default'], ['400', '400', 'Regular'], ['500', '500', 'Medium'],
        ['600', '600', 'Semibold'], ['700', '700', 'Bold'], ['800', '800', 'Extrabold'],
      ], d.font_weight || '', v => { d.font_weight = v; notifyChange(); })));

      // Colour — d.color is the light value; d.color_dark_mode is
      // same / auto / manual and d.color_dark the value the renderer
      // emits for dark mode (blank for "same").
      body.appendChild(row('Colour', colorPickerWithDarkMode({
        value: d.color || '',
        valueDark: d.color_dark || '',
        mode: d.color_dark_mode || 'same',
        placeholder: 'Default',
        onChange: (light, dark, mode) => {
          d.color = light;
          d.color_dark = dark;
          d.color_dark_mode = mode;
          notifyChange();
        },
      })));

      body.appendChild(row('Alignment', segmented([
        ['', 'Auto', 'Theme default'],
        ['left', 'icon:align-left', 'Left'], ['center', 'icon:align-center', 'Center'],
        ['right', 'icon:align-right', 'Right'], ['justify', 'icon:align-justify', 'Justify'],
      ], d.align || '', v => { d.align = v; notifyChange(); })));

      panel.appendChild(body);
      return panel;
    }

    return { ta, dynbgTrigger, colorPickerWithDarkMode, renderTypographyPanel };
  };
})();

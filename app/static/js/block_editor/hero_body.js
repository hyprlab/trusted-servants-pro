// SPDX-License-Identifier: AGPL-3.0-or-later
/* Block editor: the Hero block's settings form. */
(function () {
  const { uid, el, helpChip, withHelp } = window.BlockEditorParts;

  window.BlockEditorParts.heroBody = function (m) {
    const { notifyChange, imageBrowserCsrf } = m;

    // ── Hero block (per-instance config) ────────────────────────────
    // Mirrors the homepage's hero edit modal one-to-one — every text /
    // typography / background / particle / button control surfaces as
    // a JS-bound input on the block's `data` object. CSS class names
    // intentionally match the homepage admin's so the existing styles
    // (hero-section-grid, nav-megalink-*, hero-bg-panel, hero-typo-*)
    // apply without anything new.
    function renderHeroBody(b) {
      const d = b.data;
      // Backfill defaults for instances that predate any field.
      const DEFAULTS = {
        heading: '', subheading: '', eyebrow: '',
        tagline_enabled: true,
        heading_font: 'fraunces', heading_size_pct: 100,
        heading_grad_start: '#0f172a', heading_grad_end: '#374151',
        subheading_font: 'inter', subheading_size_pct: 100,
        subheading_color: '#475569',
        text_dynamic: false,
        height_vh_desktop: 0, height_vh_mobile: 0,
        bg_style: 'solid',
        bg_color: '', bg_color_2: '', bg_gradient_angle: 180,
        bg_image_src: '', bg_image_mode: 'cover', bg_image_scale: 100,
        bg_hue: 225, bg_hue_2: 170, bg_blur: 80, bg_opacity: 45,
        bg_randomize: false,
        bg_sinewave_colors: ['#16c2ba', '#1883d5', '#5a1ce5', '#0a3eb5'],
        bg_video_src: '', bg_video_speed: 100,
        bg_dynamic_key: '', bg_dynbg_config_json: '',
        particle_enabled: false, particle_effect: 'stars',
        particle_speed: 100, particle_size: 100,
        buttons: [],
      };
      Object.keys(DEFAULTS).forEach(k => { if (d[k] == null) d[k] = DEFAULTS[k]; });
      if (!Array.isArray(d.buttons)) d.buttons = [];
      if (!Array.isArray(d.bg_sinewave_colors)) {
        d.bg_sinewave_colors = DEFAULTS.bg_sinewave_colors.slice();
      }

      // ── DOM helpers — match the homepage admin's class names so the
      // existing CSS picks up our markup with zero new rules. Each
      // helper writes through `notifyChange()` so the save bar lights
      // up immediately. `oninput` is preferred over `onchange` for
      // text/number/range so the bar reflects every keystroke. ──────
      function field(lbl, inner, hintMd) {
        const wrap = el('div', { class: 'nav-megalink-field' });
        wrap.appendChild(el('span', { class: 'nav-megalink-field-lbl' }, withHelp(lbl, hintMd)));
        wrap.appendChild(inner);
        return wrap;
      }
      function textInput(key, placeholder) {
        return el('input', { type: 'text', value: d[key] || '',
          placeholder: placeholder || '',
          oninput: e => { d[key] = e.target.value; notifyChange(); } });
      }
      function colorInput(key) {
        return el('input', { type: 'color',
          class: 'nav-megalink-color-input',
          value: d[key] || '#ffffff',
          oninput: e => { d[key] = e.target.value; notifyChange(); } });
      }
      function slider(key, min, max, step, suffix) {
        const fld = el('div', { class: 'nav-megalink-field hero-slider-field' });
        const out = el('output', {}, [String(d[key])]);
        fld.appendChild(el('span', { class: 'nav-megalink-field-lbl' },
          [arguments[5] || key, ' ', out, suffix || '']));
        const inp = el('input', { type: 'range',
          min: String(min), max: String(max), step: String(step),
          value: String(d[key]),
          oninput: e => {
            const n = parseInt(e.target.value, 10);
            d[key] = isNaN(n) ? 0 : n;
            out.textContent = String(d[key]);
            notifyChange();
          } });
        fld.appendChild(inp);
        return fld;
      }
      function segmented(key, options) {
        // Radio-style segmented control. `options` = [['val','Label'], …]
        const seg = el('div', { class: 'nav-megalink-seg' });
        options.forEach(([v, lbl]) => {
          const opt = el('label', { class: 'nav-megalink-seg-opt' });
          const r = el('input', { type: 'radio', value: v,
            checked: (d[key] === v ? 'checked' : null),
            onchange: e => { if (e.target.checked) { d[key] = v; notifyChange(); refresh && refresh(); } } });
          r.name = 'be-hero-' + key + '-' + uid();   // unique-per-instance
          opt.appendChild(r);
          opt.appendChild(el('span', {}, [lbl]));
          seg.appendChild(opt);
        });
        return seg;
      }
      function checkRow(key, name, hint) {
        const row = el('li', { class: 'special-page-row',
          style: 'list-style:none; margin: 0.75rem 0;' });
        const info = el('div', { class: 'special-page-info' });
        info.appendChild(el('div', { class: 'u-name' }, withHelp(name, hint)));
        row.appendChild(info);
        const lbl = el('label', { class: 'mode-toggle' });
        const cb = el('input', { type: 'checkbox',
          checked: d[key] ? 'checked' : null,
          onchange: e => { d[key] = e.target.checked; notifyChange(); } });
        lbl.appendChild(cb);
        lbl.appendChild(el('span', { class: 'mode-track' },
          [el('span', { class: 'mode-thumb' })]));
        row.appendChild(lbl);
        return row;
      }

      let refresh;  // recomputed each panel-show pass; assigned below

      // ── Root wrapper ────────────────────────────────────────────
      const wrap = el('div', { class: 'be-body hero-unified' });
      wrap.appendChild(el('p', { class: 'muted smaller', style: 'margin: 0 0 12px;' },
        ["Per-instance hero — every field is independent of the site-wide hero. Edits save with the page."]));

      // ── Live preview (simplified, isolated) ─────────────────────
      // Earlier versions reused the homepage's `.hero-full-preview-
      // clip` / `.hero-full-preview` / `.fe-hero` markup so the
      // preview looked photorealistic. In the page-edit modal
      // context that markup interacted badly with surrounding CSS
      // (the preview ended up rendered outside the modal). This
      // simplified version uses unique class names + inline styles
      // so its placement is fully under our control. Loses the
      // animated bits (frosty blobs, particles, sinewave canvas,
      // video) but shows heading / subhead / eyebrow / colours /
      // typography accurately enough to dial the design in. The
      // public renderer still uses the full `.fe-hero` chain.
      const previewWrap = el('div', { class: 'be-hero-preview',
        style: 'position: relative; height: 220px; margin: 0 0 16px; ' +
               'border: 1px dashed var(--border); border-radius: 12px; ' +
               'overflow: hidden; background: linear-gradient(180deg, #fff 0%, #f4f7fb 100%);' });
      const previewLabel = el('p', { class: 'muted smaller',
        style: 'position: absolute; top: 8px; left: 12px; z-index: 2; ' +
               'margin: 0; padding: 2px 8px; border-radius: 4px; ' +
               'background: rgba(255, 255, 255, 0.85); ' +
               'font-weight: 600; letter-spacing: .04em; ' +
               'text-transform: uppercase; pointer-events: none;' },
        ['Live preview']);
      previewWrap.appendChild(previewLabel);
      const previewInner = el('div', {
        style: 'position: absolute; inset: 0; display: flex; ' +
               'flex-direction: column; align-items: center; ' +
               'justify-content: center; gap: 6px; padding: 24px; ' +
               'text-align: center; pointer-events: none;' });
      const previewEyebrow = el('p', {
        style: 'margin: 0; padding: 4px 10px; border-radius: 999px; ' +
               'background: rgba(81, 100, 255, 0.10); color: #5164ff; ' +
               'font-weight: 600; font-size: 0.72rem; letter-spacing: 0.04em; ' +
               'text-transform: uppercase; display: none;' });
      const previewHeading = el('h1', {
        style: 'margin: 0; font-family: Fraunces, Inter, Georgia, serif; ' +
               'font-weight: 800; font-size: clamp(1.6rem, 3vw, 2.4rem); ' +
               'line-height: 1.15; letter-spacing: -0.025em; color: #0f172a;' });
      const previewSub = el('p', {
        style: 'margin: 0; font-family: Inter, sans-serif; ' +
               'font-size: clamp(0.875rem, 1.4vw, 1.0625rem); ' +
               'line-height: 1.5; color: #475569; max-width: 560px;' });
      const previewCta = el('div', {
        style: 'display: flex; gap: 8px; flex-wrap: wrap; ' +
               'justify-content: center; margin-top: 6px;' });
      previewInner.appendChild(previewEyebrow);
      previewInner.appendChild(previewHeading);
      previewInner.appendChild(previewSub);
      previewInner.appendChild(previewCta);
      previewWrap.appendChild(previewInner);
      wrap.appendChild(previewWrap);

      // Stubs kept so the rest of the code (refreshPreview, etc.)
      // can still call them harmlessly without a major rewrite.
      // Sinewave / video / particles drop to no-op in this simpler
      // preview; their controls still save correctly and the public
      // render uses the full pipeline.
      const previewBg = el('div', { hidden: true });
      const previewParticles = el('canvas', { hidden: true });
      const previewVideo = el('video', { hidden: true });
      const previewSection = previewWrap;   // alias so existing refs work
      function fitPreview() { /* no-op — fixed-size preview */ }
      let _partFx = null;
      function destroyPart() { _partFx = null; }
      function buildPart() { /* particles not in this preview */ }

      // ── Refresh helpers ─────────────────────────────────────────
      function hexLightness(h) {
        h = (h || '').replace('#', '');
        if (h.length === 3) h = h.split('').map(c => c + c).join('');
        if (!/^[0-9a-fA-F]{6}$/.test(h)) return null;
        const r = parseInt(h.slice(0, 2), 16) / 255;
        const g = parseInt(h.slice(2, 4), 16) / 255;
        const bv = parseInt(h.slice(4, 6), 16) / 255;
        return (Math.max(r, g, bv) + Math.min(r, g, bv)) / 2;
      }
      function avgLightness(values) {
        const v = values.filter(x => x != null);
        return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null;
      }

      function refreshPreview() {
        // Always try — even before the wrap is in the DOM, setting
        // textContent / styles on detached nodes is harmless and
        // means the preview is already painted when the BlockEditor
        // appends the wrap to the modal. Errors get logged but never
        // bubble so one bad input can't break the whole modal.
        try { _refreshPreviewInner(); }
        catch (err) { console.warn('[hero-block preview] refresh failed', err); }
      }
      function _refreshPreviewInner() {
        // ── Text ───────────────────────────────────────────────
        previewHeading.textContent = d.heading || 'Hero heading';
        previewSub.textContent = d.subheading || '';
        const eyeOn = d.tagline_enabled !== false;
        previewEyebrow.textContent = d.eyebrow || '';
        previewEyebrow.style.display = (eyeOn && (d.eyebrow || '').trim())
          ? 'inline-block' : 'none';

        // ── Typography (inline styles on the simple preview) ──
        const FAMILY = {
          fraunces: '"Fraunces", "Inter", Georgia, serif',
          inter:    '"Inter", "Fraunces", sans-serif',
        };
        previewHeading.style.fontFamily = FAMILY[d.heading_font] || FAMILY.fraunces;
        previewSub.style.fontFamily = FAMILY[d.subheading_font] || FAMILY.inter;
        // Size: blend the admin's % into the existing clamp() so the
        // preview scales without breaking the responsive cap.
        const hSize = (parseInt(d.heading_size_pct, 10) || 100) / 100;
        const sSize = (parseInt(d.subheading_size_pct, 10) || 100) / 100;
        previewHeading.style.fontSize = 'calc(clamp(1.4rem, 3vw, 2.4rem) * ' + hSize + ')';
        previewSub.style.fontSize = 'calc(clamp(0.875rem, 1.4vw, 1.0625rem) * ' + sSize + ')';
        // Heading color — average the gradient start + end into a
        // single colour for the simple preview. Skip the
        // background-clip:text dance to keep rendering robust in
        // the admin context.
        previewHeading.style.color = _avgHex(d.heading_grad_start, d.heading_grad_end) || '#0f172a';
        previewSub.style.color = d.subheading_color || '#475569';

        // ── Background ────────────────────────────────────────
        const style = d.bg_style || 'solid';
        // Reset all bg props before applying so a prior paint
        // doesn't bleed through. previewWrap's default light wash
        // is the fallback for styles without an explicit bg.
        previewWrap.style.background = '';
        previewWrap.style.backgroundImage = '';
        previewWrap.style.backgroundSize = '';
        previewWrap.style.backgroundRepeat = '';
        previewWrap.style.backgroundColor = '';

        if (style === 'solid' && d.bg_color) {
          previewWrap.style.background = d.bg_color;
        } else if (style === 'gradient') {
          const g1 = d.bg_color || '#ffffff';
          const g2 = d.bg_color_2 || '#e0e7ff';
          const ang = parseInt(d.bg_gradient_angle, 10) || 180;
          previewWrap.style.background = 'linear-gradient(' + ang + 'deg, ' + g1 + ', ' + g2 + ')';
        } else if (style === 'image' && d.bg_image_src) {
          if (d.bg_image_mode === 'tile') {
            const s = parseInt(d.bg_image_scale, 10) || 100;
            previewWrap.style.background = 'url("' + d.bg_image_src + '") repeat';
            previewWrap.style.backgroundSize = s + 'px ' + s + 'px';
          } else {
            previewWrap.style.background = 'url("' + d.bg_image_src + '") center/cover no-repeat';
          }
        } else if (style === 'sinewave') {
          // Show the first two stops as a vertical gradient in the
          // simple preview; the public render does the full canvas
          // sine-blend. Good enough for dialling colours in.
          const cs = (d.bg_sinewave_colors || []).filter(c =>
            /^#[0-9a-fA-F]{6}$/.test((c || '').trim()));
          if (cs.length >= 2) {
            previewWrap.style.background = 'linear-gradient(180deg, ' + cs.join(', ') + ')';
          } else if (cs.length === 1) {
            previewWrap.style.background = cs[0];
          } else {
            previewWrap.style.background = 'linear-gradient(180deg, #16c2ba, #5a1ce5)';
          }
        } else if (style === 'frosty') {
          // Show the two frosty hues as a soft gradient in the
          // simple preview (the public render adds animated blobs).
          const ha = parseInt(d.bg_hue, 10) || 225;
          const hb = parseInt(d.bg_hue_2, 10) || 170;
          previewWrap.style.background = 'linear-gradient(180deg, hsl(' + ha + ', 60%, 92%) 0%, hsl(' + hb + ', 60%, 90%) 100%)';
        }
        // 'video' and 'dynamic' styles intentionally show the
        // default light wash — they're hard to preview statically.

        // ── Dynamic-text contrast ──────────────────────────────
        // Auto-pick a contrasting text colour when the bg is dark.
        if (d.text_dynamic) {
          let l = 0.95;
          if (style === 'solid') {
            l = hexLightness(d.bg_color) ?? 0.95;
          } else if (style === 'gradient') {
            l = avgLightness([hexLightness(d.bg_color), hexLightness(d.bg_color_2)]) ?? 0.95;
          } else if (style === 'sinewave') {
            l = avgLightness((d.bg_sinewave_colors || []).map(hexLightness)) ?? 0.55;
          } else if (style === 'frosty') {
            l = 0.9;
          }
          if (l < 0.55) {
            previewHeading.style.color = '#ffffff';
            previewSub.style.color = 'rgba(255,255,255,0.85)';
          }
        }
      }
      // Helper: blend two hex colours by averaging RGB channels.
      // Used for the heading colour preview since the simple
      // renderer paints with a single fill instead of a gradient.
      function _avgHex(a, b) {
        function toRgb(h) {
          h = (h || '').replace('#', '');
          if (h.length === 3) h = h.split('').map(c => c + c).join('');
          if (!/^[0-9a-fA-F]{6}$/.test(h)) return null;
          return [parseInt(h.slice(0, 2), 16),
                  parseInt(h.slice(2, 4), 16),
                  parseInt(h.slice(4, 6), 16)];
        }
        const ra = toRgb(a), rb = toRgb(b);
        if (!ra && !rb) return null;
        if (!rb) return a;
        if (!ra) return b;
        function px(n) { return Math.round(n).toString(16).padStart(2, '0'); }
        return '#' + px((ra[0] + rb[0]) / 2) + px((ra[1] + rb[1]) / 2) + px((ra[2] + rb[2]) / 2);
      }

      // Schedule a single refresh per animation frame, coalescing
      // bursts of input events (e.g. dragging a slider) into one paint.
      let _refreshScheduled = false;
      function scheduleRefresh() {
        if (_refreshScheduled) return;
        _refreshScheduled = true;
        requestAnimationFrame(() => {
          _refreshScheduled = false;
          refreshPreview();
        });
      }
      // Catch every input / change anywhere in the editor — handlers
      // mutate `d` first, this listener re-renders the preview after.
      wrap.addEventListener('input', scheduleRefresh);
      wrap.addEventListener('change', scheduleRefresh);

      // Initial paint — synchronous so the preview shows content
      // the instant the BlockEditor mounts the wrap. The
      // ResizeObserver wired earlier handles the fit-to-clip pass
      // automatically once layout settles; we also schedule one
      // explicit fit on the next frame as a safety net for
      // browsers where the observer's first measurement is
      // delayed.
      refreshPreview();
      requestAnimationFrame(fitPreview);

      // ── 1. Text column ──────────────────────────────────────────
      const textGroup = el('div', { class: 'hero-text-col' });
      textGroup.appendChild(el('h3', { class: 'hero-sub-heading' }, ['Text']));

      textGroup.appendChild(el('label', {}, ['Heading',
        textInput('heading', 'You are not alone.')]));
      const subTa = el('textarea', { rows: '5', style: 'min-height: 120px;',
        placeholder: 'Find meetings, connect with your community…',
        oninput: e => { d.subheading = e.target.value; notifyChange(); } },
        [d.subheading || '']);
      textGroup.appendChild(el('label', {}, ['Subheading', subTa]));
      textGroup.appendChild(el('label', {}, [
        'Eyebrow ', el('span', { class: 'muted small' }, ['(small pill above the heading)']),
        textInput('eyebrow', 'A recovery fellowship portal.')]));
      textGroup.appendChild(checkRow('tagline_enabled', 'Show eyebrow above heading',
        'Toggle the eyebrow pill on or off without clearing the text.'));

      // Typography grid (heading + subheading groups, side by side)
      const typoGrid = el('div', { class: 'hero-typo-grid' });

      const hGroup = el('fieldset', { class: 'hero-typo-group' });
      hGroup.appendChild(el('legend', {}, ['Heading']));
      hGroup.appendChild(field('Font family',
        segmented('heading_font', [['fraunces', 'Fraunces · serif'], ['inter', 'Inter · sans']])));
      hGroup.appendChild(slider('heading_size_pct', 50, 200, 5, '%', 'Size'));
      const hColors = el('div', { class: 'hero-typo-color-row' });
      hColors.appendChild(field('Gradient start', colorInput('heading_grad_start')));
      hColors.appendChild(field('Gradient end', colorInput('heading_grad_end')));
      hGroup.appendChild(hColors);
      typoGrid.appendChild(hGroup);

      const sGroup = el('fieldset', { class: 'hero-typo-group' });
      sGroup.appendChild(el('legend', {}, ['Subheading']));
      sGroup.appendChild(field('Font family',
        segmented('subheading_font', [['fraunces', 'Fraunces · serif'], ['inter', 'Inter · sans']])));
      sGroup.appendChild(slider('subheading_size_pct', 50, 200, 5, '%', 'Size'));
      const sColors = el('div', { class: 'hero-typo-color-row' });
      sColors.appendChild(field('Text colour', colorInput('subheading_color')));
      sGroup.appendChild(sColors);
      typoGrid.appendChild(sGroup);

      textGroup.appendChild(typoGrid);

      textGroup.appendChild(checkRow('text_dynamic', 'Dynamic text colors',
        "Auto-pick contrasting heading + subheading colors based on the background's lightness. Overrides the gradient and subheading colour above when on."));

      // Heights
      const hGrid = el('div', { class: 'hero-heading-opts hero-heading-grad-row' });
      function heightField(key, lbl, help) {
        const fld = el('div', { class: 'nav-megalink-field hero-slider-field' });
        const out = el('output', {}, [d[key] ? d[key] + 'vh' : 'Auto']);
        fld.appendChild(el('span', { class: 'nav-megalink-field-lbl' }, [lbl, ' ', out, ...(help ? [' ', helpChip(lbl, help)] : [])]));
        fld.appendChild(el('input', { type: 'range', min: '0', max: '200', step: '5',
          value: String(d[key] || 0),
          oninput: e => {
            const n = parseInt(e.target.value, 10) || 0;
            d[key] = n;
            out.textContent = n ? n + 'vh' : 'Auto';
            notifyChange();
          } }));
        return fld;
      }
      hGrid.appendChild(heightField('height_vh_desktop', 'Height',
        'Set 0 to keep the natural padding-based height. Higher values stretch the hero to that share of the viewport (50 = half-screen, 100 = full-screen).'));
      const _mobileHeight = heightField('height_vh_mobile', 'Mobile height',
        'Falls back to the desktop height when left at 0.');
      _mobileHeight.setAttribute('data-rs-legacy', '');
      hGrid.appendChild(_mobileHeight);
      textGroup.appendChild(hGrid);

      wrap.appendChild(textGroup);

      // ── 2. Background column ────────────────────────────────────
      const bgGroup = el('div', { class: 'hero-bg-col' });
      bgGroup.appendChild(el('h3', { class: 'hero-sub-heading' }, ['Background']));
      bgGroup.appendChild(el('p', { class: 'muted smaller hero-sub-help' },
        ['Pick a style, tweak it, or upload an image.']));

      const bgStyleField = el('div', { class: 'nav-megalink-field' });
      bgStyleField.appendChild(el('span', { class: 'nav-megalink-field-lbl' }, ['Style']));
      const bgSeg = el('div', { class: 'nav-megalink-seg' });
      const BG_STYLES = [
        ['frosty', 'Frosty'], ['solid', 'Solid'], ['gradient', 'Gradient'],
        ['image', 'Image'], ['sinewave', 'Sinewave'], ['video', 'Video'],
        ['dynamic', 'Dynamic'],
      ];
      const bgRadioName = 'be-hero-bg-' + uid();
      BG_STYLES.forEach(([v, lbl]) => {
        const opt = el('label', { class: 'nav-megalink-seg-opt' });
        const r = el('input', { type: 'radio', name: bgRadioName, value: v,
          checked: (d.bg_style === v ? 'checked' : null),
          onchange: e => {
            if (!e.target.checked) return;
            d.bg_style = v;
            syncBgPanels();
            notifyChange();
          } });
        opt.appendChild(r);
        opt.appendChild(el('span', {}, [lbl]));
        bgSeg.appendChild(opt);
      });
      bgStyleField.appendChild(bgSeg);
      bgGroup.appendChild(bgStyleField);

      // Reserve a stable min-height across all bg panels so flipping
      // between Frosty (tallest — 4 sliders + a toggle) and Sinewave
      // (shortest — 4 colour pickers) doesn't make the modal body's
      // scroll height jump, which otherwise re-centers the modal
      // panel and pulls the sticky preview off-screen ("viewport
      // collapses up" symptom). Tuned to the tallest panel's natural
      // height so no panel needs to overflow to fit.
      const panels = el('div', { class: 'hero-bg-panels',
        style: 'min-height: 320px;' });

      // — Frosty panel —
      const pFrosty = el('div', { class: 'hero-bg-panel', 'data-bg-panel': 'frosty' });
      pFrosty.appendChild(el('p', { class: 'muted smaller' },
        ['Animated blurred colour blobs over a light wash — the original frosty look.']));
      const frostyGrid = el('div', { class: 'hero-bg-grid' });
      frostyGrid.appendChild(slider('bg_hue', 0, 360, 5, '°', 'Primary hue'));
      frostyGrid.appendChild(slider('bg_hue_2', 0, 360, 5, '°', 'Accent hue'));
      frostyGrid.appendChild(slider('bg_blur', 0, 200, 5, 'px', 'Blur'));
      frostyGrid.appendChild(slider('bg_opacity', 0, 100, 5, '%', 'Intensity'));
      pFrosty.appendChild(frostyGrid);
      pFrosty.appendChild(checkRow('bg_randomize', 'Randomize on every page load',
        'Picks fresh hues each time so the hero never looks the same twice.'));
      panels.appendChild(pFrosty);

      // — Solid panel —
      const pSolid = el('div', { class: 'hero-bg-panel', 'data-bg-panel': 'solid' });
      pSolid.appendChild(el('p', { class: 'muted smaller' },
        ['A single flat colour behind the hero.']));
      pSolid.appendChild(field('Background color', colorInput('bg_color')));
      panels.appendChild(pSolid);

      // — Gradient panel —
      const pGrad = el('div', { class: 'hero-bg-panel', 'data-bg-panel': 'gradient' });
      pGrad.appendChild(el('p', { class: 'muted smaller' },
        ['A two-colour linear gradient at a chosen angle.']));
      const gradGrid = el('div', { class: 'hero-bg-grid' });
      gradGrid.appendChild(field('Start color', colorInput('bg_color')));
      gradGrid.appendChild(field('End color', colorInput('bg_color_2')));
      gradGrid.appendChild(slider('bg_gradient_angle', 0, 360, 5, '°', 'Angle'));
      pGrad.appendChild(gradGrid);
      panels.appendChild(pGrad);

      // — Image panel —
      const pImg = el('div', { class: 'hero-bg-panel', 'data-bg-panel': 'image' });
      pImg.appendChild(el('p', { class: 'muted smaller' },
        ['Upload a photo, illustration, or SVG. Use Tile for repeating patterns and the scale slider to size a single repeat.']));
      const imgPreview = el('div', { class: 'hero-bg-image-preview' });
      function renderImgPreview() {
        imgPreview.innerHTML = '';
        if (d.bg_image_src) {
          imgPreview.appendChild(el('img', { src: d.bg_image_src, alt: '',
            style: 'max-width: 220px; max-height: 120px; border-radius: 6px;' }));
          const clr = el('button', { type: 'button', class: 'btn btn-sm',
            onclick: () => { d.bg_image_src = ''; renderImgPreview(); notifyChange(); } },
            ['Remove']);
          imgPreview.appendChild(clr);
        }
      }
      renderImgPreview();
      pImg.appendChild(imgPreview);
      const upWrap = el('label', {}, ['Upload image ',
        el('span', { class: 'muted small' }, ['(PNG, JPG, or SVG)'])]);
      const fileInp = el('input', { type: 'file', accept: 'image/*',
        onchange: e => {
          const f = e.target.files && e.target.files[0];
          if (!f) return;
          const fd = new FormData();
          fd.append('file', f);
          fd.append('csrf_token', imageBrowserCsrf());
          fetch('/tspro/files/upload', { method: 'POST', body: fd,
            credentials: 'same-origin' })
            .then(r => r.json()).then(data => {
              if (data && data.item && data.item.original_filename) {
                d.bg_image_src = '/pub/' + data.item.original_filename;
                renderImgPreview(); notifyChange();
              }
            }).catch(err => console.warn('hero bg upload failed', err));
        } });
      upWrap.appendChild(fileInp);
      pImg.appendChild(upWrap);
      const imgGrid = el('div', { class: 'hero-bg-grid' });
      imgGrid.appendChild(field('Display mode',
        segmented('bg_image_mode', [['cover', 'Cover'], ['tile', 'Tile']])));
      imgGrid.appendChild(slider('bg_image_scale', 10, 400, 5, '%', 'Scale'));
      pImg.appendChild(imgGrid);
      panels.appendChild(pImg);

      // — Sinewave panel —
      const pSine = el('div', { class: 'hero-bg-panel', 'data-bg-panel': 'sinewave' });
      pSine.appendChild(el('p', { class: 'muted smaller' },
        ['A flowing multi-color sine-wave gradient. Pick 2–4 colors below; leave a slot blank to drop it.']));
      const sineGrid = el('div', { class: 'hero-bg-grid' });
      for (let i = 0; i < 4; i++) {
        const fld = el('div', { class: 'nav-megalink-field' });
        fld.appendChild(el('span', { class: 'nav-megalink-field-lbl' }, ['Color ' + (i + 1)]));
        const inp = el('input', { type: 'color', class: 'nav-megalink-color-input',
          value: d.bg_sinewave_colors[i] || '#ffffff',
          oninput: e => { d.bg_sinewave_colors[i] = e.target.value; notifyChange(); } });
        fld.appendChild(inp);
        sineGrid.appendChild(fld);
      }
      pSine.appendChild(sineGrid);
      panels.appendChild(pSine);

      // — Video panel —
      const pVid = el('div', { class: 'hero-bg-panel', 'data-bg-panel': 'video' });
      pVid.appendChild(el('p', { class: 'muted smaller' },
        ['Upload a short MP4/WebM clip. The video plays muted, autoplays, and fills the hero edge-to-edge.']));
      const vidPreview = el('div', { class: 'hero-bg-image-preview' });
      function renderVidPreview() {
        vidPreview.innerHTML = '';
        if (d.bg_video_src) {
          vidPreview.appendChild(el('video', { src: d.bg_video_src,
            muted: 'muted', autoplay: 'autoplay', loop: 'loop', playsinline: 'playsinline',
            style: 'max-width: 220px; max-height: 120px; border-radius: 6px;' }));
          vidPreview.appendChild(el('button', { type: 'button', class: 'btn btn-sm',
            onclick: () => { d.bg_video_src = ''; renderVidPreview(); notifyChange(); } },
            ['Remove']));
        }
      }
      renderVidPreview();
      pVid.appendChild(vidPreview);
      const vidUp = el('label', {}, ['Upload video ',
        el('span', { class: 'muted small' }, ['(MP4 or WebM, ≤ 256 MB)'])]);
      const vidInp = el('input', { type: 'file',
        accept: 'video/mp4,video/webm,video/quicktime',
        onchange: e => {
          const f = e.target.files && e.target.files[0];
          if (!f) return;
          const fd = new FormData();
          fd.append('file', f);
          fd.append('csrf_token', imageBrowserCsrf());
          fetch('/tspro/files/upload', { method: 'POST', body: fd,
            credentials: 'same-origin' })
            .then(r => r.json()).then(data => {
              if (data && data.item && data.item.original_filename) {
                d.bg_video_src = '/pub/' + data.item.original_filename;
                renderVidPreview(); notifyChange();
              }
            }).catch(err => console.warn('hero bg video upload failed', err));
        } });
      vidUp.appendChild(vidInp);
      pVid.appendChild(vidUp);
      const vidGrid = el('div', { class: 'hero-bg-grid' });
      const vsel = el('select', {
        onchange: e => { d.bg_video_speed = parseInt(e.target.value, 10) || 100; notifyChange(); } });
      [[50, '0.5×'], [100, '1×'], [150, '1.5×'], [200, '2×'], [300, '3×']].forEach(([v, lbl]) => {
        const o = el('option', { value: String(v) }, [lbl]);
        if (Number(d.bg_video_speed) === v) o.selected = true;
        vsel.appendChild(o);
      });
      vidGrid.appendChild(field('Speed', vsel));
      pVid.appendChild(vidGrid);
      panels.appendChild(pVid);

      // — Dynamic panel (dynbg key, hand-typed; full picker UI lives
      //   in a separate macro that the BlockEditor doesn't surface
      //   here yet — admins paste a key or leave blank). —
      const pDyn = el('div', { class: 'hero-bg-panel', 'data-bg-panel': 'dynamic' });
      pDyn.appendChild(el('p', { class: 'muted smaller' },
        ['Pick a CSS-driven backdrop preset by key (e.g. ', el('code', {}, ['aurora-blobs']), ', ', el('code', {}, ['mesh-gradient']), ', ', el('code', {}, ['pattern-tile']), ', etc.). Available keys come from the dynbg catalog.']));
      pDyn.appendChild(field('Dynbg key', textInput('bg_dynamic_key', 'aurora')));
      panels.appendChild(pDyn);

      bgGroup.appendChild(panels);

      function syncBgPanels() {
        panels.querySelectorAll('[data-bg-panel]').forEach(p => {
          p.hidden = p.dataset.bgPanel !== d.bg_style;
        });
      }
      syncBgPanels();

      // — Particle overlay (any bg style) —
      bgGroup.appendChild(el('h3', { class: 'hero-sub-heading',
        style: 'margin-top: 1.5rem;' }, ['Particle overlay']));
      bgGroup.appendChild(checkRow('particle_enabled', 'Show particles',
        'Animated particle layer above the background.'));
      const partGrid = el('div', { class: 'hero-bg-grid' });
      const psel = el('select', {
        onchange: e => { d.particle_effect = e.target.value; notifyChange(); } });
      ['network', 'stars', 'fireflies', 'bubbles', 'snow', 'waves', 'orbits', 'rain']
        .forEach(eff => {
          const o = el('option', { value: eff }, [eff.charAt(0).toUpperCase() + eff.slice(1)]);
          if (d.particle_effect === eff) o.selected = true;
          psel.appendChild(o);
        });
      partGrid.appendChild(field('Effect', psel));
      partGrid.appendChild(slider('particle_speed', 10, 300, 5, '%', 'Speed'));
      partGrid.appendChild(slider('particle_size', 25, 400, 5, '%', 'Size'));
      bgGroup.appendChild(partGrid);

      wrap.appendChild(bgGroup);

      // ── 3. Buttons column ───────────────────────────────────────
      const btnGroup = el('div', { class: 'hero-buttons-col' });
      const btnHead = el('h3', { class: 'hero-sub-heading' }, ['Call-to-action buttons']);
      const addBtn = el('button', { type: 'button',
        class: 'btn btn-sm btn-primary hero-sub-add',
        onclick: () => {
          d.buttons.push({ id: uid(), label: 'Click here', url: '',
            style: 'primary', open_in_new_tab: false,
            icon_before: '', icon_before_color: '', icon_before_size: '',
            icon_after: '', icon_after_color: '', icon_after_size: '',
            custom_bg_color: '', custom_text_color: '' });
          renderButtons(); notifyChange();
        } }, ['+ Add button']);
      btnHead.appendChild(addBtn);
      btnGroup.appendChild(btnHead);
      btnGroup.appendChild(el('p', { class: 'muted small hero-sub-help' },
        ['Rendered under the hero subheading. Drag the handle ↕ to reorder.']));

      const btnList = el('div');
      function renderButtons() {
        btnList.innerHTML = '';
        if (!d.buttons.length) {
          btnList.appendChild(el('p', { class: 'muted smaller' },
            ['No buttons yet — click "+ Add button" above.']));
          return;
        }
        d.buttons.forEach((btn, idx) => {
          const row = el('div', {
            style: 'display: grid; gap: 8px; padding: 12px; border: 1px solid var(--border); border-radius: 8px; margin-bottom: 8px;' });
          const head = el('div', { style: 'display: flex; gap: 6px; align-items: center;' }, [
            el('strong', { style: 'flex: 1;' }, ['Button ' + (idx + 1)]),
            el('button', { type: 'button', class: 'btn btn-sm', title: 'Move up',
              onclick: () => {
                if (idx > 0) {
                  const t = d.buttons[idx]; d.buttons[idx] = d.buttons[idx - 1];
                  d.buttons[idx - 1] = t; renderButtons(); notifyChange();
                }
              } }, ['↑']),
            el('button', { type: 'button', class: 'btn btn-sm', title: 'Move down',
              onclick: () => {
                if (idx < d.buttons.length - 1) {
                  const t = d.buttons[idx]; d.buttons[idx] = d.buttons[idx + 1];
                  d.buttons[idx + 1] = t; renderButtons(); notifyChange();
                }
              } }, ['↓']),
            el('button', { type: 'button', class: 'btn btn-sm', title: 'Remove',
              onclick: () => { d.buttons.splice(idx, 1); renderButtons(); notifyChange(); } },
              ['Remove']),
          ]);
          row.appendChild(head);
          const bind = (key, lbl, ph, type) => {
            const inp = el('input', { type: type || 'text',
              value: btn[key] != null ? String(btn[key]) : '',
              placeholder: ph || '',
              oninput: e => { btn[key] = e.target.value; notifyChange(); } });
            return el('label', {}, [lbl, inp]);
          };
          row.appendChild(bind('label', 'Label', 'Find a Meeting'));
          row.appendChild(bind('url', 'URL', '/meetings or https://…'));
          const styleSel = el('select', {
            onchange: e => { btn.style = e.target.value; notifyChange(); } });
          [['primary', 'Primary (filled)'], ['ghost', 'Ghost (outline)']].forEach(([v, lbl]) => {
            const o = el('option', { value: v }, [lbl]);
            if ((btn.style || 'primary') === v) o.selected = true;
            styleSel.appendChild(o);
          });
          row.appendChild(el('label', {}, ['Style', styleSel]));
          const newTabLbl = el('label', { class: 'be-row' });
          const newTabCb = el('input', { type: 'checkbox',
            checked: btn.open_in_new_tab ? 'checked' : null,
            onchange: e => { btn.open_in_new_tab = e.target.checked; notifyChange(); } });
          newTabLbl.appendChild(newTabCb);
          newTabLbl.appendChild(el('span', {}, ['Open in new tab']));
          row.appendChild(newTabLbl);

          // Optional icons + custom colors (collapsed by default to keep
          // the row compact — admins who only need a label + URL aren't
          // dazzled by ten extra inputs).
          const adv = el('details', {});
          adv.appendChild(el('summary', { class: 'muted smaller' },
            ['Advanced (icons, custom colours)']));
          adv.appendChild(bind('icon_before', 'Icon before', 'lucide name (e.g. calendar)'));
          adv.appendChild(bind('icon_before_color', 'Before-icon color', '#ffffff'));
          adv.appendChild(bind('icon_before_size', 'Before-icon size (px)', '24', 'number'));
          adv.appendChild(bind('icon_after', 'Icon after', 'lucide name (e.g. arrow-right)'));
          adv.appendChild(bind('icon_after_color', 'After-icon color', '#ffffff'));
          adv.appendChild(bind('icon_after_size', 'After-icon size (px)', '24', 'number'));
          adv.appendChild(bind('custom_bg_color', 'Custom bg (primary only)', '#1d4ed8'));
          adv.appendChild(bind('custom_text_color', 'Custom text (primary only)', '#ffffff'));
          row.appendChild(adv);
          btnList.appendChild(row);
        });
      }
      renderButtons();
      btnGroup.appendChild(btnList);

      wrap.appendChild(btnGroup);

      return wrap;
    }

    return { renderHeroBody };
  };
})();

// SPDX-License-Identifier: AGPL-3.0-or-later
/* Block editor: the Icon and Lottie blocks' settings forms. */
(function () {
  const { uid, loadBlockEditorIconCatalog, findIconPathsInCatalog, el, segmented, lengthField, widthValue, ALIGN_3, colorField } = window.BlockEditorParts;

  window.BlockEditorParts.iconLottieBody = function (m) {
    const { notifyChange, colorPickerWithDarkMode, uploadLottieFile } = m;

    // ── Icon block ────────────────────────────────────────────────
    // Wires into the shared icon-picker-modal (the same modal that
    // powers nav-link / footer / homepage icons): the picker writes to
    // the hidden `name`/`size` inputs by ID and dispatches input events,
    // which our oninput handlers catch to mirror the values onto
    // `b.data` and refresh the live preview.
    function renderIconBody(b) {
      const d = b.data;
      // Make sure each colour-mode field has a sane default so the
      // picker UI shows a coherent state on first open.
      if (d.color_dark_mode == null) d.color_dark_mode = 'same';
      if (d.size == null || d.size === '') d.size = 32;
      if (!d.align) d.align = 'center';
      const idBase = 'be-icon-' + (b.id || uid());
      const nameId = idBase + '-name';
      const sizeId = idBase + '-size';
      const colorSinkId = idBase + '-color-sink';

      // Live VISUAL preview — fetches the Lucide catalog (cached at
      // module level so subsequent icon blocks reuse the same data),
      // looks up the picked icon's SVG paths, and renders them inline
      // at the chosen size + colour. Custom icons (`custom:<id>`) point
      // at /pub/icon/<id>. Size is applied as `font-size` on the wrapper
      // because `.icon` is sized in 1em. Light colour is applied as a
      // direct CSS `color`; dark-mode colour is intentionally NOT shown
      // here — admins flip the page theme to see the dark variant in
      // place. Alignment + URL are styling concerns of the rendered
      // page, not the preview.
      const SVG_ATTRS = 'viewBox="0 0 24 24" fill="none" stroke="currentColor" ' +
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"';
      const visualEl = el('div', { class: 'be-icon-visual' });
      const visualMeta = el('div', { class: 'be-icon-visual-meta muted smaller' });
      const previewCard = el('div', { class: 'be-icon-preview-card' },
        [visualEl, visualMeta]);

      function renderVisualPreview() {
        const name = d.name || '';
        const px = parseInt(d.size, 10) || 32;
        // Wrapper styles drive the icon size (font-size cascades into
        // `.icon { width: 1em; height: 1em }`) and colour. Strip prior
        // inline style so toggling Clear on the colour picker actually
        // resets to the default ink colour.
        const styles = ['font-size: ' + px + 'px'];
        if (d.color) styles.push('color: ' + d.color);
        visualEl.setAttribute('style', styles.join('; '));
        visualEl.innerHTML = '';
        if (!name) {
          visualEl.classList.add('is-empty');
          visualEl.textContent = 'Pick an icon to preview';
          visualMeta.textContent = (d.size || 32) + 'px · no icon';
          return;
        }
        visualEl.classList.remove('is-empty');
        visualMeta.textContent = name + ' · ' + px + 'px' +
          (d.color ? ' · ' + d.color : '');
        if (name.indexOf('custom:') === 0) {
          // Custom icon — server-side route serves the SVG/PNG bytes.
          // Use width/height of 1em so it follows font-size like the
          // Lucide SVGs do.
          const cid = name.split(':', 2)[1] || '';
          const img = document.createElement('img');
          img.className = 'icon icon-custom';
          img.setAttribute('alt', '');
          img.src = '/pub/icon/' + encodeURIComponent(cid);
          visualEl.appendChild(img);
          return;
        }
        // Lucide — load the catalog if not yet loaded, then look up
        // the matching paths. While the fetch is in flight, show the
        // ref name; if not found at all, fall through to an "unknown"
        // hint so the admin notices a stale icon ref.
        loadBlockEditorIconCatalog().then(catalog => {
          if ((d.name || '') !== name) return;  // stale callback
          const paths = findIconPathsInCatalog(catalog, name);
          if (paths) {
            visualEl.innerHTML = '<svg class="icon" ' + SVG_ATTRS + '>' + paths + '</svg>';
          } else {
            visualEl.classList.add('is-empty');
            visualEl.textContent = 'Unknown icon: ' + name;
          }
        });
      }

      const nameInput = el('input', {
        type: 'hidden', id: nameId, value: d.name || '',
        oninput: e => { d.name = e.target.value || ''; renderVisualPreview(); notifyChange(); },
      });
      const sizeInput = el('input', {
        type: 'hidden', id: sizeId, value: d.size == null ? '' : String(d.size),
        oninput: e => {
          const n = parseInt(e.target.value, 10);
          d.size = isNaN(n) ? 32 : Math.max(8, Math.min(256, n));
          renderVisualPreview(); notifyChange();
        },
      });
      // Sink for the picker's color-target — required by the picker
      // even though we ignore its value (block colour is driven by
      // the dark-mode picker further down).
      const colorSink = el('input', { type: 'hidden', id: colorSinkId, value: '' });

      const trigger = el('button', {
        type: 'button', class: 'btn icon-picker-trigger be-icon-picker-trigger',
        'data-open-icon-picker': '',
        'data-icon-target': '#' + nameId,
        'data-color-target': '#' + colorSinkId,
        'data-size-target': '#' + sizeId,
      }, ['Pick an icon…']);

      // Manual size override (slider) — separate from the modal's
      // size slider so the admin can tweak it after closing the
      // picker without re-opening it. Updates the same hidden input.
      const sizeOut = el('output', {}, [(d.size || 32) + 'px']);
      const sizeSlider = el('input', {
        type: 'range', min: '8', max: '256', step: '1',
        value: String(d.size || 32),
        oninput: e => {
          const n = parseInt(e.target.value, 10);
          d.size = isNaN(n) ? 32 : Math.max(8, Math.min(256, n));
          sizeOut.textContent = d.size + 'px';
          sizeInput.value = String(d.size);
          renderVisualPreview();
          notifyChange();
        },
      });

      // Alignment toggle (left / center / right) mirrors the image
      // block's pattern.
      const alignTog = segmented(ALIGN_3, d.align || 'center',
        v => { d.align = v; notifyChange(); });

      const colorWrap = colorPickerWithDarkMode({
        value: d.color || '',
        valueDark: d.color_dark || '',
        mode: d.color_dark_mode || 'same',
        onChange: (v, dark, mode) => {
          d.color = v;
          d.color_dark = dark;
          d.color_dark_mode = mode;
          renderVisualPreview();
          notifyChange();
        },
      });

      // Optional click-through link.
      const urlInput = el('input', {
        type: 'text', value: d.url || '',
        placeholder: 'https://… (optional)',
        oninput: e => { d.url = e.target.value || ''; notifyChange(); },
      });
      const newTabChk = el('input', {
        type: 'checkbox', checked: d.new_tab ? 'checked' : null,
        onchange: e => { d.new_tab = e.target.checked; notifyChange(); },
      });

      // Kick off the initial render — for an existing block this
      // populates the preview with the stored icon at the stored
      // size + colour; for a fresh block it shows the empty state.
      renderVisualPreview();

      return el('div', { class: 'be-body' }, [
        el('label', {}, ['Icon', trigger]),
        nameInput, sizeInput, colorSink,
        previewCard,
        el('label', {}, [el('span', {}, ['Size ', sizeOut]), sizeSlider]),
        el('div', { class: 'be-field' }, [el('span', {}, ['Alignment']), alignTog]),
        el('label', {}, ['Colour', colorWrap]),
        el('label', {}, ['Link URL', urlInput]),
        el('label', { class: 'be-row' }, [newTabChk,
          el('span', {}, ['Open link in new tab'])]),
      ]);
    }

    // ── Lottie block ──────────────────────────────────────────────
    // Settings UI for an embedded Lottie animation. Provides a URL
    // input + Upload button (the same /tspro/files/upload endpoint the
    // image block uses, accepting JSON), the standard alignment + width
    // controls, plus loop / autoplay / speed knobs.
    //
    // Live preview: lottie-web is loaded on-demand on first lottie-block
    // open; the preview stage itself is mounted into the modal so admins
    // see the actual animation before saving.
    let _lottieEditorLoader = null;
    function ensureLottieEditorLib() {
      if (window.lottie) return Promise.resolve(window.lottie);
      if (_lottieEditorLoader) return _lottieEditorLoader;
      _lottieEditorLoader = new Promise(function (resolve, reject) {
        var s = document.createElement('script');
        // The page editor lives under the admin tree, so the asset
        // resolves relative to /static — mirroring the URL the public
        // page template uses via url_for. Hardcoded path is fine here:
        // both the editor template and frontend page template reference
        // the same vendored file, and the vendor dir doesn't move.
        s.src = '/static/vendor/lottie/lottie.min.js';
        s.async = true;
        s.onload = function () { resolve(window.lottie); };
        s.onerror = function () { reject(new Error('lottie load failed')); };
        document.head.appendChild(s);
      });
      return _lottieEditorLoader;
    }

    function renderLottieBody(b) {
      const d = b.data;
      // Defensive defaults — older blocks saved before these fields
      // existed get sensible values without forcing a migration.
      if (d.loop == null) d.loop = true;
      if (d.autoplay == null) d.autoplay = true;
      if (d.speed == null || d.speed === '') d.speed = 1;
      if (d.max_width_pct == null) d.max_width_pct = 100;
      if (!d.align) d.align = 'center';
      if (!d.renderer) d.renderer = 'svg';
      if (!d.playback) d.playback = 'auto';

      // Live preview — the stage where lottie-web mounts the SVG.
      // Recreated on every src/render-option change so we don't have to
      // reach into lottie-web's instance to update the renderer mid-flight.
      const stage = el('div', { class: 'be-lottie-stage' });
      const meta = el('div', { class: 'muted smaller be-lottie-meta' },
        ['Pick a Lottie JSON to preview']);
      let _anim = null;
      let _hoverHandlers = null;
      function teardownAnim() {
        if (_hoverHandlers) {
          stage.removeEventListener('mouseenter', _hoverHandlers.enter);
          stage.removeEventListener('mouseleave', _hoverHandlers.leave);
          _hoverHandlers = null;
        }
        if (_anim) { try { _anim.destroy(); } catch (e) { /* noop */ } }
        _anim = null;
        // Reset to fallback aspect-ratio so a freshly-loaded animation
        // re-stamps the var on its own DOMLoaded event.
        stage.style.removeProperty('--lottie-ratio');
        stage.innerHTML = '';
      }
      function attachHoverPreview(stageEl, anim) {
        var watcher = null;
        function clearWatcher() {
          if (watcher) {
            anim.removeEventListener('enterFrame', watcher);
            watcher = null;
          }
        }
        function enter() {
          clearWatcher();
          anim.setDirection(1); anim.play();
        }
        function leave() {
          clearWatcher();
          anim.setDirection(-1);
          watcher = function () {
            if (anim.currentFrame <= 0.5) {
              clearWatcher();
              anim.goToAndStop(0, true);
            }
          };
          anim.addEventListener('enterFrame', watcher);
          anim.play();
        }
        stageEl.addEventListener('mouseenter', enter);
        stageEl.addEventListener('mouseleave', leave);
        return { enter: enter, leave: leave };
      }
      function renderPreview() {
        teardownAnim();
        const src = (d.src || '').trim();
        if (!src) {
          meta.textContent = 'Pick a Lottie JSON to preview';
          stage.classList.add('is-empty');
          stage.textContent = 'No animation yet';
          return;
        }
        stage.classList.remove('is-empty');
        stage.textContent = '';
        const isHover = d.playback === 'hover';
        meta.textContent = src + ' · ' + (d.renderer || 'svg') +
          ' · ' + (isHover ? 'hover-play' : (d.autoplay ? 'autoplay' : 'manual')) +
          ' · ' + (d.loop ? 'loop' : 'no loop') +
          ' · ' + (d.speed || 1) + 'x';
        ensureLottieEditorLib().then(function (lottie) {
          if ((d.src || '').trim() !== src) return;  // stale callback
          _anim = lottie.loadAnimation({
            container: stage,
            renderer: d.renderer || 'svg',
            loop: !!d.loop,
            autoplay: !isHover && !!d.autoplay,
            path: src,
          });
          var sp = parseFloat(d.speed);
          if (!isNaN(sp) && sp > 0) _anim.setSpeed(sp);
          // Stamp aspect-ratio onto the stage so the preview matches the
          // animation's intrinsic shape (mirrors the public init script).
          _anim.addEventListener('DOMLoaded', function () {
            var ad = _anim && _anim.animationData;
            if (ad && ad.w && ad.h) {
              stage.style.setProperty('--lottie-ratio', ad.w + ' / ' + ad.h);
            }
            if (isHover) _anim.goToAndStop(0, true);
          });
          if (isHover) _hoverHandlers = attachHoverPreview(stage, _anim);
        }).catch(function (err) {
          stage.classList.add('is-empty');
          meta.textContent = 'Failed to load lottie-web: ' + (err.message || err);
        });
      }

      function setSrc(src) {
        d.src = src || '';
        srcInput.value = d.src;
        renderPreview();
        notifyChange();
      }

      const srcInput = el('input', {
        type: 'text', value: d.src || '',
        placeholder: '/pub/<filename>.json or external URL',
        oninput: e => { d.src = e.target.value; renderPreview(); notifyChange(); },
      });
      const uploadInput = el('input', {
        type: 'file', accept: '.json,.lottie,application/json',
        style: 'display: none',
        onchange: e => uploadLottieFile(e.target.files[0], setSrc),
      });
      const uploadBtn = el('button', {
        type: 'button', class: 'btn btn-sm be-image-upload',
        onclick: () => uploadInput.click(),
      }, ['⬆ Upload .json']);
      // Lotties already uploaded, from the File Browser (opened on its
      // Lottie kind).
      const browseBtn = window.tspPickFile ? el('button', {
        type: 'button', class: 'btn btn-sm be-image-browse',
        onclick: () => window.tspPickFile('lottie', it => {
          if (it && it.original_filename) setSrc('/pub/' + it.original_filename);
        }),
      }, ['📁 Choose from File Browser']) : null;
      const sourceRow = el('div', { class: 'be-image-source-row' },
        [browseBtn, uploadBtn, uploadInput]);

      // Width, as on the image block.
      const widthField = lengthField(widthValue(d), v => {
        d.width = v;
        d.max_width_pct = 100;
        notifyChange();
      });

      // Alignment toggle — same pattern as the image / icon blocks.
      const alignTog = segmented(ALIGN_3, d.align || 'center',
        v => { d.align = v; notifyChange(); });

      // Playback mode — `auto` honours autoplay+loop directly; `hover`
      // parks the animation at frame 0 and plays forward only while
      // hovered, gracefully reversing back to frame 0 on leave. The
      // autoplay checkbox is hidden in hover mode since it's implicit.
      const playbackSel = el('select', {
        onchange: e => {
          d.playback = e.target.value;
          autoplayLabel.hidden = d.playback === 'hover';
          renderPreview(); notifyChange();
        },
      }, [['auto', 'Autoplay'], ['hover', 'Play on hover (reverse on leave)']]
        .map(([v, lbl]) => {
          const o = el('option', { value: v }, [lbl]);
          if ((d.playback || 'auto') === v) o.selected = true;
          return o;
        }));

      // Loop + autoplay checkboxes.
      const loopChk = el('input', {
        type: 'checkbox', checked: d.loop ? 'checked' : null,
        onchange: e => { d.loop = e.target.checked; renderPreview(); notifyChange(); },
      });
      const autoplayChk = el('input', {
        type: 'checkbox', checked: d.autoplay ? 'checked' : null,
        onchange: e => { d.autoplay = e.target.checked; renderPreview(); notifyChange(); },
      });
      const autoplayLabel = el('label', { class: 'be-row' },
        [autoplayChk, el('span', {}, ['Autoplay'])]);
      autoplayLabel.hidden = d.playback === 'hover';

      // Speed slider — 0.25x..3x in 0.25 steps. Output reads back the
      // current multiplier so admins can dial in slow / fast.
      const speedOut = el('output', {}, [(d.speed || 1) + 'x']);
      const speedSlider = el('input', {
        type: 'range', min: '0.25', max: '3', step: '0.25',
        value: String(d.speed || 1),
        oninput: e => {
          d.speed = parseFloat(e.target.value) || 1;
          speedOut.textContent = d.speed + 'x';
          if (_anim) _anim.setSpeed(d.speed);
          notifyChange();
        },
      });

      // Renderer toggle — svg (sharp, default) vs canvas (faster for
      // heavy animations). Changing the renderer rebuilds the preview.
      const rendererSel = el('select', {
        onchange: e => { d.renderer = e.target.value; renderPreview(); notifyChange(); },
      }, [['svg', 'SVG (sharp, default)'], ['canvas', 'Canvas (faster for heavy animations)']]
        .map(([v, lbl]) => {
          const o = el('option', { value: v }, [lbl]);
          if ((d.renderer || 'svg') === v) o.selected = true;
          return o;
        }));

      // Background colour — most lottie animations are transparent;
      // this paints the figure behind the stage so admins can sit a
      // light animation on a dark backing or vice versa.
      const bgInput = colorField({ value: d.bg_color || '', placeholder: 'Transparent',
        onChange: v => { d.bg_color = v; notifyChange(); } });

      const previewCard = el('div', { class: 'be-lottie-preview-card' },
        [stage, meta]);

      // Initial render.
      renderPreview();

      return el('div', { class: 'be-body' }, [
        el('label', {}, ['Lottie source', srcInput]),
        sourceRow,
        previewCard,
        el('div', { class: 'be-field' }, [el('span', {}, ['Width']), widthField]),
        el('div', { class: 'be-field' }, [el('span', {}, ['Alignment']), alignTog]),
        el('label', {}, ['Playback', playbackSel]),
        el('label', { class: 'be-row' }, [loopChk, el('span', {}, ['Loop'])]),
        autoplayLabel,
        el('label', {}, [el('span', {}, ['Speed ', speedOut]), speedSlider]),
        el('label', {}, ['Renderer', rendererSel]),
        el('div', { class: 'be-field' }, [el('span', {}, ['Background colour']), bgInput]),
      ]);
    }

    return { renderIconBody, renderLottieBody };
  };
})();

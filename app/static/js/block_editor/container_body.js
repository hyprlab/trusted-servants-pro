// SPDX-License-Identifier: AGPL-3.0-or-later
/* Block editor: the Container block's settings form and its list of
   child blocks. */
(function () {
  const { el, segmented, colorField, withHelp } = window.BlockEditorParts;

  window.BlockEditorParts.containerBody = function (m) {
    const { notifyChange, render, renderBlocksList, dynbgTrigger, colorPickerWithDarkMode } = m;

    // ── Container block ───────────────────────────────────────────
    // Nested layout primitive: holds child blocks AND carries a deep
    // set of layout / visual / hover controls. The settings panels
    // are folded into <details> groups so the body stays compact even
    // when the admin is only adjusting one corner of the styling.
    function renderContainerBody(b) {
      const d = b.data;
      // Make sure the recursion target exists. Old container rows
      // saved before `data.blocks` was added would otherwise crash
      // findContainerBlocks.
      if (!Array.isArray(d.blocks)) d.blocks = [];

      const wrap = el('div', { class: 'be-body be-container-body' });

      // Helper: a single-row labelled control. Used by the panels below
      // so they all share alignment + spacing.
      function row(label, control, hint) {
        const r = el('div', { class: 'be-container-row' });
        r.appendChild(el('span', { class: 'be-container-row-lbl' }, withHelp(label, hint)));
        r.appendChild(control);
        return r;
      }
      function selectInput(value, options, oninput) {
        // A few short options read better as a segmented control.
        const chars = options.reduce((n, [, lbl]) => n + String(lbl).length, 0);
        if (options.length <= 5 && chars <= 36) {
          return segmented(options, value, oninput);
        }
        const sel = el('select', { onchange: e => oninput(e.target.value) });
        options.forEach(([v, lbl]) => {
          const o = el('option', { value: v }, [lbl]);
          if (String(value) === String(v)) o.selected = true;
          sel.appendChild(o);
        });
        return sel;
      }
      function textInput(value, placeholder, oninput) {
        return el('input', {
          type: 'text', value: value == null ? '' : String(value),
          placeholder: placeholder || '',
          oninput: e => oninput(e.target.value),
        });
      }
      function numInput(value, min, max, oninput, suffix) {
        const inp = el('input', {
          type: 'number', value: value == null ? '' : String(value),
          min: String(min), max: String(max), step: '1',
          oninput: e => {
            const n = parseInt(e.target.value, 10);
            oninput(isNaN(n) ? 0 : n);
          },
        });
        return suffix ? el('span', { class: 'be-container-num-wrap' },
          [inp, el('span', { class: 'be-container-num-suffix muted smaller' }, [suffix])]) : inp;
      }
      function colorPair(value, oninput) {
        return colorField({ value: value || '', placeholder: 'None',
          onChange: v => { oninput(v); notifyChange(); } });
      }

      // ── Label panel (admin-only) ──────────────────────────────────
      // Sits above Layout because it's the first thing an admin scans
      // when they open a container's settings: "what is this container
      // for?" Public render ignores the field; the structure tree uses
      // it as the row's primary heading when set, so admins can label
      // a container "Officers" or "Footer band" and see that label
      // immediately in the structure card.
      const labelPanel = el('details', { class: 'be-container-panel', open: 'open' }, [
        el('summary', {}, ['Label']),
      ]);
      const labelBody = el('div', { class: 'be-container-panel-body' });
      labelBody.appendChild(row('Label',
        textInput(d.label || '', 'Optional admin-only name (e.g. "Officers")',
          v => { d.label = v; notifyChange(); }),
        'Shows in the structure tree only — public visitors never see it.'));
      labelPanel.appendChild(labelBody);
      wrap.appendChild(labelPanel);

      // ── Card style panel ─────────────────────────────────────────
      // Opts the container into the site-wide Primary or Secondary
      // card design tokens. When set, the container picks up the
      // matching bg + border + shadow + hover lift centrally from
      // Design → Cards, so every container with the same
      // setting updates together when the admin tweaks the tokens.
      // "None" leaves the per-container inline styles alone (admins
      // can still hand-tune bg / border / shadow on this same block).
      const cardStylePanel = el('details', { class: 'be-container-panel', open: 'open' }, [
        el('summary', {}, ['Card style']),
      ]);
      const cardStyleBody = el('div', { class: 'be-container-panel-body' });
      cardStyleBody.appendChild(row('Use card tokens',
        selectInput(d.card_style || '', [
          ['', 'None · custom (use the controls below)'],
          ['primary', 'Primary card · meeting-card look'],
          ['secondary', 'Secondary card · feature-card look'],
        ], v => {
          d.card_style = v || '';
          notifyChange();
        }),
        'Linking to a card token makes this container inherit the matching primary or secondary card visuals from Design → Cards. Any per-container bg / border / shadow you set below still applies on top, so you can tweak this single container without losing the shared baseline.'));
      cardStylePanel.appendChild(cardStyleBody);
      wrap.appendChild(cardStylePanel);

      // ── Layout panel (display, flex/grid axes, gap) ──────────────
      const layoutPanel = el('details', { class: 'be-container-panel', open: 'open' }, [
        el('summary', {}, ['Layout']),
      ]);
      const layoutBody = el('div', { class: 'be-container-panel-body' });
      layoutBody.appendChild(row('Display',
        selectInput(d.display || 'flex', [
          ['flex', 'Flex'], ['grid', 'Grid'],
        ], v => { d.display = v; render(); notifyChange(); })));
      // Flex-only controls. Grid swaps in `grid-template-columns` below.
      const flexBox = el('div', { class: 'be-container-flex-controls' });
      flexBox.appendChild(row('Direction',
        selectInput(d.direction || 'column', [
          ['row', 'Row →'], ['column', 'Column ↓'],
          ['row-reverse', 'Row reverse ←'], ['column-reverse', 'Column reverse ↑'],
        ], v => { d.direction = v; notifyChange(); })));
      const _mobileDirRow = row('Mobile direction',
        selectInput(d.mobile_direction || '', [
          ['', 'Auto · stack as column (default)'],
          ['column', 'Column ↓'],
          ['column-reverse', 'Column reverse ↑ · bottom child first'],
          ['row', 'Row → · keep side-by-side'],
          ['row-reverse', 'Row reverse ← · keep side-by-side, swap order'],
        ], v => { d.mobile_direction = v; notifyChange(); }),
        'Applies at ≤720 px. Default collapses any row into a stacked column; column-reverse surfaces the bottom child first on phones.');
      _mobileDirRow.classList.add('be-container-row--mobile-section');
      _mobileDirRow.setAttribute('data-rs-legacy', '');
      flexBox.appendChild(_mobileDirRow);
      flexBox.appendChild(row('Wrap',
        (function () {
          const cb = el('input', {
            type: 'checkbox', checked: d.wrap ? 'checked' : null,
            onchange: e => { d.wrap = e.target.checked; notifyChange(); },
          });
          return el('label', { class: 'be-container-checkbox' }, [cb, el('span', {}, ['Wrap children to next line'])]);
        })()));
      flexBox.style.display = (d.display === 'grid') ? 'none' : '';
      layoutBody.appendChild(flexBox);

      // ── Grid controls (GUI-friendly column editor) ───────────────
      // The legacy single text input forced admins to type CSS like
      // `repeat(3, 1fr)`. The expanded UI gives a column-count stepper,
      // per-column track selectors with common presets (`1fr`, `2fr`,
      // `auto`, fixed px, percentages), a live proportion preview bar,
      // and an escape-hatch raw-CSS field for power users / values
      // that can't round-trip through the GUI parser.
      //
      // `d.grid_columns` stays a single CSS string (matching the
      // public renderer's contract). Round-tripping:
      //   • `repeat(N, X)`  → expanded to N copies of X
      //   • `1fr 2fr 1fr`    → split on whitespace
      //   • Anything containing parentheses (calc(), minmax(), etc.)
      //     pops the UI into Advanced mode automatically — round-
      //     tripping arbitrary CSS through chips would lose info.
      const TRACK_PRESETS = [
        { v: '1fr', label: '1fr · equal share' },
        { v: '2fr', label: '2fr · double share' },
        { v: '3fr', label: '3fr · triple share' },
        { v: 'auto', label: 'auto · size to content' },
        { v: 'min-content', label: 'min-content' },
        { v: 'max-content', label: 'max-content' },
        { v: '80px',  label: '80 px' },
        { v: '120px', label: '120 px' },
        { v: '160px', label: '160 px' },
        { v: '200px', label: '200 px' },
        { v: '240px', label: '240 px' },
        { v: '320px', label: '320 px' },
        { v: '25%', label: '25 %' },
        { v: '33%', label: '33 %' },
        { v: '50%', label: '50 %' },
        { v: '66%', label: '66 %' },
        { v: '75%', label: '75 %' },
      ];
      function parseTracks(s) {
        s = (s || '').trim();
        if (!s) return ['1fr', '1fr'];
        const m = s.match(/^repeat\(\s*(\d+)\s*,\s*(.+?)\s*\)$/);
        if (m) {
          const n = Math.max(1, Math.min(12, parseInt(m[1], 10)));
          return Array(n).fill(m[2].trim());
        }
        // Anything else with parens (calc / minmax / fit-content / …)
        // can't round-trip safely through track chips. Signal "complex"
        // so the UI falls back to advanced mode.
        if (s.includes('(') || s.includes(')')) return null;
        const parts = s.split(/\s+/).filter(Boolean);
        return parts.length ? parts : null;
      }
      function serializeTracks(tracks) {
        if (tracks.length > 1 && tracks.every(t => t === tracks[0])) {
          return 'repeat(' + tracks.length + ', ' + tracks[0] + ')';
        }
        return tracks.join(' ');
      }
      // Convert a track value to a relative weight for the preview bar.
      // `*fr` → fr value; `auto` / content keywords → 1; px → px/100; % → fraction.
      // Approximate but good enough for proportional visualisation.
      function trackWeight(t) {
        if (!t) return 1;
        if (/fr$/i.test(t)) return parseFloat(t) || 1;
        if (/^(auto|min-content|max-content)$/i.test(t)) return 1;
        if (/px$/i.test(t)) return Math.max(0.4, parseFloat(t) / 100);
        if (/%$/.test(t)) return Math.max(0.2, parseFloat(t) / 100);
        return 1;
      }

      const gridBox = el('div', { class: 'be-container-grid-controls' });
      // `forceAdvanced` lets the admin opt INTO the raw text input
      // even when the current value would round-trip cleanly. The
      // parser's `null` return is the AUTOMATIC trigger (calc/minmax/
      // etc. that the GUI can't represent); this flag is the manual
      // override. Both paths land in the same advanced branch below.
      let forceAdvanced = false;

      function renderGridBox() {
        gridBox.innerHTML = '';
        let tracks = parseTracks(d.grid_columns);
        const isAdvanced = forceAdvanced || tracks === null;
        if (isAdvanced) {
          gridBox.appendChild(row('Columns',
            textInput(d.grid_columns || 'repeat(2, 1fr)',
              'e.g. repeat(3, minmax(0, 1fr)) or calc(50% - 1rem) 1fr',
              v => { d.grid_columns = v; notifyChange(); }),
            'Raw CSS grid-template-columns — used for values the visual editor cannot round-trip (calc, minmax, fit-content, …).'));
          const visualBtn = el('button', {
            type: 'button', class: 'btn btn-sm be-grid-advanced-toggle',
            onclick: () => {
              const t = parseTracks(d.grid_columns);
              if (t) {
                // Round-trip cleanly back to the GUI.
                d.grid_columns = serializeTracks(t);
                forceAdvanced = false;
                renderGridBox();
                notifyChange();
              } else {
                // Value is too complex (calc / minmax / etc.) to
                // represent with chips. Reset to a known-good starting
                // point so the visual editor has somewhere to land,
                // and only commit that change when the admin OKs it.
                if (!confirm(
                  'The current value uses CSS the visual editor can\'t round-trip. ' +
                  'Reset to a 2-column layout (repeat(2, 1fr)) to use the visual editor?'
                )) return;
                d.grid_columns = 'repeat(2, 1fr)';
                forceAdvanced = false;
                renderGridBox();
                notifyChange();
              }
            },
          }, ['Switch to visual editor']);
          gridBox.appendChild(visualBtn);
          return;
        }

        // Column count stepper
        const stepper = el('div', { class: 'be-grid-stepper' });
        const minus = el('button', {
          type: 'button', class: 'btn btn-sm', 'aria-label': 'Remove column',
          onclick: () => {
            if (tracks.length > 1) {
              tracks.pop();
              d.grid_columns = serializeTracks(tracks);
              renderGridBox(); notifyChange();
            }
          },
        }, ['−']);
        const plus = el('button', {
          type: 'button', class: 'btn btn-sm', 'aria-label': 'Add column',
          onclick: () => {
            if (tracks.length < 12) {
              tracks.push('1fr');
              d.grid_columns = serializeTracks(tracks);
              renderGridBox(); notifyChange();
            }
          },
        }, ['+']);
        const countOut = el('span', { class: 'be-grid-count' },
          [String(tracks.length) + (tracks.length === 1 ? ' column' : ' columns')]);
        stepper.appendChild(minus);
        stepper.appendChild(countOut);
        stepper.appendChild(plus);
        gridBox.appendChild(row('Column count', stepper));

        // Equal-distribution quick presets — collapse to repeat(N, 1fr)
        // for the most common "I just want N evenly-spaced columns" path.
        const equalRow = el('div', { class: 'be-grid-presets' });
        [2, 3, 4].forEach(n => {
          const btn = el('button', {
            type: 'button',
            class: 'btn btn-sm' + (
              tracks.length === n && tracks.every(t => t === '1fr') ? ' active' : ''),
            onclick: () => {
              tracks = Array(n).fill('1fr');
              d.grid_columns = serializeTracks(tracks);
              renderGridBox(); notifyChange();
            },
          }, [String(n) + ' equal']);
          equalRow.appendChild(btn);
        });
        // Sidebar+main and main+sidebar shortcuts — common page recipes
        // that need a one-click setting rather than a 2-step (count → custom).
        const sidebars = [
          { tracks: ['260px', '1fr'], lbl: 'Sidebar + main' },
          { tracks: ['1fr', '260px'], lbl: 'Main + sidebar' },
          { tracks: ['1fr', '2fr'],   lbl: '1 : 2' },
          { tracks: ['2fr', '1fr'],   lbl: '2 : 1' },
        ];
        sidebars.forEach(p => {
          const isActive = tracks.length === p.tracks.length
                           && tracks.every((t, i) => t === p.tracks[i]);
          const btn = el('button', {
            type: 'button',
            class: 'btn btn-sm' + (isActive ? ' active' : ''),
            onclick: () => {
              tracks = p.tracks.slice();
              d.grid_columns = serializeTracks(tracks);
              renderGridBox(); notifyChange();
            },
          }, [p.lbl]);
          equalRow.appendChild(btn);
        });
        gridBox.appendChild(row('Quick presets', equalRow));

        // Per-track selectors — one row per column.
        const tracksWrap = el('div', { class: 'be-grid-tracks' });
        tracks.forEach((track, i) => {
          const trackRow = el('div', { class: 'be-grid-track-row' });
          trackRow.appendChild(el('span', { class: 'be-grid-track-label' },
            ['Col ' + (i + 1)]));
          const isPreset = TRACK_PRESETS.some(p => p.v === track);
          const sel = el('select', { class: 'be-grid-track-select' });
          TRACK_PRESETS.forEach(p => {
            const o = el('option', { value: p.v }, [p.label]);
            if (p.v === track) o.selected = true;
            sel.appendChild(o);
          });
          const customOpt = el('option', { value: '__custom' }, ['Custom value…']);
          if (!isPreset) customOpt.selected = true;
          sel.appendChild(customOpt);
          const customInp = el('input', {
            type: 'text', class: 'be-grid-track-custom',
            value: isPreset ? '' : track,
            placeholder: 'e.g. 180px or minmax(120px, 1fr)',
            oninput: e => {
              const v = (e.target.value || '').trim() || '1fr';
              tracks[i] = v;
              d.grid_columns = serializeTracks(tracks);
              updatePreview();
              notifyChange();
            },
          });
          customInp.style.display = isPreset ? 'none' : '';
          sel.addEventListener('change', e => {
            const v = e.target.value;
            if (v === '__custom') {
              customInp.style.display = '';
              customInp.focus();
              const cur = (customInp.value || '').trim() || '1fr';
              tracks[i] = cur;
            } else {
              customInp.style.display = 'none';
              tracks[i] = v;
            }
            d.grid_columns = serializeTracks(tracks);
            updatePreview();
            notifyChange();
          });
          trackRow.appendChild(sel);
          trackRow.appendChild(customInp);
          tracksWrap.appendChild(trackRow);
        });
        gridBox.appendChild(row('Track sizes', tracksWrap));

        // Live preview bar — segments scaled by track weight.
        const preview = el('div', { class: 'be-grid-preview' });
        function updatePreview() {
          preview.innerHTML = '';
          tracks.forEach(t => {
            const seg = el('div', { class: 'be-grid-preview-seg' });
            seg.style.flex = trackWeight(t) + ' 0 0';
            seg.appendChild(el('span', { class: 'be-grid-preview-label' }, [t]));
            preview.appendChild(seg);
          });
        }
        updatePreview();
        gridBox.appendChild(row('Preview', preview,
          'Approximate — `*fr` units fill remaining space at runtime; px/% sit at the size shown.'));

        // Advanced escape hatch — flips into raw-CSS mode without
        // touching the current value. Useful for `calc()`, `minmax()`,
        // `fit-content()`, named lines, etc.
        const advBtn = el('button', {
          type: 'button', class: 'btn btn-sm be-grid-advanced-toggle',
          onclick: () => {
            forceAdvanced = true;
            renderGridBox();
          },
        }, ['Edit raw CSS instead']);
        gridBox.appendChild(advBtn);
      }
      renderGridBox();
      gridBox.style.display = (d.display === 'grid') ? '' : 'none';
      layoutBody.appendChild(gridBox);

      layoutBody.appendChild(row('Justify',
        selectInput(d.justify || 'flex-start', [
          ['flex-start', 'Start'], ['center', 'Center'], ['flex-end', 'End'],
          ['space-between', 'Space between'], ['space-around', 'Space around'],
          ['space-evenly', 'Space evenly'],
        ], v => { d.justify = v; notifyChange(); })));
      layoutBody.appendChild(row('Align',
        selectInput(d.align || 'stretch', [
          ['stretch', 'Stretch'], ['flex-start', 'Start'],
          ['center', 'Center'], ['flex-end', 'End'], ['baseline', 'Baseline'],
        ], v => { d.align = v; notifyChange(); })));
      layoutBody.appendChild(row('Gap',
        textInput(d.gap || '1rem', 'e.g. 1rem, 16px, 0',
          v => { d.gap = v; notifyChange(); })));
      layoutPanel.appendChild(layoutBody);
      wrap.appendChild(layoutPanel);

      // ── Spacing + width panel ────────────────────────────────────
      const spacingPanel = el('details', { class: 'be-container-panel', open: 'open' }, [
        el('summary', {}, ['Spacing & width']),
      ]);
      const spacingBody = el('div', { class: 'be-container-panel-body' });

      // ── Padding (per-side box-style) ─────────────────────────────
      // Four numeric inputs (px) laid out around a centre label so
      // the admin can see at-a-glance which input drives which side.
      // Legacy `d.padding` (CSS shorthand) stays as a fallback in the
      // renderer when all four per-side fields are empty / 0; the
      // first time an admin touches these, we seed the per-side
      // fields by parsing the legacy shorthand so simple values
      // (`1rem`, `16px`, `24px 16px`) carry forward cleanly.
      function parseCssShorthand(raw) {
        // Returns [top, right, bottom, left] as CSS-value strings
        // ("16px", "1rem", "5%") preserving the original unit, or
        // null if the shorthand can't be parsed unambiguously.
        if (raw == null) return null;
        const s = String(raw).trim();
        if (!s) return null;
        const toCssVal = (tok) => {
          const m = tok.match(/^(-?\d+(?:\.\d+)?)(px|rem|em|vh|vw|%)?$/i);
          if (!m) return null;
          const unit = (m[2] || 'px').toLowerCase();
          return m[1] + unit;
        };
        const parts = s.split(/\s+/).map(toCssVal);
        if (parts.some(p => p == null)) return null;
        if (parts.length === 1) return [parts[0], parts[0], parts[0], parts[0]];
        if (parts.length === 2) return [parts[0], parts[1], parts[0], parts[1]];
        if (parts.length === 3) return [parts[0], parts[1], parts[2], parts[1]];
        if (parts.length === 4) return parts;
        return null;
      }
      // Seed per-side fields from the legacy `padding` shorthand on
      // first edit. Only runs when ALL four per-side fields are
      // undefined AND the legacy field parses cleanly — otherwise
      // the per-side fields stay empty so the legacy shorthand
      // keeps applying via the renderer's fallback.
      function seedPerSideFromLegacy(prefix, legacyKey) {
        const has = ['_top', '_right', '_bottom', '_left'].some(suf =>
          d[prefix + suf] !== undefined && d[prefix + suf] !== '');
        if (has) return;
        const parsed = parseCssShorthand(d[legacyKey]);
        if (!parsed) return;
        d[prefix + '_top']    = parsed[0];
        d[prefix + '_right']  = parsed[1];
        d[prefix + '_bottom'] = parsed[2];
        d[prefix + '_left']   = parsed[3];
      }
      seedPerSideFromLegacy('padding', 'padding');
      seedPerSideFromLegacy('padding_mobile', 'padding_mobile');

      // Each padding side stores a full CSS-value string ("16px",
      // "2rem", "5%", etc.) so admins can mix units freely. Legacy
      // saves carried bare integers (px); the splitter below treats
      // them as px so existing containers keep their look. Empty
      // string => unset; the renderer falls back to 0 / inherits.
      const PAD_UNITS = ['px', 'rem', 'em', 'vh', 'vw', '%'];
      function splitPaddingValue(value) {
        if (value === '' || value == null) return { num: '', unit: 'px' };
        if (typeof value === 'number') return { num: String(value), unit: 'px' };
        const s = String(value).trim();
        if (!s) return { num: '', unit: 'px' };
        const m = s.match(/^(-?\d+(?:\.\d+)?)(px|rem|em|vh|vw|%)?$/i);
        if (m) {
          const unit = (m[2] || 'px').toLowerCase();
          return {
            num: m[1],
            unit: PAD_UNITS.indexOf(unit) >= 0 ? unit : 'px',
          };
        }
        return { num: s, unit: 'px' };
      }
      function combinePaddingValue(num, unit) {
        const n = String(num == null ? '' : num).trim();
        if (n === '') return '';
        const u = PAD_UNITS.indexOf(unit) >= 0 ? unit : 'px';
        return n + u;
      }
      function sideInput(value, oninput, side) {
        const parts = splitPaddingValue(value);
        const inp = el('input', {
          title: side,
          type: 'number',
          value: parts.num,
          min: '0', max: '9999', step: '1',
          // No placeholder: an empty box must read as "undefined /
          // inherit", not as the value 0. A greyed "0" here misled
          // admins into thinking a blank mobile side was set to 0
          // (it actually inherits the desktop value at ≤720px).
          'aria-label': side + ' amount',
        });
        const sel = el('select', { 'aria-label': side + ' unit', title: side + ' unit',
                                   class: 'be-pad-cell-unit-sel' });
        PAD_UNITS.forEach(u => {
          const o = el('option', { value: u }, [u]);
          if (u === parts.unit) o.selected = true;
          sel.appendChild(o);
        });
        function emit() {
          oninput(combinePaddingValue(inp.value, sel.value));
        }
        inp.addEventListener('input', emit);
        sel.addEventListener('change', emit);
        return el('span', { class: 'be-pad-cell-wrap' }, [inp, sel]);
      }
      function paddingBox(prefix, centerLabel) {
        // A box-model diagram: each side's amount on its edge of the
        // dashed box, the label in the middle (grid areas in admin/20-block-settings.css).
        const grid = el('div', { class: 'be-pad-box' });
        const side = (key, name) => el('div', { class: 'be-pad-box-cell be-pad-box-cell--' + key },
          [sideInput(d[prefix + '_' + key], v => { d[prefix + '_' + key] = v; notifyChange(); }, name)]);
        grid.appendChild(side('top', 'Top'));
        grid.appendChild(side('left', 'Left'));
        grid.appendChild(el('div', { class: 'be-pad-box-center' }, [centerLabel]));
        grid.appendChild(side('right', 'Right'));
        grid.appendChild(side('bottom', 'Bottom'));
        return grid;
      }
      const padRow = el('div', { class: 'be-container-row be-container-row--pad-box' }, [
        el('span', { class: 'be-container-row-lbl' }, ['Padding']),
        paddingBox('padding', 'Padding'),
      ]);
      spacingBody.appendChild(padRow);
      const _mobilePadRow = el('div',
        { class: 'be-container-row be-container-row--pad-box be-container-row--mobile-section' }, [
          el('span', { class: 'be-container-row-lbl' }, withHelp('Padding (mobile)',
            'Leave any side blank to inherit the matching desktop value at ≤720 px.')),
          paddingBox('padding_mobile', 'Mobile'),
        ]);
      _mobilePadRow.setAttribute('data-rs-legacy', '');
      spacingBody.appendChild(_mobilePadRow);
      spacingBody.appendChild(row('Width',
        (function () {
          const tog = el('div', { class: 'view-toggle be-container-width-toggle' });
          ['boxed', 'full'].forEach(m => {
            tog.appendChild(el('button', {
              type: 'button',
              class: 'btn btn-sm' + ((d.width_mode || 'boxed') === m ? ' active' : ''),
              'data-w': m,
            }, [m === 'boxed' ? 'Boxed' : 'Full width']));
          });
          tog.addEventListener('click', e => {
            const btn = e.target.closest('button[data-w]');
            if (!btn) return;
            d.width_mode = btn.dataset.w;
            tog.querySelectorAll('button').forEach(x =>
              x.classList.toggle('active', x === btn));
            maxWrap.style.display = (d.width_mode === 'boxed') ? '' : 'none';
            notifyChange();
          });
          return tog;
        })()));
      const maxWrap = el('div');
      maxWrap.appendChild(row('Max width',
        numInput(d.max_width == null ? 1160 : d.max_width, 320, 2400,
          v => { d.max_width = v; notifyChange(); }, 'px')));
      maxWrap.style.display = (d.width_mode || 'boxed') === 'boxed' ? '' : 'none';
      spacingBody.appendChild(maxWrap);
      spacingBody.appendChild(row('Height',
        textInput(d.height || '', 'auto — e.g. 100%, 400px',
          v => { d.height = v; notifyChange(); }),
        'Use 100% inside a grid cell so flex children can space-between to the bottom. Blank = auto-size to content.'));
      spacingBody.appendChild(row('Min height',
        textInput(d.min_height || '', 'none — e.g. 320px, 50vh',
          v => { d.min_height = v; notifyChange(); }),
        'Container will be at least this tall but can grow. Useful when content might be shorter than your visual target.'));
      spacingPanel.appendChild(spacingBody);
      wrap.appendChild(spacingPanel);

      // ── Background + border panel ────────────────────────────────
      const visualPanel = el('details', { class: 'be-container-panel', open: 'open' }, [
        el('summary', {}, ['Background & border']),
      ]);
      const visualBody = el('div', { class: 'be-container-panel-body' });
      visualBody.appendChild(row('Background',
        colorPickerWithDarkMode({
          value: d.bg_color || '',
          valueDark: d.bg_color_dark || '',
          mode: d.bg_color_dark_mode || 'same',
          placeholder: 'transparent',
          onChange: (light, dark, mode) => {
            d.bg_color = light; d.bg_color_dark = dark;
            d.bg_color_dark_mode = mode; notifyChange();
          },
        }),
        'Empty = transparent.'));
      visualBody.appendChild(row('Dynamic background',
        dynbgTrigger({
          // Resolve the classic-recipe fallback the same way the public
          // render does, so a block laid out against the old recipes
          // shows what it actually paints (and picking anything in the
          // modal stamps the version below, opting the block in).
          key: window.dynbgRenderKey
            ? window.dynbgRenderKey(d.bg_dynamic_key || '', d)
            : (d.bg_dynamic_key || ''),
          // Per-mode block (light/dark colours, randomise-colours,
          // saturation, intensity, texture). Blocks saved before the
          // light/dark split carry the flat legacy keys instead; the
          // trigger factory expands those into both modes.
          modes: (window.dynbgModesFromConfig && d.bg_dynbg_modes && typeof d.bg_dynbg_modes === 'object')
            ? window.dynbgModesFromConfig({ modes: d.bg_dynbg_modes,
                                            randomize_positions: d.bg_dynbg_randomize_positions,
                                            randomize: d.bg_dynbg_randomize })
            : ((d.bg_dynbg_modes && typeof d.bg_dynbg_modes === 'object') ? d.bg_dynbg_modes : null),
          overlay: d.bg_dynbg_overlay || '',
          colors: d.bg_dynbg_colors || [],
          scope: d.bg_dynbg_overlay_scope || '',
          noiseSize: d.bg_dynbg_overlay_size || '',
          noiseIntensity: d.bg_dynbg_overlay_intensity || '',
          randomizeColors:    !!(d.bg_dynbg_randomize_colors    || d.bg_dynbg_randomize),
          tone: (d.bg_dynbg_tone && typeof d.bg_dynbg_tone === 'object') ? d.bg_dynbg_tone : null,
          randomizePositions: !!(d.bg_dynbg_randomize_positions || d.bg_dynbg_randomize),
          // Opt-out flag — `animate: false` means "freeze movement".
          // Default is animated, so an empty/missing field means
          // "use the preset's keyframe animation".
          animateOff: d.bg_dynbg_animate === false,
          // Per-preset knobs (dot size/gap, line angle/thickness, …).
          knobs: (d.bg_dynbg_knobs && typeof d.bg_dynbg_knobs === 'object') ? d.bg_dynbg_knobs : {},
          onChange: ({key, modes, animateOff, knobs}) => {
            // Round-trip every dimension into the block data so the
            // serialised blocks_json carries the consolidated state.
            d.bg_dynamic_key = key || '';
            // Version stamp — mirrors dynbg.CONFIG_VERSION on the server
            // side. Its presence is what tells the renderer this block
            // was configured against the current recipes, so the classic
            // fallback stops applying to it.
            if (key) d.bg_dynbg_v = window.dynbgConfigVersion || 2;
            else delete d.bg_dynbg_v;
            // Per-mode block — opt-in; store the parsed object only when
            // it carries something. Once written, the flat legacy keys
            // are dropped so there's a single source of truth. The
            // renderer keeps `bg_dynbg_overlay` as an "any texture?"
            // marker (it gates dynbg-host activation), so mirror the
            // first configured overlay there.
            let _md = null;
            if (modes) {
              try { _md = typeof modes === 'string' ? JSON.parse(modes) : modes; }
              catch (_) { _md = null; }
            }
            ['bg_dynbg_colors', 'bg_dynbg_overlay_scope', 'bg_dynbg_overlay_size',
             'bg_dynbg_overlay_intensity', 'bg_dynbg_randomize_colors', 'bg_dynbg_tone',
             'bg_dynbg_randomize', 'bg_dynbg_randomize_positions'].forEach(k => { delete d[k]; });
            if (_md && typeof _md === 'object' && Object.keys(_md).length) {
              d.bg_dynbg_modes = _md;
              const anyOv = ['light', 'dark'].map(m => (_md[m] || {}).overlay).find(Boolean);
              if (anyOv) d.bg_dynbg_overlay = anyOv; else delete d.bg_dynbg_overlay;
            } else {
              delete d.bg_dynbg_modes;
              delete d.bg_dynbg_overlay;
            }
            // animate is opt-OUT — only persist `false` so the
            // common animated case stays absent from blocks_json.
            if (animateOff) {
              d.bg_dynbg_animate = false;
            } else {
              delete d.bg_dynbg_animate;
            }
            // Per-preset knobs — opt-in; store the parsed object only
            // when non-empty so the common case stays absent from JSON.
            let _kn = null;
            if (knobs) {
              try { _kn = typeof knobs === 'string' ? JSON.parse(knobs) : knobs; }
              catch (_) { _kn = null; }
            }
            if (_kn && typeof _kn === 'object' && Object.keys(_kn).length) {
              d.bg_dynbg_knobs = _kn;
            } else {
              delete d.bg_dynbg_knobs;
            }
            notifyChange();
          },
        }),
        'CSS-driven backdrop layered behind the bg colour. The picker also lets you pair an overlay (texture), override colours per container, randomise colours and/or positions on every load, or tune the noise grain size + intensity.'));
      visualBody.appendChild(row('Border width (all sides)',
        numInput(d.border_width == null ? 0 : d.border_width, 0, 16,
          v => { d.border_width = v; notifyChange(); }, 'px'),
        'Sets every side. Use the four overrides below to vary individual sides.'));
      // Per-side width overrides. Accept empty (= inherit the uniform
      // border width set above) or an integer (incl. 0 to remove the
      // border on that side only). When all four are blank, the
      // renderer emits the existing `border: <w>px <style> <color>`
      // shorthand — no change for containers that don't touch these.
      function emptyableNumInput(value, min, max, oninput, placeholder, suffix) {
        const inp = el('input', {
          type: 'number',
          value: (value === '' || value == null) ? '' : String(value),
          min: String(min), max: String(max), step: '1',
          placeholder: placeholder || '',
          oninput: e => {
            const raw = e.target.value.trim();
            if (raw === '') { oninput(''); return; }
            const n = parseInt(raw, 10);
            oninput(isNaN(n) ? '' : Math.max(min, Math.min(max, n)));
          },
        });
        return suffix ? el('span', { class: 'be-container-num-wrap' },
          [inp, el('span', { class: 'be-container-num-suffix muted smaller' }, [suffix])]) : inp;
      }
      visualBody.appendChild(row('Top width',
        emptyableNumInput(d.border_w_top, 0, 16,
          v => { d.border_w_top = v; notifyChange(); }, 'all sides', 'px')));
      visualBody.appendChild(row('Right width',
        emptyableNumInput(d.border_w_right, 0, 16,
          v => { d.border_w_right = v; notifyChange(); }, 'all sides', 'px')));
      visualBody.appendChild(row('Bottom width',
        emptyableNumInput(d.border_w_bottom, 0, 16,
          v => { d.border_w_bottom = v; notifyChange(); }, 'all sides', 'px')));
      visualBody.appendChild(row('Left width',
        emptyableNumInput(d.border_w_left, 0, 16,
          v => { d.border_w_left = v; notifyChange(); }, 'all sides', 'px')));
      visualBody.appendChild(row('Border style',
        selectInput(d.border_style || 'solid', [
          ['solid', 'Solid'], ['dashed', 'Dashed'], ['dotted', 'Dotted'],
          ['double', 'Double'], ['none', 'None'],
        ], v => { d.border_style = v; notifyChange(); })));
      visualBody.appendChild(row('Border color',
        colorPickerWithDarkMode({
          value: d.border_color || '',
          valueDark: d.border_color_dark || '',
          mode: d.border_color_dark_mode || 'same',
          placeholder: 'inherit',
          onChange: (light, dark, mode) => {
            d.border_color = light; d.border_color_dark = dark;
            d.border_color_dark_mode = mode; notifyChange();
          },
        })));
      visualBody.appendChild(row('Rounded corners',
        numInput(d.border_radius == null ? 0 : d.border_radius, 0, 64,
          v => { d.border_radius = v; notifyChange(); }, 'px')));
      visualBody.appendChild(row('Box shadow',
        selectInput(d.shadow || 'none', [
          ['none', 'None'], ['sm', 'Subtle'], ['md', 'Medium'],
          ['lg', 'Large'], ['xl', 'Dramatic'],
        ], v => { d.shadow = v; notifyChange(); })));
      visualPanel.appendChild(visualBody);
      wrap.appendChild(visualPanel);

      // ── Hover panel ──────────────────────────────────────────────
      const hoverPanel = el('details', { class: 'be-container-panel', open: 'open' }, [
        el('summary', {}, ['Hover']),
      ]);
      const hoverBody = el('div', { class: 'be-container-panel-body' });
      hoverBody.appendChild(row('Hover background',
        colorPair(d.hover_bg_color, v => { d.hover_bg_color = v; }),
        'Empty = no hover background change.'));
      hoverBody.appendChild(row('Hover border color',
        colorPair(d.hover_border_color, v => { d.hover_border_color = v; })));
      hoverBody.appendChild(row('Hover border width',
        emptyableNumInput(d.hover_border_width, 0, 16,
          v => { d.hover_border_width = v; notifyChange(); }, 'no change', 'px'),
        'Empty = no change on hover. Pair with rest-state width 0 to make a border appear only on hover.'));
      hoverBody.appendChild(row('Hover shadow',
        selectInput(d.hover_shadow || '', [
          ['', 'No change'], ['none', 'None'], ['sm', 'Subtle'],
          ['md', 'Medium'], ['lg', 'Large'], ['xl', 'Dramatic'],
        ], v => { d.hover_shadow = v; notifyChange(); })));
      hoverBody.appendChild(row('Hover lift',
        (function () {
          const cb = el('input', {
            type: 'checkbox', checked: d.hover_lift ? 'checked' : null,
            onchange: e => { d.hover_lift = e.target.checked; notifyChange(); },
          });
          return el('label', { class: 'be-container-checkbox' },
            [cb, el('span', {}, ['Translate up 2px on hover'])]);
        })()));
      hoverPanel.appendChild(hoverBody);
      wrap.appendChild(hoverPanel);

      // ── Children (recursive blocks list) ─────────────────────────
      // A focused container shows its own settings only; its children
      // are edited from their own entries in the structure card.
      if (m.focusId !== b.id) {
        const childrenPanel = el('div', { class: 'be-container-children' });
        childrenPanel.appendChild(el('div', { class: 'be-container-children-head' },
          [el('span', {}, ['Children'])]));
        const childList = renderBlocksList(d.blocks, b.id);
        childrenPanel.appendChild(childList.blocksEl);
        childrenPanel.appendChild(childList.addBar);
        wrap.appendChild(childrenPanel);
      }

      return wrap;
    }

    return { renderContainerBody };
  };
})();

// SPDX-License-Identifier: AGPL-3.0-or-later
/* Block editor: renderBlockBody, which builds a block's settings form:
   the text, media, code, callout, list, divider and button blocks here,
   the others from the *_body.js files. */
(function () {
  const { el, segmented, lengthField, widthValue, ALIGN_3, colorField, iconEl, withHelp } = window.BlockEditorParts;

  // Which list items are open for editing, by position, per list
  // block's data object: kept across the re-render an add or a remove
  // does, never saved with the page.
  const LIST_OPEN = new WeakMap();
  let listFocus = null;   // the list whose newly added item gets the cursor
  // Grows a textarea to its text where CSS field-sizing can't.
  const FIELD_SIZING = !!(window.CSS && CSS.supports && CSS.supports('field-sizing', 'content'));
  function fitText(t) {
    if (FIELD_SIZING) return;
    t.style.height = 'auto';
    if (t.scrollHeight) t.style.height = (t.scrollHeight + t.offsetHeight - t.clientHeight) + 'px';
  }

  window.BlockEditorParts.blockBody = function (m) {
    const { notifyChange, render, ta, colorPickerWithDarkMode, renderTypographyPanel, openImageBrowser, uploadImageFile, renderIconBody, renderLottieBody, renderIntergroupMemberBody, renderIntergroupRosterBody, renderLibraryBody, renderBlogListBody, renderHeroBody, renderMeetingsBody, renderEventsBody, renderContainerBody } = m;

    function renderBlockBody(b) {
      const d = b.data;
      if (b.type === 'paragraph') {
        return el('div', { class: 'be-body' }, [
          ta(d.md, v => d.md = v, { rows: 6,
            placeholder: 'Write your text here. Markdown is supported:\n  **bold**, *italic*, [link](https://example.com)\n  # Heading, > quote, - list, ```code```\nBlank lines start a new paragraph.' }),
          renderTypographyPanel(d),
        ]);
      }
      if (b.type === 'heading') {
        const lvlSel = segmented([2, 3, 4, 5, 6].map(n => [String(n), 'H' + n]),
          String(d.level || 3), v => { d.level = parseInt(v, 10); notifyChange(); });
        // Separate labeled rows for level + heading text. The previous
        // shape (select + input on a single .be-row) clashed with the
        // .be-body width:100% rule, squeezing the text input to invisibility.
        return el('div', { class: 'be-body' }, [
          el('label', {}, ['Heading text',
            el('input', {
              type: 'text', placeholder: 'Heading text',
              value: d.text || '',
              oninput: e => { d.text = e.target.value; notifyChange(); }
            }),
          ]),
          el('div', { class: 'be-field' }, [el('span', {}, ['Level']), lvlSel]),
          renderTypographyPanel(d),
        ]);
      }
      if (b.type === 'image') {
        const alignTog = segmented(ALIGN_3, d.align || 'center',
          v => { d.align = v; notifyChange(); });
        // Any CSS length; it replaces the older percentage cap.
        const widthField = lengthField(widthValue(d), v => {
          d.width = v;
          d.max_width_pct = 100;
          notifyChange();
        });
        // Corner roundness — px slider 0..50. The renderer mirrors the
        // value into `border-radius: <n>px` on the <img>. 0 = sharp.
        const radiusOut = el('output', {},
          [(d.border_radius == null ? 0 : d.border_radius) + 'px']);
        const radiusSlider = el('input', {
          type: 'range', min: '0', max: '50', step: '1',
          value: (d.border_radius == null ? 0 : d.border_radius),
          oninput: e => {
            d.border_radius = parseInt(e.target.value, 10) || 0;
            radiusOut.textContent = d.border_radius + 'px';
            previewImg.style.borderRadius = d.border_radius + 'px';
            notifyChange();
          },
        });
        // Box-shadow preset picker. Renderer maps the chosen key to a
        // pre-baked shadow recipe; '' (none) suppresses the rule.
        const SHADOW_OPTS = [
          ['', 'None'],
          ['sm', 'Subtle'],
          ['md', 'Soft'],
          ['lg', 'Pronounced'],
          ['xl', 'Dramatic'],
        ];
        const shadowSel = el('select', {
          onchange: e => {
            d.shadow = e.target.value;
            applyShadowPreview();
            notifyChange();
          },
        }, SHADOW_OPTS.map(([v, lbl]) => {
          const o = el('option', { value: v }, [lbl]);
          if ((d.shadow || '') === v) o.selected = true;
          return o;
        }));
        // Live shadow preview on the in-modal preview image. The
        // recipes here MUST match the public-side CSS in
        // `_blocks.html` so the modal preview reflects what the
        // saved block will actually render as.
        const SHADOW_RECIPES = {
          sm: '0 1px 2px rgba(0, 0, 0, 0.06), 0 1px 3px rgba(0, 0, 0, 0.10)',
          md: '0 4px 6px rgba(0, 0, 0, 0.08), 0 2px 4px rgba(0, 0, 0, 0.06)',
          lg: '0 10px 15px rgba(0, 0, 0, 0.10), 0 4px 6px rgba(0, 0, 0, 0.08)',
          xl: '0 20px 25px rgba(0, 0, 0, 0.15), 0 10px 10px rgba(0, 0, 0, 0.06)',
        };
        function applyShadowPreview() {
          previewImg.style.boxShadow = SHADOW_RECIPES[d.shadow] || '';
        }
        // Live preview img — refreshed when src changes via Browse / Upload.
        const previewImg = el('img', {
          class: 'be-preview',
          src: d.src || '',
          style: d.src ? '' : 'display: none',
        });
        // Apply the saved radius + shadow to the preview as soon as
        // the img element exists so the modal renders the current
        // configuration on open (not just after the admin nudges a
        // control).
        previewImg.style.borderRadius = (d.border_radius || 0) + 'px';
        applyShadowPreview();
        function setSrc(src) {
          d.src = src || '';
          srcInput.value = d.src;
          previewImg.src = d.src;
          previewImg.style.display = d.src ? '' : 'none';
          notifyChange();
        }
        const srcInput = el('input', { type: 'text', value: d.src || '',
          placeholder: '/pub/<filename> or external URL',
          oninput: e => { d.src = e.target.value;
                          previewImg.src = d.src;
                          previewImg.style.display = d.src ? '' : 'none';
                          notifyChange(); } });
        const browseBtn = el('button', {
          type: 'button', class: 'btn btn-sm be-image-browse',
          onclick: () => openImageBrowser(setSrc),
        }, ['📁 Browse library']);
        const uploadInput = el('input', {
          type: 'file', accept: 'image/*',
          style: 'display: none',
          onchange: e => uploadImageFile(e.target.files[0], setSrc),
        });
        const uploadBtn = el('button', {
          type: 'button', class: 'btn btn-sm be-image-upload',
          onclick: () => uploadInput.click(),
        }, ['⬆ Upload new']);
        const sourceRow = el('div', { class: 'be-image-source-row' }, [
          browseBtn, uploadBtn, uploadInput,
        ]);
        return el('div', { class: 'be-body' }, [
          el('label', {}, ['Image source', srcInput]),
          sourceRow,
          el('label', {}, ['Alt text',
            el('input', { type: 'text', value: d.alt || '',
              oninput: e => { d.alt = e.target.value; notifyChange(); } })]),
          el('label', {}, ['Caption',
            el('input', { type: 'text', value: d.caption || '',
              oninput: e => { d.caption = e.target.value; notifyChange(); } })]),
          el('div', { class: 'be-field' }, [el('span', {}, ['Width']), widthField]),
          el('div', { class: 'be-field' }, [el('span', {}, ['Alignment']), alignTog]),
          el('label', {}, [el('span', {}, ['Corner roundness ', radiusOut]), radiusSlider]),
          el('label', {}, ['Drop shadow', shadowSel]),
          el('div', { class: 'be-field' }, [el('span', {}, ['Caption colour']),
            colorField({ value: d.caption_color || '', placeholder: 'Default',
              onChange: v => { d.caption_color = v; notifyChange(); } })]),
          el('label', {}, ['Caption size',
            el('input', { type: 'text',
              value: d.caption_size || '', placeholder: 'inherit (e.g. 0.875rem)',
              oninput: e => { d.caption_size = e.target.value; notifyChange(); } })]),
          previewImg,
        ]);
      }
      if (b.type === 'video') {
        return el('div', { class: 'be-body' }, [
          el('label', {}, ['Video URL or /uploads/…',
            el('input', { type: 'text', value: d.src || '', oninput: e => d.src = e.target.value })]),
          el('label', {}, ['Poster (optional)',
            el('input', { type: 'text', value: d.poster || '', oninput: e => d.poster = e.target.value })]),
        ]);
      }
      if (b.type === 'lottie') {
        return renderLottieBody(b);
      }
      if (b.type === 'intergroup_member') {
        return renderIntergroupMemberBody(b);
      }
      if (b.type === 'intergroup_member_roster') {
        return renderIntergroupRosterBody(b);
      }
      if (b.type === 'library') {
        return renderLibraryBody(b);
      }
      if (b.type === 'blog_list') {
        return renderBlogListBody(b);
      }
      if (b.type === 'code') {
        return el('div', { class: 'be-body' }, [
          el('label', {}, ['Language',
            el('input', { type: 'text', value: d.lang || '', placeholder: 'e.g. python', oninput: e => d.lang = e.target.value })]),
          ta(d.code, v => d.code = v, { rows: 8, placeholder: 'Code…', attrs: { style: 'font-family: ui-monospace, Menlo, monospace;' } }),
        ]);
      }
      if (b.type === 'callout') {
        const vSel = el('select', { onchange: e => d.variant = e.target.value },
          ['info','warn','danger','success'].map(v => {
            const o = el('option', { value: v }, [v]);
            if ((d.variant||'info') === v) o.selected = true;
            return o;
          }));
        return el('div', { class: 'be-body' }, [
          el('label', {}, ['Variant', vSel]),
          el('label', {}, ['Title',
            el('input', { type: 'text', value: d.title || '', oninput: e => d.title = e.target.value })]),
          ta(d.md, v => d.md = v, { rows: 4, placeholder: 'Markdown body…' }),
        ]);
      }
      if (b.type === 'list') {
        const body = el('div', { class: 'be-body' });
        const orderedChk = el('label', { class: 'be-row' }, [
          el('input', {
            type: 'checkbox', checked: d.ordered ? 'checked' : null,
            onchange: e => { d.ordered = e.target.checked; notifyChange(); }
          }),
          el('span', {}, ['Ordered (numbered)'])
        ]);
        body.appendChild(orderedChk);
        // Display style — picks the overall presentation. 'plain'
        // (default) uses a standard ul/ol with the marker style
        // dropdown below; the others render the items as a richer
        // composition (numbered cards, ✓ checklist, → arrow list,
        // inline pill chips). The marker style is hidden when a
        // non-plain display style is selected since it doesn't
        // apply.
        const displayLabel = el('label', {}, ['Display style']);
        const displaySel = el('select', {}, [
          ['', 'Plain (bulleted / numbered)'],
          ['cards', 'Numbered cards'],
          ['checklist', 'Checklist (✓)'],
          ['arrows', 'Arrow list (→)'],
          ['pills', 'Inline pills'],
        ].map(([v, lbl]) => {
          const o = el('option', { value: v }, [lbl]);
          if ((d.display_style || '') === v) o.selected = true;
          return o;
        }));
        displayLabel.appendChild(displaySel);
        body.appendChild(displayLabel);
        // Bullet style — applied as CSS list-style-type. Only
        // meaningful when display_style is empty (plain mode).
        const bulletLabel = el('label', {}, ['Marker style']);
        const bulletSel = el('select', {
          onchange: e => { d.bullet_style = e.target.value; notifyChange(); }
        }, [['', 'Theme default'], ['disc', 'Disc •'], ['circle', 'Circle ◦'],
            ['square', 'Square ▪'], ['decimal', 'Numbered 1.'],
            ['lower-alpha', 'Lower-alpha a.'], ['upper-roman', 'Upper-roman I.']]
            .map(([v, lbl]) => {
          const o = el('option', { value: v }, [lbl]);
          if ((d.bullet_style || '') === v) o.selected = true;
          return o;
        }));
        bulletLabel.appendChild(bulletSel);
        bulletLabel.hidden = !!(d.display_style || '');
        body.appendChild(bulletLabel);

        // ── Card-style panel (only relevant when display_style='cards')
        // Mirrors the container settings panel UX — collapsible
        // <details>, opened by default per the always-expand rule,
        // showing only when the admin has selected the Numbered
        // cards display. Each control reads from / writes to a
        // `card_*` field on the list block; the renderer applies
        // them as inline styles + CSS custom properties on the
        // outer `.fe-pp-steps` and per-item `.fe-pp-step` elements.
        const cardPanel = el('details', {
          class: 'be-container-panel be-list-card-panel', open: 'open',
        }, [el('summary', {}, ['Card style'])]);
        const cardBody = el('div', { class: 'be-container-panel-body' });
        function cardRow(label, control, hint) {
          const r = el('div', { class: 'be-container-row' });
          r.appendChild(el('span', { class: 'be-container-row-lbl' }, withHelp(label, hint)));
          r.appendChild(control);
          return r;
        }
        cardBody.appendChild(cardRow('Background',
          colorPickerWithDarkMode({
            value: d.card_bg || '', valueDark: d.card_bg_dark || '',
            mode: d.card_bg_dark_mode || 'same',
            placeholder: 'inherit theme',
            onChange: (light, dark, mode) => {
              d.card_bg = light; d.card_bg_dark = dark;
              d.card_bg_dark_mode = mode; notifyChange();
            },
          })));
        cardBody.appendChild(cardRow('Border colour',
          colorPickerWithDarkMode({
            value: d.card_border_color || '',
            valueDark: d.card_border_color_dark || '',
            mode: d.card_border_color_dark_mode || 'same',
            placeholder: 'theme accent',
            onChange: (light, dark, mode) => {
              d.card_border_color = light; d.card_border_color_dark = dark;
              d.card_border_color_dark_mode = mode; notifyChange();
            },
          })));
        cardBody.appendChild(cardRow('Border radius',
          el('input', { type: 'text', value: d.card_border_radius || '',
            placeholder: '16px',
            oninput: e => { d.card_border_radius = e.target.value; notifyChange(); } }),
          'CSS length, e.g. 16px, 0.5rem.'));
        cardBody.appendChild(cardRow('Padding',
          el('input', { type: 'text', value: d.card_padding || '',
            placeholder: '18px 22px',
            oninput: e => { d.card_padding = e.target.value; notifyChange(); } }),
          'CSS shorthand: 1rem, 18px 22px, 8px 12px 14px 12px.'));
        cardBody.appendChild(cardRow('Gap between cards',
          el('input', { type: 'text', value: d.card_gap || '',
            placeholder: '14px',
            oninput: e => { d.card_gap = e.target.value; notifyChange(); } })));
        cardBody.appendChild(cardRow('Shadow',
          (function () {
            const sel = el('select', {
              onchange: e => { d.card_shadow = e.target.value; notifyChange(); },
            });
            [['', 'Inherit (none)'], ['none', 'None'], ['sm', 'Subtle'],
             ['md', 'Medium'], ['lg', 'Large'], ['xl', 'Dramatic']]
              .forEach(([v, lbl]) => {
                const o = el('option', { value: v }, [lbl]);
                if ((d.card_shadow || '') === v) o.selected = true;
                sel.appendChild(o);
              });
            return sel;
          })()));
        cardBody.appendChild(cardRow('Hover lift',
          (function () {
            const wrap = el('label', { class: 'be-container-checkbox' });
            const cb = el('input', {
              type: 'checkbox',
              checked: d.card_hover_lift !== false ? 'checked' : null,
              onchange: e => { d.card_hover_lift = e.target.checked; notifyChange(); },
            });
            wrap.appendChild(cb);
            wrap.appendChild(el('span', {},
              ['Lift + shadow on hover']));
            return wrap;
          })()));
        cardBody.appendChild(cardRow('Number background',
          colorPickerWithDarkMode({
            value: d.card_num_bg || '', valueDark: d.card_num_bg_dark || '',
            mode: d.card_num_bg_dark_mode || 'same',
            placeholder: 'theme primary',
            onChange: (light, dark, mode) => {
              d.card_num_bg = light; d.card_num_bg_dark = dark;
              d.card_num_bg_dark_mode = mode; notifyChange();
            },
          })));
        cardBody.appendChild(cardRow('Number text colour',
          colorPickerWithDarkMode({
            value: d.card_num_color || '', valueDark: d.card_num_color_dark || '',
            mode: d.card_num_color_dark_mode || 'same',
            placeholder: 'inherit',
            onChange: (light, dark, mode) => {
              d.card_num_color = light; d.card_num_color_dark = dark;
              d.card_num_color_dark_mode = mode; notifyChange();
            },
          })));
        cardPanel.appendChild(cardBody);
        cardPanel.hidden = (d.display_style || '') !== 'cards';
        body.appendChild(cardPanel);

        // Wire the display-style change to also toggle marker-style
        // + card-style panel visibility.
        displaySel.addEventListener('change', e => {
          d.display_style = e.target.value;
          bulletLabel.hidden = !!(d.display_style || '');
          cardPanel.hidden = (d.display_style || '') !== 'cards';
          notifyChange();
        });
        // Item rows are drag-reorderable via the grip handle. Because a
        // drag rearranges the DOM without re-rendering, the per-row
        // handlers resolve their index from the row's live position
        // (`rowIndex`) rather than closing over the loop counter.
        // Each item is a textarea that can hold paragraphs: closed it
        // shows one line, open it grows to its text. Clicking into a
        // closed item opens it; the chevron opens and closes it.
        const items = el('div', { class: 'be-list-items' });
        const rowIndex = (row) => Array.prototype.indexOf.call(items.children, row);
        const open = LIST_OPEN.get(d) || new Set();
        LIST_OPEN.set(d, open);
        const syncOpen = () => {
          open.clear();
          Array.prototype.forEach.call(items.children, (r, i) => { if (r.classList.contains('is-open')) open.add(i); });
          allBtn.textContent = open.size ? 'Collapse all' : 'Expand all';
        };
        const setOpen = (row, on) => {
          const t = row.querySelector('textarea');
          row.classList.toggle('is-open', on);
          row.querySelector('.be-list-toggle').setAttribute('aria-expanded', on ? 'true' : 'false');
          t.rows = on ? 3 : 1;
          if (on) fitText(t);
          else { t.style.height = ''; t.scrollTop = 0; }
        };
        (d.items || []).forEach((it, i) => {
          const row = el('div', { class: 'be-row be-list-item' });
          row.appendChild(el('span', {
            class: 'be-list-drag', title: 'Drag to reorder',
          }, [iconEl('grip-vertical')]));
          const t = el('textarea', {
            class: 'be-list-text', rows: '1',
            placeholder: 'List item (supports markdown, e.g. [link](https://example.com))',
            oninput: e => { d.items[rowIndex(row)] = e.target.value; fitText(e.target); notifyChange(); },
            onfocus: () => { if (!row.classList.contains('is-open')) { setOpen(row, true); syncOpen(); } },
          }, [it || '']);
          row.appendChild(t);
          row.appendChild(el('button', {
            type: 'button', class: 'icon-btn be-list-toggle', title: 'Expand or collapse',
            'aria-expanded': 'false',
            onclick: () => { setOpen(row, !row.classList.contains('is-open')); syncOpen(); },
          }, [iconEl('chevron-down')]));
          row.appendChild(el('button', {
            type: 'button', class: 'icon-btn', title: 'Remove',
            onclick: () => {
              const at = rowIndex(row);
              row.remove();
              syncOpen();
              d.items.splice(at, 1);
              render(); notifyChange();
            },
          }, [iconEl('x')]));
          items.appendChild(row);
          if (open.has(i)) setOpen(row, true);
        });
        if (typeof Sortable !== 'undefined') {
          Sortable.create(items, {
            handle: '.be-list-drag',
            draggable: '.be-list-item',
            animation: 150,
            onEnd: (e) => {
              if (e.oldIndex === e.newIndex) return;
              const [moved] = d.items.splice(e.oldIndex, 1);
              d.items.splice(e.newIndex, 0, moved);
              syncOpen();
              notifyChange();
            },
          });
        }
        body.appendChild(items);
        // Sizes need the rows on the page: fit the open ones once they are.
        requestAnimationFrame(() => items.querySelectorAll('.is-open textarea').forEach(fitText));
        // A new item takes the cursor.
        if (listFocus === d) {
          listFocus = null;
          const last = items.lastElementChild;
          if (last) requestAnimationFrame(() => last.querySelector('textarea').focus());
        }
        const allBtn = el('button', {
          type: 'button', class: 'btn btn-sm',
          onclick: () => {
            const on = !open.size;
            Array.prototype.forEach.call(items.children, r => setOpen(r, on));
            syncOpen();
          },
        }, [open.size ? 'Collapse all' : 'Expand all']);
        allBtn.hidden = !(d.items || []).length;
        body.appendChild(el('div', { class: 'be-row be-list-foot' }, [
          el('button', {
            type: 'button', class: 'btn btn-sm',
            onclick: () => {
              d.items = d.items || [];
              d.items.push('');
              open.add(d.items.length - 1);
              listFocus = d;
              render(); notifyChange();
            },
          }, ['+ Add item']),
          allBtn,
        ]));
        body.appendChild(renderTypographyPanel(d));
        return body;
      }
      if (b.type === 'separator') {
        return el('div', { class: 'be-body muted small' }, ['Horizontal divider (no options)']);
      }
      if (b.type === 'toc_sidebar') {
        // Wiki sidebar — title + which heading levels to include +
        // sticky toggle + sticky offset. Public render walks the page's
        // heading blocks and emits a list of jump-links matching these
        // settings, so editing the title here updates the live page.
        const lvlSel = el('select', {
          onchange: e => { d.max_level = parseInt(e.target.value, 10); notifyChange(); }
        }, [2, 3, 4, 5, 6].map(n => {
          const o = el('option', { value: n }, ['H' + n]);
          if ((d.max_level || 3) === n) o.selected = true;
          return o;
        }));
        const stickyChk = el('input', {
          type: 'checkbox', checked: d.sticky ? 'checked' : null,
          onchange: e => { d.sticky = e.target.checked; notifyChange(); }
        });
        return el('div', { class: 'be-body' }, [
          el('label', {}, ['Sidebar title',
            el('input', { type: 'text', value: d.title || '',
              placeholder: 'On this page',
              oninput: e => d.title = e.target.value })]),
          el('label', {}, ['Include headings up to',
            lvlSel,
            el('small', { class: 'muted' }, [
              'Sidebar lists every <h2> (and deeper, up to this level) found in heading blocks across the page.'
            ])]),
          el('label', { class: 'be-row' }, [stickyChk,
            el('span', {}, ['Stick to viewport on scroll'])]),
          el('label', {}, ['Sticky top offset (px)',
            el('input', { type: 'number', min: '0', max: '400', step: '4',
              value: (d.sticky_offset == null ? 96 : d.sticky_offset),
              oninput: e => {
                const n = parseInt(e.target.value, 10);
                d.sticky_offset = isNaN(n) ? 0 : Math.max(0, Math.min(400, n));
                notifyChange();
              } })]),
        ]);
      }
      if (b.type === 'icon') {
        return renderIconBody(b);
      }
      if (b.type === 'button') {
        return renderButtonBody(b);
      }
      if (b.type === 'hero') {
        return renderHeroBody(b);
      }
      if (b.type === 'meetings') {
        return renderMeetingsBody(b);
      }
      if (b.type === 'events') {
        return renderEventsBody(b);
      }
      if (b.type === 'container') {
        return renderContainerBody(b);
      }
      return el('div', { class: 'be-body' }, ['Unknown block type: ' + b.type]);
    }

    // ── Button block ───────────────────────────────────────────────
    // A first-class CTA: label + url, primary/secondary/custom style.
    // The custom panel reveals once that style is picked so the colour
    // controls don't crowd a button that's just inheriting the theme.
    // Hover + shadow are paired pickers per state so it's clear which
    // colour fires when.
    function renderButtonBody(b) {
      const d = b.data;
      const wrap = el('div', { class: 'be-body be-button-body' });

      wrap.appendChild(el('label', {}, ['Label',
        el('input', { type: 'text', value: d.label || '', placeholder: 'Button label',
          oninput: e => { d.label = e.target.value; notifyChange(); } })]));
      wrap.appendChild(el('label', {}, ['Link',
        el('input', { type: 'text', value: d.url || '', placeholder: 'https://… or /relative/path',
          oninput: e => { d.url = e.target.value; notifyChange(); } })]));
      wrap.appendChild(el('label', { class: 'be-row be-checkbox-row' }, [
        el('input', { type: 'checkbox', checked: d.new_tab ? 'checked' : null,
          onchange: e => { d.new_tab = e.target.checked; notifyChange(); } }),
        el('span', {}, ['Open in new tab']),
      ]));
      wrap.appendChild(el('div', { class: 'be-field' }, [el('span', {}, ['Style']),
        segmented([['primary', 'Primary'], ['secondary', 'Secondary'], ['custom', 'Custom']],
          d.style || 'primary', v => {
            d.style = v; customPanel.hidden = (v !== 'custom'); notifyChange();
          })]));
      wrap.appendChild(el('div', { class: 'be-field' }, [el('span', {}, ['Alignment']),
        segmented(ALIGN_3, d.align || 'left', v => { d.align = v; notifyChange(); })]));

      // Custom colour panel — revealed only when style === 'custom'.
      const customPanel = el('div', { class: 'be-button-custom-panel' });
      customPanel.hidden = (d.style !== 'custom');

      function colorRow(label, key, help) {
        return el('div', { class: 'be-button-color-row' }, [
          el('span', { class: 'be-button-color-lbl' }, withHelp(label, help)),
          colorField({ value: d[key] || '', placeholder: 'Default',
            onChange: v => { d[key] = v; notifyChange(); } }),
        ]);
      }
      customPanel.appendChild(colorRow('Background', 'bg',
        'Each colour is optional: leave it blank to inherit the theme default. Borders render at 1px solid in the chosen colour; Shadow colours the soft drop beneath the button.'));
      customPanel.appendChild(colorRow('Background (hover)', 'hover_bg'));
      customPanel.appendChild(colorRow('Text', 'text_color'));
      customPanel.appendChild(colorRow('Text (hover)', 'hover_text'));
      customPanel.appendChild(colorRow('Border', 'border'));
      customPanel.appendChild(colorRow('Border (hover)', 'hover_border'));
      customPanel.appendChild(colorRow('Shadow', 'shadow'));
      wrap.appendChild(customPanel);

      return wrap;
    }

    return { renderBlockBody };
  };
})();

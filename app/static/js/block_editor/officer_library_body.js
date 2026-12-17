// SPDX-License-Identifier: AGPL-3.0-or-later
/* Block editor: the settings forms of the blocks that show the site's
   officers (one officer, the roster) and a library. */
(function () {
  const { el } = window.BlockEditorParts;

  window.BlockEditorParts.officerLibraryBody = function (m) {
    const { notifyChange } = m;

    // ── Intergroup member block ──────────────────────────────────
    // Settings UI: a dropdown of every officer (`window.tspIntergroup
    // Officers` injected by frontend_page_edit.html), plus four
    // checkboxes for which contact fields to render. Live preview
    // card mirrors the public render so admins see what visitors
    // will see before saving.
    function renderIntergroupMemberBody(b) {
      const d = b.data;
      if (d.officer_id == null) d.officer_id = 0;
      ['show_role', 'show_name', 'show_phone', 'show_email'].forEach(k => {
        if (d[k] == null) d[k] = true;
      });

      const officers = (window.tspIntergroupOfficers || []).slice();

      const wrap = el('div', { class: 'be-body be-officer-body' });

      if (!officers.length) {
        wrap.appendChild(el('p', { class: 'muted small' }, [
          'No officers yet. Add some under ',
          el('b', {}, ['Settings → Global → Intergroup Officers']),
          ' and reload the page editor.'
        ]));
        return wrap;
      }

      // Officer picker — the dropdown the user asked for. Lists every
      // officer by their position name first (the "row" identifier per
      // the spec), with the officer's name in parens for context. The
      // empty option lets admins clear the binding without removing
      // the block.
      const sel = el('select', {
        class: 'be-officer-select',
        onchange: e => {
          const v = parseInt(e.target.value, 10);
          d.officer_id = isNaN(v) ? 0 : v;
          updatePreview();
          notifyChange();
        },
      });
      sel.appendChild(el('option', { value: '0' }, ['— Select an officer —']));
      officers.forEach(o => {
        const lbl = (o.role || '(no position)') +
          (o.name ? '  ·  ' + o.name : '');
        const opt = el('option', { value: String(o.id) }, [lbl]);
        if (Number(d.officer_id) === o.id) opt.selected = true;
        sel.appendChild(opt);
      });

      // Field-toggle checkboxes — one per displayable column.
      function fieldToggle(key, lbl) {
        const cb = el('input', {
          type: 'checkbox', checked: d[key] ? 'checked' : null,
          onchange: e => { d[key] = e.target.checked; updatePreview(); notifyChange(); },
        });
        return el('label', { class: 'be-row' },
          [cb, el('span', {}, [lbl])]);
      }

      // Live preview card — same shape the public renderer emits, so
      // admins can see the chosen officer's contact info immediately.
      const preview = el('div', { class: 'be-officer-preview' });
      function updatePreview() {
        preview.innerHTML = '';
        const o = officers.find(x => x.id === Number(d.officer_id));
        if (!o) {
          preview.classList.add('is-empty');
          preview.textContent = 'Pick an officer to preview';
          return;
        }
        preview.classList.remove('is-empty');
        const inner = el('div', { class: 'be-officer-preview-card' });
        if (d.show_role && o.role) {
          inner.appendChild(el('div', { class: 'be-officer-role' }, [o.role]));
        }
        if (d.show_name && o.name) {
          inner.appendChild(el('div', { class: 'be-officer-name' }, [o.name]));
        }
        if (d.show_phone && o.phone) {
          inner.appendChild(el('div', { class: 'be-officer-phone' }, [o.phone]));
        }
        if (d.show_email && o.email) {
          inner.appendChild(el('div', { class: 'be-officer-email' }, [o.email]));
        }
        if (!inner.childNodes.length) {
          preview.classList.add('is-empty');
          preview.textContent = 'Toggle a field on to display contents.';
          return;
        }
        preview.appendChild(inner);
      }
      updatePreview();

      wrap.appendChild(el('label', {}, ['Officer (by position)', sel]));
      wrap.appendChild(el('div', { class: 'be-officer-fields' }, [
        el('div', { class: 'be-officer-fields-label muted smaller' },
          ['Fields to display']),
        fieldToggle('show_role', 'Position'),
        fieldToggle('show_name', 'Name'),
        fieldToggle('show_phone', 'Phone'),
        fieldToggle('show_email', 'Email'),
      ]));
      wrap.appendChild(el('div', { class: 'be-officer-preview-wrap' }, [
        el('div', { class: 'muted smaller' }, ['Preview']),
        preview,
      ]));

      return wrap;
    }

    // ── Officer roster block ─────────────────────────────────────
    // Settings UI: column-count toggle (2 / 3), gap input, and the
    // four field checkboxes shared with the single-member block. The
    // live preview renders the same card grid the public side will
    // emit, so admins see the layout before saving.
    function renderIntergroupRosterBody(b) {
      const d = b.data;
      if (!d.columns) d.columns = 3;
      if (!d.gap) d.gap = '1rem';
      ['show_role', 'show_name', 'show_phone', 'show_email'].forEach(k => {
        if (d[k] == null) d[k] = true;
      });
      const officers = (window.tspIntergroupOfficers || []).slice();

      const wrap = el('div', { class: 'be-body be-officer-body' });

      if (!officers.length) {
        wrap.appendChild(el('p', { class: 'muted small' }, [
          'No officers yet. Add some under ',
          el('b', {}, ['Settings → Global → Intergroup Officers']),
          ' and reload the page editor.'
        ]));
        return wrap;
      }

      // Column-count toggle (2 / 3) — segmented buttons.
      const colsTog = el('div', { class: 'view-toggle' });
      [2, 3].forEach(n => {
        colsTog.appendChild(el('button', {
          type: 'button',
          class: 'btn btn-sm' + (Number(d.columns) === n ? ' active' : ''),
          'data-cols': String(n),
        }, [n + ' columns']));
      });
      colsTog.addEventListener('click', e => {
        const btn = e.target.closest('button[data-cols]');
        if (!btn) return;
        d.columns = parseInt(btn.dataset.cols, 10) || 3;
        colsTog.querySelectorAll('button').forEach(x =>
          x.classList.toggle('active', x === btn));
        updatePreview();
        notifyChange();
      });

      // Gap input — accepts any CSS length token.
      const gapInp = el('input', {
        type: 'text', value: d.gap || '1rem',
        placeholder: 'e.g. 1rem, 24px, 0.75rem',
        oninput: e => {
          d.gap = (e.target.value || '').trim() || '1rem';
          updatePreview();
          notifyChange();
        },
      });

      // Field-toggle checkboxes — apply uniformly to every card.
      function fieldToggle(key, lbl) {
        const cb = el('input', {
          type: 'checkbox', checked: d[key] ? 'checked' : null,
          onchange: e => { d[key] = e.target.checked; updatePreview(); notifyChange(); },
        });
        return el('label', { class: 'be-row' },
          [cb, el('span', {}, [lbl])]);
      }

      // Live preview grid — one card per officer, mirrors the public
      // shape (.be-officer-roster-card with shadow + radius). Updates
      // on every column/gap/field change.
      const grid = el('div', { class: 'be-officer-roster-preview' });
      function updatePreview() {
        grid.style.gridTemplateColumns =
          'repeat(' + (Number(d.columns) || 3) + ', minmax(0, 1fr))';
        grid.style.gap = d.gap || '1rem';
        grid.innerHTML = '';
        officers.forEach(o => {
          const card = el('div', { class: 'be-officer-roster-card' });
          if (d.show_role && o.role) {
            card.appendChild(el('div', { class: 'be-officer-role' }, [o.role]));
          }
          if (d.show_name && o.name) {
            card.appendChild(el('div', { class: 'be-officer-name' }, [o.name]));
          }
          if (d.show_phone && o.phone) {
            card.appendChild(el('div', { class: 'be-officer-phone' }, [o.phone]));
          }
          if (d.show_email && o.email) {
            card.appendChild(el('div', { class: 'be-officer-email' }, [o.email]));
          }
          if (!card.childNodes.length) {
            card.classList.add('is-empty');
            card.textContent = '(no fields enabled)';
          }
          grid.appendChild(card);
        });
      }
      updatePreview();

      wrap.appendChild(el('div', { class: 'be-field' }, [el('span', {}, ['Columns']), colsTog]));
      wrap.appendChild(el('label', {}, ['Gap', gapInp]));
      wrap.appendChild(el('div', { class: 'be-officer-fields' }, [
        el('div', { class: 'be-officer-fields-label muted smaller' },
          ['Fields to display on every card']),
        fieldToggle('show_role', 'Position'),
        fieldToggle('show_name', 'Name'),
        fieldToggle('show_phone', 'Phone'),
        fieldToggle('show_email', 'Email'),
      ]));
      wrap.appendChild(el('div', { class: 'be-officer-preview-wrap' }, [
        el('div', { class: 'muted smaller' },
          ['Preview · ' + officers.length + ' officer' + (officers.length === 1 ? '' : 's')]),
        grid,
      ]));

      return wrap;
    }

    // ── Library block ────────────────────────────────────────────
    // Settings UI: library picker + display style + mode (all vs.
    // granular). When granular is active, the panel reveals a
    // checklist of every item in the chosen library so admins can
    // hand-pick which to render. Cards style adds column count + gap
    // + thumbnail toggle. Field toggles (description, categories)
    // apply across all styles.
    function renderLibraryBody(b) {
      const d = b.data;
      if (!d.mode) d.mode = 'all';
      if (!d.style) d.style = 'cards';
      if (!d.columns) d.columns = 2;
      if (!d.gap) d.gap = '1rem';
      if (!d.sort) d.sort = 'manual';
      if (d.max_items == null) d.max_items = 0;
      if (!Array.isArray(d.item_ids)) d.item_ids = [];
      ['show_description', 'show_thumbnails', 'show_categories'].forEach(k => {
        if (d[k] == null) d[k] = true;
      });

      const libraries = (window.tspLibraries || []).slice();
      const wrap = el('div', { class: 'be-body be-library-body' });

      if (!libraries.length) {
        wrap.appendChild(el('p', { class: 'muted small' }, [
          'No libraries available. Create one under ',
          el('b', {}, ['Libraries']),
          ' first.'
        ]));
        return wrap;
      }

      // ── Library picker ────────────────────────────────────────
      const libSel = el('select', { class: 'be-library-select' });
      libSel.appendChild(el('option', { value: '0' }, ['— Select a library —']));
      libraries.forEach(lib => {
        const lbl = lib.name + (lib.public_visible ? '' : '  (private)');
        const opt = el('option', { value: String(lib.id) }, [lbl]);
        if (Number(d.library_id) === lib.id) opt.selected = true;
        libSel.appendChild(opt);
      });
      libSel.addEventListener('change', e => {
        const v = parseInt(e.target.value, 10);
        d.library_id = isNaN(v) ? 0 : v;
        // Switching libraries invalidates the granular selection —
        // item ids belong to the previous library and won't match.
        d.item_ids = [];
        renderGranularList();
        notifyChange();
      });

      // ── Title (optional heading rendered above the items) ──────
      const titleInp = el('input', {
        type: 'text', value: d.title || '',
        placeholder: 'Optional heading shown above the items',
        oninput: e => { d.title = e.target.value; notifyChange(); },
      });

      // ── Display style ─────────────────────────────────────────
      // Three options shown as a segmented toggle with concise hint
      // labels. Toggling "cards" reveals the columns + gap + thumbnail
      // controls below.
      const styleTog = el('div', { class: 'view-toggle' });
      [['bulleted', 'Bulleted'], ['list', 'Plain list'], ['cards', 'Cards']]
        .forEach(([v, lbl]) => {
          styleTog.appendChild(el('button', {
            type: 'button',
            class: 'btn btn-sm' + ((d.style || 'cards') === v ? ' active' : ''),
            'data-style': v,
          }, [lbl]));
        });
      styleTog.addEventListener('click', e => {
        const btn = e.target.closest('button[data-style]');
        if (!btn) return;
        d.style = btn.dataset.style;
        styleTog.querySelectorAll('button').forEach(x =>
          x.classList.toggle('active', x === btn));
        cardsBox.style.display = (d.style === 'cards') ? '' : 'none';
        thumbsLabel.style.display = (d.style === 'cards') ? '' : 'none';
        notifyChange();
      });

      // ── Cards-only controls (columns + gap) ───────────────────
      const cardsBox = el('div', { class: 'be-library-cards-controls' });
      const colsTog = el('div', { class: 'view-toggle' });
      [1, 2, 3].forEach(n => {
        colsTog.appendChild(el('button', {
          type: 'button',
          class: 'btn btn-sm' + (Number(d.columns) === n ? ' active' : ''),
          'data-cols': String(n),
        }, [n + ' col' + (n === 1 ? '' : 's')]));
      });
      colsTog.addEventListener('click', e => {
        const btn = e.target.closest('button[data-cols]');
        if (!btn) return;
        d.columns = parseInt(btn.dataset.cols, 10) || 2;
        colsTog.querySelectorAll('button').forEach(x =>
          x.classList.toggle('active', x === btn));
        notifyChange();
      });
      const gapInp = el('input', {
        type: 'text', value: d.gap || '1rem',
        placeholder: 'e.g. 1rem, 24px',
        oninput: e => {
          d.gap = (e.target.value || '').trim() || '1rem';
          notifyChange();
        },
      });
      cardsBox.appendChild(el('div', { class: 'be-field' }, [el('span', {}, ['Columns']), colsTog]));
      cardsBox.appendChild(el('label', {}, ['Gap', gapInp]));
      cardsBox.style.display = (d.style === 'cards') ? '' : 'none';

      // ── Mode + granular checklist ─────────────────────────────
      const modeTog = el('div', { class: 'view-toggle' });
      [['all', 'All items'], ['granular', 'Hand-pick items']]
        .forEach(([v, lbl]) => {
          modeTog.appendChild(el('button', {
            type: 'button',
            class: 'btn btn-sm' + ((d.mode || 'all') === v ? ' active' : ''),
            'data-mode': v,
          }, [lbl]));
        });
      modeTog.addEventListener('click', e => {
        const btn = e.target.closest('button[data-mode]');
        if (!btn) return;
        d.mode = btn.dataset.mode;
        modeTog.querySelectorAll('button').forEach(x =>
          x.classList.toggle('active', x === btn));
        granularBox.style.display = (d.mode === 'granular') ? '' : 'none';
        notifyChange();
      });

      // Granular item checklist — rebuilt whenever the picker changes
      // or mode flips on. Each row is a checkbox + title + small
      // muted "kind" badge so admins know which items have files
      // attached vs. plain links/text.
      const granularBox = el('div', { class: 'be-library-granular' });
      function renderGranularList() {
        granularBox.innerHTML = '';
        const lib = libraries.find(l => l.id === Number(d.library_id));
        if (!lib) {
          granularBox.appendChild(el('p', { class: 'muted small' },
            ['Select a library above to choose specific items.']));
          return;
        }
        const items = lib.items || [];
        if (!items.length) {
          granularBox.appendChild(el('p', { class: 'muted small' },
            ['This library has no items yet.']));
          return;
        }
        // Quick-action row: select all / clear.
        const actions = el('div', { class: 'be-library-granular-actions' });
        actions.appendChild(el('button', {
          type: 'button', class: 'btn btn-sm',
          onclick: () => {
            d.item_ids = items.map(i => i.id);
            renderGranularList(); notifyChange();
          },
        }, ['Select all']));
        actions.appendChild(el('button', {
          type: 'button', class: 'btn btn-sm',
          onclick: () => {
            d.item_ids = [];
            renderGranularList(); notifyChange();
          },
        }, ['Clear']));
        granularBox.appendChild(actions);

        const list = el('div', { class: 'be-library-granular-list' });
        items.forEach(it => {
          const row = el('label', { class: 'be-library-granular-row' });
          const cb = el('input', {
            type: 'checkbox',
            checked: (d.item_ids || []).indexOf(it.id) >= 0 ? 'checked' : null,
            onchange: e => {
              const id = it.id;
              const set = new Set(d.item_ids || []);
              if (e.target.checked) set.add(id); else set.delete(id);
              d.item_ids = Array.from(set);
              notifyChange();
            },
          });
          row.appendChild(cb);
          row.appendChild(el('span', { class: 'be-library-granular-title' },
            [it.title || '(untitled)']));
          row.appendChild(el('span', { class: 'be-library-granular-kind muted smaller' },
            [it.kind]));
          list.appendChild(row);
        });
        granularBox.appendChild(list);
      }
      granularBox.style.display = (d.mode === 'granular') ? '' : 'none';
      renderGranularList();

      // ── Field toggles ────────────────────────────────────────
      function fieldToggle(key, lbl) {
        const cb = el('input', {
          type: 'checkbox', checked: d[key] ? 'checked' : null,
          onchange: e => { d[key] = e.target.checked; notifyChange(); },
        });
        return el('label', { class: 'be-row' },
          [cb, el('span', {}, [lbl])]);
      }
      const thumbsLabel = fieldToggle('show_thumbnails', 'Show thumbnails (cards style)');
      thumbsLabel.style.display = (d.style === 'cards') ? '' : 'none';

      // ── Sort selector ─────────────────────────────────────────
      // Manual stays the default so existing blocks keep their hand-
      // picked order. The other options are computed at render time
      // (in `library_block_data`) so an admin re-sorting on the
      // library page doesn't desync from what visitors see.
      const sortSel = el('select', { class: 'be-library-sort' });
      [['manual',    'Custom order (drag positions on the library page)'],
       ['name-asc',  'Name — A → Z'],
       ['name-desc', 'Name — Z → A'],
       ['date-desc', 'Date added — newest first'],
       ['date-asc',  'Date added — oldest first']].forEach(([v, lbl]) => {
        const opt = el('option', { value: v }, [lbl]);
        if ((d.sort || 'manual') === v) opt.selected = true;
        sortSel.appendChild(opt);
      });
      sortSel.addEventListener('change', e => {
        d.sort = e.target.value || 'manual';
        notifyChange();
      });

      // ── Max items + Load More ─────────────────────────────────
      // Positive integer → show the first N then render a Load More
      // button. Zero (or blank) disables the truncation entirely.
      const maxInp = el('input', {
        type: 'number', min: '0', step: '1',
        value: String(d.max_items || 0),
        placeholder: '0 = show every item',
        oninput: e => {
          const v = parseInt(e.target.value, 10);
          d.max_items = (isNaN(v) || v < 0) ? 0 : v;
          notifyChange();
        },
      });

      wrap.appendChild(el('label', {}, ['Library', libSel]));
      wrap.appendChild(el('label', {}, ['Title (optional)', titleInp]));
      wrap.appendChild(el('div', { class: 'be-field' }, [el('span', {}, ['Display style']), styleTog]));
      wrap.appendChild(cardsBox);
      wrap.appendChild(el('div', { class: 'be-field' }, [el('span', {}, ['Items to include']), modeTog]));
      wrap.appendChild(granularBox);
      wrap.appendChild(el('label', {}, ['Sort items by', sortSel]));
      wrap.appendChild(el('label', {}, [
        'Max items (Load More button shown when exceeded)',
        maxInp,
      ]));
      wrap.appendChild(el('div', { class: 'be-library-fields' }, [
        el('div', { class: 'muted smaller' }, ['Per-item controls']),
        fieldToggle('show_description', 'Show description / body excerpt'),
        thumbsLabel,
        fieldToggle('show_categories', 'Show category tags'),
      ]));
      return wrap;
    }

    return { renderIntergroupMemberBody, renderIntergroupRosterBody, renderLibraryBody };
  };
})();

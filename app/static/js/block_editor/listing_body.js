// SPDX-License-Identifier: AGPL-3.0-or-later
/* Block editor: the settings forms of the blocks that list blog posts,
   meetings and events. */
(function () {
  const { el, withHelp } = window.BlockEditorParts;

  window.BlockEditorParts.listingBody = function (m) {
    const { notifyChange } = m;

    // ── Blog list block ───────────────────────────────────────────
    // Picks a category OR tag (or neither) to scope the rendered list,
    // plus presentation knobs (style + columns + max + sort + which
    // metadata to surface). The frontend renderer reads these via
    // `blog_block_data` at request time so admin edits propagate to
    // every page that embeds a blog list.
    function renderBlogListBody(b) {
      const d = b.data;
      if (!d.style) d.style = 'cards';
      if (!d.columns) d.columns = 3;
      if (!d.gap) d.gap = '1.25rem';
      if (!d.sort) d.sort = 'newest';
      if (d.max_items == null) d.max_items = 6;
      ['show_image', 'show_summary', 'show_categories', 'show_date', 'show_more_link']
        .forEach(k => { if (d[k] == null) d[k] = true; });

      const cats = (window.tspBlogCategories || []).slice();
      const tags = (window.tspBlogTags || []).slice();
      const wrap = el('div', { class: 'be-body be-library-body' });

      // ── Filter scope ───────────────────────────────────────────
      const catSel = el('select', { class: 'be-library-select' });
      catSel.appendChild(el('option', { value: '0' }, ['— Any category —']));
      cats.forEach(c => {
        const opt = el('option', { value: String(c.id) }, [c.name]);
        if (Number(d.category_id) === c.id) opt.selected = true;
        catSel.appendChild(opt);
      });
      catSel.addEventListener('change', e => {
        const v = parseInt(e.target.value, 10);
        d.category_id = isNaN(v) ? 0 : v;
        notifyChange();
      });

      const tagSel = el('select', { class: 'be-library-select' });
      tagSel.appendChild(el('option', { value: '0' }, ['— Any tag —']));
      tags.forEach(t => {
        const opt = el('option', { value: String(t.id) }, ['#' + t.name]);
        if (Number(d.tag_id) === t.id) opt.selected = true;
        tagSel.appendChild(opt);
      });
      tagSel.addEventListener('change', e => {
        const v = parseInt(e.target.value, 10);
        d.tag_id = isNaN(v) ? 0 : v;
        notifyChange();
      });

      wrap.appendChild(el('label', {}, [...withHelp('Category',
        'Filter the list by category and/or tag. Pick neither to show every published post.'), catSel]));
      wrap.appendChild(el('label', {}, ['Tag', tagSel]));

      // ── Title + subtitle ───────────────────────────────────────
      wrap.appendChild(el('label', {}, ['Heading (optional)',
        el('input', {
          type: 'text', value: d.title || '',
          placeholder: 'Defaults to the category / tag name when set',
          oninput: e => { d.title = e.target.value; notifyChange(); },
        })]));
      wrap.appendChild(el('label', {}, ['Subheading (optional)',
        el('input', {
          type: 'text', value: d.subtitle || '',
          placeholder: 'A short caption shown beneath the heading',
          oninput: e => { d.subtitle = e.target.value; notifyChange(); },
        })]));

      // ── Style picker ──────────────────────────────────────────
      const styleTog = el('div', { class: 'view-toggle' });
      [['cards', 'Cards'], ['list', 'List'], ['headlines', 'Headlines']]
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
        notifyChange();
      });
      wrap.appendChild(el('div', { class: 'be-field' }, [el('span', {}, ['Display style']), styleTog]));

      // ── Cards-only controls ───────────────────────────────────
      const cardsBox = el('div', { class: 'be-library-cards-controls' });
      const colsTog = el('div', { class: 'view-toggle' });
      [1, 2, 3, 4].forEach(n => {
        colsTog.appendChild(el('button', {
          type: 'button',
          class: 'btn btn-sm' + (Number(d.columns) === n ? ' active' : ''),
          'data-cols': String(n),
        }, [n + ' col' + (n === 1 ? '' : 's')]));
      });
      colsTog.addEventListener('click', e => {
        const btn = e.target.closest('button[data-cols]');
        if (!btn) return;
        d.columns = parseInt(btn.dataset.cols, 10) || 3;
        colsTog.querySelectorAll('button').forEach(x =>
          x.classList.toggle('active', x === btn));
        notifyChange();
      });
      cardsBox.appendChild(el('div', { class: 'be-field' }, [el('span', {}, ['Columns']), colsTog]));
      cardsBox.appendChild(el('label', {}, ['Gap',
        el('input', {
          type: 'text', value: d.gap || '1.25rem',
          placeholder: '1rem, 24px',
          oninput: e => { d.gap = (e.target.value || '').trim() || '1.25rem'; notifyChange(); },
        })]));
      cardsBox.style.display = (d.style === 'cards') ? '' : 'none';
      wrap.appendChild(cardsBox);

      // ── Max items ─────────────────────────────────────────────
      wrap.appendChild(el('label', {}, ['Max items (0 = unlimited)',
        el('input', {
          type: 'number', min: '0', max: '50', step: '1',
          value: String(d.max_items == null ? 6 : d.max_items),
          oninput: e => {
            const n = parseInt(e.target.value, 10);
            d.max_items = isNaN(n) ? 0 : Math.max(0, Math.min(50, n));
            notifyChange();
          },
        })]));

      // ── Sort ──────────────────────────────────────────────────
      const sortSel = el('select', {
        onchange: e => { d.sort = e.target.value; notifyChange(); },
      });
      [['newest', 'Newest first'], ['oldest', 'Oldest first'],
       ['title', 'Title A → Z'], ['random', 'Random']]
        .forEach(([v, lbl]) => {
          const o = el('option', { value: v }, [lbl]);
          if ((d.sort || 'newest') === v) o.selected = true;
          sortSel.appendChild(o);
        });
      wrap.appendChild(el('label', {}, ['Sort', sortSel]));

      // ── Toggles ───────────────────────────────────────────────
      function fieldToggle(key, label) {
        const lbl = el('label', { class: 'be-row' });
        const cb = el('input', {
          type: 'checkbox',
          checked: d[key] !== false ? 'checked' : null,
          onchange: e => { d[key] = e.target.checked; notifyChange(); },
        });
        lbl.appendChild(cb);
        lbl.appendChild(el('span', {}, [label]));
        return lbl;
      }
      wrap.appendChild(el('div', { class: 'be-library-fields' }, [
        el('div', { class: 'muted smaller' }, ['Per-item display']),
        fieldToggle('show_image', 'Featured image'),
        fieldToggle('show_summary', 'Summary text'),
        fieldToggle('show_categories', 'Category chips'),
        fieldToggle('show_date', 'Date'),
      ]));
      wrap.appendChild(el('div', { class: 'be-library-fields' }, [
        el('div', { class: 'muted smaller' }, ['Filters']),
        fieldToggle('only_featured', 'Only featured posts'),
        fieldToggle('only_pinned', 'Only pinned posts'),
        fieldToggle('show_more_link', 'Show "View all posts" link below'),
      ]));

      return wrap;
    }

    // ── Meetings list block (data-driven) ──────────────────────────
    // Per-instance copy of the homepage meetings card grid. Each
    // block carries its own filter / display config; the page route
    // calls `blocks.filtered_meetings(d)` per block and stamps the
    // resolved groups into the render context.
    function renderMeetingsBody(b) {
      const d = b.data;
      const wrap = el('div', { class: 'be-body be-library-body' });

      wrap.appendChild(el('div', { class: 'muted smaller', style: 'margin-bottom: 4px;' },
        ['Live meetings list filtered by your chosen window. Same configurable card grid the homepage uses; each block instance can carry its own filter + display settings.']));

      wrap.appendChild(el('label', {}, ['Heading',
        el('input', { type: 'text', value: d.heading || '',
          placeholder: 'Upcoming Meetings',
          oninput: e => { d.heading = e.target.value; notifyChange(); } })]));
      wrap.appendChild(el('label', {}, ['Intro (optional)',
        el('input', { type: 'text', value: d.intro || '',
          placeholder: "A quick look at what's on the schedule.",
          oninput: e => { d.intro = e.target.value; notifyChange(); } })]));

      const filterSel = el('select', {
        onchange: e => { d.filter = e.target.value; notifyChange(); },
      });
      [['today_all', 'Everything today'],
       ['upcoming_today', "Today's upcoming (drops past)"],
       ['next_24h', 'Next 24 hours'],
       ['next_7_days', 'Next 7 days'],
       ['this_week', 'This calendar week (Mon → Sun)'],
       ['all', 'All meetings (next occurrence)']].forEach(([v, lbl]) => {
        const o = el('option', { value: v }, [lbl]);
        if ((d.filter || 'upcoming_today') === v) o.selected = true;
        filterSel.appendChild(o);
      });
      wrap.appendChild(el('label', {}, ['Window filter', filterSel]));

      wrap.appendChild(el('label', {}, ['Max cards (1–24)',
        el('input', { type: 'number', min: '1', max: '24', step: '1',
          value: String(d.max_count == null ? 6 : d.max_count),
          oninput: e => {
            const n = parseInt(e.target.value, 10);
            d.max_count = isNaN(n) ? 6 : Math.max(1, Math.min(24, n));
            notifyChange();
          } })]));

      wrap.appendChild(el('label', {}, ['Schedule lines per card',
        el('input', { type: 'number', min: '1', max: '7', step: '1',
          value: String(d.show_first_n == null ? 3 : d.show_first_n),
          oninput: e => {
            const n = parseInt(e.target.value, 10);
            d.show_first_n = isNaN(n) ? 3 : Math.max(1, Math.min(7, n));
            notifyChange();
          } })]));

      const animSel = el('select', {
        onchange: e => { d.animation = e.target.value; notifyChange(); },
      });
      [['fade', 'Fade in'], ['slide', 'Slide up'], ['none', 'No animation']]
        .forEach(([v, lbl]) => {
          const o = el('option', { value: v }, [lbl]);
          if ((d.animation || 'fade') === v) o.selected = true;
          animSel.appendChild(o);
        });
      wrap.appendChild(el('label', {}, ['Card animation', animSel]));

      wrap.appendChild(el('label', {}, ['Stagger between cards (ms)',
        el('input', { type: 'number', min: '0', max: '500', step: '10',
          value: String(d.stagger_ms == null ? 60 : d.stagger_ms),
          oninput: e => {
            const n = parseInt(e.target.value, 10);
            d.stagger_ms = isNaN(n) ? 60 : Math.max(0, Math.min(500, n));
            notifyChange();
          } })]));

      wrap.appendChild(el('label', {}, ['Empty-state message',
        el('input', { type: 'text', value: d.empty_message || '',
          placeholder: 'No meetings scheduled — check back soon.',
          oninput: e => { d.empty_message = e.target.value; notifyChange(); } })]));

      function toggle(key, label, dflt) {
        const lbl = el('label', { class: 'be-row' });
        const cb = el('input', { type: 'checkbox',
          checked: (d[key] == null ? dflt : d[key]) ? 'checked' : null,
          onchange: e => { d[key] = e.target.checked; notifyChange(); } });
        lbl.appendChild(cb);
        lbl.appendChild(el('span', {}, [label]));
        return lbl;
      }
      wrap.appendChild(el('div', { class: 'be-library-fields' }, [
        el('div', { class: 'muted smaller' }, ['Toggles']),
        toggle('group_by_day', 'Group by day (rows per Mon / Tue / …)', false),
        toggle('show_type_chip', 'Show in-person / online / hybrid chip', true),
        toggle('show_schedule', 'Show meeting schedule lines', true),
      ]));
      return wrap;
    }

    // ── Upcoming events block (data-driven) ────────────────────────
    // Per-instance copy of the homepage events list. Pulls Post rows
    // where is_event=True via `blocks.filtered_events(d)`; past events
    // drop off automatically (the auto-archive sweep flips them).
    function renderEventsBody(b) {
      const d = b.data;
      const wrap = el('div', { class: 'be-body be-library-body' });

      wrap.appendChild(el('div', { class: 'muted smaller', style: 'margin-bottom: 4px;' },
        ['Live upcoming-events list. Pulls from the Posts module — past events drop off automatically.']));

      wrap.appendChild(el('label', {}, ['Heading',
        el('input', { type: 'text', value: d.heading || '',
          placeholder: 'Upcoming Events',
          oninput: e => { d.heading = e.target.value; notifyChange(); } })]));
      wrap.appendChild(el('label', {}, ['Intro (optional)',
        el('input', { type: 'text', value: d.intro || '',
          placeholder: 'Mark your calendar',
          oninput: e => { d.intro = e.target.value; notifyChange(); } })]));

      wrap.appendChild(el('label', {}, ['Max rows (1–20)',
        el('input', { type: 'number', min: '1', max: '20', step: '1',
          value: String(d.max_count == null ? 6 : d.max_count),
          oninput: e => {
            const n = parseInt(e.target.value, 10);
            d.max_count = isNaN(n) ? 6 : Math.max(1, Math.min(20, n));
            notifyChange();
          } })]));

      const animSel = el('select', {
        onchange: e => { d.animation = e.target.value; notifyChange(); },
      });
      [['fade', 'Fade in'], ['slide', 'Slide up'], ['none', 'No animation']]
        .forEach(([v, lbl]) => {
          const o = el('option', { value: v }, [lbl]);
          if ((d.animation || 'fade') === v) o.selected = true;
          animSel.appendChild(o);
        });
      wrap.appendChild(el('label', {}, ['Row animation', animSel]));

      wrap.appendChild(el('label', {}, ['Stagger between rows (ms)',
        el('input', { type: 'number', min: '0', max: '500', step: '10',
          value: String(d.stagger_ms == null ? 60 : d.stagger_ms),
          oninput: e => {
            const n = parseInt(e.target.value, 10);
            d.stagger_ms = isNaN(n) ? 60 : Math.max(0, Math.min(500, n));
            notifyChange();
          } })]));

      wrap.appendChild(el('label', {}, ['Empty-state message',
        el('input', { type: 'text', value: d.empty_message || '',
          placeholder: 'No upcoming events — check back soon.',
          oninput: e => { d.empty_message = e.target.value; notifyChange(); } })]));

      function toggle(key, label, dflt) {
        const lbl = el('label', { class: 'be-row' });
        const cb = el('input', { type: 'checkbox',
          checked: (d[key] == null ? dflt : d[key]) ? 'checked' : null,
          onchange: e => { d[key] = e.target.checked; notifyChange(); } });
        lbl.appendChild(cb);
        lbl.appendChild(el('span', {}, [label]));
        return lbl;
      }
      wrap.appendChild(el('div', { class: 'be-library-fields' }, [
        el('div', { class: 'muted smaller' }, ['Per-row display']),
        toggle('show_image', 'Featured image', true),
        toggle('show_summary', 'Summary text', true),
        toggle('show_location', 'Location', true),
      ]));
      return wrap;
    }

    return { renderBlogListBody, renderMeetingsBody, renderEventsBody };
  };
})();

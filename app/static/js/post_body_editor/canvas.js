/* Blog post body editor: the canvas. Renders the blocks with their
   toolbars, adds, moves, duplicates and deletes them, handles drag and
   drop and the palette, and boots the editor. */
(function () {
  'use strict';

  const P = window.PostBodyEditorParts;
  if (!P) return;
  const { canvas, palette, nextId, loadInitial, assignIds, stripBlock, commit, BLOCK_DEFAULTS, BLOCK_LABELS, canHostSections, el, svgIcon, renderParagraph, RENDERERS } = P;

  // ── Render ───────────────────────────────────────────────────────
  //
  // Block rendering threads a `host` array reference through every
  // call so mutations operate on the right list — top-level `blocks`
  // OR a section's `data.blocks`. Drag-and-drop uses a WeakMap keyed
  // by zone DOM element to look the host back up after a drop.
  //
  // The canvas-bound drag handlers are registered once on the
  // outer canvas and delegate to whichever `[data-pbe-zone]` the
  // event is happening inside — so adding a section spawns a fresh
  // working drop zone for free.

  // Zone → host array map. Rebuilt on every render() so stale
  // section refs from a previous tree don't survive.
  const zoneHostMap = new WeakMap();

  // Source-of-current-drag bookkeeping. The drag handle's dragstart
  // stamps this; drop reads it to splice the block out of the
  // correct host array regardless of where the user drops it.
  let _dragSource = null;

  function renderBlock(b, index, host) {
    const wrap = el('div', {
      class: 'pbe-block pbe-block--' + b.type,
      'data-block-id': b.id,
      'data-block-type': b.type,
      tabindex: '-1',
    });
    if (b.type === 'callout') wrap.dataset.calloutVariant = b.data.variant || 'info';

    // ── Chrome ─────────────────────────────────────────────────
    const handle = el('div', {
      class: 'pbe-block-handle',
      title: 'Drag to reorder',
      'aria-label': 'Drag to reorder',
      draggable: 'true',
    });
    handle.innerHTML = svgIcon('grip-vertical');
    handle.addEventListener('dragstart', e => {
      e.dataTransfer.effectAllowed = 'move';
      e.dataTransfer.setData('application/x-pbe-move', b.id);
      try { e.dataTransfer.setDragImage(wrap, 20, 20); } catch (_) {}
      wrap.classList.add('is-dragging');
      document.body.classList.add('pbe-is-dragging');
      // Capture the source host so the drop handler knows which
      // array to splice the block out of — critical for moves
      // across zones (top-level ↔ section children).
      _dragSource = { id: b.id, host: host, type: b.type };
    });
    handle.addEventListener('dragend', () => {
      wrap.classList.remove('is-dragging');
      document.body.classList.remove('pbe-is-dragging');
      _dragSource = null;
      clearInsertMarkers();
    });

    const typeChip = el('span', { class: 'pbe-block-type-chip' }, [BLOCK_LABELS[b.type] || b.type]);

    const upBtn = el('button', {
      type: 'button', class: 'pbe-block-action',
      title: 'Move up', 'aria-label': 'Move block up',
      onclick: () => { if (index > 0) moveBlock(host, index, index - 1); },
    });
    upBtn.innerHTML = svgIcon('chevron-up');
    if (index === 0) upBtn.disabled = true;

    const downBtn = el('button', {
      type: 'button', class: 'pbe-block-action',
      title: 'Move down', 'aria-label': 'Move block down',
      onclick: () => { if (index < host.length - 1) moveBlock(host, index, index + 1); },
    });
    downBtn.innerHTML = svgIcon('chevron-down');
    if (index === host.length - 1) downBtn.disabled = true;

    const dupBtn = el('button', {
      type: 'button', class: 'pbe-block-action',
      title: 'Duplicate', 'aria-label': 'Duplicate block',
      onclick: () => duplicateBlock(host, index),
    });
    dupBtn.innerHTML = svgIcon('copy');

    const delBtn = el('button', {
      type: 'button', class: 'pbe-block-action pbe-block-action--danger',
      title: 'Delete', 'aria-label': 'Delete block',
      onclick: () => deleteBlock(host, index),
    });
    delBtn.innerHTML = svgIcon('trash-2');

    const toolbar = el('div', { class: 'pbe-block-toolbar' }, [
      typeChip, upBtn, downBtn, dupBtn, delBtn,
    ]);

    const body = (RENDERERS[b.type] || renderParagraph)(b);

    wrap.appendChild(handle);
    wrap.appendChild(toolbar);
    wrap.appendChild(body);
    return wrap;
  }

  function render() {
    // Wipe the outer canvas children but keep the empty-state placeholder.
    Array.from(canvas.querySelectorAll(':scope > .pbe-block, :scope > .pbe-insert-marker'))
      .forEach(n => n.remove());
    const empty = canvas.querySelector('[data-pbe-empty]');
    // Top-level canvas is itself a zone.
    canvas.dataset.pbeZone = 'root';
    zoneHostMap.set(canvas, P.blocks);
    if (P.blocks.length === 0) {
      if (empty) empty.style.display = '';
      commit();
      return;
    }
    if (empty) empty.style.display = 'none';
    P.blocks.forEach((b, i) => canvas.appendChild(renderBlock(b, i, P.blocks)));
    commit();
  }

  // Recursively render the blocks of a section into its own inner
  // canvas. Each call registers the inner canvas as a zone so the
  // outer drop handler routes inserts/moves to the right host.
  function renderSectionCanvas(b, host) {
    if (!Array.isArray(b.data.blocks)) b.data.blocks = [];
    const inner = el('div', {
      class: 'pbe-section-canvas',
      'data-pbe-zone': 'section',
    });
    zoneHostMap.set(inner, b.data.blocks);
    if (b.data.blocks.length === 0) {
      inner.appendChild(el('div', { class: 'pbe-section-empty' }, [
        'Empty section — drag blocks from the “Add block” palette here, or click a tile to drop one in.',
      ]));
    }
    b.data.blocks.forEach((child, i) => {
      inner.appendChild(renderBlock(child, i, b.data.blocks));
    });
    return inner;
  }

  // ── Mutation helpers ────────────────────────────────────────────
  // Every mutator takes `host` so the same logic services the
  // top-level blocks AND any section's children. `appendBlock`
  // still targets the top-level canvas — palette clicks land at
  // the end of the main body unless the writer drags onto a
  // section explicitly.
  function appendBlock(type) {
    const factory = BLOCK_DEFAULTS[type];
    if (!factory) return;
    P.blocks.push({ id: nextId(), type, data: factory() });
    render();
    setTimeout(() => {
      const last = canvas.querySelector(':scope > .pbe-block:last-of-type');
      if (last) {
        const inp = last.querySelector('input, textarea, select');
        if (inp) inp.focus();
        last.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    }, 30);
  }

  function insertBlockAt(type, index, host) {
    const factory = BLOCK_DEFAULTS[type];
    if (!factory) return;
    // Sections aren't allowed inside other sections — sanitiser
    // strips them server-side, but blocking the drop here keeps
    // the editor honest.
    if (type === 'section' && !canHostSections(host)) return;
    const target = host || P.blocks;
    const idx = Math.max(0, Math.min(target.length, index));
    target.splice(idx, 0, { id: nextId(), type, data: factory() });
    render();
  }

  function moveBlock(host, from, to) {
    if (from === to || from < 0 || to < 0 || from >= host.length || to >= host.length) return;
    const [b] = host.splice(from, 1);
    host.splice(to, 0, b);
    render();
  }

  // Move a block from its source host (captured at dragstart) into a
  // target zone's host at the given index. Handles same-zone reorder
  // AND cross-zone moves (top-level ↔ section children). The index
  // is from the drop calc BEFORE the splice — so for same-zone moves
  // where the source sat above the target we have to compensate by
  // 1, otherwise the moved block bounces back to its original slot.
  function moveBlockToZone(id, targetHost, toIdx) {
    if (!_dragSource || _dragSource.id !== id) {
      // No captured source (rare — maybe the user manipulated
      // the DOM via dev tools). Fall back to a global search.
      const found = findBlockHost(id);
      if (!found) return;
      _dragSource = found;
    }
    const sourceHost = _dragSource.host;
    const sourceType = _dragSource.type;
    // Refuse cross-zone moves that would land a section inside
    // another section.
    if (sourceType === 'section' && !canHostSections(targetHost)) return;
    const from = sourceHost.indexOf(sourceHost.find(b => b.id === id));
    if (from < 0) return;
    let to = toIdx;
    if (sourceHost === targetHost && from < to) to -= 1;
    to = Math.max(0, Math.min(targetHost.length, to));
    const [block] = sourceHost.splice(from, 1);
    targetHost.splice(to, 0, block);
    render();
  }

  // Walk the entire tree looking for the block with the given id;
  // returns the host array + index, or null. Only invoked as a
  // safety net when `_dragSource` is missing.
  function findBlockHost(id) {
    function walk(arr) {
      for (let i = 0; i < arr.length; i++) {
        if (arr[i].id === id) return { id, host: arr, type: arr[i].type };
        if (arr[i].type === 'section' && Array.isArray(arr[i].data.blocks)) {
          const inner = walk(arr[i].data.blocks);
          if (inner) return inner;
        }
      }
      return null;
    }
    return walk(P.blocks);
  }

  function duplicateBlock(host, index) {
    const src = host[index];
    if (!src) return;
    const clone = assignIds(stripBlock(src));
    host.splice(index + 1, 0, clone);
    render();
  }

  function deleteBlock(host, index) {
    const src = host[index];
    if (!src) return;
    if (hasContent(src) && !confirm('Delete this ' + (BLOCK_LABELS[src.type] || 'block') + ' block?')) {
      return;
    }
    host.splice(index, 1);
    render();
  }

  function hasContent(b) {
    const d = b.data || {};
    switch (b.type) {
      case 'paragraph': return !!(d.md && d.md.trim());
      case 'heading':   return !!(d.text && d.text.trim());
      case 'image':     return !!(d.src && d.src.trim());
      case 'button':    return !!((d.label && d.label.trim()) || (d.url && d.url.trim()));
      case 'list':      return (d.items || []).some(it => it && it.trim());
      case 'quote':     return !!(d.text && d.text.trim());
      case 'callout':   return !!((d.title && d.title.trim()) || (d.md && d.md.trim()));
      case 'video':     return !!(d.url && d.url.trim());
      case 'code':      return !!(d.code && d.code.trim());
      case 'section':   return (d.blocks || []).length > 0;
      default:          return false;
    }
  }

  function deepClone(obj) {
    return JSON.parse(JSON.stringify(obj || {}));
  }

  // ── Drag & drop ──────────────────────────────────────────────────
  // Listeners are bound to the outer canvas but delegate to whichever
  // `[data-pbe-zone]` the event is inside — so the same logic powers
  // drops onto the top-level body AND drops onto a section's inner
  // canvas. The closest-zone walk lets a section's canvas claim a
  // drop even though the listener lives on its ancestor.
  function zoneFromEvent(e) {
    const t = e.target;
    if (!t || !t.closest) return null;
    return t.closest('[data-pbe-zone]');
  }

  function indexFromYInZone(zone, clientY) {
    const children = Array.from(zone.querySelectorAll(':scope > .pbe-block'));
    for (let i = 0; i < children.length; i++) {
      const rect = children[i].getBoundingClientRect();
      if (clientY < rect.top + rect.height / 2) return i;
    }
    return children.length;
  }

  function showInsertMarkerIn(zone, index) {
    clearInsertMarkers();
    const marker = el('div', { class: 'pbe-insert-marker' });
    // Marker is `position: absolute` so the canvas DOESN'T reflow as
    // the cursor moves between insert positions during a drag — that
    // reflow was the source of the disorienting page-jump bug. We
    // compute the marker's `top` from neighbouring block offsets so
    // it still reads as "between block N-1 and block N".
    zone.appendChild(marker);
    const children = Array.from(zone.querySelectorAll(':scope > .pbe-block'));
    let top;
    if (children.length === 0) {
      top = 14; // canvas padding-top
    } else if (index <= 0) {
      // Above the first block.
      top = children[0].offsetTop - 8;
    } else if (index >= children.length) {
      // Below the last block.
      const last = children[children.length - 1];
      top = last.offsetTop + last.offsetHeight + 6;
    } else {
      // Centred in the gap between block[index-1] and block[index].
      const prev = children[index - 1];
      const next = children[index];
      const prevBottom = prev.offsetTop + prev.offsetHeight;
      top = (prevBottom + next.offsetTop) / 2 - 2;
    }
    marker.style.top = top + 'px';
  }

  function clearInsertMarkers() {
    canvas.querySelectorAll('.pbe-insert-marker').forEach(n => n.remove());
  }

  canvas.addEventListener('dragover', e => {
    const types = e.dataTransfer && e.dataTransfer.types;
    const hasNew = types && Array.from(types).includes('application/x-pbe-new');
    const hasMove = types && Array.from(types).includes('application/x-pbe-move');
    const isPaletteDrag = hasNew ||
      document.body.classList.contains('pbe-is-palette-dragging');
    const isMoveDrag = hasMove ||
      document.body.classList.contains('pbe-is-dragging');
    if (!isPaletteDrag && !isMoveDrag) return;
    const zone = zoneFromEvent(e);
    if (!zone) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = isPaletteDrag ? 'copy' : 'move';
    const idx = indexFromYInZone(zone, e.clientY);
    const key = (zone.dataset.pbeZone || '') + ':' + idx;
    if (canvas.dataset.dragKey !== key) {
      canvas.dataset.dragKey = key;
      showInsertMarkerIn(zone, idx);
    }
  });

  canvas.addEventListener('dragleave', e => {
    // Only clear markers when leaving the outer canvas itself —
    // child dragleave fires constantly during a drag and would
    // flicker the marker off.
    if (e.target === canvas) {
      clearInsertMarkers();
      delete canvas.dataset.dragKey;
    }
  });

  canvas.addEventListener('drop', e => {
    const zone = zoneFromEvent(e);
    if (!zone) return;
    e.preventDefault();
    const idx = indexFromYInZone(zone, e.clientY);
    clearInsertMarkers();
    delete canvas.dataset.dragKey;
    const targetHost = zoneHostMap.get(zone);
    if (!targetHost) return;
    const dt = e.dataTransfer;
    const newType = dt.getData('application/x-pbe-new');
    if (newType) {
      insertBlockAt(newType, idx, targetHost);
      return;
    }
    const moveId = dt.getData('application/x-pbe-move');
    if (moveId) {
      moveBlockToZone(moveId, targetHost, idx);
      return;
    }
  });

  // ── Palette tiles ────────────────────────────────────────────────
  // Each tile is draggable (drop onto canvas) AND clickable (append
  // to the end). The body class flag mirrors the data-transfer types
  // workaround above so the canvas dragover doesn't no-op when the
  // browser hides custom payload types.
  palette.querySelectorAll('[data-pbe-block-type]').forEach(tile => {
    const type = tile.dataset.pbeBlockType;
    tile.addEventListener('dragstart', e => {
      e.dataTransfer.effectAllowed = 'copy';
      e.dataTransfer.setData('application/x-pbe-new', type);
      tile.classList.add('is-dragging');
      document.body.classList.add('pbe-is-palette-dragging');
    });
    tile.addEventListener('dragend', () => {
      tile.classList.remove('is-dragging');
      document.body.classList.remove('pbe-is-palette-dragging');
      canvas.querySelectorAll('.pbe-insert-marker').forEach(n => n.remove());
    });
    tile.addEventListener('click', () => {
      appendBlock(type);
      // Keep the palette open after a click so the writer can drop
      // several blocks in a row without re-clicking the FAB.
    });
    tile.addEventListener('keydown', e => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        appendBlock(type);
      }
    });
  });

  // ── Palette open/close ──────────────────────────────────────────
  // Toggle handlers + click-outside-to-close + Esc-to-close. We
  // intentionally don't auto-close on tile click — see the comment
  // above — but click-outside dismiss is suppressed during a drag
  // so the panel doesn't yank shut mid-drop.
  function setPaletteOpen(open) {
    palette.classList.toggle('is-open', open);
    const fab = palette.querySelector('.fe-page-palette-fab');
    const panel = palette.querySelector('.fe-page-palette-panel');
    if (fab) fab.setAttribute('aria-expanded', open ? 'true' : 'false');
    if (panel) panel.setAttribute('aria-hidden', open ? 'false' : 'true');
  }
  palette.querySelectorAll('[data-pbe-palette-toggle]').forEach(btn => {
    btn.addEventListener('click', e => {
      e.stopPropagation();
      setPaletteOpen(!palette.classList.contains('is-open'));
    });
  });
  document.addEventListener('click', e => {
    if (!palette.classList.contains('is-open')) return;
    if (palette.contains(e.target)) return;
    if (document.body.classList.contains('pbe-is-palette-dragging')) return;
    setPaletteOpen(false);
  });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && palette.classList.contains('is-open')) {
      setPaletteOpen(false);
    }
  });

  // blocks.js's Section form draws its blocks with this; the boot's
  // first render needs it.
  Object.assign(P, { renderSectionCanvas });

  // ── Boot ────────────────────────────────────────────────────────
  // Pull the initial state off the hidden input. If the post has
  // legacy markdown in `body` but no blocks, we don't auto-migrate —
  // the old content stays as-is until the writer opts in by adding
  // a first block via the palette. This avoids a destructive
  // conversion of carefully-tuned Markdown.
  loadInitial();
  render();
  P.booted = true;
})();

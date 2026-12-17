// SPDX-License-Identifier: AGPL-3.0-or-later
// The Web Frontend footer layout builder (rows and columns).
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
// ── FOOTER LAYOUT BUILDER (rows + columns) ─────────────────────────────────
// Footer custom layouts have a richer shape than homepage layouts: each
// top-level entry is a "row" with 1-4 columns; blocks live inside a
// specific column. This IIFE manages the multi-row canvas (add/remove,
// per-row column-count selector, drag library blocks into row columns,
// drag blocks between columns/rows) and serializes the rows+cols
// structure on save. Triggered only when the modal carries
// data-layout-kind="footer".
(function feFooterLayoutBuilder() {
  document.querySelectorAll('.fe-layout-builder-modal').forEach(modal => {
    if ((modal.dataset.layoutKind || 'homepage') !== 'footer') return;
    const canvas = modal.querySelector('[data-builder-canvas]');
    const library = modal.querySelector('[data-builder-library]');
    const saveBtn = modal.querySelector('[data-builder-save]');
    const nameInp = modal.querySelector('[data-builder-name]');
    const titleEl = modal.querySelector('[data-builder-title]');
    const saveUrl = modal.dataset.saveLayoutUrl;
    const updateUrlTpl = modal.dataset.updateLayoutUrl;
    const deleteUrlTpl = modal.dataset.deleteLayoutUrl;
    const activateUrl = modal.dataset.activateUrl;
    const activateField = modal.dataset.activateField;
    const csrf = modal.dataset.csrfToken;
    if (!canvas || !library || !saveBtn) return;

    // Mark the modal so CSS can widen it (the panel default is too narrow
    // to comfortably show 4 column drop zones side-by-side).
    modal.classList.add('fe-layout-builder-modal--wide');
    canvas.classList.add('fe-footer-builder-canvas');

    function escapeHtml(s) {
      return String(s).replace(/[&<>"']/g, c => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
      }[c]));
    }

    function blockNameForType(type) {
      const lib = library.querySelector(
        '.fe-builder-block[data-block-type="' + CSS.escape(type) + '"]');
      return lib ? lib.dataset.blockName : type;
    }
    function blockIconForType(type) {
      const lib = library.querySelector(
        '.fe-builder-block[data-block-type="' + CSS.escape(type) + '"]');
      return lib ? lib.querySelector('.fe-builder-block-icon').innerHTML : '';
    }

    function makeBlockNode(type) {
      const el = document.createElement('div');
      el.className = 'fe-builder-canvas-block';
      el.draggable = true;
      el.dataset.blockType = type;
      el.innerHTML =
        '<div class="fe-builder-block-icon">' + blockIconForType(type) + '</div>' +
        '<div class="fe-builder-block-meta"><div class="fe-builder-block-name">' +
        escapeHtml(blockNameForType(type)) + '</div></div>' +
        '<button type="button" class="fe-builder-canvas-remove" title="Remove">&times;</button>';
      return el;
    }

    function makeRowNode(cols, rowIndex) {
      cols = Math.max(1, Math.min(4, cols || 1));
      const row = document.createElement('div');
      row.className = 'fe-footer-builder-row';
      row.dataset.cols = String(cols);
      row.innerHTML =
        '<div class="fe-footer-builder-row-head">' +
          '<div class="fe-footer-builder-row-handle" title="Drag to reorder row" aria-hidden="true">⋮⋮</div>' +
          '<span class="fe-footer-builder-row-label">Row <span data-row-num>' + (rowIndex + 1) + '</span></span>' +
          '<label class="fe-footer-builder-row-cols">' +
            '<span class="muted smaller">Columns</span>' +
            '<select data-row-cols-select>' +
              [1, 2, 3, 4].map(n =>
                '<option value="' + n + '"' + (n === cols ? ' selected' : '') + '>' + n + '</option>').join('') +
            '</select>' +
          '</label>' +
          '<button type="button" class="fe-footer-builder-row-remove" title="Remove row" aria-label="Remove row">&times;</button>' +
        '</div>' +
        '<div class="fe-footer-builder-row-cols-wrap fe-footer-builder-cols-' + cols + '" data-row-cols></div>';
      const colsWrap = row.querySelector('[data-row-cols]');
      for (let i = 0; i < cols; i++) {
        colsWrap.appendChild(makeColumnNode(i));
      }
      return row;
    }

    function makeColumnNode(index) {
      const col = document.createElement('div');
      col.className = 'fe-footer-builder-col';
      col.dataset.colIndex = String(index);
      col.innerHTML =
        '<div class="fe-footer-builder-col-head muted smaller">Col ' + (index + 1) + '</div>' +
        '<div class="fe-footer-builder-col-drop" data-col-drop>' +
          '<div class="fe-builder-empty muted smaller">Drop blocks here</div>' +
        '</div>';
      return col;
    }

    function refreshRowNumbers() {
      canvas.querySelectorAll('.fe-footer-builder-row').forEach((row, i) => {
        const num = row.querySelector('[data-row-num]');
        if (num) num.textContent = String(i + 1);
      });
      const empty = canvas.querySelector(':scope > .fe-builder-empty');
      const hasRows = !!canvas.querySelector('.fe-footer-builder-row');
      if (!hasRows && !empty) {
        const ph = document.createElement('div');
        ph.className = 'fe-builder-empty muted small';
        ph.textContent = 'Click "+ Add row" to start.';
        canvas.appendChild(ph);
      } else if (hasRows && empty) {
        empty.remove();
      }
    }

    function refreshColEmpty(col) {
      const drop = col.querySelector('[data-col-drop]');
      if (!drop) return;
      const hasBlocks = !!drop.querySelector('.fe-builder-canvas-block');
      const empty = drop.querySelector('.fe-builder-empty');
      if (!hasBlocks && !empty) {
        const ph = document.createElement('div');
        ph.className = 'fe-builder-empty muted smaller';
        ph.textContent = 'Drop blocks here';
        drop.appendChild(ph);
      } else if (hasBlocks && empty) {
        empty.remove();
      }
    }

    function refreshAllColEmpty() {
      canvas.querySelectorAll('.fe-footer-builder-col').forEach(refreshColEmpty);
    }

    function changeRowCols(row, newCols) {
      newCols = Math.max(1, Math.min(4, newCols));
      const oldCols = parseInt(row.dataset.cols || '1', 10);
      if (newCols === oldCols) return;
      const colsWrap = row.querySelector('[data-row-cols]');
      const cols = colsWrap.querySelectorAll('.fe-footer-builder-col');
      if (newCols > oldCols) {
        // Add new empty columns
        for (let i = oldCols; i < newCols; i++) {
          colsWrap.appendChild(makeColumnNode(i));
        }
      } else {
        // Move blocks from removed columns into the first column,
        // then remove the trailing column nodes.
        const firstDrop = cols[0].querySelector('[data-col-drop]');
        for (let i = oldCols - 1; i >= newCols; i--) {
          const drop = cols[i].querySelector('[data-col-drop]');
          drop.querySelectorAll('.fe-builder-canvas-block').forEach(b => firstDrop.appendChild(b));
          cols[i].remove();
        }
      }
      row.dataset.cols = String(newCols);
      colsWrap.classList.remove('fe-footer-builder-cols-1', 'fe-footer-builder-cols-2',
        'fe-footer-builder-cols-3', 'fe-footer-builder-cols-4');
      colsWrap.classList.add('fe-footer-builder-cols-' + newCols);
      refreshAllColEmpty();
    }

    function clearCanvas() {
      canvas.querySelectorAll('.fe-footer-builder-row').forEach(r => r.remove());
      canvas.querySelectorAll(':scope > .fe-builder-empty').forEach(e => e.remove());
      refreshRowNumbers();
    }

    // ── Add row button (inserted into the canvas footer area) ──
    let addRowBtn = canvas.parentElement.querySelector('[data-footer-add-row]');
    if (!addRowBtn) {
      addRowBtn = document.createElement('button');
      addRowBtn.type = 'button';
      addRowBtn.className = 'btn btn-sm fe-footer-builder-add-row';
      addRowBtn.dataset.footerAddRow = '1';
      addRowBtn.textContent = '+ Add row';
      canvas.parentElement.insertBefore(addRowBtn, canvas.nextSibling);
    }
    addRowBtn.addEventListener('click', e => {
      e.preventDefault();
      const rowCount = canvas.querySelectorAll('.fe-footer-builder-row').length;
      const row = makeRowNode(1, rowCount);
      canvas.appendChild(row);
      refreshRowNumbers();
      refreshAllColEmpty();
    });

    // ── Library → drop zone drag/drop ──
    library.querySelectorAll('.fe-builder-block').forEach(block => {
      block.addEventListener('dragstart', e => {
        e.dataTransfer.effectAllowed = 'copy';
        e.dataTransfer.setData('application/x-fe-block-type', block.dataset.blockType);
        e.dataTransfer.setData('application/x-fe-source', 'library');
        e.dataTransfer.setData('text/plain', block.dataset.blockName);
      });
    });

    // Within-canvas drag — block dragged out of one drop zone (move).
    canvas.addEventListener('dragstart', e => {
      const block = e.target.closest('.fe-builder-canvas-block');
      if (!block) return;
      e.dataTransfer.effectAllowed = 'move';
      e.dataTransfer.setData('application/x-fe-block-type', block.dataset.blockType);
      e.dataTransfer.setData('application/x-fe-source', 'canvas');
      block.dataset.dragging = '1';
      setTimeout(() => block.classList.add('is-dragging'), 0);
    });
    canvas.addEventListener('dragend', e => {
      const block = e.target.closest('.fe-builder-canvas-block');
      if (block) {
        block.classList.remove('is-dragging');
        delete block.dataset.dragging;
      }
      refreshAllColEmpty();
    });

    // Drop zones (column drops + row reorder)
    function getDropTarget(e) {
      // 1) Try a column drop zone.
      const drop = e.target.closest('[data-col-drop]');
      return drop;
    }

    canvas.addEventListener('dragover', e => {
      const drop = getDropTarget(e);
      if (drop) {
        e.preventDefault();
        e.dataTransfer.dropEffect = e.dataTransfer.effectAllowed === 'copy' ? 'copy' : 'move';
        drop.classList.add('is-dragover');
        // Compute insertion point based on cursor Y vs existing blocks.
        const blocks = drop.querySelectorAll(':scope > .fe-builder-canvas-block:not(.is-dragging)');
        let inserted = false;
        for (const b of blocks) {
          const r = b.getBoundingClientRect();
          if (e.clientY < r.top + r.height / 2) {
            drop.dataset.insertBefore = b.dataset.blockType + ':' + Array.from(b.parentElement.children).indexOf(b);
            inserted = true;
            break;
          }
        }
        if (!inserted) drop.dataset.insertBefore = '__end__';
      }
    });
    canvas.addEventListener('dragleave', e => {
      const drop = e.target.closest('[data-col-drop]');
      if (drop) drop.classList.remove('is-dragover');
    });
    canvas.addEventListener('drop', e => {
      const drop = getDropTarget(e);
      if (!drop) return;
      e.preventDefault();
      drop.classList.remove('is-dragover');
      const type = e.dataTransfer.getData('application/x-fe-block-type');
      const source = e.dataTransfer.getData('application/x-fe-source');
      if (!type) return;
      let node;
      if (source === 'canvas') {
        // Move existing block (find the one currently being dragged)
        node = canvas.querySelector('.fe-builder-canvas-block[data-dragging="1"]');
        if (!node) return;
        delete node.dataset.dragging;
        node.classList.remove('is-dragging');
      } else {
        node = makeBlockNode(type);
      }
      // Insert at computed position
      const sibs = drop.querySelectorAll(':scope > .fe-builder-canvas-block:not(.is-dragging)');
      let placed = false;
      for (const s of sibs) {
        const r = s.getBoundingClientRect();
        if (e.clientY < r.top + r.height / 2) {
          drop.insertBefore(node, s);
          placed = true; break;
        }
      }
      if (!placed) drop.appendChild(node);
      refreshAllColEmpty();
    });

    // Click handlers (delegated): remove block, remove row, change cols
    canvas.addEventListener('click', e => {
      const rmBlock = e.target.closest('.fe-builder-canvas-remove');
      if (rmBlock) {
        e.preventDefault();
        rmBlock.closest('.fe-builder-canvas-block').remove();
        refreshAllColEmpty();
        return;
      }
      const rmRow = e.target.closest('.fe-footer-builder-row-remove');
      if (rmRow) {
        e.preventDefault();
        rmRow.closest('.fe-footer-builder-row').remove();
        refreshRowNumbers();
        return;
      }
    });
    canvas.addEventListener('change', e => {
      const sel = e.target.closest('[data-row-cols-select]');
      if (!sel) return;
      const row = sel.closest('.fe-footer-builder-row');
      const newCols = parseInt(sel.value, 10);
      if (row) changeRowCols(row, newCols);
    });

    // ── Row drag-reorder via the row handle ──
    let draggingRow = null;
    canvas.addEventListener('pointerdown', e => {
      const handle = e.target.closest('.fe-footer-builder-row-handle');
      if (!handle) return;
      const row = handle.closest('.fe-footer-builder-row');
      if (!row) return;
      draggingRow = row;
      row.classList.add('is-dragging');
      handle.setPointerCapture(e.pointerId);
    });
    canvas.addEventListener('pointermove', e => {
      if (!draggingRow) return;
      const sibs = Array.from(canvas.querySelectorAll('.fe-footer-builder-row:not(.is-dragging)'));
      for (const s of sibs) {
        const r = s.getBoundingClientRect();
        if (e.clientY < r.top + r.height / 2) {
          canvas.insertBefore(draggingRow, s);
          refreshRowNumbers();
          return;
        }
      }
      canvas.appendChild(draggingRow);
      refreshRowNumbers();
    });
    function endRowDrag() {
      if (!draggingRow) return;
      draggingRow.classList.remove('is-dragging');
      draggingRow = null;
    }
    canvas.addEventListener('pointerup', endRowDrag);
    canvas.addEventListener('pointercancel', endRowDrag);

    // ── Serialize: walk the rows → cols → blocks ──
    function serialize() {
      const rows = [];
      canvas.querySelectorAll(':scope > .fe-footer-builder-row').forEach(row => {
        const cols = parseInt(row.dataset.cols || '1', 10);
        const columns = [];
        row.querySelectorAll('.fe-footer-builder-col').forEach(col => {
          const blocks = [];
          col.querySelectorAll('[data-col-drop] > .fe-builder-canvas-block').forEach(b => {
            blocks.push({ type: b.dataset.blockType });
          });
          columns.push(blocks);
        });
        rows.push({ type: 'row', cols, columns });
      });
      return rows;
    }

    // ── Edit mode rehydration ──
    function enterCreateMode() {
      delete modal.dataset.editKey;
      if (titleEl) titleEl.textContent = 'Build a footer layout';
      if (nameInp) nameInp.value = '';
      saveBtn.textContent = 'Save layout';
      clearCanvas();
      // Seed an initial row so the admin sees a drop zone immediately.
      canvas.appendChild(makeRowNode(1, 0));
      refreshRowNumbers();
      refreshAllColEmpty();
    }
    function enterEditMode(key, name, layout) {
      modal.dataset.editKey = key;
      if (titleEl) titleEl.textContent = 'Edit footer layout';
      if (nameInp) nameInp.value = name || '';
      saveBtn.textContent = 'Save changes';
      clearCanvas();
      // `layout` may be the new rows+cols shape or a legacy flat list;
      // wrap a flat list in a single 1-col row to keep editing painless.
      let rows = layout;
      if (Array.isArray(rows) && rows.length && rows[0].type !== 'row') {
        rows = [{ type: 'row', cols: 1, columns: [rows] }];
      }
      (rows || []).forEach((row, ri) => {
        const cols = row.cols || 1;
        const node = makeRowNode(cols, ri);
        canvas.appendChild(node);
        const colNodes = node.querySelectorAll('.fe-footer-builder-col');
        (row.columns || []).forEach((blocks, ci) => {
          const drop = colNodes[ci] && colNodes[ci].querySelector('[data-col-drop]');
          if (!drop) return;
          (blocks || []).forEach(b => {
            const t = b && b.type;
            if (!t) return;
            drop.appendChild(makeBlockNode(t));
          });
        });
      });
      refreshRowNumbers();
      refreshAllColEmpty();
    }

    // Document-level click delegation for the picker's Edit / Delete /
    // "+ Custom layout" buttons. Mirrors the homepage flat-list IIFE
    // patterns exactly — only routes when the button targets THIS modal.
    const builderModalId = modal.id;
    document.addEventListener('click', async e => {
      const editBtn = e.target.closest('[data-edit-layout]');
      if (editBtn && editBtn.getAttribute('data-builder-modal') === builderModalId) {
        e.preventDefault(); e.stopPropagation();
        // The button can either live inside a picker `.template-card`
        // (which carries data-layout-* attrs) OR be standalone (e.g. the
        // "Edit layout" shortcut on the Footer admin's Active layout
        // structure card). Fall back to the button's own dataset when
        // no card ancestor is present.
        const card = editBtn.closest('.template-card');
        const data = card ? card.dataset : editBtn.dataset;
        let blocks = [];
        try { blocks = JSON.parse(data.layoutBlocks || '[]'); } catch (_) {}
        enterEditMode(data.layoutKey, data.layoutName, blocks);
        const pickerModal = card && card.closest('.fe-layout-picker-modal');
        if (pickerModal) {
          pickerModal.classList.remove('open');
          pickerModal.setAttribute('aria-hidden', 'true');
        }
        modal.classList.add('open');
        modal.setAttribute('aria-hidden', 'false');
        document.body.style.overflow = 'hidden';
        return;
      }
      const delBtn = e.target.closest('[data-delete-layout]');
      if (delBtn) {
        if (!deleteUrlTpl) return;
        e.preventDefault(); e.stopPropagation();
        const key = delBtn.getAttribute('data-delete-layout');
        const card = delBtn.closest('.template-card');
        if (!confirm('Delete this layout? Any page currently using it will fall back to the Classic layout.')) return;
        try {
          const url = deleteUrlTpl.replace('__KEY__', encodeURIComponent(key));
          const fd = new FormData(); fd.append('csrf_token', csrf);
          const r = await fetch(url, { method: 'POST', credentials: 'same-origin', body: fd });
          const data = await r.json();
          if (!r.ok || !data.ok) throw new Error(data.error || 'Delete failed');
          if (card && card.classList.contains('active')) window.location.reload();
          else if (card) card.remove();
        } catch (err) {
          (window.tspShowToast || alert)('Could not delete layout: ' + (err.message || ''));
        }
        return;
      }
      const newBtn = e.target.closest('[data-builder-mode-create]');
      if (newBtn && newBtn.getAttribute('data-open-modal') === builderModalId) {
        enterCreateMode();
      }
    });

    // ── Save ──
    saveBtn.addEventListener('click', async () => {
      const blocks = serialize();
      // Drop empty rows (no columns, or all columns empty)
      const nonEmpty = blocks.filter(r =>
        (r.columns || []).some(c => (c || []).length > 0));
      if (!nonEmpty.length) {
        (window.tspShowToast || alert)('Add at least one block before saving.');
        return;
      }
      const name = (nameInp && nameInp.value.trim()) || 'Custom footer layout';
      const editKey = modal.dataset.editKey;
      saveBtn.disabled = true;
      const orig = saveBtn.textContent;
      saveBtn.textContent = 'Saving…';
      try {
        const url = editKey
          ? updateUrlTpl.replace('__KEY__', encodeURIComponent(editKey))
          : saveUrl;
        const r = await fetch(url, {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
          body: JSON.stringify({ name, blocks: nonEmpty, kind: 'footer' }),
        });
        const data = await r.json();
        if (!r.ok || !data.ok) throw new Error(data.error || 'Save failed');
        if (activateUrl && activateField && data.key) {
          const fd = new FormData();
          fd.append('csrf_token', csrf);
          fd.append(activateField, data.key);
          await fetch(activateUrl, { method: 'POST', credentials: 'same-origin', body: fd })
            .catch(() => {});
        }
        window.location.reload();
      } catch (e) {
        saveBtn.disabled = false;
        saveBtn.textContent = orig;
        (window.tspShowToast || alert)('Could not save layout: ' + (e.message || ''));
      }
    });

    // Initial empty state
    refreshRowNumbers();
  });
})();

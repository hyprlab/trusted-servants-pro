// SPDX-License-Identifier: AGPL-3.0-or-later
// The Web Frontend layout builder (drag-and-drop block composer).
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
// ── LAYOUT BUILDER (drag-and-drop block composer) ─────────────────────────
// Library blocks are drag-sources; the canvas is the drop-zone. Canvas
// blocks themselves are re-orderable via the same dragstart/dragover
// handlers. Save POSTs the resulting block sequence to the backend.
(function feLayoutBuilder() {
  document.querySelectorAll(".fe-layout-builder-modal").forEach(modal => {
    // Footer modals run a separate IIFE (feFooterLayoutBuilder) that
    // manages multi-row, multi-column canvases. Skip those here so the
    // flat-list logic below doesn't fight the row/column DOM structure.
    if ((modal.dataset.layoutKind || "homepage") === "footer") return;
    const canvas = modal.querySelector("[data-builder-canvas]");
    const library = modal.querySelector("[data-builder-library]");
    const saveBtn = modal.querySelector("[data-builder-save]");
    const nameInp = modal.querySelector("[data-builder-name]");
    const titleEl = modal.querySelector("[data-builder-title]");
    const saveUrl = modal.dataset.saveLayoutUrl;
    const updateUrlTpl = modal.dataset.updateLayoutUrl;     // contains __KEY__
    const deleteUrlTpl = modal.dataset.deleteLayoutUrl;     // contains __KEY__
    const activateUrl = modal.dataset.activateUrl;
    const activateField = modal.dataset.activateField;
    const layoutKind = modal.dataset.layoutKind || "homepage";
    const csrf = modal.dataset.csrfToken;
    if (!canvas || !library || !saveBtn) return;

    const SVG_ATTRS = 'viewBox="0 0 24 24" fill="none" stroke="currentColor" ' +
      'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true";';

    function refreshEmpty() {
      const hasBlocks = !!canvas.querySelector(".fe-builder-canvas-block");
      let empty = canvas.querySelector(".fe-builder-empty");
      if (!hasBlocks && !empty) {
        empty = document.createElement("div");
        empty.className = "fe-builder-empty muted small";
        empty.textContent = "Drag a block here to start.";
        canvas.appendChild(empty);
      } else if (hasBlocks && empty) {
        empty.remove();
      }
    }
    function makeCanvasBlock(type, name, iconHtml, opts) {
      const el = document.createElement("div");
      el.draggable = true;
      el.dataset.blockType = type;
      // Preserve split-level settings (width / margin / padding) on the
      // DOM node so the round-trip through the builder doesn't blow away
      // values the homepage admin's split settings card has written. The
      // builder itself doesn't expose UI for these — they're stored, not
      // shown — but they MUST survive serialize → save unchanged.
      if (type === "split" && opts) {
        if (opts.width)   el.dataset.splitWidth   = opts.width;
        if (opts.margin)  el.dataset.splitMargin  = opts.margin;
        if (opts.padding) el.dataset.splitPadding = opts.padding;
      }
      if (type === "split") {
        el.className = "fe-builder-canvas-block fe-builder-split";
        el.innerHTML =
          '<div class="fe-builder-split-head">' +
            '<div class="fe-builder-block-icon">' + (iconHtml || '') + '</div>' +
            '<div class="fe-builder-block-meta"><div class="fe-builder-block-name">' +
            escapeHtml(name) + '</div><div class="fe-builder-block-desc muted smaller">' +
            'Two side-by-side panels — drag blocks into each.</div></div>' +
            '<button type="button" class="fe-builder-canvas-remove" title="Remove">&times;</button>' +
          '</div>' +
          '<div class="fe-builder-split-cols">' +
            '<div class="fe-builder-split-col" data-split-side="left">' +
              '<div class="fe-builder-empty muted smaller">Left panel</div>' +
            '</div>' +
            '<div class="fe-builder-split-col" data-split-side="right">' +
              '<div class="fe-builder-empty muted smaller">Right panel</div>' +
            '</div>' +
          '</div>';
      } else if (type === "container") {
        // Containers carry a single nested drop zone so the admin can
        // compose a container block + its children inside the layout
        // builder. Same chrome shape as split (head + drop-zone) so
        // styling stays consistent.
        el.className = "fe-builder-canvas-block fe-builder-container";
        el.innerHTML =
          '<div class="fe-builder-split-head">' +
            '<div class="fe-builder-block-icon">' + (iconHtml || '') + '</div>' +
            '<div class="fe-builder-block-meta"><div class="fe-builder-block-name">' +
            escapeHtml(name) + '</div><div class="fe-builder-block-desc muted smaller">' +
            'Drop other blocks inside to nest them in this container.</div></div>' +
            '<button type="button" class="fe-builder-canvas-remove" title="Remove">&times;</button>' +
          '</div>' +
          '<div class="fe-builder-container-drop" data-container-drop>' +
            '<div class="fe-builder-empty muted smaller">Drag blocks here</div>' +
          '</div>';
      } else {
        el.className = "fe-builder-canvas-block";
        el.innerHTML =
          '<div class="fe-builder-block-icon">' + (iconHtml || '') + '</div>' +
          '<div class="fe-builder-block-meta"><div class="fe-builder-block-name">' +
          escapeHtml(name) + '</div></div>' +
          '<button type="button" class="fe-builder-canvas-remove" title="Remove">&times;</button>';
      }
      return el;
    }
    function escapeHtml(s) {
      return String(s).replace(/[&<>"']/g, c => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
      }[c]));
    }

    // Library blocks: drag → set type, on drop in canvas → append.
    library.querySelectorAll(".fe-builder-block").forEach(block => {
      block.addEventListener("dragstart", e => {
        e.dataTransfer.effectAllowed = "copy";
        e.dataTransfer.setData("application/x-fe-block-type", block.dataset.blockType);
        e.dataTransfer.setData("application/x-fe-block-name", block.dataset.blockName);
        e.dataTransfer.setData("text/plain", block.dataset.blockName);
      });
    });

    // Canvas drag handlers: accept new blocks from library, reorder existing.
    // Both the top-level canvas AND each .fe-builder-split-col panel are
    // valid drop zones; we look up the closest such zone on dragover/drop.
    let dragging = null;
    function dropZoneFor(target) {
      return target.closest(".fe-builder-split-col")
          || target.closest(".fe-builder-container-drop")
          || target.closest("[data-builder-canvas]");
    }
    function isNestedZone(zone) {
      return zone && (zone.classList.contains("fe-builder-split-col")
                   || zone.classList.contains("fe-builder-container-drop"));
    }
    function handleDragOver(e) {
      const zone = dropZoneFor(e.target);
      if (!zone) return;
      e.preventDefault();
      e.stopPropagation();
      // Highlight only the active zone.
      modal.querySelectorAll(".is-drop-target").forEach(el => el.classList.remove("is-drop-target"));
      zone.classList.add("is-drop-target");
      if (dragging) {
        // Don't allow nesting splits inside splits — too much complexity.
        // Splits inside containers are also blocked; stick to leaf-only
        // children inside container drop-zones (containers can still
        // nest containers though).
        if (dragging.dataset.blockType === "split" && isNestedZone(zone)) return;
        const after = [...zone.querySelectorAll(":scope > .fe-builder-canvas-block:not(.dragging)")]
          .find(b => e.clientY < b.getBoundingClientRect().top + b.offsetHeight / 2);
        if (after) zone.insertBefore(dragging, after);
        else zone.appendChild(dragging);
      }
    }
    function handleDrop(e) {
      const zone = dropZoneFor(e.target);
      if (!zone) return;
      e.preventDefault();
      e.stopPropagation();
      modal.querySelectorAll(".is-drop-target").forEach(el => el.classList.remove("is-drop-target"));
      if (dragging) { return; }   // reorder case is handled by dragover
      const type = e.dataTransfer.getData("application/x-fe-block-type");
      const name = e.dataTransfer.getData("application/x-fe-block-name");
      if (!type) return;
      // Block split from being placed inside another split's panel OR
      // inside a container's drop zone (keeps the tree shallow).
      if (type === "split" && isNestedZone(zone)) return;
      const libBlock = library.querySelector(
        '.fe-builder-block[data-block-type="' + CSS.escape(type) + '"]');
      const iconHtml = libBlock ? libBlock.querySelector(".fe-builder-block-icon").innerHTML : '';
      // Drop the placeholder if present.
      zone.querySelectorAll(":scope > .fe-builder-empty").forEach(el => el.remove());
      zone.appendChild(makeCanvasBlock(type, name, iconHtml));
      refreshEmpty();
    }
    canvas.addEventListener("dragover", handleDragOver);
    canvas.addEventListener("dragleave", e => {
      const zone = dropZoneFor(e.target);
      if (zone) zone.classList.remove("is-drop-target");
    });
    canvas.addEventListener("drop", handleDrop);

    canvas.addEventListener("dragstart", e => {
      const block = e.target.closest(".fe-builder-canvas-block");
      if (!block) return;
      dragging = block;
      block.classList.add("dragging");
      e.dataTransfer.effectAllowed = "move";
    });
    canvas.addEventListener("dragend", () => {
      if (dragging) dragging.classList.remove("dragging");
      dragging = null;
      modal.querySelectorAll(".is-drop-target").forEach(el => el.classList.remove("is-drop-target"));
      refreshEmpty();
    });
    canvas.addEventListener("click", e => {
      const rm = e.target.closest(".fe-builder-canvas-remove");
      if (!rm) return;
      const block = rm.closest(".fe-builder-canvas-block");
      if (block) block.remove();
      refreshEmpty();
    });

    function serializeBlocks(zone) {
      // Walk direct children of `zone` and capture nested split panels
      // and container drop-zones so the tree round-trips intact.
      return [...zone.querySelectorAll(":scope > .fe-builder-canvas-block")].map(b => {
        const t = b.dataset.blockType;
        if (t === "split") {
          const left = b.querySelector('.fe-builder-split-col[data-split-side="left"]');
          const right = b.querySelector('.fe-builder-split-col[data-split-side="right"]');
          const out = {
            type: "split",
            left: left ? serializeBlocks(left) : [],
            right: right ? serializeBlocks(right) : [],
          };
          // Round-trip width / margin / padding stashed in the dataset
          // when this block was hydrated from an existing layout, so
          // editing the structure doesn't drop spacing settings the
          // homepage admin's split card has written.
          if (b.dataset.splitWidth)   out.width   = b.dataset.splitWidth;
          if (b.dataset.splitMargin)  out.margin  = b.dataset.splitMargin;
          if (b.dataset.splitPadding) out.padding = b.dataset.splitPadding;
          return out;
        }
        if (t === "container") {
          const drop = b.querySelector(":scope > .fe-builder-container-drop");
          return {
            type: "container",
            blocks: drop ? serializeBlocks(drop) : [],
          };
        }
        return { type: t };
      });
    }

    // Restore the canvas to its empty state (drop placeholder only).
    function clearCanvas() {
      canvas.innerHTML = '<div class="fe-builder-empty muted small">Drag a block here to start.</div>';
    }

    // Inverse of serializeBlocks: takes a [{type, left?, right?}, …] list
    // and rebuilds DOM nodes inside the given drop-zone. Used for Edit
    // mode so the canvas reflects the layout being modified.
    function blockNameForType(type) {
      const lib = library.querySelector(
        '.fe-builder-block[data-block-type="' + CSS.escape(type) + '"]');
      return lib ? lib.dataset.blockName : type;
    }
    function blockIconForType(type) {
      const lib = library.querySelector(
        '.fe-builder-block[data-block-type="' + CSS.escape(type) + '"]');
      return lib ? lib.querySelector(".fe-builder-block-icon").innerHTML : '';
    }
    function hydrateZone(zone, blocks) {
      zone.querySelectorAll(":scope > .fe-builder-empty").forEach(el => el.remove());
      (blocks || []).forEach(b => {
        const t = b && b.type;
        if (!t) return;
        const splitOpts = (t === "split")
          ? { width: b.width, margin: b.margin, padding: b.padding }
          : null;
        const node = makeCanvasBlock(t, blockNameForType(t), blockIconForType(t), splitOpts);
        zone.appendChild(node);
        if (t === "split") {
          const left = node.querySelector('.fe-builder-split-col[data-split-side="left"]');
          const right = node.querySelector('.fe-builder-split-col[data-split-side="right"]');
          if (left) {
            left.querySelectorAll(":scope > .fe-builder-empty").forEach(el => el.remove());
            hydrateZone(left, b.left || []);
          }
          if (right) {
            right.querySelectorAll(":scope > .fe-builder-empty").forEach(el => el.remove());
            hydrateZone(right, b.right || []);
          }
          // Re-add empty placeholders if a side ended up empty.
          [left, right].forEach(side => {
            if (side && !side.querySelector(":scope > .fe-builder-canvas-block")) {
              const ph = document.createElement("div");
              ph.className = "fe-builder-empty muted smaller";
              ph.textContent = side.dataset.splitSide === "left" ? "Left panel" : "Right panel";
              side.appendChild(ph);
            }
          });
        } else if (t === "container") {
          const drop = node.querySelector(":scope > .fe-builder-container-drop");
          if (drop) {
            drop.querySelectorAll(":scope > .fe-builder-empty").forEach(el => el.remove());
            hydrateZone(drop, b.blocks || []);
            if (!drop.querySelector(":scope > .fe-builder-canvas-block")) {
              const ph = document.createElement("div");
              ph.className = "fe-builder-empty muted smaller";
              ph.textContent = "Drag blocks here";
              drop.appendChild(ph);
            }
          }
        }
      });
      refreshEmpty();
    }

    // Edit mode is signaled by setting modal.dataset.editKey before opening.
    // The picker macro stores the layout's blocks JSON + name on each card;
    // the click handler below copies them into the modal before opening.
    function enterCreateMode() {
      delete modal.dataset.editKey;
      if (titleEl) titleEl.textContent = "Build a custom layout";
      if (nameInp) nameInp.value = "";
      saveBtn.textContent = "Save layout";
      clearCanvas();
    }
    function enterEditMode(key, name, blocks) {
      modal.dataset.editKey = key;
      if (titleEl) titleEl.textContent = "Edit layout";
      if (nameInp) nameInp.value = name || "";
      saveBtn.textContent = "Save changes";
      clearCanvas();
      hydrateZone(canvas, blocks);
    }

    // Wire the edit / delete icon buttons on each non-prebuilt layout card
    // in the picker grid (not inside the modal — these live in the picker
    // modal that opens this builder modal). We use document-level
    // delegation so only the builder modal whose data-builder-modal id
    // matches reacts.
    const builderModalId = modal.id;
    document.addEventListener("click", async (e) => {
      const editBtn = e.target.closest("[data-edit-layout]");
      if (editBtn && editBtn.getAttribute("data-builder-modal") === builderModalId) {
        e.preventDefault(); e.stopPropagation();
        // Edit button can either live inside a picker `.template-card`
        // (carrying data-layout-* attrs on the card) OR be standalone
        // (the structure-card "Edit layout" shortcut, which carries
        // those attrs on the button itself). Fall back to the button's
        // own dataset when no card ancestor is present so both shapes
        // hydrate the builder canvas.
        const card = editBtn.closest(".template-card");
        const data = card ? card.dataset : editBtn.dataset;
        let blocks = [];
        try { blocks = JSON.parse(data.layoutBlocks || "[]"); } catch (_) {}
        enterEditMode(data.layoutKey, data.layoutName, blocks);
        // Close the picker modal and open the builder modal.
        const pickerModal = card && card.closest(".fe-layout-picker-modal");
        if (pickerModal) {
          pickerModal.classList.remove("open");
          pickerModal.setAttribute("aria-hidden", "true");
        }
        modal.classList.add("open");
        modal.setAttribute("aria-hidden", "false");
        document.body.style.overflow = "hidden";
        return;
      }
      const delBtn = e.target.closest("[data-delete-layout]");
      if (delBtn) {
        // Only the matching modal should handle this — but since there's
        // typically just one builder modal per page, all instances will
        // see the click. Guard by checking the URL template exists.
        if (!deleteUrlTpl) return;
        e.preventDefault(); e.stopPropagation();
        const key = delBtn.getAttribute("data-delete-layout");
        const card = delBtn.closest(".template-card");
        if (!confirm("Delete this layout? Any page currently using it will fall back to the Classic layout.")) return;
        try {
          const url = deleteUrlTpl.replace("__KEY__", encodeURIComponent(key));
          const fd = new FormData(); fd.append("csrf_token", csrf);
          const r = await fetch(url, { method: "POST", credentials: "same-origin", body: fd });
          const data = await r.json();
          if (!r.ok || !data.ok) throw new Error(data.error || "Delete failed");
          if (card && card.classList.contains("active")) {
            // The active layout was deleted; reload so the picker reflects
            // the fallback the server picked (classic).
            window.location.reload();
          } else if (card) {
            card.remove();
          }
        } catch (err) {
          (window.tspShowToast || alert)("Could not delete layout: " + (err.message || ""));
        }
        return;
      }
      const newBtn = e.target.closest("[data-builder-mode-create]");
      if (newBtn && newBtn.getAttribute("data-open-modal") === builderModalId) {
        // Reset to create mode every time the "+ Custom layout" tile is
        // clicked, so editing then bailing then creating doesn't smuggle
        // the prior layout's state into a new save.
        enterCreateMode();
      }
    });

    saveBtn.addEventListener("click", async () => {
      const blocks = serializeBlocks(canvas);
      if (!blocks.length) {
        (window.tspShowToast || alert)("Add at least one block before saving.");
        return;
      }
      const name = (nameInp && nameInp.value.trim()) || "Custom layout";
      const editKey = modal.dataset.editKey;
      saveBtn.disabled = true;
      const orig = saveBtn.textContent;
      saveBtn.textContent = "Saving…";
      try {
        const url = editKey
          ? updateUrlTpl.replace("__KEY__", encodeURIComponent(editKey))
          : saveUrl;
        const r = await fetch(url, {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
          body: JSON.stringify({ name, blocks, kind: layoutKind }),
        });
        const data = await r.json();
        if (!r.ok || !data.ok) throw new Error(data.error || "Save failed");
        // Auto-activate: tell the picker form to use the saved layout for
        // this page. Skip when editing the layout that's already active
        // (a re-POST of the same value would just be a no-op).
        if (activateUrl && activateField && data.key) {
          const fd = new FormData();
          fd.append("csrf_token", csrf);
          fd.append(activateField, data.key);
          await fetch(activateUrl, {
            method: "POST", credentials: "same-origin", body: fd,
          }).catch(() => {});
        }
        window.location.reload();
      } catch (e) {
        saveBtn.disabled = false;
        saveBtn.textContent = orig;
        (window.tspShowToast || alert)("Could not save layout: " + (e.message || ""));
      }
    });
  });
})();

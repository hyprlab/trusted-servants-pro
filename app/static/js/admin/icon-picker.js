// SPDX-License-Identifier: AGPL-3.0-or-later
// The icon picker dialog.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
// ── ICON PICKER MODAL ───────────────────────────────────────────────────────
// Triggered by any button with [data-open-icon-picker]. The trigger stores
// selector strings pointing at the hidden icon-name, color, and size inputs
// it should write back into. Two sources feed the grid: the Lucide catalog
// JSON (bundled, fetched once and cached) and the user's Custom icons
// (server-backed list plus upload/delete endpoints).
(function () {
  const modal = document.getElementById("icon-picker-modal");
  if (!modal) return;

  const DEFAULT_SIZE = 20;
  const SVG_ATTRS = 'viewBox="0 0 24 24" fill="none" stroke="currentColor" ' +
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"';

  let catalog = null;             // Lucide JSON
  let catalogPromise = null;
  let customIcons = [];           // array of {id, name, url, ref}
  let customPromise = null;

  let activeTrigger = null;
  let activeField = null;
  let activeIconInput = null;
  let activeColorInput = null;
  let activeSizeInput = null;
  let activePreview = null;
  let pendingRef = "";   // deferred-commit: icon ref currently highlighted in the grid

  const catalogUrl = modal.getAttribute("data-catalog-url");
  const customListUrl = modal.getAttribute("data-custom-list-url");
  const customUploadUrl = modal.getAttribute("data-custom-upload-url");
  const customDeleteUrlTpl = modal.getAttribute("data-custom-delete-url"); // ends with /0/delete
  const csrfToken = modal.getAttribute("data-csrf-token");

  const searchEl = modal.querySelector("[data-icon-search]");
  const catalogEl = modal.querySelector("[data-icon-catalog]");
  const modalSizeEl = modal.querySelector("[data-icon-modal-size]");
  const modalSizeOut = modal.querySelector("[data-icon-size-out]");
  const uploadInput = modal.querySelector("[data-icon-upload]");
  const removeBtn = modal.querySelector("[data-icon-picker-remove]");
  const saveBtn = modal.querySelector("[data-icon-picker-save]");

  function renderSvg(paths) {
    return '<svg class="icon" ' + SVG_ATTRS + '>' + paths + '</svg>';
  }
  function renderCustom(ci) {
    return '<img class="icon icon-custom" src="' + escapeAttr(ci.url) +
           '" alt="' + escapeAttr(ci.name) + '">';
  }

  function loadCatalog() {
    if (catalog) return Promise.resolve(catalog);
    if (catalogPromise) return catalogPromise;
    catalogPromise = fetch(catalogUrl, { credentials: "same-origin" })
      .then(r => r.json())
      .then(data => { catalog = data; return data; })
      .catch(() => null);
    return catalogPromise;
  }

  function loadCustom() {
    if (customPromise) return customPromise;
    customPromise = fetch(customListUrl, { credentials: "same-origin" })
      .then(r => r.json())
      .then(data => { customIcons = data.icons || []; return customIcons; })
      .catch(() => { customIcons = []; return customIcons; });
    return customPromise;
  }

  function findIcon(ref) {
    if (!ref) return null;
    if (ref.indexOf("custom:") === 0) {
      const ci = customIcons.find(x => x.ref === ref);
      return ci ? { kind: "custom", data: ci } : null;
    }
    for (const cat of (catalog && catalog.categories) || []) {
      for (const ic of cat.icons || []) {
        if (ic.name === ref) return { kind: "lucide", data: ic };
      }
    }
    return null;
  }

  function renderIconHtml(found) {
    if (!found) return "";
    return found.kind === "custom" ? renderCustom(found.data) : renderSvg(found.data.paths);
  }
  // Public helper: given an icon ref ("calendar", "custom:my-logo", etc.),
  // return the SVG HTML that the icon picker's preview would show.
  // Useful for re-painting previews when a host (page_features_modal.js etc.)
  // populates icon hidden-input values from saved data — the hidden input
  // alone can't render an SVG, but this helper resolves the ref against
  // the live picker catalog (Lucide + admin uploads) and hands back the
  // exact markup. Returns empty string for unknown refs.
  window.tspRenderIconHtml = function (ref) {
    return renderIconHtml(findIcon(ref));
  };

  function buildGrid(filter) {
    const q = (filter || "").trim().toLowerCase();
    const html = [];

    function cellSelectedCls(ref) {
      return ref && ref === pendingRef ? " is-selected" : "";
    }

    // Custom icons first (so uploads are easy to find).
    const customMatching = customIcons.filter(ic =>
      !q || ic.name.toLowerCase().indexOf(q) !== -1);
    if (customMatching.length) {
      html.push('<div class="icon-picker-group">');
      html.push('<div class="icon-picker-group-title">Your uploads</div>');
      html.push('<div class="icon-picker-grid">');
      for (const ci of customMatching) {
        html.push(
          '<div class="icon-picker-cell is-custom' + cellSelectedCls(ci.ref) +
          '" data-icon-ref="' + escapeAttr(ci.ref) +
          '" title="' + escapeAttr(ci.name) + '">' +
          '<button type="button" class="icon-picker-cell-del" data-custom-delete="' +
          ci.id + '" title="Delete">&times;</button>' +
          renderCustom(ci) +
          '<span class="icon-picker-cell-label">' + escapeHtml(ci.name) + '</span>' +
          '</div>'
        );
      }
      html.push('</div></div>');
    }

    // Built-in Lucide icons by category.
    for (const cat of (catalog && catalog.categories) || []) {
      const matching = [];
      for (const ic of (cat.icons || [])) {
        const hay = (ic.name + " " + (ic.keywords || "")).toLowerCase();
        if (!q || hay.indexOf(q) !== -1) matching.push(ic);
      }
      if (!matching.length) continue;
      html.push('<div class="icon-picker-group">');
      html.push('<div class="icon-picker-group-title">' + escapeHtml(cat.name) + '</div>');
      html.push('<div class="icon-picker-grid">');
      for (const ic of matching) {
        html.push(
          '<button type="button" class="icon-picker-cell' + cellSelectedCls(ic.name) +
          '" data-icon-ref="' +
          escapeAttr(ic.name) + '" title="' + escapeAttr(ic.name) + '">' +
          renderSvg(ic.paths) +
          '<span class="icon-picker-cell-label">' + escapeHtml(ic.name) + '</span>' +
          '</button>'
        );
      }
      html.push('</div></div>');
    }

    if (!html.length) {
      catalogEl.innerHTML = '<p class="muted smaller" style="padding: 16px;">No icons match “' +
        escapeHtml(q) + '”.</p>';
    } else {
      catalogEl.innerHTML = html.join("");
    }
    applyModalSize();
  }

  function applyModalSize() {
    const s = modalSizeEl && parseInt(modalSizeEl.value, 10);
    if (modalSizeOut) modalSizeOut.textContent = s || DEFAULT_SIZE;
    if (!catalogEl) return;
    catalogEl.style.setProperty("--icon-size", (s || DEFAULT_SIZE) + "px");
  }

  function refreshSelectedCell(newRef) {
    // Update cell highlight in the grid without rebuilding the whole thing.
    catalogEl.querySelectorAll(".icon-picker-cell.is-selected").forEach(el =>
      el.classList.remove("is-selected"));
    if (newRef) {
      const cell = catalogEl.querySelector(
        '.icon-picker-cell[data-icon-ref="' + CSS.escape(newRef) + '"]');
      if (cell) cell.classList.add("is-selected");
    }
    pendingRef = newRef || "";
    if (saveBtn) saveBtn.disabled = !pendingRef;
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, c => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }[c]));
  }
  function escapeAttr(s) { return escapeHtml(s); }

  function openPicker(trigger) {
    activeTrigger = trigger;
    activeField = trigger.closest("[data-icon-field]");
    const iconSel = trigger.getAttribute("data-icon-target");
    const colorSel = trigger.getAttribute("data-color-target");
    const sizeSel = trigger.getAttribute("data-size-target");
    activeIconInput = iconSel ? document.querySelector(iconSel) : null;
    activeColorInput = colorSel ? document.querySelector(colorSel) : null;
    activeSizeInput = sizeSel ? document.querySelector(sizeSel) : null;
    // Fallback: when a trigger has no `data-icon-target` (e.g. cloned
    // utility-bar rows that can't carry stable global IDs), the hidden
    // input lives inside the same [data-icon-field] wrapper and is
    // tagged with [data-icon-input]. This keeps the picker generic
    // without forcing every host template to mint unique IDs.
    if (!activeIconInput && activeField) {
      activeIconInput = activeField.querySelector("[data-icon-input]");
    }
    activePreview = trigger.querySelector("[data-icon-preview]");

    const storedSize = activeSizeInput && parseInt(activeSizeInput.value, 10);
    modalSizeEl.value = (storedSize && storedSize > 0) ? storedSize : DEFAULT_SIZE;
    pendingRef = (activeIconInput && activeIconInput.value) || "";
    if (saveBtn) saveBtn.disabled = !pendingRef;
    applyModalSize();
    searchEl.value = "";

    modal.classList.add("open");
    modal.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
    searchEl.focus();

    Promise.all([loadCatalog(), loadCustom()]).then(() => buildGrid(""));
  }

  function closePicker() {
    modal.classList.remove("open");
    modal.setAttribute("aria-hidden", "true");
    document.body.style.overflow = "";
    activeTrigger = null;
    activeField = null;
    activeIconInput = null;
    activeColorInput = null;
    activeSizeInput = null;
    activePreview = null;
  }

  function dispatchChange(el) {
    if (!el) return;
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  }

  function applyIconSelection(ref, found, opts) {
    opts = opts || {};
    if (activeIconInput) {
      activeIconInput.value = ref || "";
      dispatchChange(activeIconInput);
    }
    // Color is no longer chosen here — the picker always clears the hidden
    // color field so the rendered icon inherits whatever colour the
    // surrounding theme/CSS dictates (currentColor on Lucide SVGs). Per-link
    // color overrides that live OUTSIDE the picker (e.g. nav-link
    // override_color / custom_color) are unaffected.
    if (activeColorInput) {
      activeColorInput.value = "";
      dispatchChange(activeColorInput);
    }
    if (activeSizeInput) {
      if (opts.clear || !ref) {
        activeSizeInput.value = "";
      } else {
        activeSizeInput.value = (modalSizeEl && modalSizeEl.value) || DEFAULT_SIZE;
      }
      dispatchChange(activeSizeInput);
    }
    if (activePreview) {
      activePreview.innerHTML = ref ? renderIconHtml(found) : "";
      activePreview.style.color = "";
      const storedSize = activeSizeInput && activeSizeInput.value;
      if (storedSize) activePreview.style.setProperty("--icon-size", storedSize + "px");
      else activePreview.style.removeProperty("--icon-size");
    }
    if (activeField) {
      activeField.classList.toggle("has-icon", !!ref);
    }
  }

  // Wire triggers (event delegation so templates added via AJAX still work).
  document.addEventListener("click", (e) => {
    const trigger = e.target.closest("[data-open-icon-picker]");
    if (trigger) { e.preventDefault(); openPicker(trigger); return; }
    const clear = e.target.closest("[data-icon-clear]");
    if (clear) {
      e.preventDefault();
      const fieldWrap = clear.closest("[data-icon-field]");
      if (!fieldWrap) return;
      // Two ways the inputs can be located: (1) the original nav-link
      // shape uses block-field-named hidden inputs co-located in the
      // wrapper, (2) other call sites just provide a sibling
      // [data-open-icon-picker] trigger whose target selectors point
      // at hidden inputs anywhere in the form. Resolve via the trigger
      // first, then fall back to the wrapper-local lookup.
      const trigger = fieldWrap.querySelector("[data-open-icon-picker]");
      let iconHidden = null, colorHidden = null, sizeHidden = null;
      if (trigger) {
        const iconSel = trigger.getAttribute("data-icon-target");
        const colorSel = trigger.getAttribute("data-color-target");
        const sizeSel = trigger.getAttribute("data-size-target");
        if (iconSel) iconHidden = document.querySelector(iconSel);
        if (colorSel) colorHidden = document.querySelector(colorSel);
        if (sizeSel) sizeHidden = document.querySelector(sizeSel);
      }
      if (!iconHidden) {
        iconHidden = fieldWrap.querySelector("[data-icon-input]")
                  || fieldWrap.querySelector('input[type="hidden"][data-block-field="icon_before"], input[type="hidden"][data-block-field="icon_after"]');
      }
      if (!colorHidden) {
        colorHidden = fieldWrap.querySelector('input[type="hidden"][data-block-field$="_color"]');
      }
      if (!sizeHidden) {
        sizeHidden = fieldWrap.querySelector('input[type="hidden"][data-block-field$="_size"]');
      }
      const preview = fieldWrap.querySelector("[data-icon-preview]");
      if (iconHidden) { iconHidden.value = ""; dispatchChange(iconHidden); }
      if (colorHidden) { colorHidden.value = ""; dispatchChange(colorHidden); }
      if (sizeHidden) { sizeHidden.value = ""; dispatchChange(sizeHidden); }
      if (preview) {
        preview.innerHTML = "";
        preview.style.color = "";
        preview.style.removeProperty("--icon-size");
      }
      fieldWrap.classList.remove("has-icon");
      return;
    }
  });

  // Modal internals.
  catalogEl.addEventListener("click", async (e) => {
    const delBtn = e.target.closest("[data-custom-delete]");
    if (delBtn) {
      e.preventDefault();
      e.stopPropagation();
      const cid = delBtn.getAttribute("data-custom-delete");
      if (!confirm("Delete this custom icon? It will be removed from every link that uses it.")) return;
      const url = customDeleteUrlTpl.replace(/\/0\/delete$/, "/" + cid + "/delete");
      try {
        const r = await fetch(url, {
          method: "POST",
          credentials: "same-origin",
          headers: { "X-CSRFToken": csrfToken },
        });
        if (!r.ok) throw new Error("delete failed");
        customIcons = customIcons.filter(ci => String(ci.id) !== String(cid));
        buildGrid(searchEl.value);
      } catch (_) {
        (window.tspShowToast || alert)("Could not delete icon");
      }
      return;
    }
    const cell = e.target.closest("[data-icon-ref]");
    if (!cell) return;
    // Deferred commit: clicking a cell only highlights it. The color and size
    // sliders update the grid preview live but don't touch the nav-link field
    // until the user clicks Save.
    refreshSelectedCell(cell.getAttribute("data-icon-ref"));
  });

  searchEl.addEventListener("input", () => buildGrid(searchEl.value));
  modalSizeEl.addEventListener("input", () => applyModalSize());

  // Upload flow — POST the chosen file, splice into `customIcons`, redraw grid.
  uploadInput.addEventListener("change", async () => {
    const file = uploadInput.files && uploadInput.files[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("icon", file);
    fd.append("csrf_token", csrfToken);
    try {
      const r = await fetch(customUploadUrl, {
        method: "POST",
        credentials: "same-origin",
        headers: { "X-CSRFToken": csrfToken },
        body: fd,
      });
      const data = await r.json();
      if (!r.ok || !data.ok) {
        (window.tspShowToast || alert)(data.error || "Upload failed");
      } else {
        customIcons.unshift(data.icon);
        buildGrid(searchEl.value);
        // Broadcast so pages that show the icon library (e.g. Fonts & Icons)
        // can refresh their tile grid without depending on this module's state.
        document.dispatchEvent(new CustomEvent("frontend-icon:uploaded", { detail: data.icon }));
      }
    } catch (_) {
      (window.tspShowToast || alert)("Upload failed");
    } finally {
      uploadInput.value = "";
    }
  });

  removeBtn.addEventListener("click", () => {
    applyIconSelection("", null, { clear: true });
    closePicker();
  });

  if (saveBtn) saveBtn.addEventListener("click", () => {
    if (!pendingRef) return;
    applyIconSelection(pendingRef, findIcon(pendingRef));
    closePicker();
  });

  modal.querySelectorAll("[data-close]").forEach(el =>
    el.addEventListener("click", closePicker));

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && modal.classList.contains("open")) {
      closePicker();
    }
  });
})();

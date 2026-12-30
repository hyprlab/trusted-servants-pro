// SPDX-License-Identifier: AGPL-3.0-or-later
// Ordering and saving lists: drag to reorder, the toast, the Save order
// buttons and save bar, and inline saves in a file's edit panel.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
(function () {
  // Drag-and-drop reorder for .file-list-sortable
  // Works with <ul><li>, <tbody><tr>, or any parent with direct-child
  // [data-item-id] elements. Detects horizontal vs. vertical layout
  // automatically so it can handle flex-row column editors.
  //
  // Save firing: the order snapshot from dragstart is compared against the
  // post-drag order on `dragend` and the save (or `reorder-changed` event)
  // fires whenever they differ. This used to live in `drop`, but `drop`
  // only fires when the user releases ON a valid drop target — releasing
  // in the gap between rows or just outside the list silently dropped the
  // reorder and snapped the row back on next refresh.
  function initSortable(list) {
    if (list.__tspSortableInit) return;
    list.__tspSortableInit = true;
    const url = list.dataset.reorderUrl;
    const category = list.dataset.reorderCategory || null;
    let dragging = null;
    let originalOrder = null;
    const isHorizontal = () => {
      const first = list.querySelector(":scope > [data-item-id]");
      const second = first?.nextElementSibling;
      if (!first || !second) return false;
      const a = first.getBoundingClientRect();
      const b = second.getBoundingClientRect();
      return Math.abs(b.left - a.left) > Math.abs(b.top - a.top);
    };
    const clearMarkers = () => {
      list.querySelectorAll(":scope > .drop-before, :scope > .drop-after, :scope > .drag-over")
        .forEach(x => x.classList.remove("drop-before", "drop-after", "drag-over"));
    };
    const snapshotOrder = () => Array.from(list.querySelectorAll(":scope > [data-item-id]"))
      .map(x => x.dataset.itemId);
    const orderEqual = (a, b) => a && b && a.length === b.length &&
      a.every((id, i) => id === b[i]);

    async function commitImmediate(order) {
      const payload = category ? { order, category } : { order };
      const label = list.dataset.reorderToast;
      try {
        const res = await fetch(url, {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Requested-With": "XMLHttpRequest" },
          credentials: "same-origin",
          body: JSON.stringify(payload),
        });
        if (res.ok) {
          showToast(label ? (label + " saved") : "Order saved");
          // A live preview on the page shows the new order.
          document.dispatchEvent(new Event("lp:refresh"));
        }
        else showToast("Save failed — retry", "error");
      } catch (_) {
        showToast("Save failed — retry", "error");
      }
    }

    const bindItem = (item) => {
      if (item.__tspSortableBound) return;
      item.__tspSortableBound = true;
      // Toggle `draggable` synchronously on mousedown so the browser only
      // starts a drag when the press began on the handle. Leaving the
      // row permanently draggable=true breaks text-input behaviour
      // inside the row — the browser races the input for the mouse,
      // which prevents click-to-position-cursor, double/triple-click
      // selection, and drag-to-select within fields. dragstart
      // preventDefault runs too late: native text selection has already
      // been cancelled by the time it fires. Setting draggable=false at
      // the start gives inputs first claim on the cursor; we flip it
      // true only when the press lands on the .drag-handle, which is
      // before the browser decides whether a drag should happen.
      item.draggable = false;
      let mousedownOnHandle = false;
      item.addEventListener("mousedown", (e) => {
        const onHandle = !!e.target.closest?.(".drag-handle");
        mousedownOnHandle = onHandle;
        item.draggable = onHandle;
      });
      // mouseup clears the flag in case the user pressed the handle but
      // released without dragging — keeps the next click on a sibling
      // input from being intercepted.
      item.addEventListener("mouseup", () => { item.draggable = false; });
      item.addEventListener("dragstart", (e) => {
        if (!mousedownOnHandle) {
          e.preventDefault();
          return;
        }
        dragging = item;
        item.classList.add("dragging");
        originalOrder = snapshotOrder();
        e.dataTransfer.effectAllowed = "move";
        try { e.dataTransfer.setData("text/plain", item.dataset.itemId || ""); } catch (_) {}
      });
      item.addEventListener("dragend", () => {
        item.classList.remove("dragging");
        item.draggable = false;
        clearMarkers();
        const currentOrder = snapshotOrder();
        const changed = originalOrder && !orderEqual(originalOrder, currentOrder);
        dragging = null;
        mousedownOnHandle = false;
        const wasOriginal = originalOrder;
        originalOrder = null;
        if (!changed || !url) return;
        if (list.dataset.reorderManual === "1") {
          list.dispatchEvent(new CustomEvent("reorder-changed", { bubbles: true }));
        } else {
          commitImmediate(currentOrder);
        }
      });
      item.addEventListener("dragover", (e) => {
        if (!dragging || dragging === item) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = "move";
        const rect = item.getBoundingClientRect();
        const after = isHorizontal()
          ? (e.clientX - rect.left) > rect.width / 2
          : (e.clientY - rect.top) > rect.height / 2;
        // Tighten the drop indicator: show an inserting line on the
        // exact edge of the target instead of a full-row tint, so the
        // user can see precisely where the row will land.
        clearMarkers();
        item.classList.add(after ? "drop-after" : "drop-before");
        if (after) item.parentNode.insertBefore(dragging, item.nextSibling);
        else item.parentNode.insertBefore(dragging, item);
      });
      item.addEventListener("dragleave", () => {
        item.classList.remove("drop-before", "drop-after", "drag-over");
      });
      // `drop` is intentionally a no-op for the reorder save path — `dragend`
      // is the canonical commit point because it always fires regardless of
      // whether the cursor was over a valid target on release.
      item.addEventListener("drop", (e) => {
        e.preventDefault();
        clearMarkers();
      });
    };
    list.__tspBindItem = bindItem;
    list.querySelectorAll(":scope > [draggable='true'][data-item-id]").forEach(bindItem);
  }
  document.querySelectorAll(".file-list-sortable").forEach(initSortable);
  window.tspInitSortable = initSortable;

  // Minimal toast helper — one element reused for every save.
  function ensureToastHost() {
    let host = document.getElementById("tsp-toast-host");
    if (!host) {
      host = document.createElement("div");
      host.id = "tsp-toast-host";
      host.className = "tsp-toast-host";
      document.body.appendChild(host);
    }
    return host;
  }
  // `opts.action` ({label, run}) adds a button (e.g. Undo) and keeps
  // the toast up longer; `opts.ms` sets how long it stays.
  function showToast(msg, kind, opts) {
    opts = opts || {};
    const host = ensureToastHost();
    const el = document.createElement("div");
    el.className = "tsp-toast" + (kind === "error" ? " tsp-toast-error" : "");
    el.setAttribute("role", "status");
    const text = document.createElement("span");
    text.textContent = msg;
    el.appendChild(text);
    function dismiss() {
      el.classList.remove("tsp-toast-in");
      el.addEventListener("transitionend", () => el.remove(), { once: true });
      // Fallback cleanup in case transitionend doesn't fire.
      setTimeout(() => el.remove(), 500);
    }
    if (opts.action && opts.action.label) {
      el.classList.add("tsp-toast-has-action");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "tsp-toast-action";
      btn.textContent = opts.action.label;
      btn.addEventListener("click", () => {
        try { opts.action.run(); } finally { dismiss(); }
      });
      el.appendChild(btn);
    }
    host.appendChild(el);
    // Trigger transition next frame.
    requestAnimationFrame(() => el.classList.add("tsp-toast-in"));
    setTimeout(dismiss, opts.ms || (opts.action ? 6000 : 1600));
  }
  // Expose for manual "Save order" button and other callers.
  window.tspShowToast = showToast;

  // Manual "Save order" buttons for data-reorder-manual sortables.
  document.querySelectorAll("[data-save-reorder-for]").forEach(btn => {
    const sel = btn.dataset.saveReorderFor;
    const list = document.querySelector(sel);
    if (!list) return;
    btn.dataset.labelIdle = btn.textContent.trim();
    list.addEventListener("reorder-changed", () => {
      btn.classList.add("is-dirty");
      btn.textContent = "Save order *";
    });
    btn.addEventListener("click", async () => {
      const url = list.dataset.reorderUrl;
      if (!url) return;
      const order = Array.from(list.querySelectorAll(":scope > [data-item-id]"))
        .map(x => x.dataset.itemId);
      const category = list.dataset.reorderCategory || null;
      const payload = category ? { order, category } : { order };
      btn.disabled = true;
      const orig = btn.dataset.labelIdle;
      btn.textContent = "Saving…";
      try {
        const res = await fetch(url, {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Requested-With": "XMLHttpRequest" },
          credentials: "same-origin",
          body: JSON.stringify(payload),
        });
        if (!res.ok) throw new Error("Save failed");
        btn.textContent = "Saved ✓";
        btn.classList.remove("is-dirty");
        setTimeout(() => { btn.textContent = orig; btn.disabled = false; }, 1400);
      } catch (_) {
        btn.textContent = "Failed — retry";
        setTimeout(() => { btn.textContent = orig; btn.disabled = false; }, 1800);
      }
    });
  });

  const orderOf = list => [...list.querySelectorAll(':scope > [data-item-id]')].map(x => x.dataset.itemId);
  // The order each list had when someone first took hold of it.
  const savedOrder = new WeakMap();
  for (const kind of ['pointerdown', 'dragstart', 'keydown']) {
    document.addEventListener(kind, e => {
      const list = e.target.closest?.('[data-reorder-savebar="1"]');
      if (list && !savedOrder.has(list)) savedOrder.set(list, orderOf(list).join());
    }, true);
  }

  // Yellow save-bar wireup for any data-reorder-manual + data-reorder-savebar
  // sortable list. Matches the website admin's save-bar pattern: drag a
  // row, the bar fades in at the bottom-left of the viewport, click Save to
  // commit the order and reload so the rendered list matches the saved one.
  // Used on the library detail page so admins reorder readings without
  // each individual drop firing a save.
  (function reorderSaveBar(){
    const bar = document.getElementById('library-reorder-save-bar');
    const btn = document.getElementById('library-reorder-save-btn');
    if (!bar || !btn) return;
    const msg = bar.querySelector('.fe-save-bar-msg');
    const idle = btn.textContent;
    let dirtyList = null;

    // Delegated: the list may arrive later, from a live search.
    document.addEventListener('reorder-changed', (e) => {
      const list = e.target.closest && e.target.closest('[data-reorder-savebar="1"]');
      if (!list) return;
      dirtyList = savedOrder.get(list) === orderOf(list).join() ? null : list;
      bar.hidden = !dirtyList;
      bar.classList.remove('is-leaving');
      if (msg) msg.textContent = 'Unsaved changes';
      btn.disabled = false;
      btn.textContent = idle;
    });

    btn.addEventListener('click', async () => {
      if (!dirtyList) { bar.hidden = true; return; }
      const url = dirtyList.dataset.reorderUrl;
      if (!url) return;
      btn.disabled = true;
      btn.textContent = 'Saving…';
      const order = orderOf(dirtyList);
      const category = dirtyList.dataset.reorderCategory || null;
      const payload = category ? { order, category } : { order };
      try {
        const r = await fetch(url, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
          credentials: 'same-origin',
          body: JSON.stringify(payload),
        });
        if (!r.ok) throw new Error('save failed: ' + r.status);
        if (msg) msg.textContent = 'Saved';
        const reload = () => { if (!window.tspLeaving) window.location.reload(); };
        bar.addEventListener('animationend', reload, { once: true });
        bar.classList.add('is-leaving');
        setTimeout(reload, 360);
      } catch (_) {
        btn.disabled = false;
        btn.textContent = idle;
        if (msg) msg.textContent = 'Save failed — try again';
      }
    });
  })();

  // Inline save for per-file edit accordions (keep modal open)
  document.querySelectorAll("form[data-inline-save]").forEach(form => {
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const submitBtn = form.querySelector('button[type="submit"]');
      if (submitBtn) submitBtn.disabled = true;
      try {
        const res = await fetch(form.action, {
          method: "POST",
          body: new FormData(form),
          headers: { "X-Requested-With": "XMLHttpRequest" },
          credentials: "same-origin",
        });
        if (!res.ok) throw new Error("Save failed (" + res.status + ")");
        // Update the displayed title with the new value
        const li = form.closest("li");
        const fileMain = li?.querySelector(".file-main");
        const newTitle = form.querySelector('input[name="title"]')?.value?.trim();
        const titleLink = fileMain?.querySelector("a");
        if (titleLink && newTitle) titleLink.textContent = newTitle;
        // Update displayed filename if a new file was uploaded or removed
        const fileInput = form.querySelector('input[type="file"][name="file"]');
        const removeFile = form.querySelector('input[name="remove_file"]:checked');
        let subtitle = fileMain?.querySelector(".muted.smaller");
        if (fileInput?.files?.length) {
          const name = fileInput.files[0].name;
          if (!subtitle) {
            subtitle = document.createElement("div");
            subtitle.className = "muted smaller";
            fileMain.appendChild(subtitle);
          }
          subtitle.textContent = name;
        } else if (removeFile && subtitle) {
          subtitle.remove();
        }
        // Close the host modal if the form lives inside one (per-row
        // edit forms on the library detail page now open as popups
        // rather than inline accordions). Falls back to the legacy
        // ``collapsed`` toggle for callers still using the accordion
        // pattern (e.g. the meeting modal's per-file edit forms).
        const hostModal = form.closest(".modal");
        if (hostModal) {
          hostModal.classList.remove("open");
          hostModal.setAttribute("aria-hidden", "true");
          document.body.style.overflow = "";
        } else {
          form.classList.add("collapsed");
        }
        // Show an inline success message in the row that auto-fades
        let msg = li.querySelector(".inline-save-msg");
        if (!msg) {
          msg = document.createElement("div");
          msg.className = "inline-save-msg flash flash-success";
          li.querySelector(".file-main").appendChild(msg);
        }
        msg.textContent = "Saved";
        clearTimeout(msg._t);
        msg._t = setTimeout(() => msg.remove(), 2500);
      } catch (err) {
        alert(err.message || "Save failed");
      } finally {
        if (submitBtn) submitBtn.disabled = false;
      }
    });
  });
})();

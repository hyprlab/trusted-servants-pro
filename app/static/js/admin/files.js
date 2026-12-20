// SPDX-License-Identifier: AGPL-3.0-or-later
// Files in forms and the File Browser: the meeting dialog's library and file
// rows, upload, rename and select in the File Browser, a file's own view,
// and the flash messages fading out.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
(function () {
  const { onEachPage } = window.tspAdmin;

  // Library picker in meeting modal: toggle expansion and granular readings
  document.querySelectorAll(".library-row").forEach(row => {
    const include = row.querySelector(".library-include");
    const detail = row.querySelector(".library-detail");
    const readings = row.querySelector(".library-readings");
    const syncInclude = () => { if (detail) detail.style.display = include.checked ? "" : "none"; };
    const modeSwitch = row.querySelector(".library-mode-switch");
    const syncMode = () => {
      const granular = !!(modeSwitch && modeSwitch.checked);
      if (readings) readings.style.display = granular ? "" : "none";
      row.classList.toggle("is-granular", granular);
    };
    if (include) include.addEventListener("change", syncInclude);
    if (modeSwitch) modeSwitch.addEventListener("change", syncMode);
    syncInclude(); syncMode();
  });

  // Location type toggle (show/hide address fields)
  document.querySelectorAll("[data-location-form]").forEach(form => {
    const fields = form.querySelector(".loc-in-person-fields");
    if (!fields) return;
    form.querySelectorAll(".loc-type-radio").forEach(r => {
      r.addEventListener("change", () => {
        const val = form.querySelector(".loc-type-radio:checked")?.value;
        fields.style.display = val === "online" ? "none" : "";
      });
    });
  });

  // File add inline accordion (animated)
  document.querySelectorAll("[data-file-add-toggle]").forEach(btn => {
    btn.addEventListener("click", () => {
      const f = document.getElementById(btn.dataset.fileAddToggle);
      if (!f) return;
      f.classList.toggle("collapsed");
    });
  });
  document.querySelectorAll("[data-file-add-cancel]").forEach(btn => {
    btn.addEventListener("click", () => {
      const f = document.getElementById(btn.dataset.fileAddCancel);
      if (f) { f.classList.add("collapsed"); f.reset(); }
    });
  });

  // Per-row "Public" toggle in the meeting modal's file list. Posts to a
  // JSON endpoint so the row can flip without closing the modal.
  document.querySelectorAll("[data-file-public-toggle]").forEach(input => {
    input.addEventListener("change", async () => {
      const fid = input.dataset.filePublicToggle;
      const fd = new FormData();
      fd.append("public_visible", input.checked ? "1" : "0");
      input.disabled = true;
      try {
        const r = await fetch(`/tspro/files/${fid}/public-toggle`, {
          method: "POST", body: fd, credentials: "same-origin",
          headers: { "X-Requested-With": "XMLHttpRequest" },
        });
        if (!r.ok) throw new Error("toggle failed");
        const data = await r.json();
        // Reflect the canonical value the server saw.
        input.checked = !!data.public_visible;
      } catch (err) {
        // Roll back the visual state if the request failed.
        input.checked = !input.checked;
        console.error(err);
      } finally {
        input.disabled = false;
      }
    });
  });

  // Media library: upload input. Delegated, so the list brought back in
  // from a file's own view (tspSwapPage) still uploads.
  document.addEventListener("change", async (e) => {
    if (e.target.id !== "media-upload-input") return;
    const files = Array.from(e.target.files || []);
    for (const file of files) {
      const fd = new FormData();
      fd.append("file", file);
      try {
        const res = await fetch("/tspro/files/upload", {
          method: "POST", body: fd, credentials: "same-origin",
          headers: { "X-Requested-With": "XMLHttpRequest" },
        });
        if (!res.ok) throw new Error("upload failed");
        const data = await res.json();
        if (window.parent !== window && window.parent.postMessage) {
          // inside picker: hand the item to parent
          window.parent.postMessage({ type: "media-uploaded", item: data.item }, window.location.origin);
        }
      } catch (err) { alert("Upload failed: " + err.message); }
    }
    // refresh listing
    window.location.reload();
  });

  // Media library: rename. Delegated, so rows a live search swaps in
  // still answer.
  document.addEventListener("click", e => {
    const btn = e.target.closest && e.target.closest(".media-rename");
    if (!btn || btn.disabled) return;
    (async () => {
      // In a file's own view the menu is in the top bar.
      const row = btn.closest("[data-media-id]") || document.querySelector("[data-fb-file]");
      const id = row?.dataset.mediaId;
      const current = row?.dataset.original || "";
      const next = prompt("Rename file:", current);
      if (!next || next === current) return;
      const fd = new FormData();
      fd.append("name", next);
      const res = await fetch(`/tspro/files/${id}/rename`, {
        method: "POST", body: fd, credentials: "same-origin",
      });
      if (res.ok) {
        const data = await res.json();
        // The view shows the name in its heading and path: bring it in again.
        if (row.matches("[data-fb-file]")) { window.tspSwapPage(location.href, { push: false }); return; }
        row.dataset.original = data.original_filename;
        const nameEl = row.querySelector(".media-name, strong");
        if (nameEl) { nameEl.textContent = data.original_filename; nameEl.title = data.original_filename; }
      }
    })();
  });

  // Media library: select (inside picker iframe). Two modes:
  //   • Single-select (default) — clicking the per-item Select
  //     button immediately posts ``media-selected`` to the parent.
  //     Used by the meeting + library file pickers + the featured-
  //     image picker.
  //   • Multi-select (``picker_multi`` flag from the route) — the
  //     Select button instead toggles the item into a running
  //     ``selected`` set; a fixed bottom bar shows the count and a
  //     "Done — add N" button posts a single ``media-selected-batch``
  //     message back with the array of items.
  //
  // ``closest('[data-media-id]')`` walks UP to either the card
  // article OR the table row, fixing the prior bug where only card
  // view worked — list view rows are <tr>, not .media-card.
  // The picked set outlives the page: a file's own view and the list
  // swap in and out (tspSwapPage), so the bar and buttons are looked up
  // each time and marked again on every page.
  (function () {
    function bar() { return document.querySelector('[data-media-multi-bar]'); }
    var selected = new Map();  // id → {id, stored_filename, original_filename}
    function captureItem(host) {
      return {
        id: host.dataset.mediaId,
        stored_filename: host.dataset.stored,
        original_filename: host.dataset.original,
      };
    }
    function refreshBar() {
      var multiBar = bar();
      if (!multiBar) return;
      var count = selected.size;
      multiBar.hidden = count === 0;
      var countEl = multiBar.querySelector('[data-multi-count]');
      if (countEl) countEl.textContent = count;
      var doneBtn = multiBar.querySelector('[data-multi-done]');
      if (doneBtn) doneBtn.textContent = count === 1
        ? 'Add 1 item'
        : ('Add ' + count + ' items');
    }
    function mark(host, on) {
      host.classList.toggle('is-selected', on);
      // Update the Select button label so the operator can see
      // what state each row is in at a glance.
      host.querySelectorAll('.media-select').forEach(function (btn) {
        btn.textContent = on ? 'Selected ✓' : 'Select';
      });
    }
    function setSelected(host, on) {
      if (!host) return;
      var id = host.dataset.mediaId;
      if (!id) return;
      if (on) selected.set(id, captureItem(host));
      else selected.delete(id);
      mark(host, on);
      refreshBar();
    }
    function markAll() {
      selected.forEach(function (_v, id) {
        var host = document.querySelector('[data-media-id="' + id + '"]');
        if (host) mark(host, true);
      });
      refreshBar();
    }
    // Delegated, so rows a live search swaps in still answer.
    document.addEventListener('click', function (e) {
      var btn = e.target.closest && e.target.closest('.media-select');
      if (btn) {
        var host = btn.closest('[data-media-id]');
        if (!host) return;
        if (bar()) {
          var id = host.dataset.mediaId;
          setSelected(host, !selected.has(id));
          return;
        }
        // Single-select: post + done.
        var payload = { type: 'media-selected', item: captureItem(host) };
        if (window.parent !== window) {
          window.parent.postMessage(payload, window.location.origin);
        }
        return;
      }
      if (e.target.closest && e.target.closest('[data-multi-done]')) {
        if (!selected.size) return;
        if (window.parent !== window) {
          window.parent.postMessage(
            { type: 'media-selected-batch', items: Array.from(selected.values()) },
            window.location.origin
          );
        }
        return;
      }
      if (e.target.closest && e.target.closest('[data-multi-clear]')) {
        selected.forEach(function (_v, id) {
          var host = document.querySelector('[data-media-id="' + id + '"]');
          if (host) mark(host, false);
        });
        selected.clear();
        refreshBar();
      }
    });
    document.addEventListener('live:updated', markAll);
    onEachPage(markAll);
  })();

  // A file's own view (media_file.html): Left and Right step to the
  // previous and next file and Esc goes back to the files, by clicking
  // the view's own links. Back in the list, the file just seen is
  // scrolled into view.
  (function () {
    let lastFile = null;
    const KEYS = { ArrowLeft: "[data-fb-prev]", ArrowRight: "[data-fb-next]", Escape: "[data-fb-back]" };
    document.addEventListener("keydown", e => {
      const sel = KEYS[e.key];
      if (!sel || e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey || e.shiftKey) return;
      if (!document.querySelector("[data-fb-file]") || document.querySelector(".modal.open, .row-menu.is-open")) return;
      // Esc on a zoomed image fits it again (image_lightbox.js) first.
      if (e.key === "Escape" && document.querySelector("[data-zoom-stage].is-zoomed")) return;
      const t = e.target;
      if (t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT|VIDEO|AUDIO)$/.test(t.tagName))) return;
      const link = document.querySelector(sel);
      if (!link) return;
      e.preventDefault();
      link.click();
    });
    onEachPage(() => {
      const view = document.querySelector("[data-fb-file]");
      if (view) { lastFile = view.dataset.mediaId; return; }
      if (!lastFile) return;
      const host = document.querySelector('.fb [data-media-id="' + CSS.escape(lastFile) + '"]');
      lastFile = null;
      if (host) host.scrollIntoView({ block: "center" });
    });
  })();

  // Auto-dismiss flash toasts after 3s
  document.querySelectorAll(".flashes .flash").forEach(el => {
    setTimeout(() => {
      el.classList.add("flash-hide");
      el.addEventListener("animationend", () => el.remove(), { once: true });
    }, 3000);
  });
})();

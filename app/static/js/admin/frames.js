// SPDX-License-Identifier: AGPL-3.0-or-later
// Embedded frames talking to the page: the wizards' close messages, the
// sidebar's custom links, and the File Browser picker with what it fills
// in (featured image, gallery, page preview image, Markdown image).
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
(function () {
  const { closeModal, openModal } = window.tspAdmin;

  // WordPress importer iframe → parent: close the wizard modal. Sent
  // from inside the iframe by the wizard's Cancel / Close buttons so
  // the user doesn't have to mouse to the modal's X.
  window.addEventListener("message", (e) => {
    if (e.origin !== window.location.origin) return;
    if (!e.data || e.data.type !== "wp-import-close") return;
    const m = document.getElementById("wp-import-modal");
    if (m && m.classList.contains("open")) closeModal(m);
  });

  // Off-site backup wizard iframe → parent: close the wizard modal.
  // When the backups admin modal is also open, just reload its iframe
  // so the new target appears without disturbing the settings overlay
  // underneath. Otherwise (wizard was opened straight from the Data
  // tab), reload the page so the Data-tab chip refreshes.
  window.addEventListener("message", (e) => {
    if (e.origin !== window.location.origin) return;
    if (!e.data || e.data.type !== "backups-modal-close") return;
    const wiz = document.getElementById("backup-wizard-modal");
    if (wiz && wiz.classList.contains("open")) closeModal(wiz);
    if (!e.data.reload) return;
    const adm = document.getElementById("backups-modal");
    if (adm && adm.classList.contains("open")) {
      const f = document.getElementById("backups-frame");
      if (f && f.dataset.src) {
        f.src = "about:blank";
        setTimeout(() => { f.src = f.dataset.src; }, 50);
      }
    } else {
      setTimeout(() => { window.location.reload(); }, 50);
    }
  });

  // Backups admin iframe → parent: open the wizard modal alongside.
  // Lets "Add backup target" inside the admin modal stack a wizard
  // modal on top without losing the admin context behind it.
  window.addEventListener("message", (e) => {
    if (e.origin !== window.location.origin) return;
    if (!e.data || e.data.type !== "backups-open-wizard") return;
    openModal("backup-wizard-modal");
  });

  // Backups admin iframe → parent: close the admin modal. Sent by the
  // "← Back to Settings" button inside the embedded list so the X
  // isn't the only escape hatch.
  window.addEventListener("message", (e) => {
    if (e.origin !== window.location.origin) return;
    if (!e.data || e.data.type !== "backups-admin-close") return;
    const m = document.getElementById("backups-modal");
    if (m && m.classList.contains("open")) closeModal(m);
  });

  // Trusted-Servants CSV-import wizard iframe → parent: close the
  // wizard modal. When the import committed rows, reload the parent
  // (the /email-list list) so the new entries appear without
  // a manual refresh. Cancel sends reload=false so the list isn't
  // disturbed for a no-op cancel.
  window.addEventListener("message", (e) => {
    if (e.origin !== window.location.origin) return;
    if (!e.data || e.data.type !== "ts-import-modal-close") return;
    const m = document.getElementById("ts-import-wizard-modal");
    if (m && m.classList.contains("open")) closeModal(m);
    if (e.data.reload) {
      setTimeout(() => { window.location.reload(); }, 50);
    }
  });

  // Live-update sidebar custom nav links when edited in Settings
  window.addEventListener("message", (e) => {
    if (e.origin !== window.location.origin) return;
    if (!e.data || e.data.type !== "nav-links-updated") return;
    const container = document.getElementById("sidebar-custom-nav");
    const divider = document.getElementById("sidebar-custom-nav-divider");
    if (!container) return;
    container.innerHTML = "";
    const links = e.data.links || [];
    links.forEach(n => {
      const a = document.createElement("a");
      a.href = n.url;
      a.target = "_blank";
      a.rel = "noopener";
      a.setAttribute("data-nav-custom", "");
      a.textContent = n.title + " ↗";
      container.appendChild(a);
    });
    if (divider) divider.hidden = links.length === 0;
  });

  // Media picker modal: open on [data-media-picker] buttons
  let currentMediaTarget = null;
  // Mode flag — when a picker is opened for the post-edit featured
  // image, the postMessage handler routes the picked item into the
  // dedicated preview area instead of the generic "set media_id on
  // form" path used by the library + meeting modals.
  let currentMediaMode = null;
  // Point the shared picker frame at the File Browser for this kind of
  // pick: single or multi-select, and any file or images only (the
  // sidebar's Kind filter, which the writer can still change). Reopened
  // for the same kind of pick, it keeps its place (search, page).
  function pointPicker(multi, kind) {
    const frame = document.getElementById("media-picker-frame");
    if (!frame) return;
    const key = (multi ? "multi" : "single") + ":" + (kind || "any");
    if (frame.dataset.pickerKey === key && frame.getAttribute("src") !== "about:blank") return;
    frame.dataset.pickerKey = key;
    frame.src = "/tspro/files?picker=1&embed=1" + (multi ? "&multi=1" : "") + (kind ? "&kind=" + kind : "");
  }

  document.querySelectorAll("[data-media-picker]").forEach(btn => {
    btn.addEventListener("click", () => {
      currentMediaTarget = btn.dataset.mediaPicker;
      currentMediaMode = "form";
      pointPicker(false, "");
      openModal("media-picker-modal");
    });
  });
  // Post edit page — Featured image "Choose from File Browser" button.
  // Opens the same media picker modal but routes the result into the
  // post-edit form's hidden media-id input + preview swap instead of
  // the generic form/media_id handler used by library + meeting forms.
  document.querySelectorAll("[data-post-featured-picker]").forEach(btn => {
    btn.addEventListener("click", () => {
      currentMediaTarget = null;
      currentMediaMode = "post-featured";
      pointPicker(false, "img");
      openModal("media-picker-modal");
    });
  });

  // Any script: pick one file from the File Browser, opened on `kind`
  // (a Kind filter key, or '' for every file). `onPick(item)` gets the
  // picked file ({id, original_filename, …}).
  let currentMediaCallback = null;
  window.tspPickFile = function (kind, onPick) {
    if (!document.getElementById("media-picker-modal")) return false;
    currentMediaTarget = null;
    currentMediaMode = "callback";
    currentMediaCallback = onPick;
    pointPicker(false, kind || "");
    openModal("media-picker-modal");
    return true;
  };

  // Page editor, Search and link previews tab: preview image from the
  // File Browser. The page's own script (window.tspPageOgPicked) takes
  // the pick.
  document.querySelectorAll("[data-page-og-picker]").forEach(btn => {
    btn.addEventListener("click", () => {
      currentMediaTarget = null;
      currentMediaMode = "page-og";
      pointPicker(false, "img");
      openModal("media-picker-modal");
    });
  });

  // Post edit page — Gallery "Choose from File Browser" button. Same
  // picker modal as the featured-image one but the selected item
  // gets appended to the gallery list (up to the 10-image cap)
  // instead of replacing a single field. The picked id rides via a
  // hidden ``gallery_media_id`` input which the server save handler
  // resolves to a MediaItem.stored_filename.
  document.querySelectorAll("[data-post-gallery-picker]").forEach(btn => {
    btn.addEventListener("click", () => {
      currentMediaTarget = null;
      currentMediaMode = "post-gallery";
      // Multi-select, so several images come back in one go: the
      // iframe shows a bottom bar and Select toggles items into a set,
      // handed back as one batch message (handled below).
      pointPicker(true, "img");
      openModal("media-picker-modal");
    });
  });

  // Markdown toolbar "Image" button: the same picker, single-select;
  // the pick is written into the editor as ![name](/pub/file).
  let currentMdTextarea = null;
  window.tspMdPickImage = function (textarea) {
    currentMediaTarget = null;
    currentMediaMode = "md-image";
    currentMdTextarea = textarea;
    pointPicker(false, "img");
    openModal("media-picker-modal");
  };

  // Gallery — per-tile remove buttons + upload tally so the
  // 10-image cap is reflected live. Uploads count as soon as the
  // file picker dialog returns since the form submit hasn't yet
  // happened; admins see the chip increase immediately.
  (function () {
    var section = document.querySelector("[data-post-gallery]");
    if (!section) return;
    var max = parseInt(section.dataset.galleryMax, 10) || 10;
    var list = section.querySelector("[data-gallery-list]");
    var picks = section.querySelector("[data-gallery-picks]");
    var upload = section.querySelector("[data-gallery-upload]");
    var label = section.querySelector("[data-gallery-count-label]");
    function tally() {
      var existing = section.querySelectorAll('input[name="gallery_existing"]').length;
      var picked = section.querySelectorAll('input[name="gallery_media_id"]').length;
      var pending = upload && upload.files ? upload.files.length : 0;
      return Math.min(existing + picked + pending, max);
    }
    function refresh() {
      var total = tally();
      section.dataset.galleryCount = String(total);
      if (label) label.textContent = "(" + total + " / " + max + ")";
    }
    function canAdd(n) { return (tally() + (n || 0)) <= max; }
    section.addEventListener("click", function (e) {
      var btn = e.target.closest("[data-gallery-remove]");
      if (!btn) return;
      var tile = btn.closest("[data-gallery-tile]");
      if (!tile) return;
      tile.remove();
      refresh();
    });
    if (upload) {
      upload.addEventListener("change", function () {
        // If the multi-file selection would exceed the cap, drop the
        // overflow by re-creating a DataTransfer with the allowed
        // slice. Older browsers without DataTransfer just truncate
        // server-side.
        if (!upload.files) return;
        var allowed = max - tally() + upload.files.length;
        if (allowed < upload.files.length) {
          try {
            var dt = new DataTransfer();
            for (var i = 0; i < allowed && i < upload.files.length; i++) {
              dt.items.add(upload.files[i]);
            }
            upload.files = dt.files;
            (window.tspShowToast || (() => {}))(
              "Gallery is capped at " + max + " images — extras dropped.",
              "warn"
            );
          } catch (_) { /* DataTransfer unsupported — server enforces */ }
        }
        refresh();
      });
    }
    // Expose a setter the postMessage handler below uses when a
    // gallery picker selection comes back from the File Browser.
    section.__galleryAddPicked = function (item) {
      if (!canAdd(1)) {
        (window.tspShowToast || (() => {}))(
          "Gallery is full (" + max + " images).", "warn");
        return;
      }
      if (!picks) return;
      var hidden = document.createElement("input");
      hidden.type = "hidden";
      hidden.name = "gallery_media_id";
      hidden.value = item.id;
      picks.appendChild(hidden);
      // Optimistic preview tile so the operator sees their pick
      // without saving + reloading. The tile holds the
      // ``gallery_media_id`` hidden input (moved from the hidden
      // ``picks`` container so a per-tile remove takes the pick
      // out of the form too). The save handler resolves the
      // media-id into a stored filename and appends it to the
      // gallery list.
      if (list && item.original_filename) {
        var li = document.createElement("li");
        li.className = "post-gallery-tile";
        li.setAttribute("data-gallery-tile", "");
        var img = document.createElement("img");
        img.src = "/pub/" + encodeURIComponent(item.original_filename);
        img.alt = "Gallery image";
        img.loading = "lazy";
        li.appendChild(img);
        li.appendChild(hidden);  // re-parent the media-id input
        var rm = document.createElement("button");
        rm.type = "button";
        rm.className = "btn btn-sm btn-danger post-gallery-remove";
        rm.setAttribute("data-gallery-remove", "");
        rm.title = "Remove from gallery";
        rm.textContent = "×";
        li.appendChild(rm);
        list.appendChild(li);
      }
      refresh();
    };
    // The post editor's save bar rebuilds the tile list from the
    // server's response after an AJAX save; it needs the tally re-run
    // so the "(n / 6)" chip matches the tiles that are actually there.
    section.__galleryRefresh = refresh;
    refresh();
  })();
  // Featured image — instant local preview when a file is chosen via
  // the upload input, so the admin sees their pick without saving
  // first. Mirrors the preview swap the File Browser path already
  // does below.
  (function () {
    var section = document.querySelector("[data-post-featured-image]");
    if (!section) return;
    var upload = section.querySelector("[data-featured-upload]");
    var img = section.querySelector("[data-featured-preview-img]");
    if (!upload || !img) return;
    var lastUrl = null;
    upload.addEventListener("change", function () {
      var file = upload.files && upload.files[0];
      if (!file) return;
      if (lastUrl) URL.revokeObjectURL(lastUrl);
      lastUrl = URL.createObjectURL(file);
      img.src = lastUrl;
      img.hidden = false;
      var empty = section.querySelector("[data-featured-preview-empty]");
      if (empty) empty.hidden = true;
      // An upload beats a prior File-Browser pick at save time —
      // drop the stale pick + label so the UI matches what will save.
      var hidden = section.querySelector("[data-featured-media-id]");
      if (hidden) hidden.value = "";
      var label = section.querySelector("[data-featured-picked-label]");
      if (label) { label.hidden = true; label.textContent = ""; }
      // Uncheck "Remove current image" — choosing a new file means
      // swap, not clear.
      var clear = section.querySelector('input[name="clear_featured_image"]');
      if (clear) clear.checked = false;
      img.classList.remove("is-cleared");
    });
    // "Remove current image" — hide the thumbnail the moment the box
    // is armed so the admin sees the removal before saving. Unchecking
    // (or picking a new upload above) brings it back. The actual delete
    // still happens server-side on save via clear_featured_image.
    var clearBox = section.querySelector('input[name="clear_featured_image"]');
    if (clearBox) {
      clearBox.addEventListener("change", function () {
        img.classList.toggle("is-cleared", clearBox.checked);
      });
    }
  })();
  window.addEventListener("message", (e) => {
    if (e.origin !== window.location.origin) return;
    // Multi-select batch — the picker iframe sends one message
    // with the full items array on Done. Route it through the same
    // gallery handler one item at a time so the existing per-pick
    // optimistic-tile logic + count cap still apply.
    if (e.data && e.data.type === "media-picker-close") {
      const mb = document.getElementById("media-picker-modal");
      if (mb) closeModal(mb);
      return;
    }
    if (e.data && e.data.type === "media-selected-batch") {
      if (currentMediaMode === "post-gallery") {
        const gallerySection = document.querySelector("[data-post-gallery]");
        const adder = gallerySection && gallerySection.__galleryAddPicked;
        (e.data.items || []).forEach((item) => {
          if (typeof adder === "function") adder(item);
        });
      }
      const mb = document.getElementById("media-picker-modal");
      if (mb) closeModal(mb);
      currentMediaMode = null;
      return;
    }
    if (!e.data || e.data.type !== "media-selected") return;
    const item = e.data.item;
    if (currentMediaMode === "md-image") {
      const ta = currentMdTextarea;
      currentMdTextarea = null;
      const mi = document.getElementById("media-picker-modal");
      if (mi) closeModal(mi);
      currentMediaMode = null;
      if (ta && item && item.original_filename && window.tspMdInsertImage) {
        window.tspMdInsertImage(ta, item.original_filename);
      }
      return;
    }
    if (currentMediaMode === "callback") {
      const cb = currentMediaCallback;
      currentMediaCallback = null;
      const mc = document.getElementById("media-picker-modal");
      if (mc) closeModal(mc);
      currentMediaMode = null;
      if (typeof cb === "function" && item) cb(item);
      return;
    }
    if (currentMediaMode === "page-og") {
      if (typeof window.tspPageOgPicked === "function") window.tspPageOgPicked(item);
      const mp = document.getElementById("media-picker-modal");
      if (mp) closeModal(mp);
      currentMediaMode = null;
      return;
    }
    if (currentMediaMode === "post-gallery") {
      const gallerySection = document.querySelector("[data-post-gallery]");
      if (gallerySection && typeof gallerySection.__galleryAddPicked === "function") {
        gallerySection.__galleryAddPicked(item);
      }
      const mg = document.getElementById("media-picker-modal");
      if (mg) closeModal(mg);
      currentMediaMode = null;
      return;
    }
    if (currentMediaMode === "post-featured") {
      const section = document.querySelector("[data-post-featured-image]");
      if (section) {
        const hidden = section.querySelector("[data-featured-media-id]");
        if (hidden) {
          hidden.value = item.id;
          // A script-set value fires nothing; tell the page's save bar.
          hidden.dispatchEvent(new Event("change", { bubbles: true }));
        }
        // Clear any pending file-upload selection so the browser-picked
        // item is what actually gets saved (uploads otherwise win on
        // the server side).
        const upload = section.querySelector("[data-featured-upload]");
        if (upload) upload.value = "";
        // Uncheck the "Remove current image" box if it's there — the
        // admin clearly wants to swap, not clear.
        const clear = section.querySelector('input[name="clear_featured_image"]');
        if (clear) clear.checked = false;
        // Swap the preview image. Public file route resolves by
        // original filename, which the picker hands us in the
        // postMessage payload.
        const img = section.querySelector("[data-featured-preview-img]");
        if (img && item.original_filename) {
          img.src = "/pub/" + encodeURIComponent(item.original_filename);
          img.hidden = false;
        }
        const empty = section.querySelector("[data-featured-preview-empty]");
        if (empty) empty.hidden = true;
        const label = section.querySelector("[data-featured-picked-label]");
        if (label) {
          label.textContent = "Selected from File Browser: " + item.original_filename;
          label.hidden = false;
        }
      }
      const m = document.getElementById("media-picker-modal");
      if (m) closeModal(m);
      currentMediaMode = null;
      return;
    }
    if (!currentMediaTarget) return;
    const form = document.getElementById(currentMediaTarget);
    if (!form) return;
    let hidden = form.querySelector('input[name="media_id"]');
    if (!hidden) {
      hidden = document.createElement("input");
      hidden.type = "hidden"; hidden.name = "media_id";
      form.appendChild(hidden);
    }
    hidden.value = item.id;
    let label = form.querySelector(".media-picked-label");
    if (!label) {
      label = document.createElement("div");
      label.className = "media-picked-label muted small";
      form.insertBefore(label, form.querySelector(".form-actions") || null);
    }
    label.textContent = "Selected from library: " + item.original_filename;
    // An editor's save bar listens for edits.
    hidden.dispatchEvent(new Event("input", { bubbles: true }));
    // Close modal
    const m = document.getElementById("media-picker-modal");
    if (m) closeModal(m);
    currentMediaMode = null;
  });
})();

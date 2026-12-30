// SPDX-License-Identifier: AGPL-3.0-or-later
// Form helpers: the summary counter, the content-mode switch, the Markdown
// editor, the reading lightbox, the update check, Create User from a
// request, the dialogs' close buttons and the meeting form's day rows.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
(function () {
  const { openModal, onEachPage, closeModal } = window.tspAdmin;

  // Live character counter for summary textareas on library-item
  // forms. Counts down from the textarea's `maxlength` (500) so the
  // operator sees how many characters they have left to spend. The
  // `is-empty` class flips on when 0 remain so the counter reads in
  // red — matches the `maxlength` cap the browser enforces. Works
  // for any textarea carrying `[data-summary-input]` paired with a
  // sibling `[data-summary-counter]` wrapper (and a nested
  // `[data-summary-count]` for the live number).
  document.querySelectorAll("[data-summary-input]").forEach(input => {
    const label = input.closest("label");
    if (!label) return;
    const counter = label.querySelector("[data-summary-counter]");
    const count = counter && counter.querySelector("[data-summary-count]");
    if (!counter || !count) return;
    const max = parseInt(input.getAttribute("maxlength") || "500", 10);
    function update() {
      const remaining = Math.max(0, max - input.value.length);
      count.textContent = remaining;
      counter.classList.toggle("is-empty", remaining <= 0);
    }
    input.addEventListener("input", update);
    update();
  });

  // Content-mode segmented control for library-item forms. Three
  // exclusive modes: upload | paste | link. Each mode-button maps to
  // one `[data-content-panel=...]` block in the form — only the
  // active panel is shown; the others are hidden + their inputs are
  // `disabled` so the browser doesn't submit their values. The
  // chosen mode rides in the hidden `content_mode` input so the
  // server can branch on it. Falls back to the legacy 2-mode toggle
  // shape (`[data-content-mode-check]` + `[data-content-mode-label]`)
  // for any form that still uses it — keeps older templates working.
  document.querySelectorAll("[data-content-mode-toggle]").forEach(toggle => {
    const form = toggle.closest("form");
    if (!form) return;
    const hidden = toggle.querySelector("[data-content-mode-input]");
    const buttons = toggle.querySelectorAll("[data-content-mode-option]");
    const check = toggle.querySelector("[data-content-mode-check]");
    const labels = toggle.querySelectorAll("[data-content-mode-label]");
    const panels = form.querySelectorAll("[data-content-panel]");
    function apply(mode) {
      if (hidden) hidden.value = mode;
      buttons.forEach(b => {
        const on = b.dataset.contentModeOption === mode;
        b.classList.toggle("is-active", on);
        b.setAttribute("aria-pressed", on ? "true" : "false");
      });
      // Legacy 2-mode toggle support — preserved verbatim so any
      // template still using the checkbox flavour keeps working.
      if (check) check.checked = (mode === "paste");
      labels.forEach(l => l.classList.toggle("active", l.dataset.contentModeLabel === mode));
      panels.forEach(p => {
        const match = p.dataset.contentPanel === mode;
        p.hidden = !match;
        p.querySelectorAll("input, textarea, select").forEach(el => {
          el.disabled = !match;
        });
      });
    }
    buttons.forEach(b => b.addEventListener("click", () => {
      apply(b.dataset.contentModeOption);
      // An editor's save bar listens for edits.
      if (hidden) hidden.dispatchEvent(new Event("input", { bubbles: true }));
    }));
    if (check) check.addEventListener("change", () => apply(check.checked ? "paste" : "upload"));
    apply((hidden && hidden.value) || "upload");
  });

  // Markdown editor tab switcher + debounced live preview via /markdown-preview.
  // `data-md-live="1"` swaps tabbed UX for a side-by-side editor that renders
  // the preview unconditionally on every keystroke (still debounced) — both
  // panes stay visible at once, no tabs needed.
  // Exposed as window.tspInitMdEditors(root) so dynamically inserted editors
  // (e.g. features cards added via the "Add card" button) can be wired up.
  function initMdEditor(editor) {
    if (editor.__tspMdInited) return;
    editor.__tspMdInited = true;
    const isLive = editor.getAttribute("data-md-live") === "1";
    const mode = editor.getAttribute("data-md-mode") || "";
    const tabs = editor.querySelectorAll(".md-editor-tab");
    const writePane = editor.querySelector(".md-editor-pane-write");
    const previewPane = editor.querySelector(".md-editor-pane-preview");
    const previewEl = editor.querySelector(".md-editor-preview");
    const textarea = editor.querySelector("textarea");
    if (!writePane || !previewPane || !textarea) return;
    if (!isLive && !tabs.length) return;

    // `data-md-event-tokens` (the announcement / event body) resolves
    // {event_*} tags against the form's Starts / Ends inputs as typed,
    // so the preview matches what the public page will print.
    const eventTokens = editor.hasAttribute("data-md-event-tokens");
    const hostForm = textarea.form || editor.closest("form");
    function eventWindow() {
      if (!eventTokens || !hostForm) return null;
      const s = hostForm.querySelector("[data-event-start]");
      const e = hostForm.querySelector("[data-event-end]");
      return { start: (s && s.value) || "", end: (e && e.value) || "" };
    }

    let lastRendered = null;
    let pending = null;
    async function renderPreview() {
      const content = textarea.value || "";
      const win = eventWindow();
      const key = content + (win ? "\u0000" + win.start + "\u0000" + win.end : "");
      if (key === lastRendered) return;
      if (!content.trim()) {
        previewEl.innerHTML = '<p class="muted smaller">Nothing to preview yet.</p>';
        lastRendered = key;
        return;
      }
      const fd = new FormData();
      fd.append("body", content);
      if (mode) fd.append("mode", mode);
      if (win) {
        fd.append("event_tokens", "1");
        fd.append("event_start", win.start);
        fd.append("event_end", win.end);
      }
      try {
        const r = await fetch("/tspro/markdown-preview", {
          method: "POST", body: fd, credentials: "same-origin",
          headers: { "X-Requested-With": "fetch" },
        });
        if (!r.ok) return;
        const data = await r.json();
        previewEl.innerHTML = data.html || '<p class="muted smaller">(empty)</p>';
        lastRendered = key;
      } catch (_) {}
    }

    if (!isLive) {
      function activate(tabName) {
        tabs.forEach(t => t.classList.toggle("active", t.dataset.mdTab === tabName));
        writePane.classList.toggle("active", tabName === "write");
        previewPane.classList.toggle("active", tabName === "preview");
        if (tabName === "preview") renderPreview();
      }
      tabs.forEach(t => t.addEventListener("click", () => activate(t.dataset.mdTab)));
    }

    textarea.addEventListener("input", () => {
      clearTimeout(pending);
      pending = setTimeout(() => {
        if (isLive || previewPane.classList.contains("active")) renderPreview();
      }, 250);
    });

    // Event-tag editors re-render when Starts / Ends change, so the
    // resolved dates in the preview follow the fields.
    if (eventTokens && hostForm) {
      hostForm.querySelectorAll("[data-event-start], [data-event-end]").forEach(inp => {
        inp.addEventListener("change", () => {
          if (isLive || previewPane.classList.contains("active")) renderPreview();
        });
      });
    }

    // Initial paint for live editors so the user sees what's saved before
    // touching the textarea (tabbed editors render lazily on tab click).
    if (isLive) renderPreview();
  }
  function initMdEditors(root) {
    (root || document).querySelectorAll("[data-md-editor]").forEach(initMdEditor);
  }
  window.tspInitMdEditors = initMdEditors;
  initMdEditors();

  // Reading lightbox: click on [data-reading-lightbox] shows the rendered
  // body content in a paper-styled modal, with a Download PDF button.
  (function initReadingLightbox(){
    const modal = document.getElementById("reading-lightbox");
    if (!modal) return;
    const titleEl = modal.querySelector("[data-reading-lightbox-title]");
    const docTitleEl = modal.querySelector("[data-reading-lightbox-doc-title]");
    const contentEl = modal.querySelector("[data-reading-lightbox-content]");
    const pdfLink = modal.querySelector("[data-reading-lightbox-pdf]");
    // Delegated, so links a live search brings in work too.
    document.addEventListener("click", e => {
        const link = e.target.closest && e.target.closest("[data-reading-lightbox]");
        if (!link) return;
        if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button === 1) return;
        e.preventDefault();
        const rid = link.dataset.readingLightbox;
        const title = link.dataset.readingTitle || "";
        const tmpl = document.querySelector(`template[data-reading-content="${rid}"]`);
        titleEl.textContent = title;
        docTitleEl.textContent = title;
        contentEl.innerHTML = tmpl ? tmpl.innerHTML : "";
        pdfLink.href = "/tspro/readings/" + rid + "/pdf";
        openModal("reading-lightbox");
        const body = modal.querySelector(".reading-lightbox-body");
        if (body) body.scrollTop = 0;
    });
  })();

  // Settings > About: Check for updates, for admins.
  (function initUpdateCheck(){
    const btn = document.getElementById("update-check");
    if (!btn) return;
    const status = document.getElementById("update-status");
    const how = document.getElementById("update-how");
    const label = btn.textContent;
    btn.addEventListener("click", async () => {
      btn.style.minWidth = btn.offsetWidth + "px";
      btn.disabled = true;
      btn.textContent = "Checking…";
      let newer = null;
      try {
        const r = await fetch(btn.dataset.url, { credentials: "same-origin" });
        const data = await r.json();
        if (!r.ok) throw new Error(data.error);
        newer = data.newer;
        status.textContent = "Trusted Servants Pro " + (newer ? newer + " is available." : "is up to date.");
      } catch (_) {
        status.textContent = "Couldn't get the list of releases from GitHub. Try again later.";
      }
      how.hidden = !newer;
      btn.disabled = false;
      btn.textContent = label;
    });
  })();

  // Access Requests → Create User: open Settings → Users with the iframe
  // reloaded against query params so the Create User form arrives
  // pre-populated. Email seeds username + email; name and phone are
  // forwarded so the admin doesn't have to retype anything from the
  // request row they just clicked.
  onEachPage(() => document.querySelectorAll("[data-create-user-from-request]").forEach(btn => {
    if (btn._tspCreateUser) return;
    btn._tspCreateUser = true;
    btn.addEventListener("click", () => {
      const email = btn.dataset.email || "";
      const name = btn.dataset.name || "";
      const phone = btn.dataset.phone || "";
      const rid = btn.dataset.rid || "";
      const modal = document.getElementById("settings-modal");
      if (!modal) return;
      openModal("settings-modal");
      const usersTab = modal.querySelector('[data-tab="users"]');
      if (usersTab) usersTab.click();
      const pane = modal.querySelector('[data-pane="users"]');
      const iframe = pane && pane.querySelector("iframe.settings-frame");
      if (iframe) {
        const base = iframe.dataset.src || "";
        const params = new URLSearchParams();
        if (email) params.set("prefill", email);
        if (name)  params.set("prefill_name", name);
        if (phone) params.set("prefill_phone", phone);
        // Carry the originating access-request id so creating the user
        // auto-marks that request handled + archived (see auth.users_create).
        if (rid)   params.set("prefill_rid", rid);
        params.set("_", Date.now().toString());
        const sep = base.includes("?") ? "&" : "?";
        iframe.src = base + sep + params.toString();
      }
    });
  }));
  onEachPage(() => document.querySelectorAll(".modal").forEach(m => {
    m.querySelectorAll("[data-close]").forEach(el => {
      // A dialog inside another (the Sidebar section's link dialogs sit
      // in Settings) closes only itself.
      if (el._tspCloser || el.closest(".modal") !== m) return;
      el._tspCloser = true;
      el.addEventListener("click", () => closeModal(m));
    });
  }));
  document.addEventListener("keydown", e => {
    if (e.key !== "Escape") return;
    // The pop-ups first; with none open, the side pane in view.
    const popups = document.querySelectorAll(".modal.open:not(.modal--drawer)");
    (popups.length ? popups : document.querySelectorAll(".modal.open:not(.pane-under)")).forEach(closeModal);
  });

  // Day-of-week checkbox toggles enable/disable of the row's fields
  function wireDayRow(row) {
    const toggle = row.querySelector(".day-toggle");
    const fields = row.querySelectorAll(".day-field, .day-hidden");
    if (!toggle) return;
    const sync = () => {
      fields.forEach(f => { f.disabled = !toggle.checked; });
      row.classList.toggle("on", toggle.checked);
    };
    toggle.addEventListener("change", sync);
    sync();
  }
  document.querySelectorAll(".day-row").forEach(wireDayRow);

  // Meeting form: type radios show/hide Zoom fields; location select toggles custom input
  document.querySelectorAll("[data-meeting-form]").forEach(form => {
    const radios = form.querySelectorAll(".meeting-type-radio");
    const applyType = () => {
      const val = (form.querySelector(".meeting-type-radio:checked") || {}).value || "in_person";
      form.classList.toggle("hide-zoom", val === "in_person");
    };
    radios.forEach(r => r.addEventListener("change", applyType));
    applyType();

    const sel = form.querySelector(".location-select");
    const wrap = form.querySelector(".location-custom-wrap");
    if (sel && wrap) {
      const syncLoc = () => { wrap.style.display = sel.value === "__custom__" ? "" : "none"; };
      sel.addEventListener("change", syncLoc);
      syncLoc();
    }
  });
})();

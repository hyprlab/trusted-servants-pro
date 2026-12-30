// SPDX-License-Identifier: AGPL-3.0-or-later
// The Settings dialog: its sections, their lazy frames, saving and the
// save bar.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
(function () {
  const {
    swapPage, closeModal, fetchPage, swapPinned, applySidebarSectionState,
  } = window.tspAdmin;

  // Settings modal tabs (lazy-load iframes)
  const settingsModal = document.getElementById("settings-modal");
  if (settingsModal) {
    const tabs = settingsModal.querySelectorAll(".settings-tab[data-tab]");
    const panes = settingsModal.querySelectorAll(".settings-pane");
    const paneTitle = settingsModal.querySelector(".settings-pane-title");
    const activate = name => {
      tabs.forEach(t => {
        const on = t.dataset.tab === name;
        t.classList.toggle("active", on);
        t.setAttribute("aria-selected", on ? "true" : "false");
        if (on && paneTitle) {
          const label = t.querySelector(".settings-tab-label");
          paneTitle.textContent = (label || t).textContent.trim();
        }
      });
      // Phones show the nav and the pane as two screens; picking a
      // section moves to its pane.
      settingsModal.classList.add("settings-show-pane");
      panes.forEach(p => {
        const on = p.dataset.pane === name;
        p.classList.toggle("active", on);
        if (on) {
          const f = p.querySelector("iframe.settings-frame");
          if (f && !f.src && f.dataset.src) f.src = f.dataset.src;
        }
      });
      // Re-probe the email relay each time the Email tab is opened so its
      // status pill reflects the live connection, not just the value
      // persisted at last test. No-op unless relay creds are configured.
      if (name === "email") {
        const rc = settingsModal.querySelector(".relay-conn");
        if (rc && rc._relayRefresh) rc._relayRefresh();
      }
    };
    tabs.forEach(t => t.addEventListener("click", () => activate(t.dataset.tab)));
    const backBtn = settingsModal.querySelector(".settings-back");
    if (backBtn) backBtn.addEventListener("click", () => {
      settingsModal.classList.remove("settings-show-pane");
      const cur = settingsModal.querySelector(".settings-tab.active");
      if (cur) cur.focus();
    });
    // A plain open lands on the section list on phones. Deep links
    // (data-settings-tab) click a tab right after opening, which moves
    // to that pane again.
    new MutationObserver(() => {
      // Guarded: classList.remove writes the attribute even when the
      // class is absent, which would re-trigger this observer forever.
      if (!settingsModal.classList.contains("open")
          && settingsModal.classList.contains("settings-show-pane")) {
        settingsModal.classList.remove("settings-show-pane");
      }
    }).observe(settingsModal, { attributes: true, attributeFilter: ["class"] });

    // Submit top-level settings forms via fetch so the page never reloads.
    // Forms inside iframes are untouched (they already reload only the iframe).
    // Any form marked data-no-ajax="1" still performs a normal submit (e.g. data import).
    function showSettingsToast(msg, kind){
      let t = document.getElementById("settings-toast");
      if (!t){
        t = document.createElement("div");
        t.id = "settings-toast";
        t.className = "settings-toast";
        settingsModal.querySelector(".modal-panel").appendChild(t);
      }
      t.className = "settings-toast flash-" + (kind || "success") + " show";
      t.textContent = msg;
      clearTimeout(showSettingsToast._h);
      showSettingsToast._h = setTimeout(() => t.classList.remove("show"), 2200);
    }
    // Exposed so the frontend-sync wizard (a separate IIFE) can surface its
    // own AJAX results in the same in-modal toast.
    window.showSettingsToast = showSettingsToast;

    // Shared AJAX submit for any settings-modal form. Returns a promise
    // that resolves with the parsed JSON body (if any) on success and
    // rejects on HTTP/network failure. Always dispatches `settings:saved`
    // on success so downstream listeners (sidebar refresh) fire whether
    // the form was committed via Enter, the per-form submit handler, or
    // the batched save bar.
    async function submitSettingsForm(f) {
      const state = sbStates.get(f), takeBack = state?.sending();
      let editedSince = false;
      try {
        const data = await postSettingsForm(f, () => { editedSince = Boolean(state?.differs()); });
        // The save may have changed fields itself, such as emptied a password.
        if (!editedSince) state?.settle();
        return data;
      } catch (problem) {
        takeBack?.();
        throw problem;
      }
    }
    async function postSettingsForm(f, answered) {
      const r = await fetch(f.action, {
        method: (f.method || "POST").toUpperCase(),
        body: new FormData(f),
        headers: { "X-Requested-With": "fetch" },
        credentials: "same-origin",
        redirect: "follow",
      });
      answered();
      // The save went through and sent us back to this page, which the
      // change has closed (a module turned off while on one of its
      // pages): it saved, and the page to leave for is the dashboard.
      if (!r.ok && r.redirected && r.status === 404) {
        f.dispatchEvent(new CustomEvent("settings:saved", { bubbles: true, detail: null }));
        return { pageGone: true };
      }
      if (!r.ok) throw new Error("HTTP " + r.status);
      let data = null;
      const ct = r.headers.get("content-type") || "";
      if (ct.includes("application/json")) {
        try { data = await r.json(); } catch (_) {}
      }
      f.dispatchEvent(new CustomEvent("settings:saved", { bubbles: true, detail: data }));
      return data;
    }


    // Email transport toggle: the <select> is the SMTP-vs-relay switch.
    // Show only the field group for the chosen transport — relay fields
    // in relay mode, the SMTP host/port/auth fields otherwise.
    (function () {
      const sel = document.getElementById("mailTransportSelect");
      const relayFields = document.getElementById("relayFields");
      const smtpFields = document.getElementById("smtpFields");
      if (!sel || (!relayFields && !smtpFields)) return;
      const sync = () => {
        const relay = sel.value === "relay";
        if (relayFields) relayFields.style.display = relay ? "" : "none";
        if (smtpFields) smtpFields.style.display = relay ? "none" : "";
      };
      sel.addEventListener("change", sync);
      sync();
    })();

    // API-relay connection test + status pill (Settings → Domain / Email).
    // The pill server-renders the last persisted /api/health outcome; this
    // wires the "Test connection" button (validates the URL + key typed
    // above, before they're saved) and a re-probe whenever the tab opens.
    (function () {
      const wrap = settingsModal.querySelector(".relay-conn");
      if (!wrap) return;
      const pill = wrap.querySelector("[data-relay-pill]");
      const detail = wrap.querySelector("[data-relay-detail]");
      const btn = wrap.querySelector("[data-relay-test]");
      const testUrl = wrap.dataset.relayTestUrl;
      const relayForm = settingsModal.querySelector('form[action$="/settings/email-save"]');

      function setPill(state, label) {
        pill.className = "backup-status-pill " + (
          state === "ok" ? "backup-status-ok" :
          state === "fail" ? "backup-status-failed" :
          state === "checking" ? "backup-status-running" :
          "backup-status-never_run");
        pill.textContent = label;
      }
      function setDetail(msg, isFail) {
        if (msg) {
          detail.textContent = msg;
          detail.hidden = false;
          detail.classList.toggle("relay-conn-fail", !!isFail);
        } else {
          detail.hidden = true;
          detail.textContent = "";
          detail.classList.remove("relay-conn-fail");
        }
      }

      // POST the relay form (relay_url + relay_api_key, falling back to the
      // stored key when the write-only field is blank) to /settings/relay-test
      // and reflect the result in the pill. `silent` keeps the prior detail
      // text visible while a background re-probe is in flight.
      async function runTest(opts) {
        opts = opts || {};
        setPill("checking", "Checking…");
        if (!opts.silent) setDetail("", false);
        if (btn) btn.disabled = true;
        try {
          const fd = relayForm ? new FormData(relayForm) : new FormData();
          const r = await fetch(testUrl, {
            method: "POST", body: fd,
            headers: { "X-Requested-With": "fetch" },
            credentials: "same-origin",
          });
          if (!r.ok) throw new Error("HTTP " + r.status);
          const data = await r.json();
          if (data.ok) {
            setPill("ok", "Connected");
            setDetail(data.message || "", false);
          } else {
            setPill("fail", "Not connected");
            setDetail(data.message || "Connection failed.", true);
          }
        } catch (err) {
          setPill("fail", "Not connected");
          setDetail("Couldn't run the test: " + err.message, true);
        } finally {
          if (btn) btn.disabled = false;
        }
      }

      if (btn) btn.addEventListener("click", () => runTest());

      // Called by the tab-activate hook. Only re-probes when relay mode is
      // the active transport and credentials are stored — otherwise the pill
      // (hidden in SMTP mode, or meaningless with no creds) is left as-is.
      wrap._relayRefresh = function () {
        const sel = document.getElementById("mailTransportSelect");
        const relayActive = !sel || sel.value === "relay";
        if (relayActive && wrap.dataset.relayConfigured === "1") runTest({ silent: true });
      };
    })();

    // The public websites turn each other off. Once one
    // is saved as on, its row takes the access picker they share and the
    // other's switch goes off. Returns whether the other one was on.
    function websiteTurnedOn(f) {
      const mine = f.querySelector("[data-site-switch]:checked");
      if (!mine) return false;
      f.before(settingsModal.querySelector('.module-role-form [value="frontend_module"]').form);
      const other = Array.from(settingsModal.querySelectorAll("[data-site-switch]:checked")).find(x => x !== mine);
      if (other) other.checked = false;
      return !!other;
    }

    // Text that names a screen of the website: the one for the website that
    // is on, or the one for neither.
    settingsModal.addEventListener("settings:saved", e => {
      const mine = e.target.querySelector("[data-site-switch]");
      if (!mine) return;
      const kind = mine.checked ? e.target.elements.kind.value : "";
      settingsModal.querySelectorAll("[data-for-website]").forEach(x => { x.hidden = x.dataset.forWebsite !== kind; });
    });

    settingsModal.querySelectorAll("form").forEach(f => {
      if (f.closest(".settings-frame")) return;
      if (f.dataset.noAjax === "1") return;
      f.addEventListener("submit", async e => {
        e.preventDefault();
        const btn = f.querySelector('button[type="submit"], button:not([type])');
        const orig = btn ? btn.textContent : null;
        // Test buttons (e.g. Send Test on Email) hijack the verb so the
        // disabled-state text reads "Sending…" instead of "Saving…" — a
        // misleading label was a major part of the original bug report.
        const isTestForm = f.matches("[data-email-test-form]");
        const busyLabel = isTestForm ? "Sending…" : "Saving…";
        if (btn){ btn.disabled = true; btn.textContent = busyLabel; }
        try {
          // For the email-test form: if the SMTP settings form sitting
          // above it is dirty (admin typed new SMTP host/port/etc. but
          // hasn't clicked the yellow Save bar yet), persist that first
          // so the test runs against the values the admin just typed
          // rather than stale DB state. Without this the test can
          // succeed-or-fail based on settings the admin hasn't saved.
          if (isTestForm) {
            const smtpForm = settingsModal.querySelector(
              'form[action$="/settings/email-save"]'
            );
            if (smtpForm && sbDirty.has(smtpForm)) {
              await submitSettingsForm(smtpForm);
              sbDirty.delete(smtpForm);
              sbShow();
            }
          }
          const data = await submitSettingsForm(f);
          // A module turned off (or one website switched for the other):
          // its pages are gone, so the page behind
          // Settings becomes the Dashboard, which is always on (fetched
          // afresh if it is already there, so its widgets follow).
          // Settings stays open.
          // Otherwise, if the endpoint returned JSON with a `message`,
          // surface it verbatim. ``ok: false`` is treated as a soft
          // error and shown via the danger toast even though the HTTP
          // status is 200 — matches the pattern used by email-test,
          // where an SMTP failure isn't an HTTP failure.
          const moduleOff = f.matches(".special-page-toggle-form") &&
            (websiteTurnedOn(f) || !f.querySelector('input[type="checkbox"]:checked'));
          if (moduleOff || (data && data.pageGone)) {
            showSettingsToast("Saved");
            swapPage("/tspro/").catch(() => { window.location.href = "/tspro/"; });
          } else if (data && typeof data.message === "string") {
            showSettingsToast(data.message, data.ok === false ? "danger" : "success");
          } else {
            showSettingsToast(isTestForm ? "Test sent" : "Saved");
          }
          // Saved from a dialog: back to the section it opened from.
          const dlg = f.closest(".modal");
          if (dlg && dlg !== settingsModal && !(data && data.pageGone)) {
            if (/-new-/.test(dlg.id)) f.reset();
            if (dlg.classList.contains("open")) closeModal(dlg);
          }
          // A module turned on: this page stays; the pinned buttons
          // (Web, View) follow.
          if (f.matches(".special-page-toggle-form") && !moduleOff && !(data && data.pageGone)) {
            fetchPage(window.location.href).then(({ doc }) => swapPinned(doc)).catch(() => {});
          }
        } catch (err) {
          showSettingsToast(
            (isTestForm ? "Test failed: " : "Save failed: ") + err.message,
            "danger"
          );
        } finally {
          if (btn){ btn.disabled = false; btn.textContent = orig; }
        }
      });
    });

    // Rewire any element that does `this.form.submit()` on change — that
    // bypasses the submit event so our AJAX handler never sees it (the
    // modal would close on the resulting full-page redirect). Replace
    // with requestSubmit() which DOES fire the event. Covers both
    // checkboxes (toggles) and selects (the per-module role picker).
    settingsModal.querySelectorAll(
      'input[onchange*="this.form.submit()"], select[onchange*="this.form.submit()"]'
    ).forEach(el => {
      el.setAttribute(
        "onchange",
        el.getAttribute("onchange").replace("this.form.submit()", "this.form.requestSubmit()")
      );
    });

    // Live sidebar refresh — forms tagged with data-refresh-sidebar
    // (module toggles, role pickers, and the sidebar-order form) trigger
    // a fetch of the rendered nav fragment after a successful save and
    // swap it into the live sidebar. The Sidebar tab's manual reorder
    // list is also swapped so its Main/Admin partitioning mirrors the
    // current role-based section placement. No reload, modal stays open.
    let _sidebarRefreshing = false;
    settingsModal.addEventListener("settings:saved", e => {
      const f = e.target;
      if (!f || !(f instanceof HTMLFormElement)) return;
      if (f.dataset.refreshSidebar !== "1") return;
      if (_sidebarRefreshing) return;
      _sidebarRefreshing = true;
      // Skip refreshing the manual section if THIS form IS the
      // sidebar-order form — replacing the very form the admin just
      // submitted would obliterate any in-flight UI state. The role-
      // based section placement still applies on the next load.
      const refreshManual = f.id !== "sidebar-order-form";
      Promise.all([
        fetch("/tspro/_sidebar/nav", {
          credentials: "same-origin",
          headers: { "X-Requested-With": "fetch" },
        }).then(r => r.ok ? r.text() : Promise.reject(r))
          .then(html => {
            const nav = document.getElementById("sidebar-nav");
            const scroller = document.getElementById("sidebar-scroll") || nav;
            // Replacing the nav's content can move the sidebar's
            // scroll — keep the admin's place across the refresh (see
            // initSidebarScrollMemory).
            const keepScroll = scroller ? scroller.scrollTop : 0;
            if (nav) nav.innerHTML = html;
            applySidebarSectionState();
            if (scroller) {
              const max = scroller.scrollHeight - scroller.clientHeight;
              if (max > 0) scroller.scrollTop = Math.min(keepScroll, max);
            }
          }),
        refreshManual ? fetch("/tspro/_sidebar/order-manual", {
          credentials: "same-origin",
          headers: { "X-Requested-With": "fetch" },
        }).then(r => r.ok ? r.text() : null)
          .then(html => {
            if (!html) return;
            const wrap = document.querySelector("[data-sidebar-manual]");
            if (wrap) wrap.innerHTML = html;
          }) : Promise.resolve(),
      ]).catch(() => {}).finally(() => { _sidebarRefreshing = false; });
    });

    // ── Settings save bar ────────────────────────────────────────────
    // One yellow bar pinned to the bottom-left of the modal panel that
    // batches saves across every tracked top-level form. Shows when any
    // tracked form becomes dirty; click commits each dirty form via the
    // shared AJAX path. Per-form save buttons are hidden so the bar is
    // the canonical commit affordance — auto-submit toggles (modules
    // pane, role pickers) keep their existing on-change behavior since
    // they never had a save button to replace.
    //
    // sbDirty / sbBar / sbShow are declared at the settings-modal scope
    // so the per-form submit handler above (which runs for the email
    // Send Test button) can peek into the dirty set and auto-save the
    // SMTP form before issuing the test request.
    const sbBar = document.getElementById("settings-save-bar");
    const sbBtn = document.getElementById("settings-save-bar-btn");
    const sbMsg = sbBar && sbBar.querySelector(".fe-save-bar-msg");
    const sbDirty = new Set();
    const sbStates = new Map(); // form -> what form-state.js knows of it
    let sbSaving = false;
    // Panes that are pages of their own (Users, Global, in iframes)
    // report unsaved changes here through window.tspSettingsHost, with
    // the function that saves them: "<pane>:<key>" → save().
    const sbPanes = new Map();
    const sbCount = () => sbDirty.size + sbPanes.size;
    function sbHide() {
      if (sbBar) { sbBar.hidden = true; sbBar.classList.remove("is-leaving"); }
    }
    function sbShow() {
      if (!sbBar || !sbMsg || !sbBtn) return;
      if (!sbCount()) { sbHide(); return; }
      sbBar.hidden = false;
      sbBar.classList.remove("is-leaving");
      sbMsg.textContent = sbCount() > 1
        ? "Unsaved changes (" + sbCount() + " sections)"
        : "Unsaved changes";
      sbBtn.disabled = false;
      sbBtn.textContent = "Save";
    }
    // The bar is the foot of the section list; on a phone, where the
    // list and the open pane are separate screens, it moves to the pane.
    if (sbBar && window.matchMedia) {
      const phone = window.matchMedia("(max-width: 720px)");
      const nav = settingsModal.querySelector(".settings-nav");
      const main = settingsModal.querySelector(".settings-main");
      const place = () => { const to = phone.matches ? main : nav; if (to && sbBar.parentElement !== to) to.appendChild(sbBar); };
      place();
      if (phone.addEventListener) phone.addEventListener("change", place);
    }
    window.tspSettingsHost = {
      dirty(pane, key, on, save) {
        const id = pane + ":" + key;
        if (on) sbPanes.set(id, save); else sbPanes.delete(id);
        sbShow();
      },
    };
    if (sbBar && sbBtn) {

      function sbTrackable(form) {
        if (form.closest(".settings-frame")) return false;
        // A dialog's form (a page slid in over the section) keeps its
        // own button.
        if (form.closest(".modal") !== settingsModal) return false;
        if (form.dataset.noAjax === "1") return false;
        if (form.dataset.savebarSkip === "1") return false;
        if (form.querySelector('[onchange*="this.form."]')) return false;
        // Require an explicit primary save button — that's what the bar
        // replaces. Forms without one (e.g. the "Send Test" email action
        // which uses `.btn`, not `.btn-primary`) keep their own button.
        return !!form.querySelector("button.btn-primary");
      }

      function sbHideAfterSave() {
        sbMsg.textContent = "Saved";
        sbBar.classList.add("is-leaving");
        setTimeout(() => {
          sbBar.style.width = "";  // release the locked width set on click
          // One edited again while it was being saved stays.
          for (const f of [...sbDirty]) if (!sbStates.get(f).differs()) sbDirty.delete(f);
          if (!sbCount()) sbHide(); else sbShow();
        }, 320);
      }

      settingsModal.querySelectorAll("form").forEach(f => {
        if (!sbTrackable(f)) return;
        // Hide the form's primary save button (and its wrapper, if any)
        // so the bar becomes the only commit path. Wrappers handled:
        // .form-actions (most forms), .branding-save-row (logo form).
        // Bare buttons (e.g. inside .sidebar-order-head) hide themselves.
        f.querySelectorAll("button.btn-primary").forEach(b => {
          const wrap = b.closest(".form-actions, .branding-save-row");
          (wrap || b).classList.add("savebar-hidden");
        });
        const state = window.tspAdmin.trackForm(f);
        sbStates.set(f, state);
        const onChange = event => {
          const edited = state.edited(event);
          if (edited) sbDirty.add(f);
          if (sbSaving) return;
          if (!edited) sbDirty.delete(f);
          sbShow();
        };
        f.addEventListener("input", onChange);
        f.addEventListener("change", onChange);
      });

      sbBtn.addEventListener("click", async () => {
        if (!sbCount()) { sbHide(); return; }
        // Pin the bar's current pixel width before changing the message
        // so it doesn't shrink leftward as text moves "Unsaved changes
        // (N sections)" → "Saving…" → "Saved". Width is released in
        // sbHideAfterSave so the next dirty cycle re-measures.
        sbBar.style.width = sbBar.offsetWidth + "px";
        sbSaving = sbBtn.disabled = true;
        sbBtn.textContent = "Saving…";
        sbMsg.textContent = "Saving…";
        const forms = [...sbDirty];
        const panes = [...sbPanes.entries()];
        const failures = [];
        for (const f of forms) {
          try { await submitSettingsForm(f); }
          catch (err) { failures.push(err); }
        }
        // Each pane saves its own changes in the background; one that
        // saves drops out of the list (it reports again if edited).
        for (const [id, save] of panes) {
          try { await save(); sbPanes.delete(id); }
          catch (err) { failures.push(err); }
        }
        sbSaving = false;
        if (!failures.length) {
          sbHideAfterSave();
        } else {
          sbBtn.disabled = false;
          sbBtn.textContent = "Save";
          sbMsg.textContent = failures.length === 1
            ? "Save failed — try again"
            : "Some changes failed — try again";
        }
      });
    }
  }
})();

// SPDX-License-Identifier: AGPL-3.0-or-later
// Web Frontend admin screens: collapsible cards, the template picker's
// highlight, and the save bar with its place beside an open dialog.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
// ── COLLAPSIBLE CARDS (Web Frontend admin) ─────────────────────────────────
// Adds a chevron toggle to every .card inside .fe-admin-main. Clicking the
// chevron OR anywhere on the .card-head (excluding nested buttons / links /
// inputs) toggles the .is-collapsed class. State is remembered per-page in
// localStorage so cards stay collapsed across reloads.
(function feCollapsibleCards() {
  const main = document.querySelector(".fe-admin-main");
  if (!main) return;
  // Page-level opt-out: a [data-no-collapse] main column keeps every card
  // permanently expanded (no chevron, no click-to-collapse) — e.g. the
  // custom-form edit page, where collapsing the settings/fields cards just
  // gets in the way of building the form.
  if (main.hasAttribute("data-no-collapse")) return;

  const STORAGE_KEY = "fe-card-collapse:" + window.location.pathname;
  let stored = {};
  try { stored = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}"); } catch (_) {}

  // Each card needs a stable id so we can persist its state across reloads.
  // Use the heading text as the key; it's stable per-page.
  function cardKey(card) {
    const h = card.querySelector(".card-head h2");
    return h ? h.textContent.trim() : null;
  }
  function persist() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(stored)); } catch (_) {}
  }

  // Lucide chevron-up SVG paths; matches the rest of the icon set.
  const CHEVRON_SVG =
    '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" ' +
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<path d="m18 15-6-6-6 6"/></svg>';

  function decorate(card) {
    if (card.__feCollapseInit) return;
    // Explicit opt-out — cards carrying ``data-no-collapse`` are
    // never made collapsible (e.g. the Templates page's "Reusable
    // templates" intro card, which is pure legend copy that should
    // always read in full).
    if (card.hasAttribute("data-no-collapse")) {
      card.__feCollapseInit = true;
      card.classList.remove("is-collapsed");
      return;
    }
    // Cards rendered inside a modal panel (homepage / footer block-edit
    // popups) shouldn't be collapsible — the modal IS the disclosure;
    // a nested expand/collapse layer just gets in the user's way and
    // can rehydrate as collapsed from stale localStorage state.
    if (card.closest(".modal")) {
      card.__feCollapseInit = true;
      card.classList.remove("is-collapsed");
      return;
    }
    card.__feCollapseInit = true;
    const head = card.querySelector(".card-head");
    if (!head) return;

    // Inject the chevron toggle button at the end of card-head.
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "fe-card-toggle";
    btn.setAttribute("aria-label", "Toggle section");
    btn.innerHTML = CHEVRON_SVG;
    head.appendChild(btn);

    // Restore persisted state.
    const key = cardKey(card);
    if (key && stored[key]) card.classList.add("is-collapsed");
    btn.setAttribute("aria-expanded", card.classList.contains("is-collapsed") ? "false" : "true");

    function toggle() {
      card.classList.toggle("is-collapsed");
      const isCollapsed = card.classList.contains("is-collapsed");
      btn.setAttribute("aria-expanded", isCollapsed ? "false" : "true");
      const k = cardKey(card);
      if (k) {
        if (isCollapsed) stored[k] = 1; else delete stored[k];
        persist();
      }
    }

    // Click handler bound to the card itself so the entire card surface is
    // clickable when collapsed. When expanded the click zone extends from
    // the top of the card down through the heading's bottom edge — the
    // strip of padding above the heading is included so the title row
    // doesn't have a dead zone above it. Clicks inside the body still
    // interact with form fields normally instead of collapsing the card.
    card.addEventListener("click", (e) => {
      const interactive = e.target.closest(
        "button, a, input, select, textarea, label, .row-actions, [data-page-block-id], [data-open-modal]");
      if (interactive && interactive !== btn) return;
      const isCollapsed = card.classList.contains("is-collapsed");
      if (isCollapsed) { toggle(); return; }
      // Expanded: only toggle if the click is at or above the heading's
      // bottom edge (i.e. inside the head row OR in the card padding
      // above it).
      const headRect = head.getBoundingClientRect();
      if (e.clientY <= headRect.bottom) toggle();
    });
  }

  main.querySelectorAll(".card").forEach(decorate);

  // Pick up cards added later (modal-rendered, fetch-injected, etc).
  const mo = new MutationObserver(records => {
    for (const r of records) {
      r.addedNodes.forEach(n => {
        if (n.nodeType !== 1) return;
        if (n.classList && n.classList.contains("card")) decorate(n);
        n.querySelectorAll && n.querySelectorAll(".card").forEach(decorate);
      });
    }
  });
  mo.observe(main, { childList: true, subtree: true });
})();

// ── TEMPLATE-PICKER LIVE HIGHLIGHT ─────────────────────────────────────────
// When the user picks a different template radio inside a .template-library
// -grid the visual .active class needs to follow so they can confirm which
// card will be submitted. Server only marks the originally-active one.
(function () {
  document.addEventListener("change", (e) => {
    const inp = e.target;
    if (!inp || inp.type !== "radio") return;
    const grid = inp.closest(".template-library-grid");
    if (!grid) return;
    const newCard = inp.closest(".template-card");
    grid.querySelectorAll(".template-card.active").forEach(c => c.classList.remove("active"));
    if (newCard) newCard.classList.add("active");
  });
})();

// ── FRONTEND-ADMIN SAVE BAR ────────────────────────────────────────────────
// One yellow bar pinned to the sidebar that batches saves across every
// tracked form on the page. Show + bounce when anything becomes dirty;
// click to POST every dirty form sequentially, then reload so the freshly
// rendered admin sees its own values.
(function feSaveBar(){
  const bar = document.getElementById('fe-save-bar');
  const main = document.querySelector('.fe-admin-main');
  if (!bar || !main) return;
  const btn = document.getElementById('fe-save-bar-btn');
  const msg = bar.querySelector('.fe-save-bar-msg');
  const dirty = new Set();

  document.body.classList.add('has-fe-save-bar');

  function show() {
    bar.hidden = false;
    msg.textContent = dirty.size > 1
      ? 'Unsaved changes (' + dirty.size + ' sections)'
      : 'Unsaved changes';
  }
  function hide() {
    bar.hidden = true;
    dirty.clear();
  }

  function trackable(form) {
    if (!form.method || form.method.toLowerCase() !== 'post') return false;
    if (form.matches('[data-fe-skip-save-bar]')) return false;
    // Modal forms opt-in via [data-fe-savebar]. Most modals carry
    // their own Save/Cancel chrome and shouldn't fight the global
    // yellow bar — but a few (e.g. the homepage hero modal) are tall,
    // setting-dense, and rely on the global bar so the visitor isn't
    // forced to scroll to the bottom for the Save button.
    if (form.closest('.modal') && !form.matches('[data-fe-savebar]')) return false;
    // Skip the dashboard's auto-submitting toggle (clicking it navigates the
    // page itself; nothing for us to track).
    if (form.matches('[data-fe-auto-submit]')) return false;
    return true;
  }

  function instrument(form) {
    if (form.__feSaveBound) return;
    form.__feSaveBound = true;
    const onChange = () => { dirty.add(form); show(); };
    form.addEventListener('input', onChange);
    form.addEventListener('change', onChange);
    // Adding or removing form fields inside the form (clicking × on a
    // row, "+ Add column", "+ Add link", etc.) is a meaningful "unsaved
    // change" too — but those interactions only fire `click` events,
    // which the form's input/change listeners never see. A MutationObserver
    // on the form's subtree catches childList changes that add or remove
    // anything containing `input`/`select`/`textarea` and treats them as
    // a dirty event. Filtered to field-bearing mutations so style/class
    // toggles + transient JS chrome don't flap the bar.
    if (window.MutationObserver) {
      const mo = new MutationObserver(records => {
        for (const r of records) {
          for (const n of r.addedNodes) {
            if (n.nodeType === 1 &&
                (n.matches && n.matches('input, select, textarea') ||
                 n.querySelector && n.querySelector('input, select, textarea'))) {
              onChange(); return;
            }
          }
          for (const n of r.removedNodes) {
            if (n.nodeType === 1 &&
                (n.matches && n.matches('input, select, textarea') ||
                 n.querySelector && n.querySelector('input, select, textarea'))) {
              onChange(); return;
            }
          }
        }
      });
      mo.observe(form, { childList: true, subtree: true });
    }
  }
  main.querySelectorAll('form').forEach(f => { if (trackable(f)) instrument(f); });

  // Opt-in: a form marked [data-fe-savebar-force] surfaces the save bar on
  // load, before any edit — e.g. a freshly-created form stub the operator
  // should be able to save straight away. We seed it into the dirty set so
  // the Save click actually POSTs it (an empty dirty set would just hide).
  main.querySelectorAll('form[data-fe-savebar-force]').forEach(f => {
    if (trackable(f)) { dirty.add(f); show(); }
  });

  // Some forms are spliced in later (e.g. mega menu blocks via fetch); pick
  // them up via a MutationObserver so they participate too.
  const mo = new MutationObserver(records => {
    for (const r of records) {
      r.addedNodes.forEach(n => {
        if (n.nodeType !== 1) return;
        if (n.tagName === 'FORM' && trackable(n)) instrument(n);
        n.querySelectorAll && n.querySelectorAll('form').forEach(f => {
          if (trackable(f)) instrument(f);
        });
      });
    }
  });
  mo.observe(main, { childList: true, subtree: true });

  btn && btn.addEventListener('click', async () => {
    if (!dirty.size) { hide(); return; }
    btn.disabled = true;
    const origLabel = btn.textContent;
    btn.textContent = 'Saving…';
    const forms = [...dirty];
    // When every dirty form lives inside a modal we skip the post-save
    // reload — the visitor opened the modal to edit one block and would
    // be jarred by it disappearing on save. Bar just animates out and
    // the modal stays in front, so they can keep tweaking and re-save.
    // Also stay open when ANY modal is currently visible — the page
    // builder's Edit-layout modal re-dispatches its block-editor inputs
    // onto the outer page form (so the form itself looks "non-modal"
    // even though the visitor is actively working inside a modal panel).
    // The page builder stays open too: it is a layer over the screen.
    const stayOpen = forms.every(f => f.closest('.modal')) ||
                     !!document.querySelector('.modal.open') ||
                     document.body.classList.contains('pb-on');
    try {
      for (const f of forms) {
        const fd = new FormData(f);
        const r = await fetch(f.action || window.location.href, {
          method: 'POST',
          credentials: 'same-origin',
          body: fd,
        });
        if (!r.ok) throw new Error('save failed: ' + r.status);
      }
      msg.textContent = 'Saved';
      if (stayOpen) {
        // Drop the dirty set + reset the bar's chrome BEFORE the
        // animation runs so the next field change immediately re-arms
        // the bar (rather than the user finding themselves stuck on
        // "Saved" with the button disabled).
        dirty.clear();
        const finish = () => {
          bar.hidden = true;
          bar.classList.remove('is-leaving');
          msg.textContent = 'Unsaved changes';
          btn.disabled = false;
          btn.textContent = origLabel;
        };
        bar.addEventListener('animationend', finish, { once: true });
        bar.classList.add('is-leaving');
        // Safety net for reduced-motion / hidden-tab cases where
        // animationend never fires.
        setTimeout(finish, 360);
      } else {
        // Non-modal forms reload so server-normalised values (clamps,
        // sanitisation, redirects) flow back into the rendered fields.
        const reload = () => window.location.reload();
        bar.addEventListener('animationend', reload, { once: true });
        bar.classList.add('is-leaving');
        setTimeout(reload, 360);
      }
    } catch (_) {
      btn.disabled = false;
      btn.textContent = origLabel;
      msg.textContent = 'Save failed — try again';
    }
  });
})();

// ── SAVE BAR ⇄ OPEN MODAL DOCKING ──────────────────────────────────────────
// The frontend admin's yellow bar is fixed to the subnav column, which is
// exactly where you're NOT looking while a block-editor modal is open —
// and it sits behind the backdrop blur besides. While a modal is open
// and the bar is showing, pin it to the modal panel's lower-left corner
// instead. Coordinates are written inline from the panel's rect (rather
// than reparenting the bar into the modal) so the feSaveBar handler,
// the is-leaving animation, and the `hidden` toggling all keep working
// on the same element. Re-placed on: modal open/close, bar show/hide,
// window resize, and the panel changing size as its content loads.
(function feSaveBarModalDock(){
  const bar = document.getElementById('fe-save-bar') || document.getElementById('footer-save-bar');
  if (!bar) return;
  const PAD = 16;
  let ro = null, watched = null;

  // Modals that carry their own Done/Cancel footer AND sit on top of a
  // modal that owns the save (the dynbg picker opens from the hero /
  // block modal, and its Done hands the config back to that modal's
  // form). Showing the yellow bar there offers a second, redundant
  // save affordance for a dialog the visitor hasn't finished with, so
  // the bar is suppressed for as long as one is on top.
  const SUPPRESS_IN = '#dynbg-picker-modal';
  function topModal(){
    const open = document.querySelectorAll('.modal.open');
    // Last opened wins — pickers (icon / media) open on top of block modals.
    return open[open.length - 1] || null;
  }
  function openPanel(){
    const m = topModal();
    return m ? m.querySelector('.modal-panel') : null;
  }
  function suppressed(){
    const m = topModal();
    return !!(m && m.matches(SUPPRESS_IN));
  }
  function watch(panel){
    if (watched === panel) return;
    if (ro) { ro.disconnect(); ro = null; }
    if (watched) watched.removeEventListener('transitionend', place);
    watched = panel;
    if (!panel) return;
    if (window.ResizeObserver) {
      ro = new ResizeObserver(place);
      ro.observe(panel);
    }
    // The panel slides in on a transform transition when the modal
    // opens; a rect read mid-slide lands the bar a few px low. Neither
    // observer sees a transform settle, so re-place on transitionend
    // (with a timer fallback for reduced-motion / no-transition cases).
    panel.addEventListener('transitionend', place);
    setTimeout(place, 260);
  }
  function undock(){
    watch(null);
    if (!bar.classList.contains('is-in-modal')) return;
    bar.classList.remove('is-in-modal');
    bar.style.left = '';
    bar.style.bottom = '';
  }
  function place(){
    // Hide (don't clear) the bar while a self-saving picker is on top;
    // the dirty state is preserved, so it reappears intact on close.
    const hide = suppressed();
    if (bar.classList.contains('is-suppressed') !== hide) {
      bar.classList.toggle('is-suppressed', hide);
    }
    if (hide) { undock(); return; }
    const panel = openPanel();
    if (!panel || bar.hidden) { undock(); return; }
    const r = panel.getBoundingClientRect();
    if (!r.width) { undock(); return; }
    watch(panel);
    // Only write when something actually changes. classList.add() of a
    // token that's already present still rewrites the attribute — and
    // that fires a mutation record — so an unconditional add here would
    // re-trigger the observer below in a microtask loop and hang the
    // page.
    if (!bar.classList.contains('is-in-modal')) bar.classList.add('is-in-modal');
    const left = Math.round(r.left + PAD) + 'px';
    const bottom = Math.round(window.innerHeight - r.bottom + PAD) + 'px';
    if (bar.style.left !== left) bar.style.left = left;
    if (bar.style.bottom !== bottom) bar.style.bottom = bottom;
  }

  // Modal open/close is a class flip on the .modal; bar show/hide is the
  // `hidden` attribute (plus is-leaving). One observer covers both.
  const mo = new MutationObserver(records => {
    for (const rec of records) {
      const t = rec.target;
      if (t === bar || (t.classList && t.classList.contains('modal'))) { place(); return; }
    }
  });
  mo.observe(document.body, { attributes: true, subtree: true,
                              attributeFilter: ['class', 'hidden'] });
  window.addEventListener('resize', place);
  place();
})();

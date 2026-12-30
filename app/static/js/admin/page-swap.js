// SPDX-License-Identifier: AGPL-3.0-or-later
// Dialogs and the page swap: opening and closing .modal dialogs, the page
// setups that run again on new content (tspOnEachPage) and replacing the
// page without a reload (tspSwapPage).
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
(function () {
  // Modal open/close
  function openModal(id, srcOverride, titleOverride) {
    const m = document.getElementById(id);
    if (!m) return;
    m.classList.add("open");
    m.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
    // Lazy-load any iframe inside the modal whose source we can
    // resolve. `srcOverride` (from the trigger's `data-modal-src`)
    // wins; otherwise we fall back to the iframe's `data-src`. Any
    // iframe with no resolvable target stays untouched. This lets the
    // same modal be repointed at different URLs by different triggers
    // — e.g. + New story vs. per-row Edit on the stories list.
    m.querySelectorAll("iframe").forEach(f => {
      const target = srcOverride || f.dataset.src;
      if (!target) return;
      if (!f.src || f.src === "about:blank" || f.src === window.location.href || (srcOverride && f.src !== target)) {
        f.src = target;
      }
    });
    // Optional dynamic title — used by triggers that share a modal but
    // need a different head label (e.g. "New story" vs. "Edit story").
    if (titleOverride) {
      const head = m.querySelector(".modal-head h2");
      if (head) head.textContent = titleOverride;
    }
  }
  function closeModal(m) {
    m.classList.remove("open");
    m.setAttribute("aria-hidden", "true");
    document.body.style.overflow = "";
    // When the closed modal hosts a lazy-loaded iframe, blank it out so
    // the next open starts a clean wizard / form session — otherwise
    // the iframe would resume on whatever step it last landed on.
    // Match by id, not by [data-src].
    m.querySelectorAll("iframe").forEach(f => {
      if (f.id === "wp-import-frame"
          || f.id === "backup-wizard-frame" || f.id === "backups-frame"
          || f.id === "ts-import-frame") {
        f.src = "about:blank";
      }
    });
  }
  // Page setup that must run again when the page behind an open modal is
  // replaced (tspSwapPage, below): each runs once now and again on the
  // new content. Bindings mark their element so none is bound twice.
  const pageSetups = [];
  function onEachPage(fn) { pageSetups.push(fn); fn(); }
  window.tspRunPageSetups = () => pageSetups.forEach(fn => {
    try { fn(); } catch (err) { console.error(err); }
  });
  window.tspOnEachPage = onEachPage;

  // Replace the page with another without reloading (window.tspSwapPage):
  // the page behind Settings when a module is turned off, links in a
  // [data-swap-nav] (Watchtower's sections) and links marked data-swap
  // (the File Browser's files). It swaps the heading, its actions,
  // messages and content (in an embedded page, all of it), the
  // sidebar's pinned buttons, the tab title and the address. The page's admin-script setups then run again
  // (tspRunPageSetups). Scripts inside the new content are not run, so
  // this suits pages whose behavior lives in the admin script, as the Dashboard's
  // does.
  function swapParts(doc, sels) {
    sels.forEach(sel => {
      const now = document.querySelector(sel), next = doc.querySelector(sel);
      if (now && next) now.replaceWith(document.importNode(next, true));
    });
  }
  // The sidebar's tool dock and Dashboard row follow the modules that
  // are on and which page is open.
  function swapPinned(doc) {
    swapParts(doc, [".sidebar > .side-dock", ".sidebar .side-top"]);
  }
  async function fetchPage(url) {
    const r = await fetch(url, { credentials: "same-origin" });
    if (!r.ok) throw new Error("HTTP " + r.status);
    return { url: r.url, doc: new DOMParser().parseFromString(await r.text(), "text/html") };
  }
  let swapped = false;
  // A [data-swap-nav] that the new page has too (matched by aria-label)
  // stays the same element: its links and current mark take the new
  // page's, so its sliding highlight moves rather than being redrawn. A
  // data-swap-nav="fresh", whose links differ from page to page (the run
  // book's), is replaced instead.
  function keepNavs(doc) {
    const kept = [];
    document.querySelectorAll('[data-swap-nav=""][aria-label]').forEach(nav => {
      const twin = doc.querySelector('[data-swap-nav][aria-label="' + CSS.escape(nav.getAttribute("aria-label")) + '"]');
      if (!twin) return;
      const mine = nav.querySelectorAll("a[href]"), theirs = twin.querySelectorAll("a[href]");
      if (mine.length !== theirs.length) return;
      mine.forEach((a, i) => {
        a.innerHTML = theirs[i].innerHTML;
        if (theirs[i].hasAttribute("aria-current")) a.setAttribute("aria-current", theirs[i].getAttribute("aria-current"));
        else a.removeAttribute("aria-current");
      });
      const slot = doc.createElement("span");
      slot.setAttribute("data-swap-keep", String(kept.length));
      twin.replaceWith(slot);
      kept.push(nav);
    });
    return kept;
  }
  // A nav's current part, scrolled to the middle of the strip it sits in
  // when that strip scrolls sideways (Watchtower's tabs on a phone).
  function revealCurrent(nav, smooth) {
    const on = nav.querySelector('[aria-current="page"]');
    if (!on) return;
    let strip = on.parentElement;
    while (strip && strip !== nav.parentElement && strip.scrollWidth <= strip.clientWidth) strip = strip.parentElement;
    if (!strip || strip.scrollWidth <= strip.clientWidth) return;
    const s = strip.getBoundingClientRect(), a = on.getBoundingClientRect();
    strip.scrollTo({ left: strip.scrollLeft + (a.left - s.left) - (s.width - a.width) / 2,
                     behavior: smooth ? "smooth" : "auto" });
  }
  async function swapPage(url, opts) {
    const { url: landed, doc } = await fetchPage(url);
    // Moving a kept nav out and back in resets its strip's sideways
    // scroll: note it, to put it back.
    const scrolls = [];
    document.querySelectorAll("[data-swap-nav]").forEach(nav => {
      [nav, ...nav.querySelectorAll("*")].forEach(el => { if (el.scrollLeft) scrolls.push([el, el.scrollLeft]); });
    });
    const kept = keepNavs(doc);
    swapParts(doc, [".topbar > h1", ".topbar > .top-actions",
                    "main.content > .flashes", "main.content > section.page", "main.embed-content"]);
    kept.forEach((nav, i) => {
      const slot = document.querySelector('[data-swap-keep="' + i + '"]');
      if (slot) slot.replaceWith(nav);
    });
    scrolls.forEach(([el, left]) => { if (el.isConnected) el.scrollLeft = left; });
    kept.forEach(nav => revealCurrent(nav, true));
    swapPinned(doc);
    document.title = doc.title;
    document.body.classList.toggle("fe-admin-autohide", doc.body.classList.contains("fe-admin-autohide"));
    document.querySelector(".sidebar")?.classList.remove("open");
    if ((!opts || opts.push !== false) && landed !== location.href) history.pushState(null, "", landed);
    swapped = true;
    (document.scrollingElement || document.documentElement).scrollTop = 0;
    runScripts(document.querySelector("main.content > section.page, main.embed-content"));
    window.tspRunPageSetups();
  }
  // Scripts in swapped-in content don't run on their own: run each
  // inline one, and load each external one this document hasn't yet.
  function runScripts(root) {
    if (!root) return;
    const loaded = new Set(Array.from(document.scripts)
      .filter(sc => sc.src && !root.contains(sc)).map(sc => sc.src));
    root.querySelectorAll("script").forEach(old => {
      if (old.src && loaded.has(old.src)) return;
      const sc = document.createElement("script");
      Array.from(old.attributes).forEach(a => sc.setAttribute(a.name, a.value));
      if (!old.src) sc.textContent = old.textContent;
      old.replaceWith(sc);
    });
  }
  // Back or Forward after a swap: the address changed without its page,
  // so bring in the page it names the same way.
  // Over unsaved edits the address goes back too until that is answered.
  window.addEventListener("popstate", async () => {
    if (!swapped) return;
    const to = location.href, { unsaved, mayLeave, editedAt } = window.tspAdmin;
    const held = unsaved();
    if (held) {
      history.pushState(null, "", editedAt());
      if (!(await mayLeave({ swap: true }))) return;
    }
    swapPage(to, { push: held }).catch(() => window.location.assign(to));
  });
  window.tspSwapPage = swapPage;
  // The link that was used is a new one after the swap: focus stays on it.
  function refocus(a) {
    if (a.isConnected || document.activeElement !== document.body) return;
    const links = [...document.querySelectorAll("[data-swap-nav] a[href]")], same = read => links.find(x => read(x) === read(a));
    // By its words when it leads elsewhere now: a heading that turns the order around.
    (same(x => x.getAttribute("href")) || same(x => x.textContent))?.focus({ preventScroll: true });
  }
  // Links in a [data-swap-nav], and links marked data-swap, load in
  // place: a plain click swaps the page (a nav's clicked part turns
  // current at once); anything else, or a failed fetch, is an ordinary
  // navigation.
  document.addEventListener("click", async e => {
    const a = e.target.closest("[data-swap-nav] a[href], a[data-swap][href]");
    if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    if (a.target && a.target !== "_self") return;
    const url = new URL(a.href, location.href);
    if (url.origin !== location.origin) return;
    e.preventDefault();
    if (url.href === location.href || !(await window.tspAdmin.mayLeave({ swap: true }))) return;
    const nav = a.closest("[data-swap-nav]");
    if (nav) {
      const on = nav.querySelectorAll("[aria-current]"), mark = on.length ? on[0].getAttribute("aria-current") : "page";
      on.forEach(x => x.removeAttribute("aria-current"));
      a.setAttribute("aria-current", mark);
      revealCurrent(nav, true);
    }
    document.documentElement.classList.add("is-live-loading");
    swapPage(url.href).then(() => refocus(a), () => location.assign(url.href))
      .finally(() => document.documentElement.classList.remove("is-live-loading"));
  });

  // The screens of some websites have side panes (side-pane.js), not pop-up
  // dialogs. The dialogs they share with other screens are panes there.
  const SHARED = "main.content .modal, #tsp-confirm, #media-picker-modal, #fe-sync-snapshots-modal, #dynbg-picker-modal, #icon-picker-modal";
  function useDrawers() {
    if (document.querySelector(".fe-subnav[data-drawers]")) document.querySelectorAll(SHARED).forEach(m => m.classList.add("modal--drawer"));
  }
  onEachPage(useDrawers);
  document.addEventListener("DOMContentLoaded", useDrawers); // for those further down than this script
  onEachPage(() => document.querySelectorAll("[data-open-modal]").forEach(el => {
    if (el._tspOpener) return;
    el._tspOpener = true;
    el.addEventListener("click", (e) => {
      // Allow data-settings-tab="<key>" alongside data-open-modal to
      // deep-link a specific tab inside the settings modal — e.g. the
      // dashboard Server widget links to Your Access.
      const targetId = el.dataset.openModal;
      const tab = el.dataset.settingsTab;
      if (tab && targetId === "settings-modal" && el.tagName === "A") {
        e.preventDefault();
      }
      // Optional `data-close-modal="<id>"` companion — the trigger
      // closes a sibling modal before opening the target. Used by the
      // WordPress importer launch button to dismiss the Settings
      // modal so the wizard isn't stacked on top of it.
      const closeId = el.dataset.closeModal;
      if (closeId) {
        const toClose = document.getElementById(closeId);
        if (toClose && toClose.classList.contains("open")) closeModal(toClose);
      }
      openModal(targetId, el.dataset.modalSrc, el.dataset.modalTitle);
      if (tab && targetId === "settings-modal") {
        const modal = document.getElementById("settings-modal");
        const tabBtn = modal && modal.querySelector('.settings-tab[data-tab="' + tab + '"]');
        if (tabBtn) tabBtn.click();
      }
    });
  }));

  Object.assign(window.tspAdmin, {
    openModal, closeModal, onEachPage, swapPinned, fetchPage, swapPage,
  });
})();

// SPDX-License-Identifier: AGPL-3.0-or-later
// Side panes: a dialog with .modal--drawer opens as a column at the right of
// the page. The page moves left to make room (html.has-pane, in
// css/admin/10-sidebar-login-modals.css) and stays usable. A pane opened from
// a pane slides in over it, with a Back button. One opened from the page takes
// the place of what is there.
// Each dialog keeps its own open and close code: this watches its .open class,
// as the Settings pages do (controls.js). In Settings a pane is a
// Settings page, and over a pop-up or the page builder it is a pop-up.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
"use strict";
{
  const { closeModal, onEachPage } = window.tspAdmin;
  const PANE = "modal--drawer";
  const SLIDE_MS = 380; // --sub-ms in css/admin/30-dashboard-settings-pages.css
  const root = document.documentElement;
  const roomy = window.matchMedia("(min-width: 901px)"); // below it a pane covers the page
  const stack = []; // the open panes, the one in view last
  let clicked = null; // what the visitor clicked last
  let guest = null; // closes a page's own pane that is open (makeRoom)

  const isOpen = m => m.classList.contains("open");
  const fromPane = () => stack.some(p => p.contains(clicked));
  const popupsBelow = m => [...document.querySelectorAll(`.modal.open:not(.${PANE})`)].some(p => p !== m);
  /** No page beside it to make room: over a pop-up, or in the page builder. */
  const crowded = m => document.body.classList.contains("pb-on") || popupsBelow(m);
  const titleOf = m => m.querySelector(".modal-head h2")?.textContent.trim() || "";

  // ———— One pane ————

  /** The Back button in a pane's head, made the first time it is needed. */
  function backButton(m) {
    if (m._paneBack) return m._paneBack;
    const back = document.createElement("button");
    back.type = "button";
    back.className = "icon-btn pane-back";
    back.append(document.querySelector("#settings-sub-tpl").content.querySelector(".icon").cloneNode(true));
    back.addEventListener("click", () => closeModal(m));
    m.querySelector(".modal-head")?.prepend(back);
    return (m._paneBack = back);
  }
  /** No slide for what changes now: the next frames are the end state. */
  function still(m) {
    m.classList.add("pane-still");
    requestAnimationFrame(() => requestAnimationFrame(() => m.classList.remove("pane-still")));
  }
  function closeStill(panes) {
    for (const p of panes) { still(p); closeModal(p); }
  }
  /** Keyboard and screen reader go along: into the pane, and back to what
      opened it. */
  function enter(m) {
    const panel = m.querySelector(".modal-panel");
    panel.tabIndex = -1;
    if (isOpen(m) && !m.contains(document.activeElement)) panel.focus({ preventScroll: true });
  }
  function leave(m) {
    const lost = m.contains(document.activeElement) || document.activeElement === document.body;
    if (lost && m._paneOpener?.isConnected) m._paneOpener.focus({ preventScroll: true });
  }

  // ———— All of them ————

  function arrange() {
    const covered = stack.length > 0 && !roomy.matches;
    stack.forEach((m, i) => {
      m.classList.toggle("pane-under", i < stack.length - 1);
      m.querySelector(".modal-panel").setAttribute("aria-modal", String(covered));
    });
    const some = stack.length > 0 || guest !== null;
    if (some !== root.classList.contains("has-pane")) {
      root.classList.toggle("has-pane", some);
      document.querySelector(".sidebar")?.classList.remove("open"); // what the menu button showed
    }
    if (!popupsBelow(null)) document.body.style.overflow = covered ? "hidden" : "";
  }
  /** Room for a pane that a page draws itself. `close` is called when another
      opens. Gives the function to call once it is closed. */
  function makeRoom(close) {
    closeStill(stack.splice(0));
    guest = close;
    arrange();
    return () => {
      if (guest !== close) return;
      guest = null;
      arrange();
    };
  }
  function show(m) {
    guest?.();
    const under = fromPane() ? stack.at(-1) : null;
    if (!under && stack.length) {
      still(m);
      closeStill(stack.splice(0));
    }
    m._paneOpener = clicked;
    m.style.zIndex = under ? String(105 + stack.length) : "";
    m.classList.remove("pane-under");
    const back = backButton(m);
    back.hidden = !under;
    if (under) back.setAttribute("aria-label", `Back to ${titleOf(under)}`);
    stack.push(m);
    setTimeout(enter, 80, m);
  }
  function hide(m) {
    stack.splice(stack.indexOf(m), 1);
    m.classList.remove("pane-under");
    leave(m);
  }

  /** A pane that opens where there is no room beside it is an ordinary
      dialog until it closes. */
  function asDialog(m) {
    m.classList.remove(PANE);
    m._paneAway = true;
  }
  function paneAgain(m) {
    setTimeout(() => {
      if (isOpen(m) || !m._paneAway) return;
      m._paneAway = false;
      still(m);
      m.classList.add(PANE);
    }, SLIDE_MS);
  }

  function sync(m) {
    const at = stack.indexOf(m);
    if (!isOpen(m)) {
      if (at >= 0) hide(m);
      else if (m._paneAway) paneAgain(m);
    } else if (at >= 0) {
      // Filled anew from the page while another pane was over it.
      if (!fromPane()) closeStill(stack.splice(at + 1));
    } else if (m.classList.contains(PANE)) {
      if (crowded(m)) asDialog(m);
      else show(m);
    }
  }

  const watched = new WeakSet();
  const observer = new MutationObserver(records => {
    new Set(records.map(r => r.target)).forEach(sync);
    arrange();
    observer.takeRecords(); // the classes set just now
  });
  function watch() {
    stack.splice(0, stack.length, ...stack.filter(m => m.isConnected));
    document.querySelectorAll(".modal").forEach(m => {
      if (watched.has(m)) return;
      watched.add(m);
      observer.observe(m, { attributes: true, attributeFilter: ["class"] });
      if (isOpen(m)) sync(m);
    });
    arrange();
  }

  if (root.classList.contains("in-settings")) {
    onEachPage(() => document.querySelectorAll(`.${PANE}`).forEach(m => m.classList.remove(PANE)));
  } else {
    onEachPage(watch);
    document.addEventListener("DOMContentLoaded", watch); // for those further down than this script
    roomy.addEventListener("change", arrange);
    document.addEventListener("click", e => {
      if (!e.isTrusted) return;
      clicked = e.target;
      // Close in a pane over another closes both; Back and Cancel, only it.
      const m = e.target.closest(".modal-head [data-close]")?.closest(".modal");
      if (m && m === stack.at(-1)) closeStill(stack.splice(0, stack.length - 1));
    }, true);
    window.tspAdmin.makeRoom = makeRoom;
  }
}

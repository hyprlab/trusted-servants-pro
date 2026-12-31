// SPDX-License-Identifier: AGPL-3.0-or-later
/* The first page after signing in. Its parts fade in and rise into
   place one by one: the sidebar's rows from the top down and, at the same
   time, the page's heading and cards. The sign-in script leaves a mark
   (login_transitions/sign_in.js), base/_first_paint.html turns it into
   html.login-enter, which hides the page until this runs. There is no mark
   where the device asks for less motion, and the page opens as usual. */
"use strict";
{
  const root = document.documentElement;
  const EASE = "cubic-bezier(.22, .61, .36, 1)";
  const RISE = 650;      // how long one part takes, ms
  const LAST = 620;      // the latest a part sets off, ms
  const BLOCKS = ".card, .dash-widget, .flash, .site-alert";
  const SIDEBAR = ".brand, .side-dock, nav a, .sidebar-section-toggle, .sidebar-footer > :not([popover])";

  const onScreen = el => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && r.bottom > 0 && r.right > 0 &&
      r.top < window.innerHeight && r.left < window.innerWidth;
  };

  // The cards of a page however deep they sit, and whatever is beside them.
  // A closed dialog, which lies over the page, takes no turn.
  function parts(box) {
    return [...box.children].flatMap(el => {
      if (getComputedStyle(el).position === "fixed") return [];
      if (el.matches(BLOCKS)) return [el];
      return el.querySelector(BLOCKS) ? parts(el) : [el];
    });
  }

  function inOrder(els) {
    return els.filter(onScreen)
      .map(el => ({ el, row: Math.round(el.getBoundingClientRect().top / 8), left: el.getBoundingClientRect().left }))
      .sort((a, b) => a.row - b.row || a.left - b.left)
      .map(p => p.el);
  }

  // Backwards only: nothing stays on a part once it is in place.
  function rise(els, { from, step, distance }) {
    const gap = Math.min(step, (LAST - from) / Math.max(1, els.length - 1));
    els.forEach((el, i) => el.animate(
      [{ opacity: 0, translate: `0 ${distance}px` }, { opacity: 1, translate: "0 0" }],
      { duration: RISE, delay: from + i * gap, easing: EASE, fill: "backwards" }));
  }

  function enter() {
    const all = (sel, within = document) => [...within.querySelectorAll(sel)];
    const heading = inOrder(all(".topbar > *"));
    const page = all(".content > *:not(.topbar)").flatMap(el => el.matches(BLOCKS) ? [el] : parts(el));
    const sidebar = document.querySelector(".sidebar");
    const rows = sidebar ? inOrder(all(SIDEBAR, sidebar)) : [];
    // The panels they stand on only fade.
    all(".sidebar, .topbar").filter(onScreen).forEach(el => el.animate({ opacity: [0, 1] }, { duration: 420, easing: "ease-out" }));
    rise(rows, { from: 60, step: 40, distance: 18 });
    rise(heading, { from: 120, step: 60, distance: 14 });
    rise(inOrder(page), { from: 240, step: 80, distance: 32 });
    // A part on its way up must not lengthen the page: a scrollbar would flash.
    all(".layout").forEach(el => el.animate({ overflow: ["clip", "clip"] }, LAST + RISE));
    root.classList.remove("login-enter");
  }

  // Not before the page has loaded and the dashboard has packed its cards
  // (admin/dashboard.js): that work would make the parts stutter. A page
  // that loads slowly doesn't keep anyone waiting.
  let waiting = root.classList.contains("login-enter");
  const start = () => requestAnimationFrame(() => requestAnimationFrame(() => {
    if (waiting) enter();
    waiting = false;
  }));
  if (waiting) {
    window.addEventListener("load", start);
    setTimeout(start, 500);
  }
}

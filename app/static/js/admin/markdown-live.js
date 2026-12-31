// SPDX-License-Identifier: AGPL-3.0-or-later
// Loads the Markdown editor (js/md_live/, macro in _md_live.html) once one of
// its fields is on screen: it is large, and Settings, which has two, is on
// every page. The files to load are in data-parts, in order.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
"use strict";
{
  const parts = document.currentScript.dataset.parts.trim().split(/\s+/);
  let loading = null;
  const load = () => loading ??= Promise.all(parts.map(src => new Promise((done, failed) => {
    const script = Object.assign(document.createElement("script"), { src, async: false, onload: done, onerror: failed });
    document.head.append(script);
  })));

  /** Without the editor, its field is one to type Markdown in. */
  const start = box => load().then(() => window.tspMdLive.setup(box)).catch(problem => {
    box.classList.add("is-plain");
    throw problem;
  });
  const seen = new WeakSet();
  const inView = new IntersectionObserver(entries => {
    for (const { target, isIntersecting } of entries) {
      if (!isIntersecting) continue;
      inView.unobserve(target);
      start(target);
    }
  }, { rootMargin: "400px" });
  window.tspOnEachPage(() => {
    for (const box of document.querySelectorAll("[data-md-live]")) {
      if (!seen.has(box)) inView.observe(box);
      seen.add(box);
    }
  });
}

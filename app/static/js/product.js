/* SPDX-License-Identifier: AGPL-3.0-or-later
 * gettspro.com: reveal on scroll, the lightbox, the phone menu, the header
 * that trims as the page scrolls, and the footer's More projects panel. CSS does the
 * drawing; this is only the orchestration, and the page works without it.
 */
(function () {
  "use strict";

  var els = document.querySelectorAll(".pp-reveal, .pp-stagger");
  if (!("IntersectionObserver" in window)) {
    els.forEach(function (el) { el.classList.add("in"); });
  } else {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
      });
    }, { threshold: 0.12, rootMargin: "0px 0px -8% 0px" });
    els.forEach(function (el) { io.observe(el); });
  }
})();

// Lightbox — click any screenshot (.pp-browser img) to enlarge it.
(function () {
  "use strict";
  var imgs = document.querySelectorAll(".pp-browser img");
  if (!imgs.length) return;
  var box = document.createElement("div");
  box.className = "pp-lightbox";
  box.setAttribute("aria-hidden", "true");
  box.innerHTML = '<button class="pp-lightbox-close" type="button" aria-label="Close">×</button><img alt="">';
  document.body.appendChild(box);
  var big = box.querySelector("img");
  function open(src, alt) {
    big.src = src; big.alt = alt || "";
    box.classList.add("open"); box.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
  }
  function close() {
    box.classList.remove("open"); box.setAttribute("aria-hidden", "true");
    document.body.style.overflow = ""; big.removeAttribute("src");
  }
  imgs.forEach(function (im) {
    im.addEventListener("click", function () { open(im.currentSrc || im.src, im.alt); });
  });
  box.addEventListener("click", function (e) {
    if (e.target === box || e.target.classList.contains("pp-lightbox-close")) close();
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && box.classList.contains("open")) close();
  });
})();

// The header trims from 84px to 64px over the first 140px of scroll, as on
// the other Hyprlab sites: --nav-p runs from 0 to 1 (product.css).
(function () {
  "use strict";
  if (!document.querySelector("[data-nav]")) return;
  var root = document.documentElement, ticking = false;
  function set() {
    ticking = false;
    var p = Math.min(Math.max(window.scrollY / 140, 0), 1);
    root.style.setProperty("--nav-p", p.toFixed(3));
  }
  window.addEventListener("scroll", function () {
    if (!ticking) { ticking = true; requestAnimationFrame(set); }
  }, { passive: true });
  set();
})();

// Phone menu: the menu button toggles the links (the "Try the demo" button
// stays in the bar).
(function () {
  "use strict";
  var toggle = document.querySelector("[data-nav-toggle]");
  var menu = document.querySelector("[data-nav-menu]");
  if (!toggle || !menu) return;
  function close() { menu.classList.remove("open"); toggle.setAttribute("aria-expanded", "false"); }
  toggle.addEventListener("click", function (e) {
    e.stopPropagation();
    var open = menu.classList.toggle("open");
    toggle.setAttribute("aria-expanded", open ? "true" : "false");
  });
  // Close after tapping a link.
  menu.addEventListener("click", function (e) { if (e.target.closest("a")) close(); });
  // Close on outside click / Escape.
  document.addEventListener("click", function (e) {
    if (menu.classList.contains("open") && !menu.contains(e.target) && !toggle.contains(e.target)) close();
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") close(); });
})();

// More projects, in the footer: the Hyprlab family sites' own panel of the
// other Hyprlab apps. A mouse opens it by resting on it and closes it by
// leaving; a tap, a click or Enter opens it until a second press, Escape,
// or a press or focus elsewhere. It grows from whichever side of the button
// has room, and the hyprlab.co link takes a row of its own when the two
// don't fit side by side.
(function () {
  "use strict";
  document.querySelectorAll("[data-projects]").forEach(function (box) {
    var toggle = box.querySelector(".projects__toggle");
    var panel = box.querySelector(".projects__panel");
    var timer = null, viaHover = false;
    function isOpen() { return box.classList.contains("is-open"); }
    function set(open, hover) {
      clearTimeout(timer);
      viaHover = open && !!hover;
      if (open === isOpen()) return;
      if (open) {
        box.style.setProperty("--tw", toggle.offsetWidth + "px");
        box.style.setProperty("--th", toggle.offsetHeight + "px");
        var home = box.querySelector(".projects__home");
        if (home) box.style.setProperty("--hw", home.offsetWidth + "px");
        box.style.removeProperty("--pmax");
        box.classList.remove("projects--start", "projects--stacked");
        var r = toggle.getBoundingClientRect();
        var frame = box.closest(".pp-wrap") || document.documentElement;
        var fr = frame.getBoundingClientRect(), cs = getComputedStyle(frame);
        var left = r.right - (fr.left + parseFloat(cs.paddingLeft || 0));
        var right = fr.right - parseFloat(cs.paddingRight || 0) - r.left;
        var want = panel.offsetWidth;
        var start = want > left && (want <= right || right > left);
        box.classList.toggle("projects--start", start);
        var most = Math.max(start ? right : left, r.width);
        box.style.setProperty("--pmax", most + "px");
        var stacked = !!home && toggle.offsetWidth + home.offsetWidth + 28 > most;
        box.classList.toggle("projects--stacked", stacked);
        // As tall as the window has room for below the header; a longer
        // list scrolls inside.
        var bar = document.querySelector("[data-nav]");
        var room = r.bottom - Math.max(0, bar ? bar.getBoundingClientRect().bottom : 0);
        box.style.setProperty("--proom", Math.max(room - r.height * (stacked ? 2 : 1) - 36, 200) + "px");
      }
      box.classList.toggle("is-open", open);
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    }
    box.addEventListener("pointerenter", function (e) {
      if (e.pointerType !== "mouse" || isOpen()) return;
      clearTimeout(timer);
      timer = setTimeout(function () { set(true, true); }, 70);
    });
    box.addEventListener("pointerleave", function (e) {
      if (e.pointerType !== "mouse") return;
      clearTimeout(timer);
      if (isOpen() && viaHover) timer = setTimeout(function () { set(false); }, 240);
    });
    toggle.addEventListener("click", function () {
      if (isOpen() && viaHover) { viaHover = false; return; }
      set(!isOpen());
    });
    document.addEventListener("pointerdown", function (e) {
      if (isOpen() && !box.contains(e.target)) set(false);
    });
    box.addEventListener("focusout", function (e) {
      if (isOpen() && e.relatedTarget && !box.contains(e.relatedTarget)) set(false);
    });
    box.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && isOpen()) { set(false); toggle.focus(); }
    });
  });
})();

/* SPDX-License-Identifier: AGPL-3.0-or-later
 * gettspro.com: reveal on scroll, the stat count-up, the lightbox, the
 * phone menu, and the header that trims as the page scrolls. CSS does the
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

  function countUp(el) {
    var target = parseFloat(el.getAttribute("data-count"));
    var suffix = el.getAttribute("data-suffix") || "";
    if (isNaN(target)) return;
    var start = null, dur = 1100;
    function step(ts) {
      if (start === null) start = ts;
      var p = Math.min((ts - start) / dur, 1);
      var eased = 1 - Math.pow(1 - p, 3);
      el.textContent = Math.round(target * eased) + suffix;
      if (p < 1) requestAnimationFrame(step);
      else el.textContent = target + suffix;
    }
    requestAnimationFrame(step);
  }

  var band = document.querySelector(".pp-band-stat");
  if (band && "IntersectionObserver" in window) {
    var done = false;
    var so = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting && !done) {
          done = true;
          band.querySelectorAll("[data-count]").forEach(countUp);
          so.disconnect();
        }
      });
    }, { threshold: 0.4 });
    so.observe(band);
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

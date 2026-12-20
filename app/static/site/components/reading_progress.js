/* Scroll Progress (Breakdance's BreakdanceScrollProgress, which uses GSAP's
   ScrollTrigger): fills the line or the circle with how far the page has
   been scrolled, or, with Track Progress Of Custom, how far the chosen
   element has passed through the window; shows the percentage when asked. */
(function () {
  "use strict";

  HW.component(".hw-reading-progress", function (el) {
    var circle = el.getAttribute("data-type") === "circle";
    var path = el.querySelector(".hw-scroll-progress__circle-svg path.progress");
    var label = el.querySelector(".hw-scroll-progress__percentage");
    var length = 0;
    if (circle && path && path.getTotalLength) {
      length = path.getTotalLength();
      path.style.strokeDasharray = length + " " + length;
      path.style.strokeDashoffset = HW.builder ? length * 0.65 : length;
    }
    if (HW.builder) { if (label) label.textContent = "35%"; return; }
    var target = null;
    var sel = el.getAttribute("data-selector");
    if (sel) { try { target = document.querySelector(sel); } catch (_) { target = null; } }
    var leftward = el.getAttribute("data-direction") === "left";
    var queued = false;

    function update() {
      queued = false;
      var root = document.documentElement;
      var view = window.innerHeight || root.clientHeight;
      var done;
      if (target) {
        // From the element's top reaching the bottom of the window to its
        // bottom reaching the bottom of the window.
        var r = target.getBoundingClientRect();
        var span = r.height;
        done = span > 0 ? (view - r.top) / span : (r.top < view ? 1 : 0);
      } else {
        var max = root.scrollHeight - view;
        done = max > 0 ? (window.scrollY || root.scrollTop) / max : 0;
      }
      done = Math.max(0, Math.min(1, done));
      var pct = Math.round(done * 100);
      if (circle && path && length) {
        var off = length - done * length;
        path.style.strokeDashoffset = leftward ? -off : off;
      } else {
        el.style.setProperty("--hw-scroll-progress-current", pct + "%");
      }
      if (label) label.textContent = pct + "%";
    }
    function queue() { if (!queued) { queued = true; requestAnimationFrame(update); } }
    window.addEventListener("scroll", queue, { passive: true });
    window.addEventListener("resize", queue);
    update();
  });
})();

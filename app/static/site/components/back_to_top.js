/* Back To Top (Breakdance's BreakdanceBackToTop): scrolls smoothly to the
   top (less Scroll Offset), or to Scroll To Selector's element; shows the
   button half way down or near the bottom when asked, hides it at the top
   with Hide At The Top, and fills the progress ring as the page scrolls. */
(function () {
  "use strict";
  var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  HW.component(".hw-back-to-top", function (el) {
    var button = el.querySelector(".hw-back-to-top__button");
    if (!button) return;
    var root = document.documentElement;
    var tracker = el.querySelector(".hw-back-to-top__progress-svg path.tracker");
    var length = 0;
    if (tracker && tracker.getTotalLength) {
      length = tracker.getTotalLength();
      tracker.style.strokeDasharray = length + " " + length;
      tracker.style.strokeDashoffset = length;
    }
    if (HW.builder) return;
    var show = el.getAttribute("data-show") || "always";

    function target() {
      var offset = parseInt(el.getAttribute("data-offset"), 10) || 0;
      var sel = el.getAttribute("data-target");
      if (sel) {
        var dest = null;
        try { dest = document.querySelector(sel); } catch (_) { dest = null; }
        if (dest) return dest.getBoundingClientRect().top + window.scrollY - offset;
      }
      return offset;
    }
    button.addEventListener("click", function () {
      window.scrollTo({ top: target(), behavior: reduced ? "auto" : "smooth" });
    });

    var queued = false;
    function update() {
      queued = false;
      var total = root.scrollHeight - root.clientHeight;
      var y = window.scrollY || root.scrollTop;
      var past = show === "half" ? 0.5 : 0.8;
      if (total > 0 && y / total > past) button.classList.add("is-visible");
      else if (y === 0) button.classList.add("is-top");
      else button.classList.remove("is-visible", "is-top");
      if (y !== 0) button.classList.remove("is-top");
      if (tracker && length) {
        var pct = total <= 0 ? 100 : Math.min(100, Math.round(y / total * 100));
        tracker.style.strokeDashoffset = length - pct / 100 * length;
      }
    }
    window.addEventListener("scroll", function () {
      if (!queued) { queued = true; requestAnimationFrame(update); }
    }, { passive: true });
    update();
  });
})();

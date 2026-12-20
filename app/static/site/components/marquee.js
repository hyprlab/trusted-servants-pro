/* Marquee: copies the items until one half of the track is wider than the
   element, so the loop never shows a gap, and keeps the speed the same.
   It runs in the builder's canvas too. */
(function () {
  "use strict";
  HW.component(".hw-marquee", function (el) {
    var track = el.querySelector(":scope > .hw-marquee__track");
    if (!track || !track.firstElementChild) return;
    var group = track.firstElementChild;
    Array.prototype.slice.call(track.children, 1).forEach(function (g) {
      g.querySelectorAll("a").forEach(function (a) { a.setAttribute("tabindex", "-1"); });
    });
    var base = parseFloat(getComputedStyle(el).getPropertyValue("--hw-marquee-duration")) || 30;

    function fill() {
      var w = group.getBoundingClientRect().width;
      if (!w) return;
      var copies = Math.min(50, Math.max(1, Math.ceil(el.clientWidth / w)));
      var want = copies * 2;
      while (track.children.length < want) {
        var c = group.cloneNode(true);
        c.setAttribute("aria-hidden", "true");
        c.querySelectorAll("a").forEach(function (a) { a.setAttribute("tabindex", "-1"); });
        track.appendChild(c);
      }
      while (track.children.length > want) track.removeChild(track.lastElementChild);
      el.style.setProperty("--hw-marquee-duration", base * copies + "s");
    }
    fill();
    if ("ResizeObserver" in window) new ResizeObserver(fill).observe(el);
    window.addEventListener("load", fill);
  });
})();

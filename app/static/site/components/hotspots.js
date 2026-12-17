/* Hotspots: a click (or tap) on a marker opens its text box and closes the
   others; Escape or a click elsewhere closes it. Hover shows it in CSS when
   the element is set to hover. */
(function () {
  "use strict";
  HW.component(".hw-hotspots", function (el) {
    var points = Array.prototype.slice.call(el.querySelectorAll(":scope > .hw-hotspots__point"));
    if (!points.length) return;

    function set(pt, open) {
      pt.classList.toggle("is-open", open);
      var m = pt.querySelector(".hw-hotspots__marker");
      if (m) m.setAttribute("aria-expanded", open ? "true" : "false");
    }
    points.forEach(function (pt) {
      var m = pt.querySelector(".hw-hotspots__marker");
      if (!m) return;
      m.addEventListener("click", function () {
        var open = !pt.classList.contains("is-open");
        points.forEach(function (o) { if (o !== pt) set(o, false); });
        set(pt, open);
      });
    });
    document.addEventListener("click", function (e) {
      if (!el.contains(e.target)) points.forEach(function (o) { set(o, false); });
    });
    el.addEventListener("keydown", function (e) {
      if (e.key !== "Escape") return;
      points.forEach(function (o) {
        if (o.classList.contains("is-open")) { set(o, false); var m = o.querySelector(".hw-hotspots__marker"); if (m) m.focus(); }
      });
    });
  });
})();

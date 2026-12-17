/* Image With Zoom: the magnified background follows the pointer (or a
   finger) over the image. */
(function () {
  "use strict";
  HW.component(".hw-image-with-zoom", function (el) {
    function move(x, y) {
      var r = el.getBoundingClientRect();
      if (!r.width || !r.height) return;
      var px = Math.max(0, Math.min(100, ((x - r.left) / r.width) * 100));
      var py = Math.max(0, Math.min(100, ((y - r.top) / r.height) * 100));
      el.style.backgroundPosition = px + "% " + py + "%";
    }
    el.addEventListener("mousemove", function (e) { move(e.clientX, e.clientY); });
    el.addEventListener("touchmove", function (e) {
      if (e.touches && e.touches[0]) move(e.touches[0].clientX, e.touches[0].clientY);
    }, { passive: true });
  });
})();

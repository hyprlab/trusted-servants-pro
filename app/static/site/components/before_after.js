/* Image Comparison: drag on the images (or, with Start On Hover, move the
   pointer over them), or use the arrow keys on the hidden range input, to
   move the dividing line. Auto Animation sweeps it back and forth until
   someone takes over. */
(function () {
  "use strict";
  HW.component(".hw-before-after", function (el) {
    var wrap = el.querySelector(":scope > .hw-before-after__wrapper");
    var range = wrap && wrap.querySelector(":scope > .hw-before-after__range");
    if (!range) return;
    var opts = {};
    try { opts = JSON.parse(el.getAttribute("data-hw-compare") || "{}"); } catch (e) { opts = {}; }
    var vertical = el.getAttribute("data-orientation") === "vertical";
    var dragging = false;
    var animating = false;
    var raf = 0;

    function set(pct) {
      pct = Math.max(0, Math.min(100, pct));
      el.style.setProperty("--hw-ba-pos", pct + "%");
      range.value = String(Math.round(pct));
    }
    function fromEvent(e) {
      var r = wrap.getBoundingClientRect();
      return vertical ? ((e.clientY - r.top) / r.height) * 100 : ((e.clientX - r.left) / r.width) * 100;
    }
    function stop() { animating = false; if (raf) cancelAnimationFrame(raf); raf = 0; }

    wrap.addEventListener("pointerdown", function (e) {
      if (e.button !== 0) return;
      stop();
      dragging = true;
      try { wrap.setPointerCapture(e.pointerId); } catch (_) {}
      set(fromEvent(e));
    });
    wrap.addEventListener("pointermove", function (e) {
      if (dragging || (opts.hover && e.pointerType === "mouse")) { stop(); set(fromEvent(e)); }
    });
    ["pointerup", "pointercancel", "lostpointercapture"].forEach(function (t) {
      wrap.addEventListener(t, function () { dragging = false; });
    });
    range.addEventListener("input", function () { stop(); set(parseFloat(range.value) || 0); });
    if (vertical) {
      range.addEventListener("keydown", function (e) {
        if (e.key === "ArrowDown" || e.key === "ArrowUp") {
          e.preventDefault();
          stop();
          set((parseFloat(range.value) || 0) + (e.key === "ArrowDown" ? 1 : -1) * (e.shiftKey ? 10 : 1));
        }
      });
    }

    // Auto Animation: a sweep from one side to the other takes "speed"
    // seconds, eased, with a short pause at each end.
    if (opts.auto && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      var seconds = Math.max(1, Number(opts.speed) || 5);
      var from = parseFloat(range.value) || 50;
      var to = from < 50 ? 100 : 0;
      var t0 = 0;
      animating = true;
      var step = function (now) {
        if (!animating) return;
        if (!t0) t0 = now;
        var k = Math.min(1, (now - t0) / (seconds * 1000));
        var eased = k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
        set(from + (to - from) * eased);
        if (k >= 1) {
          from = to;
          to = to === 100 ? 0 : 100;
          t0 = now + 1000;
        }
        raf = requestAnimationFrame(step);
      };
      raf = requestAnimationFrame(step);
    }
  });
})();

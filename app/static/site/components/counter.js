/* Simple Counter: counts from Start to End over Duration once half of it
   is in view (Breakdance's BreakdanceCounter), straight or eased, with an
   optional thousands separator. Visitors who ask for less
   motion see the end number at once; the builder's canvas counts as the
   site does. */
(function () {
  "use strict";
  var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var SEPARATORS = { comma: ",", dot: ".", space: " " };

  function ms(v) {
    var n = parseFloat(v);
    if (isNaN(n)) return 2000;
    return /[^m]s\s*$/.test(String(v)) ? n * 1000 : n;
  }

  function decimalsOf(v) {
    var s = String(v);
    var i = s.indexOf(".");
    return i < 0 ? 0 : Math.min(4, s.length - i - 1);
  }

  HW.component(".hw-counter", function (el) {
    var digit = el.querySelector(".hw-simple-counter__digit");
    if (!digit) return;
    var startRaw = el.getAttribute("data-start"), endRaw = el.getAttribute("data-end");
    var start = parseFloat(startRaw) || 0;
    var end = parseFloat(endRaw);
    if (isNaN(end)) end = 100;
    var decimals = Math.max(decimalsOf(startRaw), decimalsOf(endRaw));
    var duration = ms(el.getAttribute("data-duration"));
    var ease = el.hasAttribute("data-ease");
    var sepKey = el.getAttribute("data-separator");
    var sep = sepKey === null ? null : (SEPARATORS[sepKey] || "");

    function format(n) {
      var s = decimals ? n.toFixed(decimals) : String(n);
      if (sep === null) return s;
      var p = s.indexOf(".");
      return s.replace(/\d(?=(?:\d{3})+(?:\.|$))/g, function (m, i) { return p < 0 || i < p ? m + sep : m; });
    }
    function show(n) { digit.textContent = format(n); }

    if (reduced || duration <= 0 || !("IntersectionObserver" in window)) { show(end); return; }
    show(start);
    var io = new IntersectionObserver(function (entries) {
      if (!entries[0].isIntersecting) return;
      io.disconnect();
      var frames = Math.round(Math.max(duration / (1000 / 60), 1));
      var frame = 0;
      var factor = Math.pow(10, decimals);
      var timer = setInterval(function () {
        frame++;
        var k = frame / frames;
        var progress = ease ? k * (2 - k) : k;
        show(Math.floor((progress * (end - start) + start) * factor) / factor);
        if (frame >= frames) { clearInterval(timer); show(end); }
      }, 1000 / 60);
    }, { root: null, rootMargin: "0px", threshold: 0.5 });
    io.observe(el);
  });
})();

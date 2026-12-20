/* Circle Counter: draws a ring on a canvas that fills up to Value out of
   Max Value once the element is fully in view, counting the number with it
   (Breakdance's BreakdanceCircleCounter). Visitors who ask
   for less motion see the finished ring at once; the builder's canvas
   counts as the site does. */
(function () {
  "use strict";
  var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function num(el, name, dflt) {
    var n = parseFloat(el.getAttribute(name));
    return isNaN(n) ? dflt : n;
  }

  HW.component(".hw-circle-counter", function (el) {
    var canvas = el.querySelector(".hw-circle-counter__canvas");
    if (!canvas || !canvas.getContext) return;
    var valueEl = el.querySelector(".hw-circle-counter__value");
    var ctx = canvas.getContext("2d");
    var o = {
      value: num(el, "data-value", 75), max: num(el, "data-max", 100) || 100, size: num(el, "data-size", 240),
      padding: num(el, "data-padding", 10), bar: num(el, "data-bar", 20), bgBar: num(el, "data-bg-bar", 10),
      cap: el.getAttribute("data-cap") || "round", background: el.getAttribute("data-background") || "transparent",
      bgBarColor: el.getAttribute("data-bg-bar-color") || "#efefef",
      style: el.getAttribute("data-bar-style") || "gradient", start: el.getAttribute("data-start") || "#5137c3",
      end: el.getAttribute("data-end") || "#D207C7FF", color: el.getAttribute("data-color") || "#5137c3"
    };

    // A global color (var(--x)) read from the element's computed style.
    function paintable(c) {
      var m = /^var\((--[^),]+)/.exec(String(c).trim());
      return m ? (getComputedStyle(el).getPropertyValue(m[1]).trim() || "transparent") : c;
    }

    var onePercent = 360 / o.max;
    var result = onePercent * o.value;
    var radius = Math.max(0, o.size / 2 - o.bar / 2 - o.padding);
    var dpr = window.devicePixelRatio || 1;

    function setup() {
      canvas.width = o.size * dpr;
      canvas.height = o.size * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      canvas.style.width = o.size + "px";
      canvas.style.height = o.size + "px";
      ctx.lineCap = o.cap;
    }

    function draw(deg) {
      var c = o.size / 2;
      ctx.clearRect(0, 0, o.size, o.size);
      if (valueEl) valueEl.textContent = (deg / onePercent).toFixed();
      ctx.beginPath();
      ctx.arc(c, c, radius, (Math.PI / 180) * 270, (Math.PI / 180) * (270 + 360));
      ctx.strokeStyle = paintable(o.bgBarColor);
      ctx.fillStyle = paintable(o.background);
      ctx.lineWidth = o.bgBar;
      ctx.fill();
      ctx.stroke();
      ctx.beginPath();
      if (o.style === "color") {
        ctx.strokeStyle = paintable(o.color);
      } else {
        var g = ctx.createLinearGradient(0, 0, o.size, o.size);
        g.addColorStop(0, paintable(o.start));
        g.addColorStop(1, paintable(o.end));
        ctx.strokeStyle = g;
      }
      ctx.lineWidth = o.bar;
      if (deg > 0) {
        ctx.arc(c, c, radius, (Math.PI / 180) * 270, (Math.PI / 180) * (270 + deg));
        ctx.stroke();
      }
    }

    setup();
    if (reduced || !("IntersectionObserver" in window)) {
      draw(result);
      if (valueEl) valueEl.textContent = String(o.value);
      return;
    }
    draw(0);
    var io = new IntersectionObserver(function (entries) {
      if (!entries[0] || !entries[0].isIntersecting) return;
      io.disconnect();
      var deg = 0;
      var timer = setInterval(function () {
        deg += 1;
        if (deg >= result) { deg = result; clearInterval(timer); }
        draw(deg);
      }, 1000 / 200);
    }, { threshold: 1.0 });
    io.observe(el);
  });
})();

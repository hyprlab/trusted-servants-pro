/* Dual Heading: annotations drawn by hand around the words that ask for
   them, once the heading is half in view (what Breakdance does with
   Rough Notation): underline, box, circle, highlight, strike-through,
   crossed-off and brackets, with their color, stroke width, duration,
   iterations, multiline and right-to-left. The builder's canvas draws them
   as the site does. */
(function () {
  "use strict";
  var SVG = "http://www.w3.org/2000/svg";
  var DEFAULTS = {
    primary: { brackets: { bottom: true }, color: "#DA2E2E", duration: 3000, iterations: 4, multiline: true,
      stroke_width: 4, rtl: false, type: "underline" },
    secondary: { brackets: { bottom: true }, color: "#EFB500", duration: 3000, iterations: 4, multiline: true,
      stroke_width: 4, rtl: false, type: "highlight" },
  };
  var PAD = 5;
  var MULTILINE = { underline: 1, "strike-through": 1, "crossed-off": 1, highlight: 1, box: 1 };

  function set(v) { return v !== null && v !== undefined && v !== ""; }

  /* Breakdance merges the element's choices over the defaults, objects
     deeply. */
  function merge(base, over) {
    var out = {}, k;
    for (k in base) out[k] = base[k];
    for (k in over || {}) {
      if (!set(over[k])) continue;
      if (typeof over[k] === "object" && !Array.isArray(over[k]) && typeof base[k] === "object") out[k] = merge(base[k], over[k]);
      else out[k] = over[k];
    }
    return out;
  }

  function num(v, d) { var n = parseFloat(v); return isNaN(n) ? d : n; }
  function jitter(n) { return (Math.random() - 0.5) * 2 * n; }

  /* A hand-drawn line: a gently bowed curve, ends a little off. */
  function line(x1, y1, x2, y2) {
    var len = Math.sqrt((x2 - x1) * (x2 - x1) + (y2 - y1) * (y2 - y1));
    var off = Math.min(len * 0.02, 2.5), bow = Math.min(len * 0.015, 3);
    var ax = x1 + jitter(off), ay = y1 + jitter(off), bx = x2 + jitter(off), by = y2 + jitter(off);
    var nx = len ? -(y2 - y1) / len : 0, ny = len ? (x2 - x1) / len : 0, b = jitter(bow);
    var c1x = ax + (bx - ax) / 3 + nx * b, c1y = ay + (by - ay) / 3 + ny * b;
    var c2x = ax + 2 * (bx - ax) / 3 + nx * b * 0.8, c2y = ay + 2 * (by - ay) / 3 + ny * b * 0.8;
    return "M" + [ax, ay].map(r).join(" ") + " C" + [c1x, c1y, c2x, c2y, bx, by].map(r).join(" ");
  }

  function r(n) { return Math.round(n * 100) / 100; }

  function polyline(pts) {
    var d = [];
    for (var i = 0; i < pts.length - 1; i++) d.push(line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]));
    return d;
  }

  /* An ellipse that overlaps where it starts, as a pen would. */
  function ellipse(cx, cy, w, h, rtl) {
    var steps = 18, start = Math.PI * (0.9 + jitter(0.1)), sweep = Math.PI * 2 * (1.08 + Math.random() * 0.06);
    var pts = [];
    for (var i = 0; i <= steps; i++) {
      var a = start + (rtl ? -1 : 1) * sweep * (i / steps);
      var k = 1 + jitter(0.04);
      pts.push([cx + Math.cos(a) * (w / 2) * k, cy + Math.sin(a) * (h / 2) * k]);
    }
    var d = "M" + r(pts[0][0]) + " " + r(pts[0][1]);
    for (var j = 0; j < pts.length - 1; j++) {
      var p0 = pts[Math.max(0, j - 1)], p1 = pts[j], p2 = pts[j + 1], p3 = pts[Math.min(pts.length - 1, j + 2)];
      d += " C" + [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6,
        p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6, p2[0], p2[1]].map(r).join(" ");
    }
    return d;
  }

  function shapes(type, rect, o) {
    var x = rect.x, y = rect.y, w = rect.w, h = rect.h, rtl = !!o.rtl, out = [];
    function ln(x1, y1, x2, y2) { out.push(rtl ? line(x2, y2, x1, y1) : line(x1, y1, x2, y2)); }
    if (type === "underline") ln(x, y + h + 2, x + w, y + h + 2);
    else if (type === "strike-through") ln(x, y + h / 2, x + w, y + h / 2);
    else if (type === "highlight") ln(x, y + h / 2, x + w, y + h / 2);
    else if (type === "crossed-off") { ln(x, y, x + w, y + h); ln(x + w, y, x, y + h); }
    else if (type === "box") {
      var l = x - PAD, t = y - PAD, rt = x + w + PAD, b = y + h + PAD;
      out = out.concat(polyline(rtl ? [[rt, t], [l, t], [l, b], [rt, b], [rt, t]] : [[l, t], [rt, t], [rt, b], [l, b], [l, t]]));
    } else if (type === "circle") {
      out.push(ellipse(x + w / 2, y + h / 2, w + PAD * 4, h + PAD * 3, rtl));
    } else if (type === "bracket") {
      var bw = Math.min(10, w / 4), L = x - PAD, T = y - PAD, R = x + w + PAD, B = y + h + PAD, br = o.brackets || {};
      if (br.left) out = out.concat(polyline([[L + bw, T], [L, T], [L, B], [L + bw, B]]));
      if (br.right) out = out.concat(polyline([[R - bw, T], [R, T], [R, B], [R - bw, B]]));
      if (br.top) out = out.concat(polyline([[L, T + bw], [L, T], [R, T], [R, T + bw]]));
      if (br.bottom) out = out.concat(polyline([[L, B - bw], [L, B], [R, B], [R, B - bw]]));
    }
    return out;
  }

  function rects(word, root, o) {
    var base = root.getBoundingClientRect(), list = [];
    var src = o.multiline && MULTILINE[o.type] ? word.getClientRects() : [word.getBoundingClientRect()];
    for (var i = 0; i < src.length; i++) {
      var b = src[i];
      if (b.width < 1 || b.height < 1) continue;
      list.push({ x: b.left - base.left, y: b.top - base.top, w: b.width, h: b.height });
    }
    return list;
  }

  function draw(word, root, o, animate) {
    if (word.__hwNote) word.__hwNote.remove();
    var svg = document.createElementNS(SVG, "svg");
    svg.setAttribute("class", "hw-dual-heading__annotation" + (o.type === "highlight" ? " hw-dual-heading__annotation--under" : ""));
    svg.setAttribute("aria-hidden", "true");
    var paths = [], iterations = Math.max(1, Math.round(num(o.iterations, 1)));
    rects(word, root, o).forEach(function (rect) {
      for (var i = 0; i < iterations; i++) {
        shapes(o.type, rect, o).forEach(function (d) {
          var p = document.createElementNS(SVG, "path");
          p.setAttribute("d", d);
          p.setAttribute("fill", "none");
          p.setAttribute("stroke", o.color || "currentColor");
          p.setAttribute("stroke-linecap", "round");
          p.setAttribute("stroke-width", o.type === "highlight" ? rect.h : num(o.stroke_width, 1));
          if (o.type === "highlight") p.setAttribute("stroke-linecap", "butt");
          svg.appendChild(p);
          paths.push(p);
        });
      }
    });
    root.appendChild(svg);
    word.__hwNote = svg;
    var duration = Math.max(0, num(o.duration, 800));
    if (!animate || !duration || !paths.length || !paths[0].animate) return;
    var lengths = paths.map(function (p) { return p.getTotalLength(); });
    var total = lengths.reduce(function (a, b) { return a + b; }, 0) || 1, delay = 0;
    paths.forEach(function (p, i) {
      var share = duration * lengths[i] / total;
      p.style.strokeDasharray = lengths[i] + " " + lengths[i];
      p.animate([{ strokeDashoffset: lengths[i] }, { strokeDashoffset: 0 }],
        { duration: share, delay: delay, fill: "both", easing: "ease-out" });
      delay += share;
    });
  }

  HW.component("[data-hw-dual-heading]", function (el) {
    var opts;
    try { opts = JSON.parse(el.getAttribute("data-hw-dual-heading") || "{}"); } catch (e) { opts = {}; }
    var settings = { primary: merge(DEFAULTS.primary, opts.primary), secondary: merge(DEFAULTS.secondary, opts.secondary) };
    var words = el.querySelectorAll(".js-annotate"), shown = false;
    function show(animate) {
      words.forEach(function (w) { draw(w, el, settings[w.getAttribute("data-style")] || settings.primary, animate); });
    }
    if (!("IntersectionObserver" in window)) { shown = true; show(false); }
    else {
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (!entry.isIntersecting) return;
          io.disconnect();
          shown = true;
          show(true);
        });
      }, { threshold: 0.5 });
      io.observe(el);
    }
    var timer;
    window.addEventListener("resize", function () {
      if (!shown) return;
      clearTimeout(timer);
      timer = setTimeout(function () { show(false); }, 150);
    });
  });
})();

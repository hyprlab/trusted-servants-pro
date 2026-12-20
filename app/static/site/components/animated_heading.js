/* Animated Heading (Breakdance's BreakdanceAnimatedHeading): the changing
   text is typed and backspaced (what Breakdance does with Typed.js: speeds,
   delays, shuffle, loop, cursor) or rotated word by word (what it does with
   anime.js: slide, rotate, flip and zoom in and out with its easings and
   delays). Visitors who ask for less motion see the first word, still; the
   builder's canvas plays it as the site does. Timers stop once the element leaves the page. */
(function () {
  "use strict";
  var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function ms(v, dflt) {
    if (v === null || v === undefined || String(v).trim() === "") return dflt;
    var n = parseFloat(v);
    if (isNaN(n)) return dflt;
    return /[^m]s\s*$/.test(String(v)) ? n * 1000 : n;
  }

  /* ———— Easings (anime.js's Penner functions) ———— */
  var IN = {
    Sine: function (t) { return 1 - Math.cos(t * Math.PI / 2); },
    Expo: function (t) { return t ? Math.pow(2, 10 * t - 10) : 0; },
    Back: function (t) { return t * t * (3 * t - 2); },
    Bounce: function (t) {
      var pow2, b = 4;
      while (t < ((pow2 = Math.pow(2, --b)) - 1) / 11) { /* find the bounce */ }
      return 1 / Math.pow(4, 3 - b) - 7.5625 * Math.pow((pow2 * 3 - 2) / 22 - t, 2);
    }
  };
  function easing(name, fallback) {
    var m = /^ease(In|Out|InOut)(Sine|Expo|Back|Bounce)$/.exec(String(name || "").trim());
    if (!m) return name === "linear" ? function (t) { return t; } : easing(fallback);
    var f = IN[m[2]];
    if (m[1] === "In") return f;
    if (m[1] === "Out") return function (t) { return 1 - f(1 - t); };
    return function (t) { return t < 0.5 ? f(t * 2) / 2 : 1 - f(t * -2 + 2) / 2; };
  }

  /* What each effect animates: [property, in from, in to, out to], as
     Breakdance gives anime.js. */
  var EFFECTS = {
    slideDown: ["translateY", -150, 0, 150], slideRight: ["translateX", -100, 0, 100],
    slideUp: ["translateY", 150, 0, -150], slideLeft: ["translateX", 100, 0, -100],
    rotate: ["rotate", 45, 0, -45], flipX: ["rotateX", -90, 0, -90], flipY: ["rotateY", -90, 0, -90],
    zoomIn: ["scale", 0, 1, 2], zoomOut: ["scale", 2, 1, 0]
  };
  function transform(prop, v) {
    if (prop === "translateX" || prop === "translateY") return prop + "(" + v + "%)";
    if (prop === "scale") return "scale(" + v + ")";
    return prop + "(" + v + "deg)";
  }

  function rotating(el) {
    var wrapper = el.querySelector(".hw-animated-heading__wrapper");
    if (!wrapper) return;
    var words = Array.prototype.slice.call(wrapper.querySelectorAll(".hw-animated-heading__word"));
    if (!words.length) return;
    if (reduced) { words[0].style.opacity = "1"; return; }
    var fx = EFFECTS[el.getAttribute("data-effect")] || EFFECTS.flipX;
    var duration = ms(el.getAttribute("data-duration"), 700);
    var delay = ms(el.getAttribute("data-delay"), 200);
    var easeIn = easing(el.getAttribute("data-easing-in"), "easeOutSine");
    var easeOut = easing(el.getAttribute("data-easing-out"), "easeInExpo");
    // One word's turn: in (duration), wait (delay), out (duration).
    var turn = duration * 2 + delay;
    var start = null, current = -1;

    function frame(now) {
      if (!el.isConnected) return;
      if (start === null) start = now;
      var t = (now - start) % (turn * words.length);
      var i = Math.floor(t / turn), local = t - i * turn;
      if (i !== current) {
        words.forEach(function (w, k) { if (k !== i) w.style.opacity = "0"; });
        wrapper.style.width = words[i].offsetWidth + "px";
        current = i;
      }
      var w = words[i], k, v, op;
      if (local < duration) {
        k = easeIn(duration ? local / duration : 1);
        v = fx[1] + (fx[2] - fx[1]) * k;
        op = k;
      } else if (local < duration + delay) {
        v = fx[2];
        op = 1;
      } else {
        k = easeOut(duration ? Math.min(1, (local - duration - delay) / duration) : 1);
        v = fx[2] + (fx[3] - fx[2]) * k;
        op = 1 - k;
      }
      w.style.transform = transform(fx[0], v);
      w.style.opacity = String(Math.max(0, Math.min(1, op)));
      requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }

  function typing(el) {
    var target = el.querySelector(".hw-animated-heading__typed");
    if (!target) return;
    var strings = [];
    try {
      strings = JSON.parse(target.getAttribute("data-words") || "[]").map(function (w) {
        return w && w.text ? String(w.text) : "";
      });
    } catch (e) { strings = []; }
    var cursor = null;
    if (!el.hasAttribute("data-no-cursor")) {
      cursor = document.createElement("span");
      cursor.className = "hw-animated-heading__cursor hw-animated-heading__cursor--blink";
      cursor.setAttribute("aria-hidden", "true");
      cursor.textContent = el.getAttribute("data-cursor") || "|";
      target.parentNode.insertBefore(cursor, target.nextSibling);
    }
    if (!strings.length || reduced) { target.textContent = strings[0] || ""; return; }
    var typeSpeed = ms(el.getAttribute("data-type-speed"), 100);
    var startDelay = ms(el.getAttribute("data-start-delay"), 0);
    var backSpeed = ms(el.getAttribute("data-back-speed"), 100);
    var backDelay = ms(el.getAttribute("data-back-delay"), 100);
    var shuffle = el.hasAttribute("data-shuffle"), loop = !el.hasAttribute("data-no-loop");
    var order = [], pos = 0;

    function makeOrder() {
      order = strings.map(function (_, i) { return i; });
      if (shuffle) order.sort(function () { return Math.random() - 0.5; });
    }
    function humanize(speed) { return Math.round(Math.random() * speed / 2) + speed; }
    function blink(on) { if (cursor) cursor.classList.toggle("hw-animated-heading__cursor--blink", on); }
    function later(fn, wait) { setTimeout(function () { if (el.isConnected) fn(); }, wait); }

    function type(str, at) {
      blink(false);
      if (at < str.length) {
        later(function () { target.textContent = str.slice(0, at + 1); type(str, at + 1); }, humanize(typeSpeed));
        return;
      }
      blink(true);
      var last = pos === order.length - 1;
      if (last && !loop) return;
      later(function () { backspace(str, str.length); }, backDelay);
    }

    function backspace(str, at) {
      blink(false);
      var nextPos = pos + 1 >= order.length ? 0 : pos + 1;
      var next = strings[order[nextPos]] || "";
      // Smart backspace: keep what the next string starts with.
      if (at > 0 && !(next.slice(0, at) === str.slice(0, at) && pos + 1 < order.length)) {
        later(function () { target.textContent = str.slice(0, at - 1); backspace(str, at - 1); }, humanize(backSpeed));
        return;
      }
      pos++;
      if (pos >= order.length) { pos = 0; makeOrder(); }
      type(strings[order[pos]] || "", at);
    }

    makeOrder();
    target.textContent = "";
    later(function () { type(strings[order[0]] || "", 0); }, startDelay);
  }

  HW.component(".hw-animated-heading", function (el) {
    if (el.getAttribute("data-effect-type") === "typing") typing(el);
    else rotating(el);
  });
})();

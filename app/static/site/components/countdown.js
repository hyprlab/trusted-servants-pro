/* Countdown Timer (Breakdance's BreakdanceCountdownTimer): counts down to a
   fixed date (in the visitor's time zone or a chosen one) or, Evergreen, to
   a time after the visitor's first visit, remembered in their browser. Digits
   are plain, donuts or flip cards; singular labels show at one. When it
   ends: a message (and the timer hidden if asked) or a redirect, which the
   builder never follows. The timer stops once its element leaves the page. */
(function () {
  "use strict";
  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var UNITS = ["days", "hours", "minutes", "seconds"];
  var DONUT = 295;

  function int(v) { var n = parseInt(v, 10); return isNaN(n) ? 0 : n; }
  function pad(n) { return n > 0 ? (n < 10 ? "0" + n : String(n)) : "00"; }

  // The instant a wall-clock time in an IANA time zone stands for.
  function inZone(y, mo, d, h, mi, s, tz) {
    var guess = Date.UTC(y, mo, d, h, mi, s);
    try {
      var f = new Intl.DateTimeFormat("en-US", { timeZone: tz, hourCycle: "h23", year: "numeric", month: "numeric",
        day: "numeric", hour: "numeric", minute: "numeric", second: "numeric" });
      var parts = {};
      f.formatToParts(new Date(guess)).forEach(function (p) { parts[p.type] = p.value; });
      var asUtc = Date.UTC(int(parts.year), int(parts.month) - 1, int(parts.day), int(parts.hour) % 24,
        int(parts.minute), int(parts.second));
      return guess - (asUtc - guess);
    } catch (e) {
      return new Date(y, mo, d, h, mi, s).getTime();
    }
  }

  function storage() {
    try { return window.localStorage; } catch (e) { return null; }
  }

  HW.component(".hw-countdown", function (el) {
    var time = el.querySelector(".hw-countdown__time");
    var wrap = el.querySelector(".hw-countdown__wrap");
    if (!time || !wrap) return;
    var a = function (n) { return el.getAttribute("data-" + n); };
    var type = a("type") || "fixed";
    var days = int(a("days")), hours = int(a("hours")), minutes = int(a("minutes")), seconds = int(a("seconds"));
    var target;
    if (type === "evergreen") {
      var store = storage(), key = (a("key") || "hw-countdown") + "-evergreen-date";
      var start = store && parseInt(store.getItem(key), 10);
      if (!start) {
        start = Date.now();
        if (store && !HW.builder) { try { store.setItem(key, String(start)); } catch (e) { /* full */ } }
      }
      target = start + (((days * 24 + hours) * 60 + minutes) * 60 + seconds) * 1000;
    } else {
      var mo = Math.max(0, MONTHS.indexOf(a("month") || "Jun"));
      var y = int(a("year")) || 2023, tz = a("timezone") || "local";
      target = tz === "local" ? new Date(y, mo, days, hours, minutes, seconds).getTime()
        : inZone(y, mo, days, hours, minutes, seconds, tz);
    }
    var expire = a("expire") || "redirect", redirect = a("redirect") || "";
    var message = el.querySelector(".js-message"), redirectMessage = el.querySelector(".js-redirect-message");
    var parts = {};
    UNITS.forEach(function (u) {
      parts[u] = { num: el.querySelector(".js-" + u), wrap: el.querySelector(".js-" + u + "-wrap"),
        donut: el.querySelector(".js-donut-" + u + " circle") };
    });
    var flipWrap = el.querySelector(".hw-countdown__wrap--flip");
    var firstPlay = true;
    var timer = null;

    function split(distance) {
      var d = Math.floor(distance / 86400000);
      var h = Math.floor((distance % 86400000) / 3600000);
      var m = Math.floor((distance % 3600000) / 60000);
      var s = Math.floor((distance % 60000) / 1000);
      return {
        days: { value: d, percentage: type === "evergreen" ? (days ? d / days : 0) : d / 31, ones: Math.floor(d % 10),
          tens: Math.floor((d / 10) % 10), hundreds: Math.floor((d / 100) % 10) },
        hours: { value: h, percentage: h / 24, ones: Math.floor(h % 10), tens: Math.floor(h / 10) },
        minutes: { value: m, percentage: m / 60, ones: Math.floor(m % 10), tens: Math.floor(m / 10) },
        seconds: { value: s, percentage: s / 60, ones: Math.floor(s % 10), tens: Math.floor(s / 10) }
      };
    }

    function flipList(name) { return el.querySelector(".js-flip-" + name); }
    function setDefault(list, digit) {
      if (list) list.querySelectorAll("li .inn").forEach(function (n) { n.textContent = digit; });
    }
    function nextValue(kind, digit) {
      if (digit > 0) return digit - 1;
      return kind === "minutes" ? 5 : kind === "hours" ? 3 : kind === "hours-tens" ? 2 : 9;
    }
    function setDigit(list, kind, digit) {
      if (!list) return;
      list.querySelectorAll("li.before .inn").forEach(function (n) { n.textContent = digit; });
      list.querySelectorAll("li.active .inn").forEach(function (n) { n.textContent = nextValue(kind, digit); });
    }
    function flip(name) {
      var list = flipList(name);
      if (!list) return;
      time.classList.remove("play");
      var li = list.querySelectorAll("li");
      li[0].className = li[0].className.indexOf("active") > -1 ? "before" : "active";
      li[1].className = li[1].className.indexOf("before") > -1 ? "active" : "before";
      void time.offsetWidth;
      time.classList.add("play");
    }

    function flipTick(t) {
      if (firstPlay) {
        ["seconds", "minutes", "hours", "days"].forEach(function (u) {
          setDefault(flipList(u), t[u].ones);
          setDefault(flipList(u + "-tens"), t[u].tens);
        });
        var hundreds = flipList("days-hundreds");
        if (hundreds) {
          hundreds.classList.toggle("is-hidden", t.days.hundreds === 0);
          if (t.days.hundreds !== 0) setDefault(hundreds, t.days.hundreds);
        }
        firstPlay = false;
      }
      var s0 = t.seconds.ones === 0, s00 = s0 && t.seconds.tens === 0;
      var m0 = s00 && t.minutes.ones === 0, m00 = m0 && t.minutes.tens === 0;
      var h0 = m00 && t.hours.ones === 0, h00 = h0 && t.hours.tens === 0;
      flip("seconds"); setDigit(flipList("seconds"), false, t.seconds.ones);
      if (s0) { flip("seconds-tens"); setDigit(flipList("seconds-tens"), "minutes", t.seconds.tens); }
      if (s00) { flip("minutes"); setDigit(flipList("minutes"), "seconds", t.minutes.ones); }
      if (m0) { flip("minutes-tens"); setDigit(flipList("minutes-tens"), "minutes", t.minutes.tens); }
      if (m00) { flip("hours"); setDigit(flipList("hours"), "hours", t.hours.ones); }
      if (h0) { flip("hours-tens"); setDigit(flipList("hours-tens"), "hours-tens", t.hours.tens); }
      if (h00) { flip("days"); setDigit(flipList("days"), false, t.days.ones); }
      if (h00 && t.days.ones === 0) { flip("days-tens"); setDigit(flipList("days-tens"), false, t.days.tens); }
      if (h00 && t.days.ones === 0 && t.days.tens === 0) {
        flip("days-hundreds"); setDigit(flipList("days-hundreds"), false, t.days.hundreds);
      }
    }

    function tick() {
      if (!el.isConnected) { clearInterval(timer); return; }
      var distance = target - Date.now();
      var t = split(Math.max(distance, 0));
      UNITS.forEach(function (u) {
        var p = parts[u];
        if (p.wrap) p.wrap.classList.toggle("is-one", t[u].value === 1);
        if (p.num) p.num.textContent = pad(t[u].value);
        if (p.donut) p.donut.style.strokeDashoffset = (DONUT * (1 - t[u].percentage)).toFixed(2);
      });
      if (flipWrap && distance >= 1000) flipTick(t);
      if (distance < 0 && expire === "message") {
        clearInterval(timer);
        if (message) message.classList.remove("is-hidden");
        if (el.hasAttribute("data-hide-timer")) wrap.classList.add("is-hidden");
      }
      if (distance < 0 && expire === "redirect" && redirect) {
        clearInterval(timer);
        if (redirectMessage) redirectMessage.classList.remove("is-hidden");
        if (!HW.builder) window.location.href = redirect;
      }
    }

    if (HW.builder && message && el.hasAttribute("data-preview")) message.classList.remove("is-hidden");
    tick();
    timer = setInterval(tick, 1000);
  });
})();

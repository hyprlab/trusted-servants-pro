/* The site's runtime: what makes built pages move. The Settings tab every
   element shares (entrance and scrolling animations, sticky, interactions:
   Breakdance's, without GreenSock), the sticky header, forms sent without a
   reload, and the lightbox; elements with behavior of their own (tabs,
   sliders, menus, popups...) add theirs with HW.component() in
   static/site/components/*.js. The server serves this file and those as one
   (/hw/runtime.js).

   In the builder's canvas (window.HW_BUILDER) the builder calls HW.init on
   what it redraws. Everything moves there as on the site (TS Pro: the
   canvas is the page 1:1), except what would leave the canvas or keep
   something: popups, form sending, the lightbox, and interactions set off
   by a click or a key (a click selects there, keys type). An entrance
   animation plays again after a redraw only when its settings changed. */
(function () {
  "use strict";
  var HW = (window.HW = window.HW || {});
  var components = [];
  HW.builder = !!window.HW_BUILDER;
  document.documentElement.classList.add("hw-js");

  HW.component = function (selector, init) {
    components.push({ selector: selector, init: init });
  };

  HW.init = function (root) {
    root = root || document;
    components.forEach(function (c) {
      var found = [];
      if (root.matches && root.matches(c.selector)) found.push(root);
      root.querySelectorAll(c.selector).forEach(function (el) { found.push(el); });
      found.forEach(function (el) {
        el.__hw = el.__hw || {};
        if (el.__hw[c.selector]) return;
        el.__hw[c.selector] = true;
        try { c.init(el); } catch (err) { console.error("hyprweb:", c.selector, err); }
      });
    });
  };

  HW.ready = function (fn) {
    if (document.readyState !== "loading") fn();
    else document.addEventListener("DOMContentLoaded", fn);
  };

  /* ———— Shared helpers: breakpoints, units, easing ———— */
  // The breakpoints of builder/breakpoints.py: each applies at or below max.
  HW.BREAKPOINTS = [
    { id: "base", max: null }, { id: "tablet_landscape", max: 1119 }, { id: "tablet_portrait", max: 1023 },
    { id: "phone_landscape", max: 767 }, { id: "phone_portrait", max: 479 }
  ];
  function bpId(id) { return String(id || "").replace(/^breakpoint_/, "").replace(/^@/, ""); }
  // Whether the window is at or below a breakpoint (Breakdance's matchMedia).
  HW.atBreakpoint = function (id) {
    id = bpId(id);
    if (!id) return false;
    if (id === "base") return true;
    var b = HW.BREAKPOINTS.filter(function (x) { return x.id === id; })[0];
    return !!b && window.matchMedia("(max-width: " + b.max + "px)").matches;
  };
  HW.currentBreakpoint = function () {
    var found = "base";
    HW.BREAKPOINTS.forEach(function (b) { if (b.max && window.matchMedia("(max-width: " + b.max + "px)").matches) found = b.id; });
    return found;
  };
  // A responsive value ({"@base": ..., "@phone_portrait": ...}) as it applies now.
  HW.responsive = function (v) {
    if (!v || typeof v !== "object" || Array.isArray(v) || !Object.keys(v).some(function (k) { return k.charAt(0) === "@"; })) return v;
    var ids = HW.BREAKPOINTS.map(function (b) { return b.id; });
    var at = ids.indexOf(HW.currentBreakpoint());
    for (var i = at; i >= 0; i--) {
      var x = v["@" + ids[i]];
      if (x !== undefined && x !== null && x !== "") return x;
    }
    return undefined;
  };
  // "500ms", "1.5s", 500 or {number, unit} as milliseconds.
  HW.ms = function (v, fallback) {
    if (v && typeof v === "object") v = v.style || (v.number + (v.unit || "ms"));
    if (v === undefined || v === null || v === "") return fallback;
    var m = /^\s*(-?[\d.]+)\s*(ms|s)?\s*$/.exec(String(v));
    if (!m) return fallback;
    return m[2] === "s" ? parseFloat(m[1]) * 1000 : parseFloat(m[1]);
  };
  // "100px" as {n: 100, unit: "px"}.
  HW.unit = function (v, fallbackUnit) {
    if (v && typeof v === "object") v = v.style || (v.number + (v.unit || ""));
    var m = /^\s*(-?[\d.]+)\s*([a-z%]*)\s*$/i.exec(String(v === undefined || v === null ? "" : v));
    return m ? { n: parseFloat(m[1]), unit: m[2] || fallbackUnit || "px" } : null;
  };
  // GreenSock's eases, as CSS easing functions.
  var EASES = {
    "linear": "linear", "none": "linear",
    "power1.in": "cubic-bezier(.55,.085,.68,.53)", "power1.out": "cubic-bezier(.25,.46,.45,.94)", "power1.inOut": "cubic-bezier(.455,.03,.515,.955)",
    "power2.in": "cubic-bezier(.55,.055,.675,.19)", "power2.out": "cubic-bezier(.215,.61,.355,1)", "power2.inOut": "cubic-bezier(.645,.045,.355,1)",
    "power3.in": "cubic-bezier(.895,.03,.685,.22)", "power3.out": "cubic-bezier(.165,.84,.44,1)", "power3.inOut": "cubic-bezier(.77,0,.175,1)",
    "power4.in": "cubic-bezier(.755,.05,.855,.06)", "power4.out": "cubic-bezier(.23,1,.32,1)", "power4.inOut": "cubic-bezier(.86,0,.07,1)",
    "expo.in": "cubic-bezier(.95,.05,.795,.035)", "expo.out": "cubic-bezier(.19,1,.22,1)", "expo.inOut": "cubic-bezier(1,0,0,1)",
    "sine.in": "cubic-bezier(.47,0,.745,.715)", "sine.out": "cubic-bezier(.39,.575,.565,1)", "sine.inOut": "cubic-bezier(.445,.05,.55,.95)",
    "circ.in": "cubic-bezier(.6,.04,.98,.335)", "circ.out": "cubic-bezier(.075,.82,.165,1)", "circ.inOut": "cubic-bezier(.785,.135,.15,.86)",
    "back.in": "cubic-bezier(.6,-.28,.735,.045)", "back.out": "cubic-bezier(.175,.885,.32,1.275)", "back.inOut": "cubic-bezier(.68,-.55,.265,1.55)",
    "elastic.in": "cubic-bezier(.6,-.28,.735,.045)", "elastic.out": "cubic-bezier(.175,.885,.32,1.275)", "elastic.inOut": "cubic-bezier(.68,-.55,.265,1.55)",
    "bounce.in": "cubic-bezier(.6,-.28,.735,.045)", "bounce.out": "cubic-bezier(.175,.885,.32,1.275)", "bounce.inOut": "cubic-bezier(.68,-.55,.265,1.55)"
  };
  HW.ease = function (name) {
    if (!name) return EASES["power1.out"];
    if (EASES[name]) return EASES[name];
    var base = String(name).split("(")[0];
    if (EASES[base]) return EASES[base];
    if (EASES[base + ".out"]) return EASES[base + ".out"];
    return /^(cubic-bezier|steps|ease|linear)/.test(name) ? name : EASES["power1.out"];
  };
  // A number from 0 to 1 eased as a CSS easing would (for scroll-linked motion).
  function bezier(x1, y1, x2, y2) {
    return function (t) {
      if (t <= 0 || t >= 1) return t <= 0 ? 0 : 1;
      var lo = 0, hi = 1, u = t;
      for (var i = 0; i < 24; i++) {
        u = (lo + hi) / 2;
        var x = 3 * (1 - u) * (1 - u) * u * x1 + 3 * (1 - u) * u * u * x2 + u * u * u;
        if (x < t) lo = u; else hi = u;
      }
      return 3 * (1 - u) * (1 - u) * u * y1 + 3 * (1 - u) * u * u * y2 + u * u * u;
    };
  }
  HW.easeFn = function (name) {
    var css = HW.ease(name || "linear");
    var m = /cubic-bezier\(([^)]+)\)/.exec(css);
    if (!m) return function (t) { return t; };
    var n = m[1].split(",").map(Number);
    return bezier(n[0], n[1], n[2], n[3]);
  };
  HW.reducedMotion = function () {
    return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  };
  if (HW.reducedMotion()) document.documentElement.classList.add("hw-reduced-motion");

  /* Breakdance's entrance (and popup) animations as keyframes: where the
     element starts (from) and ends (to). distance: {n, unit}. */
  HW.animKeyframes = function (type, distance, exit) {
    var d = distance || { n: 100, unit: "px" };
    var len = d.n + d.unit, neg = (-d.n) + d.unit, deg = d.n + "deg", ndeg = (-d.n) + "deg";
    var p = "perspective(2500px) ";
    var entrance = {
      fade: ["none", "none"],
      slideUp: ["translateY(" + len + ")", "translateY(0)"],
      slideDown: ["translateY(" + neg + ")", "translateY(0)"],
      slideLeft: ["translateX(" + neg + ")", "translateX(0)"],
      slideRight: ["translateX(" + len + ")", "translateX(0)"],
      flipUp: [p + "rotateX(" + ndeg + ")", p + "rotateX(0deg)"],
      flipDown: [p + "rotateX(" + deg + ")", p + "rotateX(0deg)"],
      flipLeft: [p + "rotateY(" + ndeg + ")", p + "rotateY(0deg)"],
      flipRight: [p + "rotateY(" + deg + ")", p + "rotateY(0deg)"],
      zoomIn: ["scale(.6)", "scale(1)"],
      zoomOut: ["scale(1.2)", "scale(1)"]
    };
    var leave = {
      fade: ["none", "none"],
      slideDown: ["translateY(0)", "translateY(" + len + ")"],
      slideUp: ["translateY(0)", "translateY(" + neg + ")"],
      slideRight: ["translateX(0)", "translateX(" + len + ")"],
      slideLeft: ["translateX(0)", "translateX(" + neg + ")"],
      flipUp: [p + "rotateX(0deg)", p + "rotateX(" + deg + ")"],
      flipDown: [p + "rotateX(0deg)", p + "rotateX(" + ndeg + ")"],
      flipLeft: [p + "rotateY(0deg)", p + "rotateY(" + deg + ")"],
      flipRight: [p + "rotateY(0deg)", p + "rotateY(" + ndeg + ")"],
      zoomOut: ["scale(1)", "scale(.6)"],
      zoomIn: ["scale(1)", "scale(1.2)"]
    };
    var pair = (exit ? leave : entrance)[type];
    if (!pair) return null;
    return [
      { transform: pair[0], opacity: exit ? 1 : 0 },
      { transform: pair[1], opacity: exit ? 0 : 1 }
    ];
  };

  /* ———— Entrance animations (Settings > Animations > Entrance Animation) ———— */
  function Entrance(el) {
    this.el = el;
    this.type = el.getAttribute("data-hw-anim");
    this.duration = HW.ms(el.getAttribute("data-hw-anim-duration"), 500);
    this.delay = HW.ms(el.getAttribute("data-hw-anim-delay"), 0);
    this.distance = HW.unit(el.getAttribute("data-hw-anim-distance") || "100px", "px");
    var off = HW.unit(el.getAttribute("data-hw-anim-offset") || "0px", "px");
    // Element top at the viewport's bottom looks bad with no offset.
    this.offset = off && off.n ? off.n : 120;
    this.easing = HW.ease(el.getAttribute("data-hw-anim-ease") || "power1.out");
    this.once = el.hasAttribute("data-hw-anim-once");
    this.disableAt = el.getAttribute("data-hw-anim-disable");
    this.extraDelay = 0;
    el.__hwAnim = this;
    var self = this;
    window.addEventListener("resize", function () { self.check(); }, { passive: true });
    this.check();
  }
  Entrance.prototype.check = function () {
    if (this.disableAt && HW.atBreakpoint(this.disableAt)) { this.stop(); this.el.classList.add("is-animated"); return; }
    this.start();
  };
  Entrance.prototype.start = function () {
    if (this.io) return;
    var self = this;
    this.el.classList.add("is-before");
    this.io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { if (e.isIntersecting) self.play(); });
    }, { rootMargin: "0px 0px -" + this.offset + "px 0px" });
    this.io.observe(this.el);
    if (!this.once) {
      // Reset once it is below the screen again, to play the next time.
      this.back = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
          if (!e.isIntersecting && e.boundingClientRect.top > (window.innerHeight || 0)) self.reset();
        });
      }, { rootMargin: "0px 0px 10px 0px" });
      this.back.observe(this.el);
    }
  };
  Entrance.prototype.stop = function () {
    if (this.io) { this.io.disconnect(); this.io = null; }
    if (this.back) { this.back.disconnect(); this.back = null; }
    if (this.anim) { this.anim.cancel(); this.anim = null; }
  };
  Entrance.prototype.play = function () {
    var el = this.el, self = this;
    if (this.played) return;
    this.played = true;
    if (this.once && this.io) { this.io.disconnect(); this.io = null; }
    var frames = HW.animKeyframes(this.type, this.distance);
    if (!frames || !el.animate) { el.classList.remove("is-before"); el.classList.add("is-animated"); return; }
    var anim = el.animate(frames, { duration: this.duration, delay: this.delay + this.extraDelay, easing: this.easing, fill: "both" });
    this.anim = anim;
    // The element shows once its animation starts.
    setTimeout(function () {
      if (self.anim !== anim) return;
      el.classList.remove("is-before");
      el.classList.add("is-animating");
    }, this.delay + this.extraDelay);
    anim.onfinish = function () {
      el.classList.remove("is-animating", "is-before");
      el.classList.add("is-animated");
      anim.cancel();
      if (self.anim === anim) self.anim = null;
    };
  };
  Entrance.prototype.reset = function () {
    if (this.anim) { this.anim.cancel(); this.anim = null; }
    this.played = false;
    this.el.classList.add("is-before");
    this.el.classList.remove("is-animated", "is-animating");
  };
  Entrance.prototype.replay = function (delay) {
    this.reset();
    this.extraDelay = delay || 0;
    this.stop();
    this.check();
  };
  // Play the entrance animations in part of the page again (a popup opening).
  HW.replayAnimations = function (root, delay) {
    var list = [];
    if (root.matches && root.matches("[data-hw-anim]")) list.push(root);
    root.querySelectorAll("[data-hw-anim]").forEach(function (x) { list.push(x); });
    list.forEach(function (x) { if (x.__hwAnim) x.__hwAnim.replay(delay); });
  };
  var ANIM_ATTRS = ["data-hw-anim", "data-hw-anim-duration", "data-hw-anim-delay", "data-hw-anim-distance",
    "data-hw-anim-offset", "data-hw-anim-ease", "data-hw-anim-once", "data-hw-anim-disable"];
  var playedInBuilder = {};
  HW.component("[data-hw-anim]", function (el) {
    if (HW.reducedMotion() || !("IntersectionObserver" in window)) { el.classList.add("is-animated"); return; }
    if (HW.builder) {
      // A redraw (an edit) plays it again only when its animation changed.
      var id = el.getAttribute("data-hw-id") || "";
      var sig = ANIM_ATTRS.map(function (a) { return el.getAttribute(a); }).join("|");
      if (id && playedInBuilder[id] === sig) { el.classList.add("is-animated"); return; }
      if (id) playedInBuilder[id] = sig;
    }
    new Entrance(el);
  });

  /* ———— Scrolling animations (Settings > Animations > Scrolling Animation) ———— */
  var colorProbe = null;
  function rgba(c) {
    if (!c) return null;
    if (!colorProbe) { colorProbe = document.createElement("i"); colorProbe.style.display = "none"; document.body.appendChild(colorProbe); }
    colorProbe.style.color = "";
    colorProbe.style.color = c;
    var m = /rgba?\(([^)]+)\)/.exec(getComputedStyle(colorProbe).color);
    if (!m) return null;
    var p = m[1].split(/[,\s/]+/).filter(Boolean).map(Number);
    return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1];
  }
  var SCROLL_PROPS = ["x", "y", "opacity", "blur", "rotation", "scale", "color", "background_color"];
  var IDENTITY = { x: 0, y: 0, opacity: 1, blur: 0, rotation: 0, scale: 1 };

  function Parallax(el, opts) {
    this.el = el;
    this.opts = opts;
    var adv = opts.advanced || {};
    this.ease = HW.easeFn(adv.ease || "linear");
    this.scrub = HW.ms(adv.scrub, 0);
    this.tracks = [];
    var self = this;
    SCROLL_PROPS.forEach(function (prop) {
      var v = opts[prop];
      if (!v || typeof v !== "object") return;
      var has = function (x) { return x !== undefined && x !== null && x !== ""; };
      if (!has(v.start) && !has(v.end)) return;
      var trig = v.trigger;
      var range = Array.isArray(trig) ? trig : (typeof trig === "number" || (typeof trig === "string" && trig !== "") ? [Number(trig), 100] : [0, 100]);
      self.tracks.push({ prop: prop, start: v.start, middle: v.middle, end: v.end, range: range, shown: null, has: has });
    });
    if (adv.origin && typeof adv.origin === "object") el.style.transformOrigin = (adv.origin.x || 50) + "% " + (adv.origin.y || 50) + "%";
    if (self.tracks.some(function (t) { return t.prop === "color" || t.prop === "background_color"; })) {
      var cs = getComputedStyle(el);
      this.original = { color: cs.color, background_color: cs.backgroundColor };
    }
    if (adv.debug) this.markers();
  }
  Parallax.prototype.trigger = function () {
    var adv = this.opts.advanced || {};
    if (adv.relative_to === "page") return document.documentElement;
    if (adv.relative_to === "custom" && adv.relative_selector) {
      try { var t = document.querySelector(adv.relative_selector); if (t) return t; } catch (_) {}
    }
    return this.el;
  };
  Parallax.prototype.progress = function (range) {
    var vh = window.innerHeight, t = this.trigger();
    var r = t === document.documentElement ? { top: -window.scrollY, bottom: document.documentElement.scrollHeight - window.scrollY } : t.getBoundingClientRect();
    var bottom = (100 - range[0]) / 100 * vh;      // starts: the trigger's top here
    var top = (100 - range[1]) / 100 * vh;         // ends: the trigger's bottom here
    var span = (r.bottom - r.top) + bottom - top;
    if (span <= 0) return r.top < bottom ? 1 : 0;
    return Math.max(0, Math.min(1, (bottom - r.top) / span));
  };
  function lerpValue(prop, a, b, t, orig) {
    if (prop === "color" || prop === "background_color") {
      var ca = rgba(a || orig), cb = rgba(b || orig);
      if (!ca || !cb) return b || a;
      var out = ca.map(function (x, i) { return x + (cb[i] - x) * t; });
      return "rgba(" + Math.round(out[0]) + "," + Math.round(out[1]) + "," + Math.round(out[2]) + "," + out[3].toFixed(3) + ")";
    }
    var ua = HW.unit(a === undefined || a === null || a === "" ? IDENTITY[prop] : a, prop === "x" || prop === "y" ? "px" : "");
    var ub = HW.unit(b === undefined || b === null || b === "" ? IDENTITY[prop] : b, prop === "x" || prop === "y" ? "px" : "");
    if (!ua || !ub) return null;
    var unit = ub.unit || ua.unit;
    return { n: ua.n + (ub.n - ua.n) * t, unit: unit };
  }
  Parallax.prototype.valueAt = function (tr, p) {
    var e = this.ease, orig = this.original ? this.original[tr.prop] : null;
    var s = tr.start, m = tr.middle, en = tr.end;
    if (tr.has(s) && tr.has(en) && tr.has(m)) {
      return p < 0.5 ? lerpValue(tr.prop, s, m, e(p * 2), orig) : lerpValue(tr.prop, m, en, e((p - 0.5) * 2), orig);
    }
    if (tr.has(s) && tr.has(en)) return lerpValue(tr.prop, s, en, e(p), orig);
    if (tr.has(s)) return lerpValue(tr.prop, s, null, e(p), orig);
    return lerpValue(tr.prop, null, en, e(p), orig);
  };
  Parallax.prototype.update = function (dt) {
    var self = this, el = this.el;
    if ((this.opts.advanced || {}).disable_at && HW.atBreakpoint(this.opts.advanced.disable_at)) { this.clear(); return false; }
    var moving = false, active = false;
    var tf = { x: null, y: null, rotation: null, scale: null };
    this.tracks.forEach(function (tr) {
      var target = self.progress(tr.range);
      if (target > 0 && target < 1) active = true;
      if (tr.shown === null || !self.scrub) tr.shown = target;
      else {
        var k = Math.min(1, dt / self.scrub);
        tr.shown += (target - tr.shown) * k;
        if (Math.abs(target - tr.shown) < 0.0005) tr.shown = target; else moving = true;
      }
      var v = self.valueAt(tr, tr.shown);
      if (v === null || v === undefined) return;
      if (tr.prop === "opacity") el.style.opacity = v.n;
      else if (tr.prop === "blur") el.style.filter = "blur(" + v.n + "px)";
      else if (tr.prop === "color") el.style.color = v;
      else if (tr.prop === "background_color") el.style.backgroundColor = v;
      else tf[tr.prop] = v;
    });
    var parts = [];
    if (tf.x || tf.y) parts.push("translate(" + (tf.x ? tf.x.n + tf.x.unit : "0px") + "," + (tf.y ? tf.y.n + tf.y.unit : "0px") + ")");
    if (tf.rotation) parts.push("rotate(" + tf.rotation.n + "deg)");
    if (tf.scale) parts.push("scale(" + tf.scale.n + ")");
    if (parts.length) el.style.transform = parts.join(" ");
    el.classList.toggle("is-parallax-active", active);
    return moving;
  };
  Parallax.prototype.clear = function () {
    ["opacity", "filter", "color", "backgroundColor", "transform"].forEach((function (k) { this.el.style[k] = ""; }).bind(this));
    this.tracks.forEach(function (tr) { tr.shown = null; });
  };
  Parallax.prototype.markers = function () {
    var self = this;
    this.tracks.slice(0, 1).forEach(function (tr) {
      [["start", 100 - tr.range[0], "#2a9d4b"], ["end", 100 - tr.range[1], "#d33"]].forEach(function (m) {
        var line = document.createElement("div");
        line.className = "hw-scroll-marker";
        line.style.cssText = "position:fixed;left:0;right:0;height:0;border-top:1px dashed " + m[2] + ";top:" + m[1] + "%;z-index:99999;pointer-events:none;font:11px/1 monospace;color:" + m[2];
        line.textContent = "scroller-" + m[0] + " (" + (self.el.className.split(" ")[1] || "") + ")";
        document.body.appendChild(line);
      });
    });
  };
  var parallaxes = [], parallaxQueued = false, lastFrame = 0;
  function frame(now) {
    parallaxQueued = false;
    var dt = lastFrame ? now - lastFrame : 16;
    lastFrame = now;
    var again = false;
    parallaxes.forEach(function (p) {
      if (p.update(dt)) again = true;
      p.el.classList.add("is-animating");
      clearTimeout(p.idle);
      p.idle = setTimeout(function () { p.el.classList.remove("is-animating"); }, 300);
    });
    if (again) queueParallax();
    else lastFrame = 0;
  }
  function queueParallax() {
    if (!parallaxQueued) { parallaxQueued = true; requestAnimationFrame(frame); }
  }
  HW.component("[data-hw-scroll]", function (el) {
    if (HW.reducedMotion()) return;
    var opts;
    try { opts = JSON.parse(el.getAttribute("data-hw-scroll") || "{}"); } catch (_) { return; }
    if (!opts.enabled) return;
    parallaxes.push(new Parallax(el, opts));
    if (parallaxes.length === 1) {
      window.addEventListener("scroll", queueParallax, { passive: true });
      window.addEventListener("resize", queueParallax, { passive: true });
    }
    queueParallax();
  });

  /* ———— Sticky (Settings > Animations > Sticky) ———— */
  // To the parent: CSS (position: sticky). To the viewport, a selector, or
  // centered: pinned here while the page scrolls past.
  function Sticky(el, opts) {
    this.el = el;
    this.opts = opts;
    var self = this;
    this.onScroll = function () { self.update(); };
    window.addEventListener("scroll", this.onScroll, { passive: true });
    window.addEventListener("resize", function () { self.unpin(); self.update(); }, { passive: true });
    this.update();
  }
  Sticky.prototype.offset = function () {
    var u = HW.unit(HW.responsive(this.opts.offset), "px");
    return u ? Math.max(u.n, 0) : 0;
  };
  Sticky.prototype.endTrigger = function () {
    var o = this.opts;
    if (o.relative_to === "viewport") return document.body;
    if (o.relative_to === "custom" && o.relative_selector) {
      try { var t = document.querySelector(o.relative_selector); if (t) return t; } catch (_) {}
    }
    return this.el.parentElement || document.body;
  };
  Sticky.prototype.unpin = function () {
    var s = this.el.style;
    if (this.spacer) { this.spacer.remove(); this.spacer = null; }
    s.position = s.top = s.left = s.width = s.translate = "";
    this.el.classList.remove("is-sticky", "hw-sticky-on");
    this.pinned = false;
  };
  Sticky.prototype.update = function () {
    var o = this.opts, el = this.el;
    if (!o.position || o.position === "none") return;
    if (o.disable_at && HW.atBreakpoint(o.disable_at)) { this.unpin(); return; }
    if ((o.relative_to || "parent") === "parent") {
      // CSS keeps it (builder/elements/_settings.css); center needs its half height.
      if (o.position === "center") el.style.setProperty("--hw-sticky-half", (el.offsetHeight / 2) + "px");
      return;
    }
    var off = this.offset(), vh = window.innerHeight;
    var ref = this.spacer || el;
    var rect = ref.getBoundingClientRect();
    var h = el.offsetHeight;
    var pinTop = o.position === "bottom" ? vh - off - h : o.position === "center" ? (vh - h) / 2 + off : off;
    var end = this.endTrigger().getBoundingClientRect().bottom;
    var before = rect.top > pinTop;
    var after = this.endTrigger() !== document.body && end < pinTop + h;
    if (before) { this.unpin(); return; }
    if (!this.pinned) {
      this.spacer = document.createElement("div");
      this.spacer.className = "hw-sticky-spacer";
      this.spacer.style.cssText = "height:" + h + "px;width:" + rect.width + "px;flex:none;margin:0;padding:0;";
      el.parentNode.insertBefore(this.spacer, el);
      this.pinned = true;
      el.classList.add("is-sticky", "hw-sticky-on");
      rect = this.spacer.getBoundingClientRect();
    }
    var sr = this.spacer.getBoundingClientRect();
    if (after) {
      // Past the end: it moves on with what it was pinned to.
      el.style.position = "fixed";
      el.style.top = (end - h) + "px";
    } else {
      el.style.position = "fixed";
      el.style.top = pinTop + "px";
    }
    el.style.left = sr.left + "px";
    el.style.width = sr.width + "px";
  };
  HW.component("[data-hw-sticky]", function (el) {
    var opts;
    try { opts = JSON.parse(el.getAttribute("data-hw-sticky") || "{}"); } catch (_) { return; }
    if (!opts || !opts.position || opts.position === "none") return;     // the sticky header's own marker
    new Sticky(el, opts);
  });

  /* ———— Interactions (Settings > Interactions) ———— */
  // Interactions saved before Hyprweb took Breakdance's, in its shape.
  var OLD_TRIGGERS = { click: "click", mouseenter: "mouse_enter", mouseleave: "mouse_leave", in_view: "scroll_into_view",
    out_view: "scroll_out_of_view", page_load: "page_loaded" };
  var OLD_ACTIONS = { toggle_class: "toggle_class", add_class: "add_class", remove_class: "remove_class", toggle: "toggle_element",
    show: "show_element", hide: "hide_element", toggle_attribute: "toggle_attribute", open_popup: "control_popup",
    close_popup: "control_popup", scroll_to: "scroll_to", copy: "copy_text" };
  function upgradeInteraction(ix) {
    if (!ix || Array.isArray(ix.actions) || !ix.action) return ix;
    var a = { name: OLD_ACTIONS[ix.action] || ix.action, target: "this_element", legacy: true };
    var v = ix.value || "";
    if (ix.target === "selector") { a.target = "custom"; a.css_selector = ix.selector; a.match = "everywhere"; }
    else if (ix.target === "parent" || ix.target === "next") a.target = ix.target;
    if (/_class$/.test(ix.action)) a.css_class = v;
    if (ix.action === "toggle_attribute") a.attribute_name = v;
    if (ix.action === "open_popup") { a.popup = v; a.popup_action = "open"; }
    if (ix.action === "close_popup") { a.popup = ""; a.popup_action = "close"; }
    if (ix.action === "scroll_to") { a.target = "custom"; a.css_selector = v; a.match = "everywhere"; }
    if (ix.action === "copy") a.text = v;
    return { trigger: OLD_TRIGGERS[ix.trigger] || ix.trigger, target: "this_element", actions: [a], legacy: true };
  }
  function cleanClass(s) { s = String(s || "").trim(); return s.charAt(0) === "." ? s.slice(1) : s; }
  function randomIn(value) {
    return String(value || "").replace(/\{random:(-?\d+),(-?\d+)}/g, function (_, a, b) {
      var lo = Math.min(+a, +b), hi = Math.max(+a, +b);
      return String(Math.floor(Math.random() * (hi - lo + 1) + lo));
    });
  }
  function nodeIndex(n) { return n && n.parentElement ? Array.prototype.indexOf.call(n.parentElement.children, n) + 1 : 1; }
  function matching(source, node, match, selector) {
    if (!selector) return [];
    var sel = String(selector).replace(/\{(\w+)(?:\s+([^}]+))?\}/g, function (all, key, param) {
      if (key === "index") return String(nodeIndex(node));
      if (key === "parent_index") {
        var p = param ? node.closest(param) : node.parentElement;
        return p ? String(nodeIndex(p)) : "";
      }
      return all;
    });
    try {
      if (match === "limit_to_this_element") return Array.prototype.slice.call(source.querySelectorAll(sel));
      if (match === "closest_parent") { var c = node.closest(sel); return c ? [c] : []; }
      if (match === "children_of_target") return Array.prototype.slice.call(node.querySelectorAll(sel));
      return Array.prototype.slice.call(document.querySelectorAll(sel));
    } catch (_) { return []; }
  }
  function targetList(source, node, target, selector, match) {
    if (target === "custom") return matching(source, node, match, selector);
    if (target === "target") return [node];
    if (target === "parent") return source.parentElement ? [source.parentElement] : [];
    if (target === "next") return source.nextElementSibling ? [source.nextElementSibling] : [];
    return [source];
  }
  var ACTIONS = {
    add_class: function (e, t, a) { if (a.css_class) t.classList.add(cleanClass(a.css_class)); },
    remove_class: function (e, t, a) { if (a.css_class) t.classList.remove(cleanClass(a.css_class)); },
    toggle_class: function (e, t, a) { if (a.css_class) t.classList.toggle(cleanClass(a.css_class)); },
    hide_element: function (e, t) { t.style.display = "none"; if (t.hidden) t.hidden = false; },
    show_element: function (e, t, a) {
      if (t.hidden) t.hidden = false;
      if (t.style.display === "none") t.style.display = "";
      if (getComputedStyle(t).display === "none") t.style.display = a.display || "block";
    },
    toggle_element: function (e, t, a) {
      if (t.hidden || getComputedStyle(t).display === "none") ACTIONS.show_element(e, t, a); else ACTIONS.hide_element(e, t, a);
    },
    set_variable: function (e, t, a) {
      var name = "--" + String(a.variable_name || "").replace(/^--/, "");
      if (a.variable_value === undefined || a.variable_value === null) t.style.removeProperty(name);
      else t.style.setProperty(name, randomIn(a.variable_value));
    },
    set_attribute: function (e, t, a) { if (a.attribute_name) t.setAttribute(a.attribute_name, randomIn(a.attribute_value || "")); },
    remove_attribute: function (e, t, a) { if (a.attribute_name) t.removeAttribute(a.attribute_name); },
    toggle_attribute: function (e, t, a) {
      if (!a.attribute_name) return;
      if (a.legacy) { t.setAttribute(a.attribute_name, t.getAttribute(a.attribute_name) === "true" ? "false" : "true"); return; }
      if (t.hasAttribute(a.attribute_name)) t.removeAttribute(a.attribute_name);
      else t.setAttribute(a.attribute_name, randomIn(a.attribute_value || ""));
    },
    scroll_to: function (e, t, a) {
      var offset = Number(a.scroll_offset) || 0;
      setTimeout(function () {
        window.scrollTo({ top: t.getBoundingClientRect().top + window.scrollY - offset, behavior: "smooth" });
      }, HW.ms(a.scroll_delay, 0));
    },
    focus: function (e, t) { if (t.focus) t.focus(); },
    blur: function (e, t) { if (t.blur) t.blur(); },
    javascript_function: function (e, t, a) {
      var fn = a.js_function_name && window[a.js_function_name];
      if (typeof fn === "function") fn(e, t, a);
      else console.log("[INTERACTIONS] Function " + a.js_function_name + " not found.");
    },
    control_popup: function (e, t, a) {
      if (!a.popup && a.popup_action === "close") { if (HW.closePopups) HW.closePopups(); return; }
      if (HW.popup) HW.popup(a.popup, a.popup_action || "open");
    },
    copy_text: function (e, t, a) { if (navigator.clipboard) navigator.clipboard.writeText(a.text || ""); }
  };
  HW.interactionActions = ACTIONS;
  function actionDisabled(a) {
    if (!a.name) return true;
    var list = (a.advanced && a.advanced.disable_at) || [];
    if (!Array.isArray(list)) list = [list];
    var now = HW.currentBreakpoint();
    return list.some(function (b) { return bpId(b) === now; });
  }
  function runAction(event, node, source, a) {
    if (actionDisabled(a)) return;
    var fn = ACTIONS[a.name];
    if (!fn) return;
    targetList(source, node, a.target, a.css_selector, a.match).forEach(function (t) { fn(event, t, a); });
  }
  function once(a, fn) {
    var done = false;
    return function (e) {
      if (a.advanced && a.advanced.run_only_once && done) return;
      done = true;
      fn(e);
    };
  }
  var TRIGGERS = {
    click: function (a, src, node, ix) {
      node.addEventListener("click", once(a, function (e) { if (ix.legacy && a.name !== "copy_text") e.preventDefault(); runAction(e, node, src, a); }));
    },
    mouse_enter: function (a, src, node) { node.addEventListener("mouseenter", once(a, function (e) { runAction(e, node, src, a); })); },
    mouse_leave: function (a, src, node) { node.addEventListener("mouseleave", once(a, function (e) { runAction(e, node, src, a); })); },
    scroll_into_view: function (a, src, node) { observeView(a, src, node, true); },
    scroll_out_of_view: function (a, src, node) { observeView(a, src, node, false); },
    page_loaded: function (a, src) { runAction(undefined, src, src, a); },
    page_scrolled: function (a, src, node) {
      var last = window.scrollY, done = false;
      window.addEventListener("scroll", function (e) {
        if (a.advanced && a.advanced.run_only_once && done) return;
        if (window.scrollY > last) { runAction(e, node, src, a); done = true; }
        last = window.scrollY;
      }, { passive: true });
    },
    key_down: function (a, src, node, ix) { keys("keydown", a, src, node, ix); },
    key_up: function (a, src, node, ix) { keys("keyup", a, src, node, ix); }
  };
  function observeView(a, src, node, into) {
    if (!("IntersectionObserver" in window)) return;
    var done = false;
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting === into && !(a.advanced && a.advanced.run_only_once && done)) { runAction(e, node, src, a); done = true; }
        if (a.advanced && a.advanced.run_only_once && done) io.disconnect();
      });
    }, { threshold: Number(a.threshold) || 0.5 });
    io.observe(node);
  }
  function keys(type, a, src, node, ix) {
    var done = false;
    document.addEventListener(type, function (e) {
      if (!(node === e.target || node.contains(e.target))) return;
      if (ix.shift_key && !e.shiftKey) return;
      if (ix.ctrl_key && !e.ctrlKey) return;
      if (a.advanced && a.advanced.run_only_once && done) return;
      if (!ix.key || String(e.key).toLowerCase() === String(ix.key).toLowerCase()) { runAction(e, node, src, a); done = true; }
    }, true);
  }
  HW.interactionTriggers = TRIGGERS;
  // In the builder's canvas a click selects and keys type.
  var BUILDER_OFF = { click: true, key_down: true, key_up: true };
  HW.component("[data-hw-ix]", function (el) {
    var list;
    try { list = JSON.parse(el.getAttribute("data-hw-ix") || "[]"); } catch (_) { return; }
    if (!Array.isArray(list)) return;
    list.map(upgradeInteraction).forEach(function (ix) {
      if (!ix || !ix.trigger || (HW.builder && BUILDER_OFF[ix.trigger])) return;
      var trig = TRIGGERS[ix.trigger] || (typeof window[ix.trigger] === "function" ? window[ix.trigger] : null);
      if (!trig) return;
      var nodes = targetList(el, el, ix.target, ix.css_selector, ix.match);
      nodes.forEach(function (node) {
        (ix.actions || []).forEach(function (a) { if (a) trig(a, el, node, ix); });
      });
    });
  });

  /* ———— The sticky header ———— */
  function stickyHeader() {
    var wrap = document.querySelector(".hw-header-wrap.is-sticky, .hw-header-wrap[data-hw-hide-on-scroll]");
    if (!wrap) return;
    var hide = wrap.hasAttribute("data-hw-hide-on-scroll");
    var last = scrollY;
    var onScroll = function () {
      var y = scrollY;
      wrap.classList.toggle("is-scrolled", y > 8);
      if (hide) wrap.classList.toggle("is-hidden", y > last && y > wrap.offsetHeight * 2);
      last = y;
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }

  /* ———— Forms ———— */
  /* Cloudflare Turnstile, for forms that ask for it (the site key comes
     from Settings > Security). */
  var turnstileLoading = null;
  function loadTurnstile() {
    if (window.turnstile) return Promise.resolve(window.turnstile);
    if (!turnstileLoading) {
      turnstileLoading = new Promise(function (resolve) {
        var s = document.createElement("script");
        s.src = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
        s.async = true;
        s.onload = function () { resolve(window.turnstile); };
        document.head.appendChild(s);
      });
    }
    return turnstileLoading;
  }
  HW.component("[data-hw-turnstile]", function (el) {
    var meta = document.querySelector('meta[name="hw-turnstile"]');
    if (HW.builder || !meta) return;
    loadTurnstile().then(function (t) { if (t) t.render(el, { sitekey: meta.content }); });
  });

  HW.component("form[data-hw-form]", function (form) {
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      if (HW.builder) return;
      var msg = form.querySelector(".hw-form__message");
      var btn = form.querySelector("[type=submit]");
      form.querySelectorAll(".hw-field__error").forEach(function (x) { x.textContent = ""; });
      form.classList.remove("is-sent", "has-error");
      if (btn) btn.disabled = true;
      var data = new FormData(form);
      data.append("hw_page", location.href);
      fetch(form.action, { method: "POST", body: data, headers: { Accept: "application/json", "X-HW-Form": "1" } })
        .then(function (r) { return r.json().catch(function () { return { ok: false, message: "Something went wrong." }; }); })
        .then(function (res) {
          if (btn) btn.disabled = false;
          if (res.redirect) { location.href = res.redirect; return; }
          if (msg) { msg.textContent = res.message || ""; msg.hidden = !res.message; }
          form.classList.add(res.ok ? "is-sent" : "has-error");
          Object.keys(res.errors || {}).forEach(function (name) {
            var err = form.querySelector('[data-error-for="' + name + '"]');
            if (err) err.textContent = res.errors[name];
          });
          if (res.ok) {
            form.reset();
            if (form.getAttribute("data-hw-hide-on-success") !== null) form.querySelector(".hw-form__fields").hidden = true;
            if (form.getAttribute("data-hw-close-popup") !== null) setTimeout(HW.closePopups, 1500);
          }
        })
        .catch(function () {
          if (btn) btn.disabled = false;
          if (msg) { msg.textContent = "Can't reach the site. Try again."; msg.hidden = false; }
          form.classList.add("has-error");
        });
    });
  });

  /* ———— Lightbox ———— */
  HW.lightbox = function (items, start) {
    if (HW.builder || !items.length) return;
    var i = start || 0;
    var box = document.createElement("div");
    box.className = "hw-lightbox";
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-modal", "true");
    box.innerHTML = '<img alt=""><div class="hw-lightbox__caption"></div><button class="hw-lightbox__close" aria-label="Close">×</button>' +
      (items.length > 1 ? '<button class="hw-lightbox__prev" aria-label="Previous">‹</button><button class="hw-lightbox__next" aria-label="Next">›</button>' : "");
    var img = box.querySelector("img");
    var cap = box.querySelector(".hw-lightbox__caption");
    var show = function () {
      img.src = items[i].src;
      img.alt = items[i].alt || "";
      cap.textContent = items[i].caption || "";
    };
    var close = function () { box.remove(); document.removeEventListener("keydown", key); document.documentElement.classList.remove("hw-no-scroll"); };
    var key = function (e) {
      if (e.key === "Escape") close();
      if (e.key === "ArrowRight") { i = (i + 1) % items.length; show(); }
      if (e.key === "ArrowLeft") { i = (i - 1 + items.length) % items.length; show(); }
    };
    box.addEventListener("click", function (e) {
      if (e.target.closest(".hw-lightbox__next")) { i = (i + 1) % items.length; show(); }
      else if (e.target.closest(".hw-lightbox__prev")) { i = (i - 1 + items.length) % items.length; show(); }
      else if (e.target === box || e.target.closest(".hw-lightbox__close")) close();
    });
    document.addEventListener("keydown", key);
    document.body.appendChild(box);
    document.documentElement.classList.add("hw-no-scroll");
    show();
  };

  document.addEventListener("click", function (e) {
    if (HW.builder) return;
    var a = e.target.closest && e.target.closest("a[data-hw-lightbox]");
    if (!a) return;
    e.preventDefault();
    var group = a.getAttribute("data-hw-lightbox");
    var links = group ? Array.prototype.slice.call(document.querySelectorAll('a[data-hw-lightbox="' + group + '"]')) : [a];
    var items = links.map(function (l) {
      var im = l.querySelector("img");
      return { src: l.getAttribute("href"), alt: im ? im.alt : "", caption: l.getAttribute("data-caption") || "" };
    });
    HW.lightbox(items, links.indexOf(a));
  });

  // Element components register after this file, in the same bundle
  // (/hw/runtime.js): start once the whole bundle has run.
  HW.ready(function () { setTimeout(start, 0); });
  function start() {
    HW.init(document);
    stickyHeader();
  }
})();

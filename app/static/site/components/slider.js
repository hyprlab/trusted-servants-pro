/* The slider atom: starts Swiper on every .hw-swiper-wrapper (Advanced
   Slider, Basic Slider, the Gallery's slider) from the Slider section's
   settings in its data-hw-swiper attribute. Breakdance's breakdance-swiper.js,
   for Swiper 8, which is loaded from static/vendor on the first page that
   needs it. In the builder's canvas it plays as on the site, waiting while
   the pointer is on it, but doesn't loop (a loop's copies would repeat the
   elements in it) or take drags, and it keeps its slide when redrawn. */
(function () {
  "use strict";
  var BASE = "/static/vendor/swiper-8.0.3/";
  // builder/breakpoints.py: each breakpoint applies at or below its width.
  var BREAKPOINTS = [["base", Infinity], ["tablet_landscape", 1119], ["tablet_portrait", 1023],
    ["phone_landscape", 767], ["phone_portrait", 479]];
  var IDS = BREAKPOINTS.map(function (b) { return b[0]; });
  var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var loading = null;
  var instances = [];
  var remembered = {};

  function load() {
    if (window.Swiper) return Promise.resolve(window.Swiper);
    if (loading) return loading;
    loading = new Promise(function (resolve, reject) {
      var pending = 2;
      function done() { if (--pending === 0) resolve(window.Swiper); }
      var css = document.createElement("link");
      css.rel = "stylesheet";
      css.href = BASE + "swiper-bundle.min.css";
      css.onload = done;
      css.onerror = done;
      // First in <head>, so the page's own rules come after Swiper's.
      document.head.insertBefore(css, document.head.firstChild);
      var js = document.createElement("script");
      js.src = BASE + "swiper-bundle.min.js";
      js.onload = done;
      js.onerror = reject;
      document.head.appendChild(js);
    });
    return loading;
  }

  /* ———— Values ———— */

  function breakpoint() {
    var w = window.innerWidth, id = "base";
    BREAKPOINTS.forEach(function (b) { if (w <= b[1]) id = b[0]; });
    return id;
  }

  function atOrBelow(bp) {
    if (Array.isArray(bp)) bp = bp[0];
    var i = IDS.indexOf(bp);
    return i !== -1 && IDS.indexOf(breakpoint()) >= i;
  }

  function isResponsive(v) {
    return !!v && typeof v === "object" && !Array.isArray(v) && Object.keys(v).some(function (k) { return k.charAt(0) === "@"; });
  }

  // A responsive value at the current breakpoint: its own, else the nearest larger one's.
  function at(v) {
    if (!isResponsive(v)) return v;
    for (var i = IDS.indexOf(breakpoint()); i >= 0; i--) {
      var x = v["@" + IDS[i]];
      if (x !== undefined && x !== null && x !== "") return x;
    }
    return undefined;
  }

  function num(v, dflt) {
    v = at(v);
    if (v === undefined || v === null || v === "") return dflt;
    var n = parseFloat(v);
    return isFinite(n) ? n : dflt;
  }

  function get(obj, path) {
    return path.split(".").reduce(function (o, k) { return o && typeof o === "object" ? o[k] : undefined; }, obj);
  }

  /* ———— Slides per view, per group and the space between, per breakpoint ———— */

  function setBreakpoint(swiper, s) {
    var adv = s.advanced || {};
    var loop = s.infinite === "enabled" && !HW.builder;
    var alwaysOne = s.effect === "fade" || s.effect === "flip" || atOrBelow(adv.one_per_view_at);
    var perView = alwaysOne ? 1 : num(adv.slides_per_view, 1);
    var perGroup = alwaysOne ? 1 : num(adv.slides_per_group, 1);
    var needsReLoop = loop && (perView !== swiper.params.slidesPerView || perGroup !== swiper.params.slidesPerGroup);
    swiper.params.slidesPerView = perView;
    swiper.params.slidesPerGroup = perGroup;
    swiper.params.spaceBetween = num(adv.between_slides, 0);
    var active = swiper.activeIndex, looped = swiper.loopedSlides || 0;
    if (needsReLoop && swiper.initialized) {
      swiper.loopDestroy();
      swiper.loopCreate();
      swiper.updateSlides();
      swiper.slideTo(active - looped + swiper.loopedSlides, 0, false);
    } else {
      swiper.updateSlides();
      swiper.slideReset(0);
    }
  }

  /* ———— Entrance animations of the slides that come into view ————
     Each slide that comes into view gets "hw:reset-animations" and then
     "hw:play-animations" ({delay} in seconds), as Breakdance's slides do.
     When nothing handles them (preventDefault), the elements' entrance
     animations are replayed here. */

  function animated(slide) {
    return Array.prototype.slice.call(slide.querySelectorAll("[data-hw-anim]"));
  }

  function resetAnimations(slide) {
    var ev = new CustomEvent("hw:reset-animations", { bubbles: true, cancelable: true });
    if (!slide.dispatchEvent(ev)) return;
    animated(slide).forEach(function (el) {
      el.style.transition = "none";
      el.classList.remove("is-in");
      void el.offsetWidth;
      el.style.transition = "";
    });
  }

  function playAnimations(slide, delay) {
    var ev = new CustomEvent("hw:play-animations", { bubbles: true, cancelable: true, detail: { delay: delay / 1000 } });
    if (!slide.dispatchEvent(ev)) return;
    setTimeout(function () { animated(slide).forEach(function (el) { el.classList.add("is-in"); }); }, delay);
  }

  function supportAnimations(swiper, s) {
    var playOn = (s.advanced && s.advanced.play_animations_on) || "transition_end";
    var last = swiper.visibleSlides || [];
    function visible() { return Array.prototype.slice.call(swiper.visibleSlides || []); }
    swiper.on("sliderFirstMove", function () {
      var shown = visible();
      Array.prototype.slice.call(swiper.slides || []).forEach(function (slide) {
        if (shown.indexOf(slide) === -1) resetAnimations(slide);
      });
    });
    swiper.on("slideChange", function () {
      var delay = playOn === "transition_start" ? 0 : swiper.params.speed * 0.3;
      visible().filter(function (x) { return Array.prototype.indexOf.call(last, x) === -1; }).forEach(function (slide) {
        resetAnimations(slide);
        playAnimations(slide, delay);
      });
      last = visible();
    });
  }

  /* ———— Starting one ———— */

  function child(el, cls) {
    for (var i = 0; i < el.children.length; i++) {
      if (el.children[i].classList.contains(cls)) return el.children[i];
    }
    return null;
  }

  function start(wrapper) {
    // Swipers whose element the canvas has redrawn away.
    instances = instances.filter(function (sw) {
      if (sw.el && sw.el.isConnected) return true;
      try { sw.destroy(true, true); } catch (_) { /* already gone */ }
      return false;
    });
    var container = child(wrapper, "swiper");
    if (!container) return;
    var config = {};
    try { config = JSON.parse(wrapper.getAttribute("data-hw-swiper") || "{}"); } catch (_) { config = {}; }
    var s = config.settings || {};
    var pag = config.pagination || {};
    var adv = s.advanced || {};
    var builder = HW.builder;
    var key = (wrapper.parentElement && wrapper.parentElement.getAttribute("data-hw-id")) || "";
    var coverflow = s.effect === "coverflow";
    var autoplay = s.autoplay === "enabled" && !reduced;
    var pagEl = child(wrapper, "swiper-pagination");
    var nextEl = child(wrapper, "swiper-button-next"), prevEl = child(wrapper, "swiper-button-prev");
    var options = {
      speed: num(s.speed, 1000),
      loop: s.infinite === "enabled" && !builder,
      autoplay: autoplay ? {
        delay: num(get(s, "autoplay_settings.speed"), 3000),
        // In the canvas it waits while the pointer is on it, to edit a slide.
        pauseOnMouseEnter: builder || !!get(s, "autoplay_settings.pause_on_hover"),
        disableOnInteraction: !!get(s, "autoplay_settings.stop_on_interaction"),
        stopOnLastSlide: s.infinite !== "enabled",
      } : false,
      effect: s.effect || "slide",
      pagination: pagEl ? { el: pagEl, type: pag.type || "bullets", clickable: true } : false,
      navigation: nextEl || prevEl ? { nextEl: nextEl, prevEl: prevEl } : false,
      keyboard: !adv.disable_keyboard_control,
      mousewheel: adv.swipe_on_scroll ? { releaseOnEdges: true } : false,
      autoHeight: !!adv.auto_height,
      loopPreventsSlide: false,
      // Breakdance always centers coverflow: it looks wrong otherwise.
      centeredSlides: coverflow ? true : !!s.center_slides,
      watchSlidesProgress: true,
      parallax: true,
      direction: "horizontal",
      a11y: { slideRole: "" },
      initialSlide: num(adv.initial_slide, 0),
    };
    if (coverflow) {
      options.coverflowEffect = {
        rotate: num(get(s, "coverflow.rotate"), 50),
        slideShadows: !!get(s, "coverflow.shadow"),
        depth: num(get(s, "coverflow.depth"), 100),
        stretch: num(get(s, "coverflow.stretch"), 0),
      };
    }
    if (s.effect === "fade") options.fadeEffect = { crossFade: true };
    if (builder) {
      // Swiper would swallow the canvas's clicks and drags.
      options.preventClicksPropagation = false;
      options.preventClicks = false;
      options.simulateTouch = false;
      options.allowTouchMove = false;
      if (key && remembered[key] !== undefined) options.initialSlide = remembered[key];
    }
    var swiper = new window.Swiper(container, options);
    setBreakpoint(swiper, s);
    supportAnimations(swiper, s);
    swiper.on("resize", function () { setBreakpoint(swiper, s); });
    if (builder && key) {
      swiper.on("slideChange", function () { remembered[key] = swiper.realIndex; });
      // The canvas selecting an element inside a slide shows that slide.
      wrapper.addEventListener("hw:select", function (e) {
        var slide = e.target.closest && e.target.closest(".swiper-slide");
        if (!slide || slide.parentElement !== swiper.wrapperEl) return;
        swiper.slideTo(Array.prototype.indexOf.call(swiper.slides, slide), 0);
      });
    }
    instances.push(swiper);
  }

  HW.component(".hw-swiper-wrapper", function (wrapper) {
    load().then(function () { if (wrapper.isConnected) start(wrapper); }, function () { /* Swiper didn't load */ });
  });
})();

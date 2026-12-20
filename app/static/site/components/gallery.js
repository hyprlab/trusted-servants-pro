/* Gallery (Breakdance's): masonry rows, the filter bar of several
   galleries, and the slider (Swiper 8, static/vendor/, loaded the first time
   a page has one). The lightbox is lightbox.js; justified rows are CSS. */
(function () {
  "use strict";
  var SWIPER = "/static/vendor/swiper-8.0.3/swiper-bundle.min";
  var BPS = [["tablet_landscape", 1119], ["tablet_portrait", 1023], ["phone_landscape", 767], ["phone_portrait", 479]];

  HW.loadScript = HW.loadScript || function (src) {
    HW._scripts = HW._scripts || {};
    if (!HW._scripts[src]) {
      HW._scripts[src] = new Promise(function (resolve, reject) {
        var s = document.createElement("script");
        s.src = src;
        s.async = true;
        s.onload = resolve;
        s.onerror = reject;
        document.head.appendChild(s);
      });
    }
    return HW._scripts[src];
  };
  function loadStyle(href) {
    if (document.querySelector('link[href="' + href + '"]')) return;
    var l = document.createElement("link");
    l.rel = "stylesheet";
    l.href = href;
    document.head.insertBefore(l, document.head.firstChild);
  }

  // The breakpoints in force now, smallest last ("base" first).
  function activeBps() {
    var w = window.innerWidth;
    var out = ["base"];
    BPS.forEach(function (b) { if (w <= b[1]) out.push(b[0]); });
    return out;
  }
  // A value as it applies now: its own at the current breakpoint, else the
  // nearest larger one's.
  function atBp(v) {
    if (!v || typeof v !== "object" || Array.isArray(v)) return v;
    if (!Object.keys(v).some(function (k) { return k.charAt(0) === "@"; })) return v;
    var bps = activeBps();
    for (var i = bps.length - 1; i >= 0; i--) {
      var x = v["@" + bps[i]];
      if (x !== undefined && x !== null && x !== "") return x;
    }
    return undefined;
  }
  function num(v, d) {
    v = atBp(v);
    if (v && typeof v === "object") v = v.number;
    var n = parseFloat(v);
    return isFinite(n) ? n : d;
  }
  function below(bp) {
    if (!bp) return false;
    if (bp === "base") return true;
    return activeBps().indexOf(bp) !== -1;
  }

  HW.component(".hw-gallery", function (el) {
    var items = el.querySelector(":scope .hw-gallery__items");
    if (!items) return;
    var opts = {};
    try { opts = JSON.parse(el.getAttribute("data-hw-gallery") || "{}"); } catch (e) { opts = {}; }
    var swiper = null;

    // ———— Masonry ————
    function masonry() {
      if (!items.classList.contains("hw-gallery--masonry")) return;
      var gap = parseFloat(getComputedStyle(items).columnGap) || 0;
      items.classList.add("is-laid-out");
      Array.prototype.forEach.call(items.children, function (item) {
        if (!item.classList.contains("hw-gallery__item")) return;
        var fig = item.firstElementChild || item;
        item.style.setProperty("--hw-span", Math.ceil(fig.getBoundingClientRect().height + gap));
      });
    }
    if (items.classList.contains("hw-gallery--masonry")) {
      items.querySelectorAll("img").forEach(function (im) { if (!im.complete) im.addEventListener("load", masonry); });
      if ("ResizeObserver" in window) new ResizeObserver(function () { masonry(); }).observe(items);
      masonry();
    }

    // ———— Filter bar ————
    var tabs = Array.prototype.slice.call(el.querySelectorAll(".hw-gtabs__tab"));
    var select = el.querySelector(".hw-gtabs__select");
    function filter(value) {
      Array.prototype.forEach.call(items.querySelectorAll(":scope > .hw-gallery__item"), function (it) {
        var show = value === "all" || it.getAttribute("data-category") === String(value);
        it.hidden = !show;
      });
      tabs.forEach(function (t) {
        var on = t.getAttribute("data-value") === String(value);
        t.classList.toggle("is-active", on);
        t.setAttribute("aria-selected", on ? "true" : "false");
      });
      if (select) {
        Array.prototype.forEach.call(select.options, function (o) { o.selected = o.getAttribute("data-value") === String(value); });
      }
      masonry();
      if (swiper) { swiper.update(); swiper.slideTo(0, 0); }
    }
    if (tabs.length) {
      tabs.forEach(function (t) {
        t.addEventListener("click", function (e) { e.preventDefault(); filter(t.getAttribute("data-value")); });
      });
      if (select) {
        select.addEventListener("change", function () {
          var o = select.options[select.selectedIndex];
          filter(o ? o.getAttribute("data-value") : "all");
        });
      }
      filter(tabs[0].getAttribute("data-value"));
    }

    // ———— Slider ————
    var wrap = el.querySelector(":scope .hw-gallery__swiper");
    if (wrap) {
      loadStyle(SWIPER + ".css");
      HW.loadScript(SWIPER + ".js").then(function () { swiper = slider(wrap); }).catch(function () {});
    }
  });

  function slider(wrap) {
    if (!window.Swiper || wrap.__hwSwiper) return wrap.__hwSwiper || null;
    var data = {};
    try { data = JSON.parse(wrap.getAttribute("data-hw-swiper") || "{}"); } catch (e) { data = {}; }
    var s = data.settings || {};
    var pg = data.pagination || {};
    var adv = s.advanced || {};
    var auto = s.autoplay_settings || {};
    var effect = s.effect || "slide";
    var loop = s.infinite === "enabled";
    var config = {
      speed: num(s.speed, 1000),
      loop: loop,
      effect: effect,
      autoplay: s.autoplay === "enabled" && !window.matchMedia("(prefers-reduced-motion: reduce)").matches ? {
        delay: num(auto.speed, 3000), pauseOnMouseEnter: !!auto.pause_on_hover,
        disableOnInteraction: !!auto.stop_on_interaction, stopOnLastSlide: s.infinite !== "enabled",
      } : false,
      pagination: pg.type === "none" ? false : { el: wrap.querySelector(":scope > .swiper-pagination"), type: pg.type || "bullets", clickable: true },
      navigation: { nextEl: wrap.querySelector(":scope > .swiper-button-next"), prevEl: wrap.querySelector(":scope > .swiper-button-prev") },
      keyboard: !adv.disable_keyboard_control,
      mousewheel: adv.swipe_on_scroll ? { releaseOnEdges: true } : false,
      autoHeight: !!adv.auto_height,
      loopPreventsSlide: false,
      centeredSlides: effect === "coverflow" ? true : !!s.center_slides,
      watchSlidesProgress: true,
      initialSlide: num(adv.initial_slide, 0),
      a11y: { slideRole: "" },
    };
    if (effect === "coverflow") {
      var cf = s.coverflow || {};
      config.coverflowEffect = { rotate: num(cf.rotate, 50), depth: num(cf.depth, 100), stretch: num(cf.stretch, 0), slideShadows: !!cf.shadow };
    }
    if (effect === "fade") config.fadeEffect = { crossFade: true };
    if (HW.builder) Object.assign(config, { preventClicksPropagation: false, preventClicks: false, simulateTouch: false, allowTouchMove: false });
    if (!config.navigation.nextEl) config.navigation = false;
    function perView(sw) {
      var one = effect === "fade" || effect === "flip" || below(adv.one_per_view_at);
      sw.params.slidesPerView = one ? 1 : num(adv.slides_per_view, 1);
      sw.params.slidesPerGroup = one ? 1 : num(adv.slides_per_group, 1);
      sw.params.spaceBetween = num(adv.between_slides, 0);
    }
    config.slidesPerView = 1;
    var sw = new window.Swiper(wrap.querySelector(":scope > .swiper"), config);
    wrap.__hwSwiper = sw;
    var last = "";
    function apply() {
      var key = activeBps().join();
      if (key === last) return;
      last = key;
      perView(sw);
      if (loop) { sw.loopDestroy(); sw.loopCreate(); }
      sw.update();
      sw.slideTo(loop ? sw.loopedSlides || 0 : config.initialSlide, 0, false);
    }
    apply();
    sw.on("resize", apply);
    return sw;
  }
})();

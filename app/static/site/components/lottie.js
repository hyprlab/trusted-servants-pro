/* Lottie Animation (Breakdance's): loads the player (lottie-web, light
   build) the first time a page has one, then plays the animation between
   the chosen frames when it scrolls into view, on click, on hover or at
   once, with its speed, loops and reversing. The builder's canvas plays
   it as the site does. */
(function () {
  "use strict";
  var PLAYER = "/static/vendor/lottie-web-5.9.1/lottie_light.min.js";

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

  function lastFrame(anim) { return anim.currentFrame + 1 >= anim.totalFrames; }
  function playFromStart(anim) { if (anim.isPaused) anim.goToAndPlay(0); }
  function play(anim) {
    if (lastFrame(anim)) playFromStart(anim);
    else { anim.setDirection(1); anim.play(); }
  }

  HW.component("[data-hw-lottie]", function (el) {
    var s;
    try { s = JSON.parse(el.getAttribute("data-hw-lottie")); } catch (e) { return; }
    if (!s || !s.asset_url) return;
    if (s.trigger === "hover") s.reverse_on_finish = false;
    HW.loadScript(PLAYER).then(function () {
      if (!window.lottie || el.__hwLottie) return;
      var anim = window.lottie.loadAnimation({ container: el, renderer: "svg", loop: false, autoplay: false, path: s.asset_url });
      el.__hwLottie = anim;
      anim.addEventListener("DOMLoaded", function ready() {
        anim.removeEventListener("DOMLoaded", ready);
        var frames = s.frames || [0, 100];
        var total = anim.totalFrames;
        anim.playSegments([total * (Number(frames[0]) || 0) / 100, total * (Number(frames[1]) || 100) / 100], true);
        anim.stop();
        anim.setSpeed(Number(s.animation_speed) || 1);
        trigger(el, anim, s);
        loops(anim, s);
      });
    }).catch(function () {});
  });

  function trigger(el, anim, s) {
    var still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (s.trigger === "click") {
      el.addEventListener("click", function () { playFromStart(anim); });
    } else if (s.trigger === "hover") {
      var area = el;
      if (s.hover_area === "parent") area = el.parentElement;
      else if (s.hover_area === "section") area = el.parentElement && el.parentElement.closest("section, .hw-section");
      if (!area) return;
      area.addEventListener("mouseover", function () { play(anim); });
      area.addEventListener("mouseout", function () {
        if (s.on_hover_out === "pause") anim.pause();
        else if (s.on_hover_out === "reverse") anim.setDirection(-1);
      });
    } else if (still) {
      // Shown, not played: reduced motion keeps it at its first frame.
    } else if (s.trigger === "viewport" && "IntersectionObserver" in window) {
      new IntersectionObserver(function (entries) {
        if (entries[0].isIntersecting) play(anim);
      }, { threshold: 0.5 }).observe(el);
    } else {
      playFromStart(anim);
    }
  }

  function loops(anim, s) {
    var count = 0;
    anim.onComplete = function () {
      if (s.reverse_on_finish) {
        var dir = anim.playDirection * -1;
        anim.setDirection(dir);
        anim.play();
        if (dir === 1) count++;
      } else {
        play(anim);
        count++;
      }
      if ((s.times_to_loop > 0 && count >= s.times_to_loop) || (!s.loop_animation && count >= 1)) anim.stop();
    };
  }
})();

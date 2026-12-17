/* Fancy backgrounds (Section, Fancy Container, and the Background of Div,
   Column, Grid and Wrapper Link): background videos from a file, YouTube or
   Vimeo, background slideshows, and background images that load when
   scrolled into view (Lazy Load). The markup is
   builder/elements/_background.html. The builder's canvas plays them as the
   site does. */
(function () {
  function phone() { return window.matchMedia("(max-width: 767px)").matches; }
  function seconds(v) { var n = parseFloat(v); return isFinite(n) && n > 0 ? n : 0; }
  function ms(v, dflt) { var n = parseFloat(v); return isFinite(n) && n >= 0 ? n : dflt; }

  /* ———— Lazy-loaded background images ———— */
  HW.component("[data-hw-lazy-bg]", function (el) {
    if (el.getAttribute("data-hw-lazy-bg") !== "waiting") return;
    var load = function () { el.setAttribute("data-hw-lazy-bg", "loaded"); };
    if (HW.builder || !("IntersectionObserver" in window)) return load();
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { if (e.isIntersecting) { load(); io.disconnect(); } });
    });
    io.observe(el);
  });

  /* Pause a video while less than all of it shows, as Breakdance does. */
  function whenOutOfView(box, pause, play) {
    if (!("IntersectionObserver" in window)) return;
    var paused = false;
    new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.intersectionRatio < 1 && !paused) { pause(); paused = true; }
        else if (e.intersectionRatio >= 1 && paused) { play(); paused = false; }
      });
    }, { threshold: [0.2, 1] }).observe(box);
  }

  function youtubeId(url) {
    var m = String(url).match(/(?:youtu\.be\/|[?&]v=|\/embed\/|\/shorts\/|\/live\/)([A-Za-z0-9_-]{6,})/);
    return m ? m[1] : "";
  }

  function vimeoId(url) {
    var m = String(url).match(/vimeo\.com\/(?:video\/|.*\/)?(\d+)/);
    return m ? m[1] : "";
  }

  function iframe(src, title) {
    var f = document.createElement("iframe");
    f.src = src;
    f.title = title;
    f.setAttribute("allow", "autoplay; fullscreen; picture-in-picture");
    f.setAttribute("tabindex", "-1");
    f.setAttribute("aria-hidden", "true");
    return f;
  }

  function fileVideo(box, cfg) {
    var video = box.querySelector("video");
    if (!video) return;
    if (!cfg.mobile && phone()) { video.removeAttribute("autoplay"); video.pause(); return; }
    var start = seconds(cfg.start), end = seconds(cfg.end);
    if (start || end) {
      video.addEventListener("loadedmetadata", function () { if (start) video.currentTime = start; });
      video.addEventListener("timeupdate", function () {
        if (end && video.currentTime >= end) {
          if (cfg.loop) { video.currentTime = start; video.play(); } else video.pause();
        }
      });
      if (cfg.loop) {
        video.loop = false;
        video.addEventListener("ended", function () { video.currentTime = start; video.play(); });
      }
    }
    if (cfg.pause) whenOutOfView(box, function () { video.pause(); }, function () { video.play(); });
  }

  function youtube(box, cfg) {
    var id = youtubeId(cfg.url);
    var holder = box.querySelector(".hw-bg-video__youtube");
    if (!id || !holder || (!cfg.mobile && phone())) return;
    var start = seconds(cfg.start), end = seconds(cfg.end);
    var host = cfg.privacy ? "https://www.youtube-nocookie.com" : "https://www.youtube.com";
    var q = "autoplay=1&mute=1&controls=0&disablekb=1&fs=0&rel=0&playsinline=1&modestbranding=1&iv_load_policy=3&enablejsapi=1"
      + (start ? "&start=" + Math.floor(start) : "") + (end ? "&end=" + Math.floor(end) : "")
      + "&origin=" + encodeURIComponent(location.origin);
    var f = iframe(host + "/embed/" + id + "?" + q, "Background video");
    holder.appendChild(f);
    var send = function (func, args) {
      if (f.contentWindow) f.contentWindow.postMessage(JSON.stringify({ event: "command", func: func, args: args || [] }), "*");
    };
    // Loop from the start time when the video ends (YouTube's own loop restarts at 0).
    window.addEventListener("message", function (e) {
      if (e.source !== f.contentWindow || typeof e.data !== "string") return;
      var data;
      try { data = JSON.parse(e.data); } catch (err) { return; }
      var state = data && data.info && data.info.playerState;
      if (state === 0 && cfg.loop) { send("seekTo", [start, true]); send("playVideo"); }
    });
    f.addEventListener("load", function () {
      if (f.contentWindow) f.contentWindow.postMessage(JSON.stringify({ event: "listening", id: id }), "*");
    });
    if (cfg.pause) whenOutOfView(box, function () { send("pauseVideo"); }, function () { send("playVideo"); });
  }

  function vimeo(box, cfg) {
    var id = vimeoId(cfg.url);
    var holder = box.querySelector(".hw-bg-video__vimeo");
    if (!id || !holder) return;
    var start = seconds(cfg.start), end = seconds(cfg.end);
    var q = "background=1&autoplay=1&muted=1&autopause=0&dnt=1&loop=" + (cfg.loop && !end ? 1 : 0)
      + "&playsinline=" + (cfg.mobile ? 1 : 0) + (start ? "#t=" + Math.floor(start) + "s" : "");
    var f = iframe("https://player.vimeo.com/video/" + id + "?" + q, "Background video");
    holder.appendChild(f);
    var send = function (method, value) {
      if (f.contentWindow) f.contentWindow.postMessage(JSON.stringify(value === undefined ? { method: method } : { method: method, value: value }), "*");
    };
    if (end || (cfg.loop && start)) {
      f.addEventListener("load", function () { send("addEventListener", "timeupdate"); send("addEventListener", "ended"); });
      window.addEventListener("message", function (e) {
        if (e.source !== f.contentWindow) return;
        var data = e.data;
        if (typeof data === "string") { try { data = JSON.parse(data); } catch (err) { return; } }
        if (!data) return;
        var at = data.data && data.data.seconds;
        if ((data.event === "timeupdate" && end && at >= end) || data.event === "ended") {
          if (cfg.loop) { send("setCurrentTime", start); send("play"); } else send("pause");
        }
      });
    }
    if (cfg.pause) whenOutOfView(box, function () { send("pause"); }, function () { send("play"); });
  }

  HW.component(".hw-bg-video", function (box) {
    var cfg;
    try { cfg = JSON.parse(box.getAttribute("data-hw-bg-video") || "{}"); } catch (err) { return; }
    if (cfg.kind === "youtube") youtube(box, cfg);
    else if (cfg.kind === "vimeo") vimeo(box, cfg);
    else fileVideo(box, cfg);
  });

  /* ———— Background slideshow ———— */
  HW.component(".hw-bg-slideshow", function (box) {
    var slides = box.querySelectorAll(".hw-bg-slideshow__slide");
    if (slides.length < 2) return;
    var cfg;
    try { cfg = JSON.parse(box.getAttribute("data-hw-bg-slideshow") || "{}"); } catch (err) { cfg = {}; }
    var wait = ms(cfg.slide, 3000), speed = ms(cfg.speed, 300);
    box.style.setProperty("--hw-bg-speed", speed + "ms");
    var current = 0;
    var timer = setInterval(function () {
      var next = current + 1;
      if (next >= slides.length) {
        if (cfg.once) { clearInterval(timer); return; }
        next = 0;
      }
      var from = slides[current], to = slides[next];
      to.classList.add("is-instant");
      to.classList.remove("is-leaving");
      void to.offsetWidth;
      to.classList.remove("is-instant");
      from.classList.remove("is-active");
      from.classList.add("is-leaving");
      to.classList.add("is-active");
      setTimeout(function () { from.classList.add("is-instant"); from.classList.remove("is-leaving"); void from.offsetWidth; from.classList.remove("is-instant"); }, speed + 20);
      current = next;
    }, wait + speed);
  });
})();

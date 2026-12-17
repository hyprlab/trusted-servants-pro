/* The lightbox (Breakdance's, for galleries and any element): images and
   videos shown large over the page, with a counter, captions, previous and
   next (buttons, arrow keys, swiping), zoom, full screen, download,
   thumbnails and a slideshow.

   How an element asks for it (the attribute contract):

     <a href="FULL-SIZE-URL" data-hw-lightbox="GROUP">…</a>
       Links with the same GROUP open as one set (an element's class makes a
       good group); an empty GROUP opens that link alone.
     data-caption="…"                 the caption under the item
     data-hw-lightbox-type="video"    a video (an MP4 file, or a YouTube or
                                      Vimeo address); found from the address
                                      when left out
     data-hw-lightbox-thumb="URL"     the thumbnail (else the link's <img>)

     data-hw-lightbox-options='{…}' on the link or any element around it:
       thumbnails, animated_thumbnails, autoplay, speed ("3000ms" or 3000),
       show_download_button, disable_autoplay_on_first_video, zoom (default
       on): Breakdance's Lightbox design section, as JSON.

     Colors: --hw-lightbox-background, --hw-lightbox-controls,
     --hw-lightbox-controls-hover, --hw-lightbox-thumbnail and
     --hw-lightbox-thumbnail-active, read from the link where it is
     clicked (an element's Lightbox design section sets them).

   hw.js listens for clicks on a[data-hw-lightbox] and calls HW.lightbox;
   this file replaces HW.lightbox with the full lightbox and remembers which
   link was clicked, so the set, options and colors come from the page. It
   does nothing in the builder's canvas. */
(function () {
  "use strict";
  if (window.__hwLightbox) return;
  window.__hwLightbox = true;

  var VARS = ["--hw-lightbox-background", "--hw-lightbox-controls", "--hw-lightbox-controls-hover",
    "--hw-lightbox-thumbnail", "--hw-lightbox-thumbnail-active"];
  var ICONS = {
    prev: '<path d="m15 18-6-6 6-6"/>', next: '<path d="m9 18 6-6-6-6"/>', close: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
    zoom: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/><path d="M11 8v6"/><path d="M8 11h6"/>',
    full: '<path d="M8 3H5a2 2 0 0 0-2 2v3"/><path d="M21 8V5a2 2 0 0 0-2-2h-3"/><path d="M3 16v3a2 2 0 0 0 2 2h3"/><path d="M16 21h3a2 2 0 0 0 2-2v-3"/>',
    download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/><path d="M12 15V3"/>',
    play: '<path d="m6 3 14 9-14 9z"/>', pause: '<path d="M14 4h4v16h-4z"/><path d="M6 4h4v16H6z"/>',
    thumbs: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  };
  function svg(name) {
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + ICONS[name] + "</svg>";
  }

  var clicked = null;
  document.addEventListener("click", function (e) {
    clicked = (e.target.closest && e.target.closest("a[data-hw-lightbox]")) || null;
  }, true);

  function isVideo(url, type) {
    if (type) return type === "video";
    return /\.(mp4|mov|webm|ogg|ogv|m4v)(\?|#|$)/i.test(url) || /youtube\.com|youtu\.be|vimeo\.com/i.test(url);
  }
  function embedUrl(url) {
    var m = url.match(/(?:youtube\.com\/(?:watch\?v=|embed\/)|youtu\.be\/)([\w-]{6,})/i);
    if (m) return "https://www.youtube-nocookie.com/embed/" + m[1] + "?autoplay=1&rel=0";
    m = url.match(/vimeo\.com\/(?:video\/)?(\d+)/i);
    if (m) return "https://player.vimeo.com/video/" + m[1] + "?autoplay=1";
    return "";
  }
  function fromLink(a) {
    var im = a.querySelector("img");
    var src = a.getAttribute("href") || "";
    return {
      src: src, link: a, alt: im ? im.alt : "", caption: a.getAttribute("data-caption") || "",
      video: isVideo(src, a.getAttribute("data-hw-lightbox-type")),
      thumb: a.getAttribute("data-hw-lightbox-thumb") || (im ? im.currentSrc || im.src : ""),
    };
  }
  function optionsFor(a) {
    var host = a && a.closest("[data-hw-lightbox-options]");
    var o = {};
    if (host) { try { o = JSON.parse(host.getAttribute("data-hw-lightbox-options")) || {}; } catch (e) { o = {}; } }
    return o;
  }
  function ms(v, d) {
    if (v && typeof v === "object") v = v.number;
    var n = parseFloat(v);
    if (!isFinite(n)) return d;
    return /(^|[^m])s$/.test(String(v).trim()) ? n * 1000 : n;
  }

  HW.lightbox = function (items, start, opts) {
    if (HW.builder) return;
    var origin = null;
    if (clicked && (!opts)) {
      var a = clicked;
      clicked = null;
      var group = a.getAttribute("data-hw-lightbox");
      var links = group ? Array.prototype.slice.call(document.querySelectorAll('a[data-hw-lightbox="' + group.replace(/"/g, '\\"') + '"]')) : [a];
      // Swiper's loop copies slides; open the originals.
      // Swiper's loop copies slides, and a filter hides items: open the
      // originals that show.
      var dup = a.closest(".swiper-slide-duplicate");
      links = links.filter(function (l) {
        return !l.closest(".swiper-slide-duplicate") && (l === a || l.offsetParent !== null);
      });
      var real = a;
      if (dup) {
        var idx = dup.getAttribute("data-swiper-slide-index");
        real = links.filter(function (l) { var s = l.closest(".swiper-slide"); return s && s.getAttribute("data-swiper-slide-index") === idx; })[0] || links[0];
      }
      items = links.map(fromLink);
      start = Math.max(0, links.indexOf(real));
      opts = optionsFor(a);
      origin = a;
    }
    if (!items || !items.length) return;
    open(items, start || 0, opts || {}, origin);
  };

  function open(items, start, o, origin) {
    var i = start;
    var zoomOn = o.zoom !== false;
    var box = document.createElement("div");
    box.className = "hw-lightbox hw-lightbox--rich" + (o.thumbnails ? " has-thumbs" : "");
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-modal", "true");
    box.setAttribute("aria-label", "Image viewer");
    if (origin) {
      var cs = getComputedStyle(origin);
      VARS.forEach(function (v) { var val = cs.getPropertyValue(v).trim(); if (val) box.style.setProperty(v, val); });
    }
    var multi = items.length > 1;
    box.innerHTML =
      '<div class="hw-lightbox__bar"><span class="hw-lightbox__counter"></span><span class="hw-lightbox__tools">' +
      (zoomOn ? '<button type="button" class="hw-lightbox__zoom" aria-label="Zoom">' + svg("zoom") + "</button>" : "") +
      (multi && o.autoplay ? '<button type="button" class="hw-lightbox__play" aria-label="Pause slideshow">' + svg("pause") + "</button>" : "") +
      (document.fullscreenEnabled ? '<button type="button" class="hw-lightbox__full" aria-label="Full screen">' + svg("full") + "</button>" : "") +
      (o.show_download_button ? '<a class="hw-lightbox__download" aria-label="Download" download>' + svg("download") + "</a>" : "") +
      (o.thumbnails && multi ? '<button type="button" class="hw-lightbox__thumbs-toggle" aria-label="Thumbnails">' + svg("thumbs") + "</button>" : "") +
      '<button type="button" class="hw-lightbox__close" aria-label="Close">' + svg("close") + "</button></span></div>" +
      '<div class="hw-lightbox__stage"></div><div class="hw-lightbox__caption"></div>' +
      (multi ? '<button type="button" class="hw-lightbox__prev" aria-label="Previous">' + svg("prev") + '</button><button type="button" class="hw-lightbox__next" aria-label="Next">' + svg("next") + "</button>" : "") +
      (o.thumbnails && multi ? '<div class="hw-lightbox__thumbs">' + items.map(function (it, n) {
        return '<button type="button" class="hw-lightbox__thumb' + (it.video ? " is-video" : "") + '" data-n="' + n + '" aria-label="Item ' + (n + 1) + '">' +
          (it.thumb ? '<img alt="" src="' + it.thumb.replace(/"/g, "&quot;") + '">' : "") + "</button>";
      }).join("") + "</div>" : "");
    var stage = box.querySelector(".hw-lightbox__stage");
    var cap = box.querySelector(".hw-lightbox__caption");
    var counter = box.querySelector(".hw-lightbox__counter");
    var dl = box.querySelector(".hw-lightbox__download");
    var playBtn = box.querySelector(".hw-lightbox__play");
    var zoomed = false;
    var timer = 0;
    var playing = !!(multi && o.autoplay);
    var interval = ms(o.speed, 3000);
    var first = true;

    function show() {
      var it = items[i];
      zoomed = false;
      box.classList.remove("is-zoomed");
      stage.innerHTML = "";
      var el;
      if (it.video) {
        var embed = embedUrl(it.src);
        var auto = !(first && o.disable_autoplay_on_first_video);
        if (embed) {
          el = document.createElement("iframe");
          el.src = auto ? embed : embed.replace(/autoplay=1&?/, "");
          el.allow = "autoplay; fullscreen; picture-in-picture";
          el.setAttribute("allowfullscreen", "");
        } else {
          el = document.createElement("video");
          el.src = it.src;
          el.controls = true;
          el.playsInline = true;
          el.autoplay = auto;
        }
        el.className = "hw-lightbox__video";
      } else {
        el = document.createElement("img");
        el.src = it.src;
        el.alt = it.alt || "";
        el.className = "hw-lightbox__img";
      }
      stage.appendChild(el);
      cap.textContent = it.caption || "";
      cap.hidden = !it.caption;
      if (counter) counter.textContent = multi ? (i + 1) + " / " + items.length : "";
      if (dl) { dl.href = it.src; dl.hidden = !!embedUrl(it.src); }
      box.querySelectorAll(".hw-lightbox__thumb").forEach(function (t, n) {
        t.classList.toggle("is-active", n === i);
        if (n === i && t.scrollIntoView) t.scrollIntoView({ block: "nearest", inline: "center" });
      });
      if (first && o.animated_thumbnails && origin && !it.video) fromOrigin(el);
      first = false;
      schedule();
    }
    function fromOrigin(el) {
      var thumb = origin.querySelector("img");
      if (!thumb || !el.animate) return;
      var r0 = thumb.getBoundingClientRect();
      el.addEventListener("load", function () {
        var r1 = el.getBoundingClientRect();
        if (!r1.width || !r1.height) return;
        el.animate([
          { transform: "translate(" + (r0.left - r1.left) + "px," + (r0.top - r1.top) + "px) scale(" + (r0.width / r1.width) + "," + (r0.height / r1.height) + ")", transformOrigin: "0 0" },
          { transform: "none", transformOrigin: "0 0" },
        ], { duration: 350, easing: "ease-out" });
      }, { once: true });
    }
    function go(d) { i = (i + d + items.length) % items.length; show(); }
    function schedule() {
      clearTimeout(timer);
      if (playing && !items[i].video) timer = setTimeout(function () { go(1); }, interval);
    }
    function close() {
      clearTimeout(timer);
      if (document.fullscreenElement === box && document.exitFullscreen) document.exitFullscreen();
      box.remove();
      document.removeEventListener("keydown", key);
      document.documentElement.classList.remove("hw-no-scroll");
      if (origin && origin.focus) origin.focus({ preventScroll: true });
    }
    function key(e) {
      if (e.key === "Escape") close();
      else if (e.key === "ArrowRight" && multi) go(1);
      else if (e.key === "ArrowLeft" && multi) go(-1);
    }
    box.addEventListener("click", function (e) {
      var t = e.target;
      if (t.closest(".hw-lightbox__next")) go(1);
      else if (t.closest(".hw-lightbox__prev")) go(-1);
      else if (t.closest(".hw-lightbox__close")) close();
      else if (t.closest(".hw-lightbox__thumb")) { i = Number(t.closest(".hw-lightbox__thumb").getAttribute("data-n")) || 0; show(); }
      else if (t.closest(".hw-lightbox__thumbs-toggle")) box.classList.toggle("thumbs-hidden");
      else if (t.closest(".hw-lightbox__play")) {
        playing = !playing;
        playBtn.innerHTML = svg(playing ? "pause" : "play");
        playBtn.setAttribute("aria-label", playing ? "Pause slideshow" : "Play slideshow");
        schedule();
      } else if (t.closest(".hw-lightbox__full")) {
        if (document.fullscreenElement) document.exitFullscreen();
        else if (box.requestFullscreen) box.requestFullscreen();
      } else if ((t.closest(".hw-lightbox__zoom") || t.classList.contains("hw-lightbox__img")) && zoomOn) {
        zoomed = !zoomed;
        box.classList.toggle("is-zoomed", zoomed);
        var img = stage.querySelector(".hw-lightbox__img");
        if (img && zoomed && t === img) {
          var r = img.getBoundingClientRect();
          img.style.transformOrigin = ((e.clientX - r.left) / r.width * 100) + "% " + ((e.clientY - r.top) / r.height * 100) + "%";
        }
      } else if (t === box || t === stage) close();
    });
    var x0 = null;
    box.addEventListener("touchstart", function (e) { if (e.touches.length === 1 && !zoomed) x0 = e.touches[0].clientX; }, { passive: true });
    box.addEventListener("touchend", function (e) {
      if (x0 === null || !multi) return;
      var dx = e.changedTouches[0].clientX - x0;
      x0 = null;
      if (Math.abs(dx) > 40) go(dx < 0 ? 1 : -1);
    });
    document.addEventListener("keydown", key);
    document.body.appendChild(box);
    document.documentElement.classList.add("hw-no-scroll");
    show();
    var closeBtn = box.querySelector(".hw-lightbox__close");
    if (closeBtn) closeBtn.focus({ preventScroll: true });
  }
})();

/* Link types beyond an address, as Breakdance's link control has them
   (render.py's link_attrs writes the attributes read here):

   - Lightbox: a[data-lightbox="image"] opens its href in the site's
     lightbox; a[data-lightbox="video"] plays it over the page, an embed
     (YouTube, Vimeo...) in a frame, a file in a video player, and starts
     playing unless data-lightbox-autoplay="false".
   - Action, popup: #hw-popup-<id> opens and #hw-close-popup closes (hw.js
     handles those); #hw-toggle-popup-<id> opens the popup, or closes it
     when it is open.
   - Action, slider: data-hw-slider names a slider by its unique class,
     data-hw-slider-action is next, previous or goto (data-hw-slide, from 1).

   Nothing here runs in the builder's canvas. */
(function () {
  "use strict";

  var FILE_RE = /\.(mp4|m4v|webm|ogv|ogg|mov)(\?|#|$)/i;

  function withAutoplay(url, on) {
    if (!on) return url;
    return url + (url.indexOf("?") === -1 ? "?" : "&") + "autoplay=1";
  }

  function videoBox(url, autoplay) {
    var box = document.createElement("div");
    box.className = "hw-lightbox hw-lightbox--video";
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-modal", "true");
    var frame = document.createElement("div");
    frame.className = "hw-lightbox__video";
    if (FILE_RE.test(url)) {
      var v = document.createElement("video");
      v.src = url;
      v.controls = true;
      v.playsInline = true;
      v.autoplay = autoplay;
      frame.appendChild(v);
    } else {
      var f = document.createElement("iframe");
      f.src = withAutoplay(url, autoplay);
      f.allow = "autoplay; fullscreen; picture-in-picture";
      f.allowFullscreen = true;
      f.title = "Video";
      frame.appendChild(f);
    }
    var close = document.createElement("button");
    close.className = "hw-lightbox__close";
    close.setAttribute("aria-label", "Close");
    close.textContent = "×";
    box.appendChild(frame);
    box.appendChild(close);
    var done = function () {
      box.remove();
      document.removeEventListener("keydown", key);
      document.documentElement.classList.remove("hw-no-scroll");
    };
    var key = function (e) { if (e.key === "Escape") done(); };
    box.addEventListener("click", function (e) {
      if (e.target === box || e.target.closest(".hw-lightbox__close")) done();
    });
    document.addEventListener("keydown", key);
    document.body.appendChild(box);
    document.documentElement.classList.add("hw-no-scroll");
    close.focus();
  }

  function openLightbox(a) {
    var href = a.getAttribute("href") || "";
    if (!href || href === "#") return;
    if (a.getAttribute("data-lightbox") === "video") {
      videoBox(href, a.getAttribute("data-lightbox-autoplay") !== "false");
      return;
    }
    var im = a.querySelector("img");
    if (HW.lightbox) HW.lightbox([{ src: href, alt: im ? im.alt : "", caption: a.getAttribute("data-caption") || "" }], 0);
  }

  function togglePopup(id) {
    var p = document.getElementById("hw-popup-" + id);
    if (p && p.classList.contains("is-open")) {
      if (HW.closePopups) HW.closePopups();
    } else if (HW.openPopup) {
      HW.openPopup(id, true);
    }
  }

  function sliderAction(a) {
    var cls = a.getAttribute("data-hw-slider") || "";
    if (!/^-?[_a-zA-Z][_a-zA-Z0-9-]*$/.test(cls)) return;
    var el = document.querySelector("." + cls);
    if (!el) return;
    var action = a.getAttribute("data-hw-slider-action") || "next";
    var index = Math.max(0, (parseInt(a.getAttribute("data-hw-slide"), 10) || 1) - 1);
    // A slider that listens (its component) handles it; otherwise press
    // its own arrows and dots.
    var ev = new CustomEvent("hw:slider", { cancelable: true, detail: { action: action, index: index } });
    if (!el.dispatchEvent(ev)) return;
    var pick = function (sel) { return el.querySelector(sel); };
    if (action === "next") {
      var n = pick(".hw-slider__arrow--next, .swiper-button-next, [data-hw-next]");
      if (n) n.click();
    } else if (action === "previous") {
      var p = pick(".hw-slider__arrow--prev, .swiper-button-prev, [data-hw-prev]");
      if (p) p.click();
    } else if (action === "goto") {
      var dots = el.querySelectorAll(".hw-slider__dots > *, .swiper-pagination-bullet");
      if (dots[index]) dots[index].click();
    }
  }

  document.addEventListener("click", function (e) {
    if (HW.builder) return;
    var a = e.target.closest && e.target.closest("a[data-lightbox], a[href^='#hw-toggle-popup-'], a[data-hw-slider]");
    if (!a) return;
    e.preventDefault();
    var href = a.getAttribute("href") || "";
    if (a.hasAttribute("data-lightbox")) openLightbox(a);
    else if (href.indexOf("#hw-toggle-popup-") === 0) togglePopup(href.slice(17));
    else sliderAction(a);
  });
})();

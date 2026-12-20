/* Header Builder (Breakdance's header-builder.js): a sticky header takes
   its scrolled look once the page moves, hides after a distance ("Hide
   After"), stays hidden until a distance ("Hide Until Scroll"), and comes
   back when scrolling up ("Reveal On Scroll Up"). In the builder the page
   is drawn long and marked where those distances are. */
(function () {
  "use strict";
  var HIDDEN = "hw-header-builder--sticky-scroll-hide";
  var START = "hw-header-builder--sticky-scroll-start-off-hidden";
  var STYLES = "hw-header-builder--sticky-styles";

  function marker(top, text) {
    var m = document.createElement("span");
    m.className = "hw-header-builder-marker";
    m.style.top = top + "px";
    m.textContent = text;
    document.body.appendChild(m);
  }

  HW.component(".hw-header-builder", function (el) {
    var num = function (name) { return parseInt(el.getAttribute(name), 10) || 0; };
    var hideAfter = num("data-hw-sticky-hide-after");
    var showAfter = num("data-hw-sticky-show-after");
    var revealUp = el.hasAttribute("data-hw-sticky-reveal-up");
    var last = 0;

    if (HW.builder && el.hasAttribute("data-hw-header-preview")) {
      document.documentElement.classList.add("hw-header-preview");
      document.querySelectorAll(".hw-header-builder-marker").forEach(function (m) { m.remove(); });
      if (hideAfter && showAfter && hideAfter < showAfter) marker(hideAfter, "Error: 'Hide' must be higher than 'Show'");
      else if (hideAfter) marker(hideAfter, "Hide (" + hideAfter + "px)");
      if (showAfter) marker(showAfter, "Show (" + showAfter + "px)");
    }
    if (!el.classList.contains("hw-header-builder--sticky")) {
      el.classList.remove(START, HIDDEN, STYLES);
      return;
    }

    function shouldHide(y) {
      return (hideAfter && y > hideAfter) || (showAfter && y < showAfter);
    }
    function onScroll() {
      if (!el.isConnected) { window.removeEventListener("scroll", onScroll); return; }
      el.classList.remove(START);
      var y = document.documentElement.scrollTop;
      if (y > 0) el.classList.add(STYLES);
      else if (!showAfter) el.classList.remove(STYLES);
      if (showAfter && y > showAfter) el.classList.remove(HIDDEN);
      if (shouldHide(y)) el.classList.add(HIDDEN);
      else el.classList.remove(HIDDEN);
      if (revealUp && !(showAfter > y) && y < last) el.classList.remove(HIDDEN);
      last = y;
    }
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  });
})();

/* TS Pro: with a Header Builder in place of the theme's header (no
   #fe-header), its bottom edge is the --fe-header-full-h the public site
   sizes heroes and mega menus by (frontend/base.html measures #fe-header). */
(function () {
  "use strict";
  if (document.getElementById("fe-header")) return;
  var h = document.querySelector(".hw-header-builder");
  if (!h) return;
  function setH() {
    var r = h.getBoundingClientRect();
    document.documentElement.style.setProperty("--fe-header-full-h", Math.max(0, r.bottom) + "px");
  }
  setH();
  window.addEventListener("resize", setH, { passive: true });
  window.addEventListener("scroll", setH, { passive: true });
  if (window.ResizeObserver) new ResizeObserver(setH).observe(h);
})();

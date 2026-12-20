/* Menu Builder (Breakdance's awesome menu). Above the "Show At" breakpoint
   dropdowns open on hover (or on click), placed under their link and kept
   inside the window; a vertical menu opens them as dropdowns, an accordion
   or to the side. At and below it the toggle opens the mobile menu (a
   panel under the menu, a full screen or an offcanvas side) whose dropdowns
   open as an accordion. Escape, the arrow keys and leaving with the focus
   close and move as in Breakdance. The listeners sit on the <nav>, so the
   builder's canvas can redraw the links inside it; there a dropdown that
   was open stays open after a redraw. */
(function () {
  "use strict";
  var DROPDOWN_MODES = ["dropdown", "accordion", "side"];
  var FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), select, textarea, [tabindex]:not([tabindex="-1"])';
  var keptOpen = {};

  function px(v) { return parseFloat(v) || 0; }
  function viewport() { return document.documentElement.clientWidth || window.innerWidth; }
  function scrollbar() { return window.innerWidth - document.documentElement.clientWidth; }

  function transitionEnd(el) {
    var d = getComputedStyle(el).transitionDuration || "0s";
    if (d.split(",").every(function (x) { return parseFloat(x) === 0; })) return Promise.resolve();
    return new Promise(function (resolve) {
      var done = false;
      var finish = function () { if (!done) { done = true; resolve(); } };
      el.addEventListener("transitionend", finish, { once: true });
      setTimeout(finish, 1000);
    });
  }

  /* Height animations, as Breakdance's: is-collapsing while it moves,
     is-visible once open. */
  function expand(el) {
    if (el.classList.contains("is-collapsing") || el.classList.contains("is-visible")) return Promise.resolve();
    el.classList.add("is-collapsing");
    el.style.height = "0";
    var h = Math.max(el.scrollHeight, el.getBoundingClientRect().height);
    el.style.height = h + "px";
    return transitionEnd(el).then(function () {
      el.classList.add("is-visible");
      el.classList.remove("is-collapsing");
      el.style.height = "";
    });
  }
  function collapse(el) {
    if (el.classList.contains("is-collapsing") || !el.classList.contains("is-visible")) return Promise.resolve();
    el.style.height = Math.max(el.scrollHeight, el.getBoundingClientRect().height) + "px";
    void el.offsetHeight;
    el.classList.add("is-collapsing");
    el.classList.remove("is-visible");
    el.style.height = "";
    return transitionEnd(el).then(function () { el.classList.remove("is-collapsing"); });
  }

  HW.component(".hw-nav", function (nav) {
    var at = nav.getAttribute("data-hw-nav-at") || "";
    var desktopMode = nav.getAttribute("data-hw-nav-mode") || "dropdown";
    var animation = nav.getAttribute("data-hw-nav-anim") || "";
    var placement = nav.getAttribute("data-hw-nav-placement") || "left";
    var width = Number(nav.getAttribute("data-hw-nav-width") || 0);
    var openOnClick = nav.hasAttribute("data-hw-nav-click");
    var isTouch = window.matchMedia("(pointer: coarse)").matches;
    var mq = at && at !== "base" ? window.matchMedia("(max-width: " + at + "px)") : null;
    var list = nav.querySelector(".hw-nav-list");
    var gapWatch = null;

    function isMobile() { return at === "base" || (mq ? mq.matches : false); }
    function isVertical() { return nav.classList.contains("hw-nav--vertical"); }
    function mode() { return isMobile() ? "accordion" : (isVertical() ? desktopMode : "dropdown"); }
    function mobileMode() {
      return nav.classList.contains("hw-nav--offcanvas") ? "offcanvas"
        : nav.classList.contains("hw-nav--fullscreen") ? "fullscreen" : "default";
    }
    function own(el) { return el && el.closest(".hw-nav") === nav; }
    function dropdowns() {
      return Array.prototype.filter.call(nav.querySelectorAll(".hw-nav-dropdown"), own);
    }
    function part(dd, sel) {
      var found = dd.querySelector(sel);
      return found && found.closest(".hw-nav-dropdown") === dd ? found : null;
    }
    function toggleOf(dd) { return part(dd, ".hw-nav-dropdown-toggle > .hw-nav-link"); }
    function arrowOf(dd) { return part(dd, ".hw-nav-link-arrow"); }
    function floaterOf(dd) { return part(dd, ".hw-nav-dropdown-floater"); }
    function isOpen(dd) { return dd.classList.contains("hw-nav-dropdown--open"); }
    function setVar(el, name, value) {
      if (value === null) el.style.removeProperty("--" + name);
      else el.style.setProperty("--" + name, value);
    }

    /* ———— Placing a desktop dropdown ———— */
    function align(dd) {
      var floater = floaterOf(dd);
      var toggle = toggleOf(dd);
      if (!floater || !toggle) return;
      setVar(dd, "dropdown-offset-x", null);
      setVar(dd, "dropdown-offset-y", null);
      var m = mode();
      if (m === "accordion") return;
      var box = dd.getBoundingClientRect();
      var ref = toggle.getBoundingClientRect();
      var w = floater.offsetWidth;
      var h = floater.offsetHeight;
      if (m === "side") {
        var head = (part(dd, ".hw-nav-dropdown-toggle") || toggle).getBoundingClientRect();
        setVar(dd, "dropdown-offset-x", (head.right - box.left + 10) + "px");
        setVar(dd, "dropdown-offset-y", (ref.top - box.top) + "px");
        return;
      }
      var edge = px(getComputedStyle(nav).getPropertyValue("--dropdown-edge-offset"));
      var vw = viewport();
      var left;
      if (placement === "left" || placement === "section-width") left = ref.left;
      else if (placement === "right") left = ref.right - w;
      else left = ref.left + ref.width / 2 - w / 2;
      if (placement === "section-width") left = (vw - w) / 2;
      left = Math.max(edge, Math.min(left, vw - edge - w));
      var top = ref.bottom;
      var custom = px(getComputedStyle(dd).getPropertyValue("--dropdown-custom-offset-y"));
      var flip = ref.bottom + custom + h > window.innerHeight && ref.top - custom - h > 0;
      if (flip) top = ref.top - h;
      dd.classList.toggle("hw-nav-dropdown--top", flip);
      setVar(dd, "dropdown-offset-x", (left - box.left) + "px");
      setVar(dd, "dropdown-offset-y", (top - box.top) + "px");
      var caret = part(dd, ".hw-nav-dropdown-caret");
      if (caret) {
        var cw = caret.offsetWidth || 24;
        var arrow = arrowOf(dd);
        var half = arrow && arrow.offsetParent !== null ? arrow.offsetWidth / 2 : 0;
        var x = ref.left + ref.width / 2 - left - cw / 2;
        var clamped = Math.max(0, Math.min(x, w - cw));
        setVar(dd, "dropdown-caret-x", (clamped + half) + "px");
        caret.classList.toggle("hw-nav-dropdown-caret--hide", clamped !== x);
      }
    }

    /* ———— Opening and closing dropdowns ———— */
    function open(dd) {
      if (isOpen(dd)) return;
      align(dd);
      dd.classList.add("hw-nav-dropdown--open");
      nav.classList.add("hw-nav--dp-open");
      aria(dd, true);
      remember(dd, true);
      if (mode() === "accordion") expand(floaterOf(dd));
      if (mode() !== "accordion" && !isMobile()) watchLeave(dd);
    }
    function close(dd) {
      if (!isOpen(dd)) return;
      dd.classList.remove("hw-nav-dropdown--open");
      if (!nav.querySelector(".hw-nav-dropdown--open")) nav.classList.remove("hw-nav--dp-open");
      aria(dd, false);
      remember(dd, false);
      if (mode() === "accordion") collapse(floaterOf(dd));
    }
    function toggle(dd) { if (isOpen(dd)) close(dd); else open(dd); }
    function closeAll(except) { dropdowns().forEach(function (dd) { if (dd !== except) close(dd); }); }
    function aria(dd, on) {
      var v = on ? "true" : "false";
      [toggleOf(dd), arrowOf(dd)].forEach(function (b) { if (b && b.hasAttribute("aria-expanded")) b.setAttribute("aria-expanded", v); });
      var f = floaterOf(dd);
      if (f) f.setAttribute("aria-hidden", on ? "false" : "true");
    }
    function itemOf(dd) { return dd.closest(".hw-nav-item"); }
    function remember(dd, on) {
      var item = itemOf(dd);
      var id = HW.builder && item && item.getAttribute("data-hw-id");
      if (!id) return;
      if (on) keptOpen[id] = true; else delete keptOpen[id];
    }

    /* Leaving an open dropdown with the mouse closes it, unless the pointer
       crosses the gap between its link and its panel. */
    function watchLeave(dd) {
      if (dd.__hwLeave) return;
      dd.__hwLeave = true;
      dd.addEventListener("mouseleave", function (e) {
        if (!isOpen(dd)) return;
        if (e.clientY < 0) { close(dd); return; }
        if (isMobile() || (openOnClick && !dd.classList.contains("hw-nav-dropdown--with-link"))) return;
        stopGapWatch();
        var ctrl = new AbortController();
        gapWatch = ctrl;
        window.addEventListener("mousemove", function (ev) {
          var t = toggleOf(dd).getBoundingClientRect();
          var f = floaterOf(dd).getBoundingClientRect();
          var gap = t.top > f.top ? { top: f.bottom, bottom: t.top } : { top: t.bottom, bottom: f.top };
          var inGap = ev.clientY >= Math.floor(gap.top) && ev.clientY <= gap.bottom && ev.clientX > f.left && ev.clientX < f.right;
          if (inGap || dd.contains(ev.target)) return;
          close(dd);
          stopGapWatch();
        }, { signal: ctrl.signal });
      });
    }
    function stopGapWatch() { if (gapWatch) { gapWatch.abort(); gapWatch = null; } }

    /* ———— The mobile menu ———— */
    function mobileOpen() { return nav.classList.contains("hw-nav-responsive--open"); }
    function canCollapse() { return isMobile() && mobileMode() === "default"; }
    function toggles() { return Array.prototype.filter.call(nav.querySelectorAll(".hw-nav-toggle"), own); }
    function reposition() {
      var first = toggles()[0];
      if (!first || !list) return;
      var bottom = first.getBoundingClientRect().y > window.innerHeight * 0.65;
      nav.classList.toggle("hw-nav-responsive--bottom", bottom);
      var r = list.getBoundingClientRect();
      setVar(nav, "mobile-buffer-y", (bottom ? window.innerHeight - r.bottom : r.top) + "px");
      setVar(nav, "mobile-offset-x", null);
      setVar(nav, "mobile-offset-x", "-" + Math.abs(list.getBoundingClientRect().left) + "px");
    }
    function openMobile() {
      reposition();
      nav.classList.add("hw-nav-responsive--open");
      document.documentElement.classList.add("is-hw-menu-open");
      if ((mobileMode() === "offcanvas" || mobileMode() === "fullscreen") && !HW.builder) {
        document.documentElement.classList.add("hw-stop-scrolling");
      }
      toggles().forEach(function (b) { b.setAttribute("aria-expanded", "true"); });
      if (canCollapse()) expand(list);
    }
    function closeMobile() {
      if (!mobileOpen()) return;
      nav.classList.remove("hw-nav-responsive--open");
      if (canCollapse()) collapse(list);
      document.documentElement.classList.remove("is-hw-menu-open", "hw-stop-scrolling");
      closeAll();
      toggles().forEach(function (b) { b.setAttribute("aria-expanded", "false"); });
    }

    /* ———— Columns that fold on phones ———— */
    function columns() {
      return Array.prototype.filter.call(nav.querySelectorAll(".hw-nav--collapse .hw-nav-dropdown-column--collapsible"), own);
    }
    function columnTitle(col) { return col.querySelector(".hw-nav-dropdown-column__title"); }
    function columnLinks(col) { return col.querySelector(".hw-nav-dropdown-links"); }
    function toggleColumn(col) {
      var on = !col.classList.contains("hw-nav-dropdown-column--open");
      col.classList.toggle("hw-nav-dropdown-column--open", on);
      var t = columnTitle(col);
      if (t) t.setAttribute("aria-expanded", on ? "true" : "false");
      var links = columnLinks(col);
      if (links) { links.setAttribute("aria-hidden", on ? "false" : "true"); (on ? expand : collapse)(links); }
    }
    function setColumns() {
      columns().forEach(function (col) {
        var t = columnTitle(col);
        var links = columnLinks(col);
        if (!t) return;
        if (isMobile()) {
          t.setAttribute("role", "button");
          t.setAttribute("tabindex", "0");
          t.removeAttribute("aria-level");
          if (!col.classList.contains("hw-nav-dropdown-column--open")) {
            t.setAttribute("aria-expanded", "false");
            if (links) links.setAttribute("aria-hidden", "true");
          }
        } else {
          t.setAttribute("role", "heading");
          t.setAttribute("aria-level", "3");
          t.removeAttribute("tabindex");
          t.removeAttribute("aria-expanded");
          if (links) links.removeAttribute("aria-hidden");
        }
      });
    }

    /* ———— Modes ———— */
    function applyMode() {
      var m = mode();
      DROPDOWN_MODES.forEach(function (x) { nav.classList.toggle("hw-nav--dropdown-" + x, x === m); });
      if (animation) nav.classList.toggle("hw-nav--anim-" + animation, m !== "accordion");
      if (placement === "full-width") setVar(nav, "dropdown-custom-width", "calc(100vw - " + scrollbar() + "px)");
      else if (width) setVar(nav, "dropdown-custom-width", Math.min(width, viewport()) + "px");
      setVar(nav, "menu-scrollbar-width", scrollbar() + "px");
      setColumns();
    }
    var wasMobile = isMobile();
    function onResize() {
      var now = isMobile();
      if (now !== wasMobile) {
        dropdowns().forEach(function (dd) {
          dd.classList.remove("hw-nav-dropdown--open");
          aria(dd, false);
          var f = floaterOf(dd);
          if (f) f.classList.remove("is-visible", "is-collapsing");
        });
        wasMobile = now;
      }
      applyMode();
      reposition();
      if (!now) { closeMobile(); dropdowns().forEach(function (dd) { if (isOpen(dd)) align(dd); }); }
    }

    /* ———— Events ———— */
    nav.addEventListener("click", function (e) {
      var t = e.target;
      if (!own(t)) return;
      var btn = t.closest(".hw-nav-toggle");
      if (btn && own(btn)) { e.preventDefault(); if (mobileOpen()) closeMobile(); else openMobile(); return; }
      if (t.closest(".hw-nav-close-button") || t.closest(".hw-nav-overlay")) { closeMobile(); return; }
      var arrow = t.closest(".hw-nav-link-arrow");
      var link = t.closest(".hw-nav-dropdown-toggle > .hw-nav-link");
      if (arrow || link) {
        var dd = (arrow || link).closest(".hw-nav-dropdown");
        if (link && !arrow && dd.classList.contains("hw-nav-dropdown--with-link") && !HW.builder) return;
        e.preventDefault();
        toggle(dd);
        if (isOpen(dd)) closeAll(dd);
        return;
      }
      var title = t.closest(".hw-nav-dropdown-column__title");
      if (title && isMobile()) {
        var col = title.closest(".hw-nav-dropdown-column--collapsible");
        if (col && col.closest(".hw-nav--collapse")) toggleColumn(col);
        return;
      }
      var a = t.closest("a[href]");
      if (a && (a.getAttribute("href") || "").indexOf("#") !== -1) closeMobile();
    });

    nav.addEventListener("mouseover", function (e) {
      if (isMobile() || isTouch) return;
      var t = e.target.closest(".hw-nav-dropdown-toggle > .hw-nav-link, .hw-nav-link-arrow");
      if (!t || !own(t)) return;
      var dd = t.closest(".hw-nav-dropdown");
      if (!dd || isOpen(dd)) return;
      if (openOnClick && !dd.classList.contains("hw-nav-dropdown--with-link")) return;
      stopGapWatch();
      open(dd);
      closeAll(dd);
    });

    document.addEventListener("pointerup", function (e) {
      if (!nav.isConnected) return;
      var openDd = dropdowns().filter(isOpen);
      if (!openDd.length || isMobile()) return;
      if (openDd.some(function (dd) { return dd.contains(e.target); })) return;
      closeAll();
    });

    nav.addEventListener("keydown", function (e) {
      if (e.key === " " || e.key === "Enter") {
        var title = e.target.closest && e.target.closest(".hw-nav-dropdown-column__title");
        if (title && isMobile()) {
          e.preventDefault();
          var col = title.closest(".hw-nav-dropdown-column--collapsible");
          if (col) toggleColumn(col);
          return;
        }
      }
      if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
      var openDd = dropdowns().filter(function (dd) { return isOpen(dd) && dd.contains(document.activeElement); })[0];
      var scope = openDd ? floaterOf(openDd) : (isMobile() && mobileOpen() ? list : null);
      if (!scope || (document.activeElement && document.activeElement.matches("input, select, textarea"))) return;
      var items = Array.prototype.filter.call(scope.querySelectorAll(FOCUSABLE), function (el) {
        return el.offsetParent !== null && !el.closest('[aria-hidden="true"]');
      });
      if (!items.length) return;
      e.preventDefault();
      var i = items.indexOf(document.activeElement);
      var next = e.key === "ArrowDown" ? (i + 1) % items.length : (i <= 0 ? items.length - 1 : i - 1);
      items[next].focus();
    });

    document.addEventListener("keydown", function (e) {
      if (e.key !== "Escape" || !nav.isConnected) return;
      var openDd = dropdowns().filter(isOpen)[0];
      if (openDd) {
        var inside = openDd.contains(document.activeElement);
        close(openDd);
        if (inside) (arrowOf(openDd) && arrowOf(openDd).offsetParent !== null ? arrowOf(openDd) : toggleOf(openDd)).focus();
      } else if (mobileOpen()) {
        closeMobile();
        var first = toggles()[0];
        if (first) first.focus();
      }
    });

    nav.addEventListener("focusout", function (e) {
      var to = e.relatedTarget;
      if (!to) return;
      dropdowns().forEach(function (dd) { if (isOpen(dd) && dd.contains(e.target) && !dd.contains(to)) close(dd); });
      if (isMobile() && mobileOpen() && !nav.contains(to) && mobileMode() !== "default") closeMobile();
    });

    window.addEventListener("resize", function () { if (nav.isConnected) onResize(); });
    window.addEventListener("scroll", function () {
      if (!nav.isConnected || isMobile()) return;
      dropdowns().forEach(function (dd) { if (isOpen(dd)) align(dd); });
    }, { passive: true });
    if (mq && mq.addEventListener) mq.addEventListener("change", function () { if (nav.isConnected) onResize(); });

    applyMode();
    nav.classList.add("hw-nav--enabled");
    reposition();
    window.addEventListener("load", function () { if (nav.isConnected) dropdowns().forEach(align); });
    dropdowns().forEach(function (dd) {
      var item = itemOf(dd);
      if (HW.builder && item && keptOpen[item.getAttribute("data-hw-id")]) open(dd);
    });
  });

  /* In the builder, a dropdown the canvas redraws opens again if it was open. */
  if (HW.builder) {
    HW.component(".hw-nav-item[data-hw-id]", function (item) {
      if (!keptOpen[item.getAttribute("data-hw-id")]) return;
      var dd = item.querySelector(".hw-nav-dropdown");
      var arrow = dd && dd.querySelector(".hw-nav-link-arrow");
      if (dd && arrow && !dd.classList.contains("hw-nav-dropdown--open")) {
        setTimeout(function () { if (!dd.classList.contains("hw-nav-dropdown--open")) arrow.click(); }, 0);
      }
    });
  }
})();

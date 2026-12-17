/* Advanced Accordion (Breakdance's BreakdanceAdvancedAccordion): a title
   opens and closes its item with a height transition; with Accordion on,
   opening one closes the others; First Item Opened opens the first. In the
   builder the open items survive a redraw, an accordion with one item shows
   it open, and an Accordion Content drawn again asks its accordion to show
   the items that were open. */
(function () {
  "use strict";
  var remembered = {};

  function onTransitionEnd(el) {
    var d = window.getComputedStyle(el).getPropertyValue("transition-duration");
    if (!d || d === "0s") return Promise.resolve();
    return new Promise(function (resolve) {
      var done = false;
      var finish = function () { if (!done) { done = true; resolve(); } };
      el.addEventListener("transitionend", finish, { once: true });
      setTimeout(finish, (parseFloat(d) || 0) * (d.indexOf("ms") > 0 ? 1 : 1000) + 50);
    });
  }

  HW.component(".hw-accordion", function (el) {
    var key = el.getAttribute("data-hw-id");
    var single = el.hasAttribute("data-accordion");

    function buttons() {
      return Array.prototype.slice.call(el.querySelectorAll(":scope > .hw-accordion-item > .hw-accordion__title-tag > .hw-accordion__button"));
    }
    function itemOf(b) { return b.closest(".hw-accordion-item"); }
    function panelOf(b) { return itemOf(b).querySelector(":scope > .hw-accordion__panel"); }
    function isOpen(b) { return itemOf(b).classList.contains("is-active"); }
    function remember() { if (key) remembered[key] = buttons().map(isOpen); }

    function open(b, instant) {
      var item = itemOf(b), panel = panelOf(b);
      if (!panel || item.classList.contains("is-collapsing") || isOpen(b)) return;
      var complete = function () {
        item.classList.add("is-active");
        item.classList.remove("is-collapsing");
        panel.style.height = "";
        remember();
      };
      b.setAttribute("aria-expanded", "true");
      if (instant) { complete(); return; }
      item.classList.add("is-collapsing");
      panel.style.height = "0px";
      panel.style.height = Math.max(panel.scrollHeight, panel.getBoundingClientRect().height) + "px";
      onTransitionEnd(panel).then(complete);
    }

    function close(b, instant) {
      var item = itemOf(b), panel = panelOf(b);
      if (!panel || item.classList.contains("is-collapsing") || !isOpen(b)) return;
      b.setAttribute("aria-expanded", "false");
      if (instant) { item.classList.remove("is-active"); remember(); return; }
      panel.style.height = Math.max(panel.scrollHeight, panel.getBoundingClientRect().height) + "px";
      void panel.offsetHeight;
      item.classList.add("is-collapsing");
      item.classList.remove("is-active");
      panel.style.height = "";
      onTransitionEnd(panel).then(function () { item.classList.remove("is-collapsing"); remember(); });
    }

    el.addEventListener("click", function (e) {
      var b = e.target.closest(".hw-accordion__button");
      if (!b || buttons().indexOf(b) < 0) return;
      if (single) buttons().forEach(function (x) { if (x !== b) close(x); });
      if (isOpen(b)) close(b); else open(b);
    });

    function restore() {
      var list = buttons();
      var was = key && remembered[key];
      if (HW.builder && was) {
        list.forEach(function (b, i) { if (was[i]) open(b, true); else close(b, true); });
        return;
      }
      if (el.hasAttribute("data-open-first") && list[0]) open(list[0], true);
      if (HW.builder && list.length === 1) open(list[0], true);
    }
    el.__hwAccordionSync = restore;
    restore();
    el.classList.add("is-ready");
  });

  // An Accordion Content drawn again in the builder: its accordion shows
  // the items that were open.
  HW.component(".hw-accordion-item", function (el) {
    var acc = el.parentNode;
    if (acc && acc.__hwAccordionSync) acc.__hwAccordionSync();
  });
})();

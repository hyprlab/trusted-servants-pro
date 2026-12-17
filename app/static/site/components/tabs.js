/* Tabs and Advanced Tabs (Breakdance's BreakdanceTabs): a click on a tab (or
   hovering it, with Open On Hover), the arrow keys, Home and End, or the
   small-screen dropdown open a tab and its panel. Vertical tabs turn
   horizontal from their Horizontal At breakpoint down. In the builder too,
   so each panel can be edited; the open tab survives a redraw there, and a
   Tab Content drawn again asks its tabs to show the open one. */
(function () {
  "use strict";
  var remembered = {};
  var BP_MAX = { tablet_landscape: 1119, tablet_portrait: 1023, phone_landscape: 767, phone_portrait: 479 };

  function kids(el, sel) {
    return Array.prototype.slice.call(el.querySelectorAll(sel));
  }

  function setup(el) {
    var list = el.querySelector(":scope > .js-tabs-container > .js-tablist");
    var holder = el.querySelector(":scope > .hw-tabs-content-container");
    if (!list || !holder) return;
    var container = list.parentNode;
    var select = el.querySelector(":scope > .js-tab-select");
    var tabs = kids(list, ":scope > .js-tab");
    var key = el.getAttribute("data-hw-id");
    var tabsId = list.getAttribute("data-tabs-id") || "";
    var current = -1;

    function panels() {
      var found = kids(holder, ":scope > .js-panel, :scope > .hw-tab > .js-panel");
      found.forEach(function (panel, i) {
        panel.id = "tab-panel-" + tabsId + "-" + (i + 1);
        panel.setAttribute("aria-labelledby", "tab-" + tabsId + "-" + (i + 1));
      });
      return found;
    }

    function open(i, focus) {
      if (i < 0 || i >= tabs.length) return;
      var all = panels();
      tabs.forEach(function (t, j) {
        var on = j === i;
        t.classList.toggle("is-active", on);
        t.setAttribute("aria-selected", on ? "true" : "false");
        if (on) t.removeAttribute("tabindex");
        else t.setAttribute("tabindex", "-1");
      });
      all.forEach(function (p, j) { p.classList.toggle("is-active", j === i); });
      if (select) select.value = tabs[i].getAttribute("id");
      if (focus && !HW.builder) tabs[i].focus();
      current = i;
      if (key) remembered[key] = i;
    }

    tabs.forEach(function (t, i) {
      t.addEventListener("click", function () { open(i, false); });
      if (el.hasAttribute("data-hover") && !HW.builder) t.addEventListener("mouseover", function () { open(i, false); });
    });
    if (select) {
      select.addEventListener("change", function () {
        var t = document.getElementById(select.value);
        if (t) open(tabs.indexOf(t), false);
      });
    }
    list.addEventListener("keydown", function (e) {
      var i = tabs.indexOf(document.activeElement);
      if (i < 0) return;
      var vertical = list.getAttribute("aria-orientation") === "vertical";
      var next = null;
      if (e.key === "End") next = tabs.length - 1;
      else if (e.key === "Home") next = 0;
      else if (vertical ? e.key === "ArrowDown" : e.key === "ArrowRight") next = (i + 1) % tabs.length;
      else if (vertical ? e.key === "ArrowUp" : e.key === "ArrowLeft") next = (i - 1 + tabs.length) % tabs.length;
      if (next === null) return;
      e.preventDefault();
      open(next, true);
    });

    // Vertical tabs turn horizontal from their breakpoint down.
    var at = el.getAttribute("data-horizontal-at");
    if (at) {
      var mq = BP_MAX[at] ? window.matchMedia("(max-width: " + BP_MAX[at] + "px)") : null;
      var orient = function () {
        var horizontal = at === "base" || (mq && mq.matches);
        container.classList.toggle("is-vertical", !horizontal);
        list.setAttribute("aria-orientation", horizontal ? "horizontal" : "vertical");
      };
      if (mq) {
        if (mq.addEventListener) mq.addEventListener("change", orient);
        else if (mq.addListener) mq.addListener(orient);
      }
      orient();
    }

    var start = (parseInt(el.getAttribute("data-active"), 10) || 1) - 1;
    if (HW.builder && key && remembered[key] !== undefined && remembered[key] < tabs.length) start = remembered[key];
    open(start, false);
    el.__hwTabsSync = function () { open(current < 0 ? start : current, false); };
    el.classList.add("is-ready");
  }

  HW.component(".hw-tabs", setup);
  HW.component(".hw-simple-tabs", setup);

  // A Tab Content drawn again in the builder: its tabs show the open panel.
  HW.component(".hw-tab", function (el) {
    var tabs = el.parentNode && el.parentNode.parentNode;
    if (tabs && tabs.__hwTabsSync) tabs.__hwTabsSync();
  });
})();

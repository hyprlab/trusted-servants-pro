/* Content Toggle (Breakdance's BreakdanceContentToggle): the switch, or a
   click on either label, shows the first or the second panel. In the
   builder the chosen panel survives a redraw, and a panel drawn again asks
   its toggle to show the chosen one. */
(function () {
  "use strict";
  var remembered = {};

  HW.component(".hw-content-toggle", function (el) {
    var key = el.getAttribute("data-hw-id");
    var checkbox = el.querySelector(":scope > .hw-content-toggle__switcher .js-content-toggle-checkbox");
    var labels = Array.prototype.slice.call(el.querySelectorAll(":scope > .hw-content-toggle__switcher > .js-content-toggle-label"));
    var current = 0;
    if (!checkbox) return;

    function activate(i) {
      var panels = Array.prototype.slice.call(el.querySelectorAll(":scope > .hw-content-toggle-panel"));
      if (!labels[i] || !panels[i]) return;
      labels.forEach(function (l, j) { l.classList.toggle("is-active", j === i); });
      panels.forEach(function (p, j) { p.classList.toggle("is-active", j === i); });
      checkbox.checked = i === 1;
      current = i;
      if (key) remembered[key] = i;
    }

    labels.forEach(function (l, i) { l.addEventListener("click", function () { activate(i); }); });
    // A click on the switch flips it here, so the builder's canvas (which
    // cancels clicks) behaves as the page does.
    checkbox.parentNode.addEventListener("click", function (e) {
      e.preventDefault();
      activate(current === 1 ? 0 : 1);
    });
    checkbox.addEventListener("keydown", function (e) {
      if (e.key === " " || e.key === "Enter") { e.preventDefault(); activate(current === 1 ? 0 : 1); }
    });

    var start = HW.builder && key && remembered[key] !== undefined ? remembered[key] : 0;
    activate(start);
    el.__hwToggleSync = function () { activate(current); };
    el.classList.add("is-ready");
  });

  HW.component(".hw-content-toggle-panel", function (el) {
    var toggle = el.parentNode;
    if (toggle && toggle.__hwToggleSync) toggle.__hwToggleSync();
  });
})();

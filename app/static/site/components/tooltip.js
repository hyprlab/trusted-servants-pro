/* Tooltip (Breakdance's BreakdanceTooltip, which uses Tippy.js): hovering or
   focusing the element shows its tooltip at the chosen placement and
   offset, flipped to the other side when it wouldn't fit, with its arrow
   pointing at the element. The pointer may move onto the tooltip (to follow
   a link in it). In the builder it shows only with In-Builder Preview. */
(function () {
  "use strict";
  var GAP = 5;

  function place(el, box, placement, offset) {
    var r = el.getBoundingClientRect();
    var vw = document.documentElement.clientWidth, vh = document.documentElement.clientHeight;
    var parts = placement.split("-");
    var side = parts[0], align = parts[1] || "";
    var w = box.offsetWidth, h = box.offsetHeight;
    var fits = {
      top: r.top - offset - h >= GAP, bottom: r.bottom + offset + h <= vh - GAP,
      left: r.left - offset - w >= GAP, right: r.right + offset + w <= vw - GAP,
    };
    var opposite = { top: "bottom", bottom: "top", left: "right", right: "left" };
    if (!fits[side] && fits[opposite[side]]) side = opposite[side];
    var x, y;
    if (side === "top" || side === "bottom") {
      y = side === "top" ? r.top - offset - h : r.bottom + offset;
      x = align === "start" ? r.left : align === "end" ? r.right - w : r.left + r.width / 2 - w / 2;
      x = Math.max(GAP, Math.min(x, vw - w - GAP));
    } else {
      x = side === "left" ? r.left - offset - w : r.right + offset;
      y = align === "start" ? r.top : align === "end" ? r.bottom - h : r.top + r.height / 2 - h / 2;
      y = Math.max(GAP, Math.min(y, vh - h - GAP));
    }
    box.style.transform = "translate(" + Math.round(x) + "px, " + Math.round(y) + "px)";
    box.setAttribute("data-placement", side + (align ? "-" + align : ""));
    var arrow = box.querySelector(":scope > .hw-tooltip__arrow");
    if (arrow) {
      var pad = 8;
      if (side === "top" || side === "bottom") {
        arrow.style.top = arrow.style.bottom = "";
        arrow.style.left = Math.max(pad, Math.min(r.left + r.width / 2 - x, w - pad)) + "px";
      } else {
        arrow.style.left = arrow.style.right = "";
        arrow.style.top = Math.max(pad, Math.min(r.top + r.height / 2 - y, h - pad)) + "px";
      }
    }
  }

  HW.component(".hw-tooltip", function (el) {
    var box = el.querySelector(":scope > .hw-tooltip__box");
    if (!box) return;
    var placement = el.getAttribute("data-placement") || "bottom";
    var offset = parseInt(el.getAttribute("data-offset"), 10);
    if (isNaN(offset)) offset = 10;
    var hideTimer = null;

    function show() {
      clearTimeout(hideTimer);
      box.hidden = false;
      place(el, box, placement, offset);
      box.classList.add("is-visible");
    }
    function hide() {
      hideTimer = setTimeout(function () {
        box.classList.remove("is-visible");
        box.hidden = true;
      }, 100);
    }
    function follow() { if (!box.hidden) place(el, box, placement, offset); }

    if (HW.builder) {
      if (el.hasAttribute("data-preview")) {
        show();
        window.addEventListener("scroll", follow, { passive: true });
        window.addEventListener("resize", follow);
      }
      return;
    }
    var id = "hw-tooltip-" + Math.random().toString(36).slice(2, 8);
    box.id = id;
    el.setAttribute("aria-describedby", id);
    el.addEventListener("mouseenter", show);
    el.addEventListener("mouseleave", hide);
    el.addEventListener("focusin", show);
    el.addEventListener("focusout", hide);
    box.addEventListener("mouseenter", function () { clearTimeout(hideTimer); });
    el.addEventListener("keydown", function (e) { if (e.key === "Escape") { clearTimeout(hideTimer); box.classList.remove("is-visible"); box.hidden = true; } });
    window.addEventListener("scroll", follow, { passive: true });
    window.addEventListener("resize", follow);
  });
})();

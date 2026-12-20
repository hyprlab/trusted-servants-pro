/* Frequently Asked Questions (Breakdance's BreakdanceFaq): a question opens
   and closes its answer with a height transition; with Accordion on,
   opening one closes the others; First tab opened opens the first. */
(function () {
  "use strict";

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

  HW.component(".hw-faq", function (el) {
    var single = el.hasAttribute("data-accordion");
    var items = Array.prototype.slice.call(el.querySelectorAll(":scope > .hw-faq__item"));

    function parts(item) {
      return { button: item.querySelector(".hw-faq__question"), answer: item.querySelector(":scope > .hw-faq__answer") };
    }
    function show(item, instant) {
      var p = parts(item);
      if (!p.answer || item.classList.contains("is-collapsing") || item.classList.contains("is-active")) return;
      var complete = function () {
        item.classList.add("is-active");
        item.classList.remove("is-collapsing");
        p.answer.style.height = "";
      };
      p.button.setAttribute("aria-expanded", "true");
      if (instant) { complete(); return; }
      item.classList.add("is-collapsing");
      p.answer.style.height = "0px";
      p.answer.style.height = Math.max(p.answer.scrollHeight, p.answer.getBoundingClientRect().height) + "px";
      onTransitionEnd(p.answer).then(complete);
    }
    function hide(item) {
      var p = parts(item);
      if (!p.answer || item.classList.contains("is-collapsing") || !item.classList.contains("is-active")) return;
      p.answer.style.height = Math.max(p.answer.scrollHeight, p.answer.getBoundingClientRect().height) + "px";
      void p.answer.offsetHeight;
      item.classList.add("is-collapsing");
      item.classList.remove("is-active");
      p.answer.style.height = "";
      p.button.setAttribute("aria-expanded", "false");
      onTransitionEnd(p.answer).then(function () { item.classList.remove("is-collapsing"); });
    }

    items.forEach(function (item) {
      var b = parts(item).button;
      if (!b) return;
      b.addEventListener("click", function () {
        var active = item.classList.contains("is-active");
        if (single) items.forEach(function (x) { if (x !== item) hide(x); });
        if (active) hide(item); else show(item);
      });
    });
    if (el.hasAttribute("data-open-first") && items[0]) show(items[0], true);
    el.classList.add("is-ready");
  });
})();

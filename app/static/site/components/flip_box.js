/* Flip box: hover and keyboard focus turn it over in CSS. On touch screens a
   tap turns it, and in the builder a click does, so the back can be edited. */
(function () {
  "use strict";
  var hover = window.matchMedia && window.matchMedia("(hover: hover)");
  HW.component(".hw-flip-box", function (el) {
    el.addEventListener("click", function (e) {
      if (!HW.builder) {
        if ((hover && hover.matches) || e.target.closest("a")) return;
      }
      el.classList.toggle("is-flipped");
    });
  });
})();

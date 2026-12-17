/* Notification Bar: the close button hides the bar (not in the builder,
   where it stays to be edited). */
(function () {
  "use strict";
  HW.component(".hw-notification-bar", function (el) {
    var close = el.querySelector(".hw-notification-bar__close");
    if (!close || HW.builder) return;
    close.addEventListener("click", function () { el.classList.add("is-hidden"); });
  });
})();

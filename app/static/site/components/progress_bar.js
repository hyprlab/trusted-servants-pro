/* Progress Bar: with Animate Progress On Scroll, the bar fills when it
   scrolls into view and empties when it leaves, unless Animate Once (what
   Breakdance does with ScrollOut's data-scroll="in"). The builder's canvas
   fills it as the site does. */
(function () {
  "use strict";
  HW.component(".hw-progress-bar[data-scroll-animate]", function (el) {
    var wrap = el.querySelector(".hw-progress-bar__progress-wrap");
    if (!wrap) return;
    if (!("IntersectionObserver" in window)) { wrap.setAttribute("data-scroll", "in"); return; }
    var once = el.hasAttribute("data-once");
    wrap.setAttribute("data-scroll", "out");
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        wrap.setAttribute("data-scroll", entry.isIntersecting ? "in" : "out");
        if (entry.isIntersecting && once) io.disconnect();
      });
    }, { threshold: 0 });
    io.observe(wrap);
  });
})();

/* Content Reveal (Breakdance's BreakdanceContentReveal): the button opens
   the content to its full height and closes it again, swapping its label;
   Hide By Lines cuts the content at a number of its lines. */
(function () {
  "use strict";

  HW.component(".hw-content-reveal", function (el) {
    var container = el.querySelector(":scope > .hw-content-reveal__container");
    if (!container) return;
    var content = container.querySelector(":scope > .hw-content-reveal__content");
    var button = container.querySelector(":scope > .hw-content-reveal__button");
    if (!content || !button) return;
    var label = button.querySelector(".hw-btn__text") || button;
    var more = container.getAttribute("data-i18n-more") || "Read More";
    var less = container.getAttribute("data-i18n-less") || "Read Less";
    var byLines = el.getAttribute("data-hide-by") === "lines";
    var maxLines = parseInt(el.getAttribute("data-max-lines"), 10) || 10;
    var busy = false;

    function setHeight(h) { el.style.setProperty("--hw-content-reveal-height", h); }
    function lineHeight() {
      var lh = parseFloat(window.getComputedStyle(content).getPropertyValue("line-height"));
      if (isNaN(lh)) {
        var probe = content.cloneNode();
        probe.innerHTML = "<br>";
        content.appendChild(probe);
        var one = probe.offsetHeight;
        probe.innerHTML = "<br><br>";
        lh = probe.offsetHeight - one;
        content.removeChild(probe);
      }
      return lh * maxLines + 10;
    }
    function setHidden() {
      if (byLines) setHeight(lineHeight() + "px");
      else el.style.removeProperty("--hw-content-reveal-height");
    }
    function setVisible() { setHeight(content.scrollHeight + "px"); }
    function whenDone(fn) {
      var d = window.getComputedStyle(content).getPropertyValue("transition-duration");
      if (!d || d === "0s") { fn(); return; }
      var done = false;
      var finish = function () { if (!done) { done = true; fn(); } };
      content.addEventListener("transitionend", finish, { once: true });
      setTimeout(finish, (parseFloat(d) || 0) * (d.indexOf("ms") > 0 ? 1 : 1000) + 50);
    }

    function show() {
      if (busy || container.classList.contains("is-visible")) return;
      busy = true;
      label.textContent = less;
      container.classList.remove("is-hidden");
      container.classList.add("is-transitioning", "hide-overlay");
      setHidden();
      void content.offsetHeight;
      container.classList.add("is-transitioning");
      setVisible();
      whenDone(function () {
        busy = false;
        container.classList.remove("is-transitioning");
        container.classList.add("is-visible");
      });
    }
    function hide() {
      if (busy || !container.classList.contains("is-visible")) return;
      busy = true;
      label.textContent = more;
      container.classList.remove("is-visible", "hide-overlay");
      container.classList.add("is-transitioning");
      setVisible();
      void content.offsetHeight;
      setHidden();
      whenDone(function () {
        busy = false;
        container.classList.remove("is-transitioning");
        container.classList.add("is-hidden");
        if (el.hasAttribute("data-scroll-top")) el.scrollIntoView({ behavior: "smooth", block: "center" });
      });
    }

    button.addEventListener("click", function (e) {
      e.preventDefault();
      if (container.classList.contains("is-visible")) hide(); else show();
    });
    label.textContent = more;
    container.classList.add("is-hidden");
    setHidden();
  });
})();

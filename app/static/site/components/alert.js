/* Alert: the close button hides it; with a key, it stays closed on later visits. */
(function () {
  function key(el) {
    var k = el.getAttribute("data-hw-dismiss");
    return k ? "hw-alert-" + k : "";
  }
  HW.component(".hw-alert[data-hw-dismiss]", function (el) {
    if (HW.builder) return;
    var k = key(el);
    if (k) {
      try { if (localStorage.getItem(k)) { el.hidden = true; return; } } catch (_) {}
    }
    var btn = el.querySelector(".hw-alert__close");
    if (!btn) return;
    btn.addEventListener("click", function () {
      el.hidden = true;
      if (k) { try { localStorage.setItem(k, "1"); } catch (_) {} }
    });
  });
})();

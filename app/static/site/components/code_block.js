/* Code Block: in the builder, Execute JavaScript runs the element's script once for each press
   (the press is the data-hw-run stamp). On the published page the script is an ordinary one. */
(function () {
  var ran = {};
  HW.component('script[type="text/hw-code-block"]', function (el) {
    if (!HW.builder) return;
    var stamp = el.getAttribute("data-hw-run");
    var owner = el.closest("[data-hw-id]");
    var key = (owner ? owner.getAttribute("data-hw-id") : "") + ":" + stamp;
    // Only a press just now: a stamp saved with the page doesn't run again on opening it.
    if (!stamp || ran[key] || Math.abs(Date.now() - Number(stamp)) > 15000) return;
    ran[key] = true;
    try {
      new Function(el.textContent)();
    } catch (err) {
      console.error("Code Block:", err);
    }
  });
})();

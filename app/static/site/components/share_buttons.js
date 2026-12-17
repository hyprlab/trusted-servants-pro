/* Social Share Buttons: each button opens its network's share page for this
   page (or the element's own address and text) in a small window; Print
   prints, Copy Link copies. The Share button shown on phones folds the
   buttons out. */
(function () {
  "use strict";

  var URLS = {
    twitter: function (u, t) { return "https://twitter.com/intent/tweet?text=" + t + "%20" + u; },
    pinterest: function (u) { return "https://www.pinterest.com/pin/create/button/?url=" + u + "&media="; },
    facebook: function (u) { return "https://www.facebook.com/sharer.php?u=" + u; },
    vk: function (u, t) { return "https://vkontakte.ru/share.php?url=" + u + "&title=" + t + "&description=" + t + "&image="; },
    linkedin: function (u, t) { return "https://www.linkedin.com/shareArticle?mini=true&url=" + u + "&title=" + t + "&summary=" + t + "&source=" + u; },
    tumblr: function (u) { return "https://tumblr.com/share/link?url=" + u; },
    digg: function (u) { return "https://digg.com/submit?url=" + u; },
    reddit: function (u, t) { return "https://reddit.com/submit?url=" + u + "&title=" + t; },
    stumbleupon: function (u) { return "https://www.stumbleupon.com/submit?url=" + u; },
    pocket: function (u) { return "https://getpocket.com/edit?url=" + u; },
    whatsapp: function (u, t) { return "https://api.whatsapp.com/send?text=" + t + "%20" + u; },
    xing: function (u) { return "https://www.xing.com/app/user?op=share&url=" + u; },
    email: function (u, t) { return "mailto:?subject=" + t + "&body=" + t + "%20" + u; },
    telegram: function (u, t) { return "https://telegram.me/share/url?url=" + u + "&text=" + t; },
    skype: function (u) { return "https://web.skype.com/share?url=" + u; },
    bluesky: function (u, t) { return "https://bsky.app/intent/compose?text=" + t + "%20" + u; },
    threads: function (u, t) { return "https://www.threads.net/intent/post?text=" + t + "%20" + u; }
  };

  function copy(text, done) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () {});
      return;
    }
    var tmp = document.createElement("textarea");
    tmp.value = text;
    tmp.setAttribute("readonly", "");
    tmp.style.position = "absolute";
    tmp.style.left = "-9999px";
    document.body.appendChild(tmp);
    tmp.select();
    try { document.execCommand("copy"); done(); } catch (_) {}
    tmp.remove();
  }

  HW.component(".hw-share-buttons", function (el) {
    var buttons = el.querySelectorAll(".hw-share-buttons__button[data-network]");
    var mobile = el.querySelector(".hw-share-buttons__button--mobile");
    if (mobile) {
      mobile.addEventListener("click", function () {
        var open = mobile.getAttribute("aria-expanded") !== "true";
        mobile.setAttribute("aria-expanded", open ? "true" : "false");
        buttons.forEach(function (b) { b.classList.toggle("is-visible", open); });
      });
    }
    buttons.forEach(function (b) {
      b.addEventListener("click", function (e) {
        e.preventDefault();
        if (HW.builder) return;
        var given = b.getAttribute("data-url");
        var url;
        try { url = new URL(given || location.href, location.href).href; } catch (_) { url = location.href; }
        var title = b.getAttribute("data-text") || document.title;
        var network = (b.getAttribute("data-network") || "").toLowerCase();
        if (network === "print") { window.print(); return; }
        if (network === "copy") {
          copy(url, function () {
            var label = b.querySelector(".hw-share-buttons__text");
            var before = label ? label.textContent : "";
            if (label) label.textContent = "Link copied";
            b.classList.add("is-done");
            setTimeout(function () {
              if (label) label.textContent = before;
              b.classList.remove("is-done");
            }, 2000);
          });
          return;
        }
        var make = URLS[network];
        if (!make) return;
        var share = make(encodeURIComponent(url), encodeURIComponent(title));
        if (network === "email") location.href = share;
        else window.open(share, "popup", "width=600,height=480");
      });
    });
  });
})();

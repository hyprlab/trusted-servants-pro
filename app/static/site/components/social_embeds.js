/* Facebook, X (Twitter) and Instagram embeds: each network's script is
   loaded only once an element that needs it is on the page, then draws the
   element (Facebook's plugins, X's buttons, posts and timelines, Instagram's
   posts). In the builder's canvas each element shows a placeholder until its
   embed has been drawn, so one whose script can't load still has a place. */
(function () {
  "use strict";

  var loading = {};
  function load(src, id, attrs) {
    if (!loading[id]) {
      loading[id] = new Promise(function (resolve, reject) {
        var s = document.createElement("script");
        s.src = src;
        s.id = id;
        s.async = true;
        Object.keys(attrs || {}).forEach(function (k) { s.setAttribute(k, attrs[k]); });
        s.onload = function () { resolve(); };
        s.onerror = function () { loading[id] = null; reject(new Error("could not load " + src)); };
        document.body.appendChild(s);
      });
    }
    return loading[id];
  }

  /* The element is drawn once the network's iframe in it has a size (an
     iframe the network couldn't fill stays at none). */
  function watch(el) {
    function check() {
      var frames = el.querySelectorAll("iframe");
      for (var i = 0; i < frames.length; i++) {
        if (frames[i].getBoundingClientRect().height > 0) {
          el.classList.add("is-embedded");
          return true;
        }
      }
      return false;
    }
    if (check() || !("MutationObserver" in window)) return;
    var mo = new MutationObserver(function () { if (check()) mo.disconnect(); });
    mo.observe(el, { childList: true, subtree: true, attributes: true, attributeFilter: ["style", "height", "class"] });
  }

  /* This page's own address, as Facebook knows it. */
  function pageUrl() {
    var canonical = document.querySelector('link[rel="canonical"]');
    if (canonical && canonical.href) return canonical.href;
    return location.origin + location.pathname;
  }

  /* ———— Facebook ———— */
  HW.component('[data-hw-sdk="facebook"]', function (el) {
    el.querySelectorAll("[data-href]").forEach(function (plugin) {
      var href = plugin.getAttribute("data-href");
      try { href = href ? new URL(href, location.href).href : pageUrl(); } catch (_) { href = pageUrl(); }
      plugin.setAttribute("data-href", href);
    });
    if (HW.builder) {
      el.querySelectorAll('[data-autoplay="true"]').forEach(function (v) { v.setAttribute("data-autoplay", "false"); });
    }
    watch(el);
    if (window.FB && window.FB.XFBML) { window.FB.XFBML.parse(el); return; }
    var appId = document.querySelector('meta[property="fb:app_id"]');
    var src = "https://connect.facebook.net/en_US/sdk.js#xfbml=1&version=v19.0" +
      (appId && appId.content ? "&appId=" + encodeURIComponent(appId.content) : "");
    // The SDK draws every plugin on the page as it starts; ones added later
    // (the canvas redrawing an element) are drawn above.
    load(src, "fb-sdk", { crossorigin: "anonymous", defer: "" }).catch(function () {});
  });

  /* ———— X (Twitter) ———— */
  function tweetId(url) {
    var m = /^https?:\/\/(?:www\.|mobile\.)?(?:twitter|x)\.com\/(?:#!\/)?(\w+)\/status(?:es)?\/(\d+)/.exec(url || "");
    return m ? m[2] : null;
  }

  function num(v) {
    var n = parseInt(v, 10);
    return isNaN(n) ? undefined : n;
  }

  function drawX(el) {
    var d = el.dataset;
    var target = el.querySelector(".hw-twitter-embed") || el;
    var w = window.twttr.widgets;
    target.innerHTML = "";
    if (d.twitterEmbed === "button") {
      var size = d.size || undefined;
      if (d.type === "follow") {
        return w.createFollowButton(d.followUser, target, { size: size, showCount: d.showCount === "true",
          showScreenName: d.showScreenName === "true" });
      }
      if (d.type === "mention") return w.createMentionButton(d.mentionUser, target, { size: size });
      if (d.type === "hashtag") return w.createHashtagButton(d.hashtag, target, { size: size });
      var share = d.shareUrl;
      try { share = share ? new URL(share, location.href).href : location.href; } catch (_) { share = location.href; }
      return w.createShareButton(share, target, { size: size, text: d.tweetText || undefined, via: d.via || undefined });
    }
    if (d.twitterEmbed === "tweet") {
      var id = tweetId(d.url);
      if (!id) return null;
      return w.createTweet(id, target, { theme: d.theme, conversation: d.conversation, cards: d.cards });
    }
    if (d.twitterEmbed === "timeline") {
      return w.createTimeline({ sourceType: "profile", screenName: d.username }, target, {
        height: num(d.height), width: num(d.width), chrome: d.chrome || undefined, theme: d.theme,
        tweetLimit: num(d.limit)
      });
    }
    return null;
  }

  HW.component('[data-hw-sdk="twitter"]', function (el) {
    watch(el);
    function draw() {
      if (!(window.twttr && window.twttr.widgets)) return;
      try { drawX(el); } catch (err) { console.error("hyprweb: X embed", err); }
    }
    if (window.twttr && window.twttr.widgets) { draw(); return; }
    load("https://platform.twitter.com/widgets.js", "twitter-wjs", { charset: "utf-8" }).then(function () {
      if (window.twttr && window.twttr.ready) window.twttr.ready(draw);
      else draw();
    }, function () {});
  });

  /* ———— Instagram ———— */
  HW.component('[data-hw-sdk="instagram"]', function (el) {
    watch(el);
    function draw() { if (window.instgrm && window.instgrm.Embeds) window.instgrm.Embeds.process(); }
    if (window.instgrm && window.instgrm.Embeds) { draw(); return; }
    load("https://www.instagram.com/embed.js", "instagram-embed").then(draw, function () {});
  });
})();

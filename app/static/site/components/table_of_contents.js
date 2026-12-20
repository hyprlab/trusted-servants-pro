/* Table Of Contents (Breakdance's BreakdanceTOC, which uses tocbot): lists
   the chosen heading levels found in the Container Selector's element
   (the page's main content when empty) as nested links, skipping headings
   that match Ignore Selectors and those in popups; gives headings an id
   when they have none; scrolls smoothly to a heading less Scroll Offset;
   marks the link of the heading being read (Heading Offset from the top);
   with Collapse, shows sub-lists only under the current heading; and folds
   the list under the header with Accordion. The builder shows an example. */
(function () {
  "use strict";
  var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function slugify(text) {
    return text.toString().normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim()
      .replace(/\s+/g, "-").replace(/[^\w-]+/g, "").replace(/--+/g, "-");
  }
  function px(v, dflt) {
    var n = parseFloat(v);
    return isNaN(n) ? dflt : n;
  }

  HW.component(".hw-table-of-contents", function (el) {
    var header = el.querySelector(".js-toc-accordion");
    if (header) {
      header.classList.remove("is-on");
      header.addEventListener("click", function (e) { e.preventDefault(); header.classList.toggle("is-on"); });
    }
    if (HW.builder) return;
    var nav = el.querySelector(".hw-toc");
    if (!nav) return;
    var levels = (el.getAttribute("data-levels") || "").split(/\s+/).filter(function (s) { return /^h[1-6]$/.test(s); });
    if (!levels.length) levels = ["h2", "h3", "h4"];
    var sel = el.getAttribute("data-container");
    var root = null;
    if (sel) { try { root = document.querySelector(sel); } catch (_) { root = null; } }
    if (!sel) root = document.querySelector(".hw-main") || document.body;
    if (!root) return;
    var ignore = el.getAttribute("data-ignore") || ".toc-ignore";
    var scrollOffset = px(el.getAttribute("data-scroll-offset"), 10);
    var headingOffset = px(el.getAttribute("data-heading-offset"), 10);
    var collapse = el.hasAttribute("data-collapse");
    var inPopup = !!el.closest(".hw-popup");

    var heads = Array.prototype.slice.call(root.querySelectorAll(levels.join(","))).filter(function (h) {
      if (el.contains(h) || !h.textContent.trim()) return false;
      try { if (ignore && h.matches(ignore)) return false; } catch (_) {}
      return inPopup || !h.closest(".hw-popup");
    });
    if (!heads.length) return;
    heads.forEach(function (h, i) { if (!h.id) h.id = slugify(h.textContent) + "-" + i; });

    // Nested lists, as tocbot builds them.
    nav.textContent = "";
    var top = document.createElement("ol");
    top.className = "hw-toc-list";
    nav.appendChild(top);
    var stack = [{ level: 0, list: top, li: null }];
    var links = [];
    heads.forEach(function (h) {
      var level = parseInt(h.tagName.slice(1), 10);
      while (stack.length > 1 && stack[stack.length - 1].level >= level) stack.pop();
      var parent = stack[stack.length - 1];
      var list = parent.list;
      if (parent.li) {
        if (!parent.sub) {
          parent.sub = document.createElement("ol");
          parent.sub.className = "hw-toc-list is-collapsible" + (collapse ? " is-collapsed" : "");
          parent.li.appendChild(parent.sub);
        }
        list = parent.sub;
      }
      var li = document.createElement("li");
      li.className = "hw-toc-list-item";
      var a = document.createElement("a");
      a.className = "hw-toc-link node-name--" + h.tagName;
      a.href = "#" + h.id;
      a.textContent = h.textContent.replace(/\s+/g, " ").trim();
      li.appendChild(a);
      list.appendChild(li);
      links.push({ a: a, li: li, h: h });
      stack.push({ level: level, list: list, li: li });
    });

    nav.addEventListener("click", function (e) {
      var a = e.target.closest(".hw-toc-link");
      if (!a) return;
      var h = document.getElementById(decodeURIComponent(a.getAttribute("href").slice(1)));
      if (!h) return;
      e.preventDefault();
      window.scrollTo({ top: h.getBoundingClientRect().top + window.scrollY - scrollOffset, behavior: reduced ? "auto" : "smooth" });
      if (history.replaceState) history.replaceState(null, "", "#" + h.id);
    });

    var current = null;
    function mark() {
      var found = links[0];
      links.forEach(function (l) { if (l.h.getBoundingClientRect().top <= headingOffset + 1) found = l; });
      if (found === current) return;
      links.forEach(function (l) {
        l.a.classList.remove("is-active-link");
        l.li.classList.remove("is-active-li");
        l.a.removeAttribute("aria-current");
      });
      current = found;
      current.a.classList.add("is-active-link");
      current.li.classList.add("is-active-li");
      current.a.setAttribute("aria-current", "location");
      if (collapse) {
        nav.querySelectorAll(".is-collapsible").forEach(function (o) { o.classList.add("is-collapsed"); });
        for (var n = current.li; n && n !== nav; n = n.parentElement) {
          if (n.classList && n.classList.contains("is-collapsible")) n.classList.remove("is-collapsed");
        }
        var own = current.li.querySelector(":scope > .is-collapsible");
        if (own) own.classList.remove("is-collapsed");
      }
    }
    var ticking = false;
    window.addEventListener("scroll", function () {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(function () { ticking = false; mark(); });
    }, { passive: true });
    mark();

    // Breakdance describes the list to search engines too.
    var ld = document.createElement("script");
    ld.type = "application/ld+json";
    ld.textContent = JSON.stringify({ "@context": "https://schema.org", "@graph": [links.map(function (l) {
      return { "@context": "https://schema.org", "@type": "SiteNavigationElement", name: l.a.textContent, url: l.a.href };
    })] });
    document.head.appendChild(ld);
  });
})();

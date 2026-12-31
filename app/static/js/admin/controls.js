// SPDX-License-Identifier: AGPL-3.0-or-later
// Shared controls: segmented controls, the delete confirmation, Settings
// panes and subpages, the phone filter fold, live search, bulk select and
// mirrored fields.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
// Segmented controls (.st-seg, .ds-seg-btns, both a raised chip): the
// chosen part's highlight is one shape that slides to whichever part is
// chosen, rather than each part lighting up on its own. It moves in both
// directions, since a control with many parts wraps onto a second row,
// and follows the parts when they resize or one is hidden. Whatever
// chooses the part (fe_studio.js, design_studio.js, a link, a radio)
// only has to mark it: aria-selected, aria-checked, aria-current, or a
// checked radio inside a label.
(function () {
  var CHOSEN = '[aria-selected="true"], [aria-checked="true"], [aria-current="page"], label:has(> input:checked)';
  function setup(nav) {
    if (nav._segThumb) return;
    var thumb = document.createElement('span');
    thumb.className = 'st-seg-thumb is-still';
    thumb.setAttribute('aria-hidden', 'true');
    nav.insertBefore(thumb, nav.firstChild);
    nav._segThumb = thumb;
    nav.classList.add('has-thumb');
    var shown = false;
    function place(animate) {
      var on = Array.prototype.find.call(nav.children, function (el) { return el !== thumb && el.matches(CHOSEN); });
      if (!on || on.hidden || !on.offsetWidth) { thumb.style.opacity = '0'; shown = false; return; }
      // The first placement (and one after a resize) lands without
      // sliding in from wherever the shape last was.
      var still = !animate || !shown;
      thumb.classList.toggle('is-still', still);
      thumb.style.width = on.offsetWidth + 'px';
      thumb.style.height = on.offsetHeight + 'px';
      thumb.style.transform = 'translate(' + on.offsetLeft + 'px, ' + on.offsetTop + 'px)';
      thumb.style.opacity = '1';
      shown = true;
      if (still) requestAnimationFrame(function () { thumb.classList.remove('is-still'); });
    }
    place(false);
    if (window.MutationObserver) {
      new MutationObserver(function () { place(true); })
        .observe(nav, { attributes: true, attributeFilter: ['aria-selected', 'aria-checked', 'aria-current', 'hidden'], subtree: true });
    }
    nav.addEventListener('change', function () { place(true); });
    if (window.ResizeObserver) new ResizeObserver(function () { place(false); }).observe(nav);
    window.addEventListener('load', function () { place(false); });
  }
  function init() { document.querySelectorAll('.st-seg, .ds-seg-btns').forEach(setup); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
  // Controls on a page brought in by tspSwapPage get theirs too.
  if (window.tspOnEachPage) window.tspOnEachPage(init);
})();

// Segmented controls that scroll sideways ([data-seg-scroll] around the
// .st-seg): fade the edge with parts out of view, let a vertical wheel
// scroll it, and keep the chosen part in view.
(function () {
  function setup(wrap) {
    var strip = wrap.querySelector('.st-seg');
    if (!strip) return;
    function fade() {
      var max = strip.scrollWidth - strip.clientWidth;
      wrap.toggleAttribute('data-fade-start', strip.scrollLeft > 1);
      wrap.toggleAttribute('data-fade-end', strip.scrollLeft < max - 1);
    }
    function reveal(behavior) {
      var on = strip.querySelector('[aria-selected="true"]');
      if (!on) return;
      var l = on.offsetLeft - strip.offsetLeft, r = l + on.offsetWidth, pad = 48;
      if (l < strip.scrollLeft + pad) strip.scrollTo({ left: l - pad, behavior: behavior });
      else if (r > strip.scrollLeft + strip.clientWidth - pad) strip.scrollTo({ left: r - strip.clientWidth + pad, behavior: behavior });
    }
    strip.addEventListener('scroll', fade, { passive: true });
    strip.addEventListener('wheel', function (e) {
      if (strip.scrollWidth <= strip.clientWidth || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
      e.preventDefault();
      strip.scrollLeft += e.deltaY;
    }, { passive: false });
    // However the part changes (a click on it, or a jump from elsewhere
    // on the page such as a preview's color swatch), slide it into view.
    if (window.MutationObserver) {
      new MutationObserver(function (recs) {
        if (recs.some(function (r) { return r.target.getAttribute('aria-selected') === 'true'; })) reveal('smooth');
      }).observe(strip, { attributes: true, attributeFilter: ['aria-selected'], subtree: true });
    }
    if (window.ResizeObserver) new ResizeObserver(fade).observe(strip);
    reveal('auto');
    fade();
    // The page's own script may pick the remembered part after this runs.
    window.addEventListener('load', function () { reveal('auto'); fade(); });
  }
  function init() { document.querySelectorAll('[data-seg-scroll]').forEach(setup); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();

// ── Delete confirmation (_confirm_modal.html) ──────────────────────
// window.tspConfirm({title, message, confirmLabel, tone}) shows the
// dialog and resolves true (confirmed), false, or "other" for the extra
// button that otherLabel names; tone "neutral" is for
// a question that isn't a deletion. A form carrying
// data-confirm="<message>" asks first and submits only once confirmed
// (data-confirm-title / -label / -tone set the heading, button and tone).
(function () {
  const modal = document.getElementById("tsp-confirm");
  if (!modal) return;
  const title = modal.querySelector("#tsp-confirm-title");
  const msg = modal.querySelector("#tsp-confirm-msg");
  const ok = modal.querySelector("[data-confirm-ok]");
  const other = modal.querySelector("[data-confirm-other]");
  let settle = null, lastFocus = null;

  function close(result) {
    modal.classList.remove("open");
    modal.setAttribute("aria-hidden", "true");
    if (!document.querySelector(".modal.open")) document.body.style.overflow = "";
    const done = settle; settle = null;
    if (lastFocus && lastFocus.focus) { try { lastFocus.focus({ preventScroll: true }); } catch (_) {} }
    if (done) done(result);
  }
  window.tspConfirm = function (opts) {
    opts = opts || {};
    if (settle) close(false);
    title.textContent = opts.title || "Delete this?";
    msg.textContent = opts.message || "This can't be undone.";
    ok.textContent = opts.confirmLabel || "Delete";
    other.hidden = !opts.otherLabel;
    other.textContent = opts.otherLabel || "";
    const neutral = opts.tone === "neutral";
    modal.classList.toggle("is-neutral", neutral);
    ok.classList.toggle("btn-danger", !neutral);
    ok.classList.toggle("btn-primary", neutral);
    lastFocus = document.activeElement;
    modal.classList.add("open");
    modal.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
    setTimeout(() => ok.focus(), 30);
    return new Promise(resolve => { settle = resolve; });
  };
  ok.addEventListener("click", () => close(true));
  other.addEventListener("click", () => close("other"));
  modal.querySelectorAll("[data-confirm-cancel]").forEach(el => el.addEventListener("click", () => close(false)));
  // Escape cancels this dialog only, not a modal open beneath it.
  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && modal.classList.contains("open")) {
      e.stopImmediatePropagation();
      close(false);
    }
  }, true);

  document.addEventListener("submit", e => {
    const f = e.target;
    if (!(f instanceof HTMLFormElement) || !f.hasAttribute("data-confirm")) return;
    if (f._tspConfirmed) { f._tspConfirmed = false; return; }
    e.preventDefault();
    e.stopImmediatePropagation();
    const submitter = e.submitter || null;
    window.tspConfirm({
      title: f.dataset.confirmTitle,
      message: f.dataset.confirm,
      confirmLabel: f.dataset.confirmLabel,
      tone: f.dataset.confirmTone,
    }).then(yes => {
      if (!yes) return;
      f._tspConfirmed = true;
      if (f.requestSubmit) f.requestSubmit(submitter && submitter.form === f ? submitter : undefined);
      else f.submit();
    });
  }, true);
})();

// ── Settings panes that are pages of their own (Users, Global) ─────
// window.tspSettingsPane.dirty(key, on, save) tells the Settings save
// bar, in the page around this iframe, that this pane has unsaved
// changes and how to save them (save() resolves when saved, throws if
// not). .attached is false when the page isn't inside Settings; it then
// keeps its own save buttons.
(function () {
  let host = null, pane = "frame";
  try {
    if (window.frameElement && window.parent.tspSettingsHost) {
      host = window.parent.tspSettingsHost;
      const p = window.frameElement.closest("[data-pane]");
      if (p) pane = p.dataset.pane;
    }
  } catch (_) {}
  const reported = new Set();
  window.tspSettingsPane = {
    attached: !!host,
    dirty(key, on, save) {
      if (!host) return;
      if (on) reported.add(key); else reported.delete(key);
      host.dirty(pane, key, on, save);
    },
  };
  // A reload (after saving, or a dialog's own post) takes back what this
  // page reported: its unsaved edits go with it.
  window.addEventListener("pagehide", () => {
    if (host) reported.forEach(k => host.dirty(pane, k, false));
  });
})();

// ── Live search ─────────────────────────────────────────────────────
// A GET form marked data-live-search (the list pages' sidebar search)
// runs as its search box changes: the page is fetched with the form's
// values and every [data-live="<name>"] part is swapped for the same
// part of the answer, so the list and the sidebar's counts follow the
// typing while the box keeps focus. Enter runs it at once. Parts that
// are swapped lose listeners bound to their elements, so handlers for
// anything inside one are delegated; "live:updated" fires after each
// swap for anything that needs to look again.
// The filter sidebar on a phone (760px and under, where it stacks above
// the list): its groups fold away behind a Filters button beside the
// search, so the list comes first. The button counts the filters in
// use, and each shows as a chip that clears it. A filter in use is a
// group whose current link isn't its first (the group's "All" or
// default). Picking a filter loads the page folded again, showing the
// result. Desktop is unchanged: the bar is display: contents there and
// the button and chips are hidden.
(function initSideFold() {
  var tpl = document.getElementById("fb-side-fold-tpl");
  if (!tpl) return;
  function inUse(side) {
    var out = [];
    side.querySelectorAll(".fb-side-group:not(.fb-side-keep)").forEach(function (g) {
      var links = g.querySelectorAll(".fb-side-link");
      var cur = g.querySelector('.fb-side-link[aria-current="true"]');
      if (links.length < 2 || !cur || cur === links[0]) return;
      // The link's label: its first span with text (some lead with an
      // empty swatch), not the count.
      var span = Array.prototype.find.call(cur.querySelectorAll("span:not(.fb-side-count)"),
        function (el) { return el.textContent.trim(); });
      out.push({ label: (span || cur).textContent.trim(), href: links[0].getAttribute("href"),
                 group: g.getAttribute("aria-label") || "" });
    });
    return out;
  }
  function refresh(side) {
    var f = side._fold;
    if (!f) return;
    var used = inUse(side);
    f.n.textContent = used.length;
    f.n.hidden = !used.length;
    f.btn.setAttribute("aria-label", "Filters" + (used.length ? ", " + used.length + " in use" : ""));
    f.chips.textContent = "";
    used.forEach(function (u) {
      var a = document.createElement("a");
      a.className = "fb-side-chip";
      a.href = u.href;
      a.title = "Clear " + (u.group ? u.group + ": " : "") + u.label;
      var t = document.createElement("span");
      t.textContent = u.label;
      a.appendChild(t);
      a.appendChild(f.x.cloneNode(true));
      f.chips.appendChild(a);
    });
    f.chips.hidden = !used.length;
  }
  function setup(side) {
    if (side._fold || !side.querySelector(".fb-side-group:not(.fb-side-keep)")) return;
    var search = side.querySelector(".fb-search");
    var frag = tpl.content.cloneNode(true);
    var btn = frag.querySelector(".fb-side-fold");
    var bar = document.createElement("div");
    bar.className = "fb-side-bar";
    if (search) { search.parentNode.insertBefore(bar, search); bar.appendChild(search); }
    else side.insertBefore(bar, side.querySelector(".fb-side-group"));
    bar.appendChild(btn);
    var chips = document.createElement("div");
    chips.className = "fb-side-chips";
    chips.hidden = true;
    bar.parentNode.insertBefore(chips, bar.nextSibling);
    side.classList.add("is-foldable");
    side._fold = { btn: btn, n: btn.querySelector(".fb-side-fold-n"), chips: chips,
                   x: frag.querySelector(".fb-side-chip-x .icon") };
    btn.addEventListener("click", function () {
      var open = !side.classList.contains("is-open");
      side.classList.toggle("is-open", open);
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    });
    refresh(side);
  }
  // Again after a live search, and on a list brought back in from a
  // file's own view (tspSwapPage).
  function setupAll() {
    document.querySelectorAll(".fb-side").forEach(function (side) { setup(side); refresh(side); });
  }
  window.tspOnEachPage(setupAll);
  document.addEventListener("live:updated", setupAll);
})();

(function initLiveSearch() {
  var DELAY = 200;
  function urlFor(form) {
    var url = new URL(form.getAttribute("action") || location.pathname, location.href);
    var params = new URLSearchParams();
    new FormData(form).forEach(function (v, k) { if (v !== "") params.append(k, v); });
    url.search = params.toString();
    return url;
  }
  function run(form) {
    var url = urlFor(form);
    var seq = (form._liveSeq || 0) + 1;
    form._liveSeq = seq;
    if (form._liveCtl) form._liveCtl.abort();
    var ctl = window.AbortController ? new AbortController() : null;
    form._liveCtl = ctl;
    document.documentElement.classList.add("is-live-loading");
    fetch(url, { credentials: "same-origin", signal: ctl ? ctl.signal : undefined })
      .then(function (r) { if (!r.ok) throw new Error(String(r.status)); return r.text(); })
      .then(function (html) {
        if (seq !== form._liveSeq) return;
        var doc = new DOMParser().parseFromString(html, "text/html");
        document.querySelectorAll("[data-live]").forEach(function (el) {
          var next = doc.querySelector('[data-live="' + el.getAttribute("data-live") + '"]');
          if (next) el.replaceWith(document.importNode(next, true));
        });
        if (history.replaceState) history.replaceState(history.state, "", url.pathname + url.search + location.hash);
        document.dispatchEvent(new CustomEvent("live:updated", { detail: { form: form } }));
      })
      .catch(function (err) {
        if (err && err.name === "AbortError") return;
        location.assign(url.href);
      })
      .then(function () {
        if (seq === form._liveSeq) document.documentElement.classList.remove("is-live-loading");
      });
  }
  document.addEventListener("input", function (e) {
    var el = e.target, form = el && el.form;
    if (!form || el.type !== "search" || !form.hasAttribute("data-live-search")) return;
    clearTimeout(form._liveTimer);
    form._liveTimer = setTimeout(function () { run(form); }, DELAY);
  });
  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (!(form instanceof HTMLFormElement) || !form.hasAttribute("data-live-search")) return;
    e.preventDefault();
    clearTimeout(form._liveTimer);
    run(form);
  });
})();

// ── Ticking rows for a bulk action ──────────────────────────────────
// On a list page, [data-bulk-scope="<form id>"] holds the rows'
// checkboxes [data-bulk-check] (named ids, owned by that form through
// form="…"), a select-all [data-bulk-all] and the bar [data-bulk-bar],
// which shows while anything is ticked. A button [data-bulk="<action>"]
// in the bar posts the form with that action:
//   data-bulk-confirm   asks first, with this as the message; the title
//                       is data-bulk-title ("{n}" becomes "3 posts") or
//                       "<button text> 3 posts?"; data-bulk-noun /
//                       data-bulk-nouns name the rows.
//   data-bulk-needs=X   needs the menu [data-bulk-pick="X"] chosen; its
//                       value goes in the form's [data-bulk-value="X"].
// Delegated, so it survives a live search swapping the list.
(function initBulkSelect() {
  function scopeOf(el) { return el && el.closest && el.closest("[data-bulk-scope]"); }
  function checks(scope) { return Array.prototype.slice.call(scope.querySelectorAll("[data-bulk-check]")); }
  function refresh(scope) {
    var all = checks(scope), n = all.filter(function (c) { return c.checked; }).length;
    var bar = scope.querySelector("[data-bulk-bar]");
    var count = scope.querySelector("[data-bulk-count]");
    var sa = scope.querySelector("[data-bulk-all]");
    if (bar) bar.hidden = n === 0;
    if (count) count.textContent = n + " selected";
    if (sa) { sa.checked = n > 0 && n === all.length; sa.indeterminate = n > 0 && n < all.length; }
    all.forEach(function (c) {
      var host = c.closest("tr, .lst-card");
      if (host) host.classList.toggle("is-selected", c.checked);
    });
  }
  document.addEventListener("change", function (e) {
    var el = e.target, scope = scopeOf(el);
    if (!scope) return;
    if (el.hasAttribute("data-bulk-all")) {
      checks(scope).forEach(function (c) { c.checked = el.checked; });
      refresh(scope);
    } else if (el.hasAttribute("data-bulk-check")) {
      refresh(scope);
    }
  });
  document.addEventListener("click", function (e) {
    var t = e.target.closest && e.target.closest("[data-bulk], [data-bulk-clear]");
    var scope = scopeOf(t);
    if (!scope) return;
    if (t.hasAttribute("data-bulk-clear")) {
      checks(scope).forEach(function (c) { c.checked = false; });
      refresh(scope);
      return;
    }
    var form = document.getElementById(scope.getAttribute("data-bulk-scope"));
    var n = checks(scope).filter(function (c) { return c.checked; }).length;
    if (!form || !n) return;
    var needs = t.getAttribute("data-bulk-needs");
    if (needs) {
      var pick = scope.querySelector('[data-bulk-pick="' + needs + '"]');
      if (!pick || !pick.value) { if (pick) pick.focus(); return; }
      var field = form.querySelector('[data-bulk-value="' + needs + '"]');
      if (field) field.value = pick.value;
    }
    var noun = n === 1 ? (t.dataset.bulkNoun || "item")
      : (t.dataset.bulkNouns || (t.dataset.bulkNoun ? t.dataset.bulkNoun + "s" : "items"));
    var what = n + " " + noun;
    var go = function () {
      form.querySelector("[data-bulk-action-field]").value = t.getAttribute("data-bulk");
      form.submit();
    };
    if (!t.dataset.bulkConfirm) { go(); return; }
    var title = t.dataset.bulkTitle ? t.dataset.bulkTitle.replace("{n}", what)
      : t.textContent.trim() + " " + what + "?";
    var ask = window.tspConfirm
      ? window.tspConfirm({ title: title, message: t.dataset.bulkConfirm,
                            confirmLabel: t.dataset.bulkLabel || t.textContent.trim() })
      : Promise.resolve(window.confirm(title + " " + t.dataset.bulkConfirm));
    ask.then(function (yes) { if (yes) go(); });
  });
  // Going back to a list restores ticked boxes; show the bar for them.
  window.addEventListener("pageshow", function () {
    document.querySelectorAll("[data-bulk-scope]").forEach(refresh);
  });
})();

// A preview that follows a field as it is typed: [data-mirror="<name>"]
// shows the value of the same form's [data-mirror-source="<name>"], or its
// data-mirror-empty text while that is blank (the external-link dialog's
// sidebar row).
(function initMirrors() {
  function sync(src) {
    const form = src.form;
    if (!form) return;
    form.querySelectorAll('[data-mirror="' + src.dataset.mirrorSource + '"]').forEach(el => {
      const v = src.value.trim();
      el.textContent = v || el.dataset.mirrorEmpty || "";
      el.classList.toggle("is-empty", !v);
    });
  }
  document.addEventListener("input", e => {
    if (e.target.matches && e.target.matches("[data-mirror-source]")) sync(e.target);
  });
  // A form reset puts the values back after the event; follow them then.
  document.addEventListener("reset", e => {
    setTimeout(() => e.target.querySelectorAll("[data-mirror-source]").forEach(sync));
  }, true);
  document.querySelectorAll("[data-mirror-source]").forEach(sync);
})();

// Dialogs opened from Settings become pages, like a phone's settings app:
// the section and the page sit side by side on one strip that moves left
// to show the page and back again for Back, whose label names the page
// it returns to. In the Settings window a dialog qualifies while Settings
// is open; in a page shown in a section (html.in-settings) every dialog
// does. Each dialog keeps its own open and close code: this watches its
// .open class, adds .settings-sub, and Back presses the dialog's own
// close button. Confirmations and the pickers stay dialogs.
(function settingsSubpages() {
  const settings = document.getElementById("settings-modal");
  const tpl = document.getElementById("settings-sub-tpl");
  const inFrame = document.documentElement.classList.contains("in-settings");
  if (!tpl || (!inFrame && !settings)) return;
  const NOT_SUB = "#settings-modal, .confirm-modal, #search-modal, #media-picker-modal, "
                + "#dynbg-picker-modal, #icon-picker-modal";
  const SLIDE_MS = 380;  // --sub-ms in admin/30-dashboard-settings-pages.css
  // The strip: the surface that moves aside, and where the pages go
  // while open, beside it rather than inside it.
  const surface = inFrame ? document.documentElement : settings.querySelector(".settings-main");
  const pageHost = inFrame ? document.body : surface;
  const stack = [];
  // The toasts belong to the window, not the surface: moved out, they
  // stay in view over a page (a failed Add user reopens with its error).
  if (inFrame) {
    const toasts = document.querySelector(".embed-content > .flashes");
    if (toasts) document.body.appendChild(toasts);
  }

  const qualifies = () => inFrame || settings.classList.contains("open");
  const titleOf = m => {
    const h = m.querySelector(".modal-head h2");
    return h ? h.textContent.trim() : "";
  };
  // The page beneath the first dialog: the open section, or in a frame
  // the section or page the frame sits in.
  function baseLabel() {
    let host = settings;
    if (inFrame) {
      try { host = window.frameElement && window.frameElement.closest(".modal"); } catch (e) { host = null; }
    }
    if (host && host.id === "settings-modal") {
      const t = host.querySelector(".settings-pane-title");
      return (t && t.textContent.trim()) || "Settings";
    }
    return (host && titleOf(host)) || "Back";
  }

  function chrome(m) {
    if (m._subChrome) return m._subChrome;
    let head = m.querySelector(".modal-head");
    if (!head) {
      const panel = m.querySelector(".modal-panel") || m;
      head = document.createElement("div");
      head.className = "modal-head";
      const h = document.createElement("h2");
      h.textContent = panel.getAttribute("aria-label") || "";
      head.appendChild(h);
      panel.prepend(head);
    }
    const parts = tpl.content.cloneNode(true);
    const back = parts.querySelector(".settings-sub-back");
    head.prepend(back);
    back.addEventListener("click", () => dismiss(m));
    // On a phone the page covers the Settings head and its close button,
    // so it brings one (the admin stylesheet shows it there only).
    if (!inFrame) {
      const close = parts.querySelector(".settings-sub-close");
      head.appendChild(close);
      close.addEventListener("click", () => {
        const x = settings.querySelector(".settings-main-head [data-close]");
        if (x) x.click();
      });
    }
    return (m._subChrome = { back, label: back.querySelector(".settings-sub-back-label") });
  }

  function dismiss(m) {
    const x = m.querySelector(".modal-head [data-close]") || m.querySelector("[data-close]");
    if (x) x.click();
    if (m.classList.contains("open")) {
      m.classList.remove("open");
      m.setAttribute("aria-hidden", "true");
    }
  }

  // A dialog moves beside the surface while it is a page (a placeholder
  // keeps its place) and goes home once closed.
  function moveOut(m) {
    if (m.parentNode === pageHost) return;
    if (!m._subHome) {
      m._subHome = document.createComment("settings-sub");
      m.parentNode.insertBefore(m._subHome, m);
    }
    pageHost.appendChild(m);
  }
  function goHome(m) {
    if (m._subHome && m._subHome.parentNode) m._subHome.replaceWith(m);
    m._subHome = null;
  }
  function release(m) {
    m.classList.remove("settings-sub", "settings-sub-under");
    m.style.zIndex = "";
    goHome(m);
  }

  // Everything below the top page moves one width to the left.
  function shift(instant) {
    if (instant) {
      surface.classList.add("settings-sub-instant");
      stack.forEach(m => m.classList.add("settings-sub-instant"));
    }
    surface.classList.toggle("settings-pushed", stack.length > 0);
    stack.forEach((m, i) => m.classList.toggle("settings-sub-under", i < stack.length - 1));
    if (instant) {
      requestAnimationFrame(() => requestAnimationFrame(() => {
        surface.classList.remove("settings-sub-instant");
        document.querySelectorAll(".modal.settings-sub-instant")
          .forEach(m => m.classList.remove("settings-sub-instant"));
      }));
    }
    if (inFrame) {
      try { window.parent.postMessage({ type: "tsp-subpage" }, window.location.origin); } catch (e) {}
    }
  }

  function push(m) {
    const c = chrome(m);
    const under = stack[stack.length - 1];
    c.label.textContent = (under && titleOf(under)) || baseLabel();
    c.back.setAttribute("aria-label", "Back to " + c.label.textContent);
    clearTimeout(m._subT);
    m.classList.add("settings-sub");
    m.classList.remove("settings-sub-under");
    m.style.zIndex = String(101 + stack.length);
    moveOut(m);
    stack.push(m);
    shift();
    setTimeout(() => {
      if (m.classList.contains("open") && !m.contains(document.activeElement)) {
        c.back.focus({ preventScroll: true });
      }
    }, 80);
  }

  function drop(m, instant) {
    const i = stack.indexOf(m);
    if (i >= 0) stack.splice(i, 1);
    m.classList.remove("settings-sub-under");
    clearTimeout(m._subT);
    const settle = () => {
      if (m.classList.contains("open")) return;
      if (qualifies()) goHome(m); else release(m);
    };
    if (instant) settle(); else m._subT = setTimeout(settle, SLIDE_MS);
  }

  // Back to the section: every page closes, at once when Settings itself
  // is closing.
  function closeAll(instant) {
    stack.slice().reverse().forEach(m => {
      if (instant) m.classList.add("settings-sub-instant");
      if (m.classList.contains("open")) dismiss(m);
      drop(m, instant);
    });
    shift(instant);
  }
  window.tspCloseSubpages = closeAll;
  window.tspSubDepth = () => stack.length;

  function frames() {
    return settings ? Array.from(settings.querySelectorAll("iframe")) : [];
  }
  function closeFrames() {
    frames().forEach(f => {
      try { if (f.contentWindow.tspCloseSubpages) f.contentWindow.tspCloseSubpages(true); } catch (e) {}
    });
  }
  // On a phone the section's head (Back to the list) gives way while the
  // section's frame shows a page; that page has its own.
  function syncFrameSub() {
    const pane = settings.querySelector(".settings-pane.active");
    const f = pane && pane.querySelector("iframe");
    let depth = 0;
    try { depth = f && f.contentWindow.tspSubDepth ? f.contentWindow.tspSubDepth() : 0; } catch (e) {}
    const on = depth > 0 && settings.classList.contains("open");
    if (settings.classList.contains("settings-frame-sub") !== on) settings.classList.toggle("settings-frame-sub", on);
  }

  function settingsChanged() {
    if (settings.classList.contains("open")) return;
    closeAll(true);
    closeFrames();
    document.querySelectorAll(".modal.settings-sub:not(.open)").forEach(release);
    if (settings.classList.contains("settings-frame-sub")) settings.classList.remove("settings-frame-sub");
  }

  function sync(m) {
    if (m === settings) { settingsChanged(); return; }
    const open = m.classList.contains("open");
    const i = stack.indexOf(m);
    if (open && i < 0) {
      if (qualifies()) push(m);
      else if (m.classList.contains("settings-sub")) release(m);
    } else if (!open && i >= 0) {
      drop(m);
      shift();
    }
  }

  const watched = new WeakSet();
  const mo = new MutationObserver(recs => recs.forEach(r => sync(r.target)));
  function scan() {
    if (settings && !watched.has(settings)) {
      watched.add(settings);
      mo.observe(settings, { attributes: true, attributeFilter: ["class"] });
    }
    document.querySelectorAll(".modal").forEach(m => {
      if (watched.has(m) || m.matches(NOT_SUB)) return;
      watched.add(m);
      mo.observe(m, { attributes: true, attributeFilter: ["class"] });
      if (m.classList.contains("open")) sync(m);
    });
  }
  if (window.tspOnEachPage) window.tspOnEachPage(scan); else scan();
  shift(true);

  if (inFrame) return;
  // Picking another section leaves any page that was open.
  settings.querySelectorAll(".settings-tab[data-tab]").forEach(t => t.addEventListener("click", () => {
    closeAll(false);
    closeFrames();
    syncFrameSub();
  }));
  window.addEventListener("message", e => {
    if (e.origin === window.location.origin && e.data && e.data.type === "tsp-subpage") syncFrameSub();
  });
})();

// SPDX-License-Identifier: AGPL-3.0-or-later
// Small admin behaviors: swipe fades on the top bar, IPv6 reveal, the
// Markdown toolbar, row action menus, the sidebar's scroll memory and
// reopening a dialog after a reload.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
/* Mobile swipe strips — the top-bar actions and the Watchtower tabs
   overflow into a horizontal swipe strip below 720px (scrollbar
   hidden), so without a cue there's no hint that more exists
   off-screen. Drive the CSS mask vars (--swipe-fade-l / -r) from the
   live scroll position: an edge only fades while content is actually
   hidden past it. */
(function topActionsSwipeFade() {
  const FADE = "28px";
  // Each strip once; the hook runs this again on a page brought in by
  // tspSwapPage (Watchtower's sections), whose strips are new elements.
  function init() {
    // Open a tab strip scrolled to the current tab, so arriving on
    // Requests doesn't leave it hidden past the right edge.
    document.querySelectorAll(".wt-tabs-track").forEach(track => {
      if (track._fadeCentered) return;
      track._fadeCentered = true;
      const active = track.querySelector('[aria-current="page"]');
      if (!active || track.scrollWidth <= track.clientWidth) return;
      const t = track.getBoundingClientRect(), a = active.getBoundingClientRect();
      track.scrollLeft += (a.left - t.left) - (t.width - a.width) / 2;
    });
    document.querySelectorAll(".top-actions, .wt-tabs-track").forEach(strip => {
      if (strip._swipeFade) return;
      const update = () => {
        const max = strip.scrollWidth - strip.clientWidth;
        strip.style.setProperty("--swipe-fade-l", max > 2 && strip.scrollLeft > 2 ? FADE : "0px");
        strip.style.setProperty("--swipe-fade-r", max > 2 && strip.scrollLeft < max - 2 ? FADE : "0px");
      };
      strip._swipeFade = update;
      strip.addEventListener("scroll", update, { passive: true });
      if (typeof ResizeObserver !== "undefined") {
        // The strip resizing, or anything inside it (a control appearing).
        const ro = new ResizeObserver(update);
        ro.observe(strip);
        Array.from(strip.children).forEach(c => ro.observe(c));
      } else {
        window.addEventListener("resize", update);
      }
      update();
    });
  }
  const run = window.tspOnEachPage || (fn => fn());
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", () => run(init));
  else run(init);
})();

/* ── Click-to-reveal for abbreviated IPv6 in the Watchtower tables ──
   Markup comes from the ip_cell() macro (templates/watchtower/
   _ip_cell.html): the button carries the elided label and the full
   stored address, and this swaps between them.

   Delegated off the document so it covers every Watchtower view plus
   rows injected later (the 404 tab's fetch-rendered IP lists, the
   requests table's live row removal) without each page wiring its own
   listener. Toggles both ways so an expanded address can be collapsed
   again rather than leaving the column wide for the rest of the
   session. */
(function () {
  document.addEventListener("click", function (ev) {
    const btn = ev.target.closest && ev.target.closest("[data-ip-reveal]");
    if (!btn) return;
    const open = btn.getAttribute("aria-expanded") === "true";
    btn.textContent = open ? btn.dataset.ipShort : btn.dataset.ipFull;
    btn.setAttribute("aria-expanded", open ? "false" : "true");
    btn.classList.toggle("is-open", !open);
    btn.title = open ? btn.dataset.ipFull + " — click to show in full"
                     : "Click to shorten";
  });
})();

/* ── Row actions dropdown (templates/_row_menu.html) ───────────────
   Collapses an admin table row's action buttons behind one trigger.
   The panel is `position: fixed` and placed here on open rather than
   absolutely positioned in the row: the card clips overflow, and below
   720px `.card .tbl { overflow-x: auto }` makes the table its own
   scroll container — either would cut an in-flow panel off.

   Delegated off the document so it covers rows the client-side column
   sort has re-ordered (the Pages list moves <tr> nodes around) and any
   table that adopts the macro later, without per-page wiring. */
/* ── Markdown toolbar ([data-md-toolbar] inside a [data-md-editor]) ──
   Each button writes Markdown into the editor's textarea at the caret
   or around the selection; pressing it again on already-formatted text
   takes the formatting off. Edits go through execCommand("insertText")
   where the browser has it, so Ctrl+Z undoes them like typing, and they
   fire "input", so the save bar follows.
   Ctrl/Cmd+B, I and K are bold, italic and link.
   The editor (js/md_live/) gives an "area" with a textarea's value and
   selection, a put() of its own and more commands. A textarea is written in
   itself where the editor can't load, or is none (tspInsertText). */
(function initMdToolbars() {
  function areaFor(el) {
    var ed = el.closest("[data-md-editor]");
    return ed && (ed.mdArea || ed.querySelector("textarea"));
  }

  // Replace [start, end) with text, then select [selStart, selEnd).
  function put(ta, start, end, text, selStart, selEnd) {
    if (ta.put) { ta.put(start, end, text, selStart, selEnd); return; }
    ta.focus();
    ta.setSelectionRange(start, end);
    var done = false;
    try { done = document.execCommand("insertText", false, text); } catch (_) {}
    if (!done || ta.value.slice(start, start + text.length) !== text) {
      ta.setRangeText(text, start, end, "end");
      ta.dispatchEvent(new Event("input", { bubbles: true }));
    }
    ta.setSelectionRange(selStart, selEnd);
  }

  // Bold, italic and inline code: wrap the selection, or a placeholder.
  function wrap(ta, mark, placeholder) {
    var v = ta.value, s = ta.selectionStart, e = ta.selectionEnd;
    // A double-click can take the space after a word; leave it outside.
    while (e > s && /\s/.test(v[e - 1])) e--;
    while (s < e && /\s/.test(v[s])) s++;
    var sel = v.slice(s, e), n = mark.length;
    if (sel && v.slice(s - n, s) === mark && v.slice(e, e + n) === mark) {
      put(ta, s - n, e + n, sel, s - n, e - n);
    } else if (sel.length > 2 * n && sel.slice(0, n) === mark && sel.slice(-n) === mark) {
      var inner = sel.slice(n, -n);
      put(ta, s, e, inner, s, s + inner.length);
    } else if (sel) {
      put(ta, s, e, mark + sel + mark, s + n, e + n);
    } else {
      put(ta, s, e, mark + placeholder + mark, s + n, s + n + placeholder.length);
    }
  }

  // The whole lines the selection touches.
  function lineRange(ta) {
    var v = ta.value, s = ta.selectionStart, e = ta.selectionEnd;
    if (e > s && v[e - 1] === "\n") e--;
    var ls = v.lastIndexOf("\n", s - 1) + 1;
    var le = v.indexOf("\n", e);
    if (le < 0) le = v.length;
    return [ls, le];
  }

  // Headings, lists and quotes: prefix every line, or take it off when
  // every line already has it. Python-Markdown needs a blank line
  // between a paragraph and a list, heading or quote, so one is added
  // on either side where the neighbouring line has text.
  var LINE = {
    heading: { re: /^#{1,6} /, add: function () { return "## "; } },
    ul: { re: /^[-*+] /, add: function () { return "- "; } },
    ol: { re: /^\d+\. /, add: function (i) { return (i + 1) + ". "; } },
    quote: { re: /^> ?/, add: function () { return "> "; } },
  };
  function prefixLines(ta, kind) {
    var spec = LINE[kind], v = ta.value, r = lineRange(ta);
    var lines = v.slice(r[0], r[1]).split("\n");
    var filled = lines.filter(function (l) { return l.trim(); });
    var off = filled.length && filled.every(function (l) { return spec.re.test(l); });
    var i = 0;
    var out = lines.map(function (l) {
      if (off) return l.replace(spec.re, "");
      if (!l.trim() && lines.length > 1) return l;
      // Switching list type (or heading level) replaces the old marker.
      var bare = l.replace(LINE.ul.re, "").replace(LINE.ol.re, "").replace(LINE.heading.re, "");
      return spec.add(i++) + bare;
    }).join("\n");
    var before = "", after = "";
    if (!off) {
      var prev = v.slice(0, r[0]);
      if (prev && !/\n\s*\n$/.test(prev) && prev.replace(/\n$/, "").split("\n").pop().trim()) before = prev.endsWith("\n") ? "\n" : "\n\n";
      var next = v.slice(r[1]);
      if (next && next.replace(/^\n/, "").split("\n")[0].trim() && !/^\n\s*\n/.test(next)) after = next.startsWith("\n") ? "\n" : "\n\n";
    }
    var text = before + out + after;
    var a = r[0] + before.length, b = a + out.length;
    if (lines.length === 1) a = b;   // one line: caret at its end
    put(ta, r[0], r[1], text, a, b);
  }

  function link(ta) {
    var v = ta.value, s = ta.selectionStart, e = ta.selectionEnd;
    var sel = v.slice(s, e).trim();
    if (/^(https?:\/\/|\/|mailto:)\S*$/.test(sel)) {
      var t = "[link text](" + sel + ")";
      put(ta, s, e, t, s + 1, s + 10);
    } else if (sel) {
      var u = "[" + sel + "](https://)";
      put(ta, s, e, u, s + sel.length + 3, s + sel.length + 11);
    } else {
      var w = "[link text](https://)";
      put(ta, s, e, w, s + 1, s + 10);
    }
  }

  function code(ta) {
    var v = ta.value, s = ta.selectionStart, e = ta.selectionEnd;
    var sel = v.slice(s, e);
    if (sel.indexOf("\n") < 0) { wrap(ta, "`", "code"); return; }
    var lead = s && v[s - 1] !== "\n" ? "\n" : "";
    var t = lead + "```\n" + sel.replace(/\n$/, "") + "\n```\n";
    put(ta, s, e, t, s + lead.length + 4, s + lead.length + 4 + sel.replace(/\n$/, "").length);
  }

  // A block (divider, image) on lines of its own.
  function block(ta, body) {
    var v = ta.value, s = ta.selectionStart, e = ta.selectionEnd;
    var prev = v.slice(0, s), next = v.slice(e);
    var lead = !prev || /\n\n$/.test(prev) ? "" : (prev.endsWith("\n") ? "\n" : "\n\n");
    var tail = /^\n\n/.test(next) ? "" : (next.startsWith("\n") ? "\n" : "\n\n");
    var t = lead + body + tail;
    put(ta, s, e, t, s + t.length, s + t.length);
  }

  window.tspMdInsertImage = function (ta, filename) {
    var sel = ta.value.slice(ta.selectionStart, ta.selectionEnd).trim();
    var alt = (sel || filename.replace(/\.[^.]+$/, "").replace(/[-_]+/g, " ")).replace(/[\[\]]/g, "");
    block(ta, "![" + alt + "](/pub/" + encodeURIComponent(filename) + ")");
  };

  function image(ta) {
    if (window.tspMdPickImage) window.tspMdPickImage(ta);
    else block(ta, "![description](https://)");
  }
  var COMMANDS = {
    bold: function (ta) { wrap(ta, "**", "bold text"); },
    italic: function (ta) { wrap(ta, "_", "italic text"); },
    code: code,
    link: link,
    hr: function (ta) { block(ta, "---"); },
    image: image,
  };
  function run(cmd, ta) {
    if (ta.unmark && ta.unmark(cmd)) return;
    var command = (ta.commands && ta.commands[cmd]) || COMMANDS[cmd];
    if (command) command(ta);
    else if (LINE[cmd]) prefixLines(ta, cmd);
  }
  window.tspMdRun = run;
  /** Puts text at the caret of a field: a textarea, or the one of an editor.
      With `apart`, a space keeps it from the words beside it. */
  window.tspInsertText = function (field, text, apart) {
    var ta = field.mdArea || field, start = ta.selectionStart, end = ta.selectionEnd;
    var before = apart && /[\w.,;:!?)]$/.test(ta.value.slice(0, start)) ? " " : "";
    var after = apart && /^\w/.test(ta.value.slice(end)) ? " " : "";
    var caret = start + before.length + text.length;
    put(ta, start, end, before + text + after, caret, caret);
  };

  // mousedown keeps the selection from being lost to the button before
  // the click runs.
  document.addEventListener("mousedown", function (e) {
    if (e.target.closest && e.target.closest("[data-md-toolbar] [data-md-cmd], [data-md-insert]")) e.preventDefault();
  });
  document.addEventListener("click", function (e) {
    var btn = e.target.closest && e.target.closest("[data-md-toolbar] [data-md-cmd]");
    if (!btn) return;
    var ta = areaFor(btn);
    if (ta) run(btn.getAttribute("data-md-cmd"), ta);
  });
  document.addEventListener("keydown", function (e) {
    if (!(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey) return;
    var ta = e.target;
    if (!ta || ta.tagName !== "TEXTAREA") return;
    var ed = ta.closest("[data-md-editor]");
    if (!ed || !ed.querySelector("[data-md-toolbar]")) return;
    var k = (e.key || "").toLowerCase();
    var cmd = k === "b" ? "bold" : k === "i" ? "italic" : k === "k" ? "link" : null;
    if (!cmd) return;
    e.preventDefault();
    run(cmd, ta);
  });
})();

(function initRowMenus() {
  var GAP = 6;          // px between trigger and panel
  var ARROW_GAP = 12;   // the same, with room for an arrow
  var VIEWPORT_PAD = 8; // keep the panel this far from the viewport edge
  var open = null;      // { menu, btn, panel }

  // For the arrow of a .row-menu--arrow: which side of the trigger the
  // panel is on (neither when it had to cover it), and where its middle is.
  function point(r, left, top) {
    var p = open.panel;
    p.dataset.side = top >= r.bottom ? "below" : top + p.offsetHeight <= r.top ? "above" : "";
    p.style.setProperty("--arrow-at", Math.round(r.left + r.width / 2 - left) + "px");
  }

  // `stay`: the panel changed its size, so leave it on the side it is on.
  function place(stay) {
    if (!open) return;
    var r = open.btn.getBoundingClientRect();
    var p = open.panel;
    var gap = open.menu.classList.contains("row-menu--arrow") ? ARROW_GAP : GAP;
    // How high a panel that scrolls can be without covering the trigger.
    var below = window.innerHeight - r.bottom - gap - VIEWPORT_PAD, above = r.top - gap - VIEWPORT_PAD;
    p.style.setProperty("--room", Math.floor(Math.max(below, above)) + "px");
    if (!stay) p.style.minHeight = "";
    // Measure with the panel laid out but before committing a position.
    var pw = p.offsetWidth, ph = p.offsetHeight;
    // Right-align to the trigger (actions live at the row's right edge),
    // or left-align a .row-menu--start, then clamp so a narrow viewport
    // can't push it off-screen.
    var left = open.menu.classList.contains("row-menu--start") ? r.left : r.right - pw;
    left = Math.max(VIEWPORT_PAD,
                    Math.min(left, document.documentElement.clientWidth - pw - VIEWPORT_PAD));
    // Below the trigger, flipping above when there isn't room.
    var top = r.bottom + gap;
    var under = stay && p.dataset.side ? p.dataset.side === "below" : ph <= below;
    if (!under && ph <= above) {
      top = Math.floor(r.top - gap - ph);
      // As high as it is now while its list gets shorter, or what is at its
      // top, such as a search field, would move while someone types.
      p.style.minHeight = ph + "px";
    }
    top = Math.max(VIEWPORT_PAD, Math.min(top, window.innerHeight - ph - VIEWPORT_PAD));
    p.style.left = Math.round(left) + "px";
    p.style.top = Math.round(top) + "px";
    point(r, left, top);
  }

  var resized = new ResizeObserver(function () { place(true); });

  function close(restoreFocus) {
    if (!open) return;
    var o = open;
    open = null;
    resized.disconnect();
    o.panel.hidden = true;
    o.menu.classList.remove("is-open");
    o.btn.setAttribute("aria-expanded", "false");
    if (restoreFocus) o.btn.focus();
  }

  function openFor(menu) {
    close(false);
    var btn = menu.querySelector("[data-row-menu-btn]");
    var panel = menu.querySelector("[data-row-menu-panel]");
    if (!btn || !panel) return;
    panel.hidden = false;
    menu.classList.add("is-open");
    btn.setAttribute("aria-expanded", "true");
    open = { menu: menu, btn: btn, panel: panel };
    place();
    resized.observe(panel);
    menu.dispatchEvent(new CustomEvent("row-menu:open", { bubbles: true }));
  }

  document.addEventListener("click", function (ev) {
    var btn = ev.target.closest && ev.target.closest("[data-row-menu-btn]");
    if (btn) {
      ev.preventDefault();
      var menu = btn.closest("[data-row-menu]");
      if (open && open.menu === menu) close(false);
      else openFor(menu);
      return;
    }
    if (ev.target.closest && ev.target.closest("[data-row-menu-stay]")) return;
    // A click inside the open panel is an action (a link, a form submit,
    // or the Rename button's `data-open-modal` handler). Never
    // preventDefault it — just dismiss the menu so it isn't left hanging
    // open behind a modal or a confirm. Those handlers are bound to the
    // element itself, so they've already run by the time this
    // document-level listener sees the event.
    close(false);
  });

  document.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape" && open) close(true);
  });

  // Any scroll (page or a scrollable ancestor) moves the trigger out
  // from under a fixed panel, so follow it. Capture phase catches
  // scrolls on inner containers, which don't bubble.
  window.addEventListener("scroll", function (ev) {
    if (open && !open.panel.contains(ev.target)) place();
  }, true);
  // Typing in the panel brings up the keyboard of a phone, which resizes too.
  window.addEventListener("resize", function () {
    if (open && open.panel.contains(document.activeElement)) place();
    else close(false);
  });
})();

/* ── Sidebar scroll memory ──────────────────────────────────────────
   #sidebar-scroll (brand, top rows and nav) is its own scroll
   container and every admin navigation
   is a full page load, so the nav snapped back to the top on each one
   — anyone working in a section near the bottom had to re-scroll after
   every click. Persist the offset per tab (sessionStorage, so a new tab
   starts fresh) and put it back before paint.

   The nav is also re-rendered in place by the live-badge poller
   (`nav.innerHTML = html`), which resets scrollTop just as hard; that
   path calls save()/restore() around the swap via the hook below. */
(function initSidebarScrollMemory() {
  var KEY = "tsp-sidebar-scroll";
  function nav() { return document.getElementById("sidebar-scroll"); }

  function save() {
    var n = nav();
    if (!n) return;
    try { sessionStorage.setItem(KEY, String(n.scrollTop)); } catch (e) {}
  }
  function restore() {
    var n = nav();
    if (!n) return;
    var raw;
    try { raw = sessionStorage.getItem(KEY); } catch (e) { return; }
    if (raw == null) return;
    var want = parseFloat(raw) || 0;
    if (!want) return;
    // The nav's height varies between pages (collapsed sections, badges
    // appearing), so clamp rather than trusting the stored offset.
    var max = n.scrollHeight - n.clientHeight;
    if (max > 0) n.scrollTop = Math.min(want, max);
    syncFade();
  }

  // The top fade (admin/01-base.css) follows the scroll offset, up to 40px, so it
  // is gone the instant the list is back at the top.
  function syncFade() {
    var n = nav();
    if (n) n.style.setProperty("--sidebar-fade-top", Math.min(Math.max(n.scrollTop, 0), 40) + "px");
  }

  var pending = false;
  document.addEventListener("scroll", function (e) {
    if (!e.target || e.target.id !== "sidebar-scroll") return;
    syncFade();
    if (pending) return;
    pending = true;
    requestAnimationFrame(function () { pending = false; save(); });
  }, true);

  // Belt and braces: a click that navigates away may beat the rAF.
  window.addEventListener("pagehide", save);
  window.addEventListener("beforeunload", save);

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", restore);
  } else {
    restore();
  }
  // Section collapse state is applied after DOMContentLoaded and changes
  // the nav's height, so re-apply once everything has settled.
  window.addEventListener("load", restore);

  window.tspSidebarScroll = { save: save, restore: restore };
})();

/* ── Modal reopen memory ────────────────────────────────────────────
   Reloading the page — the browser's refresh, the update banner's
   reload, the save bar's post-save reload — used to drop you back on
   the bare page with whatever modal you were editing closed. That's
   the wrong side of the trade for a block editor you live inside.

   Remember which modal is open (per tab, via sessionStorage) and
   replay the open on the next load of the same URL. The replay goes
   through the ORIGINAL trigger — clicking the structure-card pill or
   the [data-open-modal] button — so every handler that normally runs
   on open (BlockEditor mount, hero-modal populate, dynbg trigger
   decoration) runs exactly as if the admin had clicked it.

   Cleared when the last open modal closes, so closing a modal and then
   reloading stays a plain reload. Nested pickers on top of a block
   modal (dynbg, icon, media) aren't remembered — they're transient.

   Settings comes back on the section it was on, with the page opened
   from that section if there was one. Its embedded pages run this script
   too, and share the tab's sessionStorage: they keep a memory of their
   own, dropped along with the page's. */
(function initModalReopenMemory() {
  var FRAME_KEY = "tsp-reopen-modal-frame";
  var KEY = window.parent === window ? "tsp-reopen-modal" : FRAME_KEY;
  var MAX_AGE_MS = 12 * 60 * 60 * 1000;

  function read() {
    try { return JSON.parse(sessionStorage.getItem(KEY) || "null"); } catch (e) { return null; }
  }
  function write(state) {
    try {
      if (state) sessionStorage.setItem(KEY, JSON.stringify(state));
      else { sessionStorage.removeItem(KEY); sessionStorage.removeItem(FRAME_KEY); }
    } catch (e) {}
  }

  var settings = document.getElementById("settings-modal");
  function isOpen(modal) { return !!modal && modal.classList.contains("open"); }
  function settingsTab(name) {
    return settings.querySelector(".settings-tab" + (name ? '[data-tab="' + CSS.escape(name) + '"]' : ".active"));
  }

  // Record the trigger that opened a modal. Capture phase so we see
  // the click before any handler that might stop propagation.
  document.addEventListener("click", function (e) {
    var t = e.target;
    if (!t || !t.closest) return;
    var pill = t.closest("[data-page-block-id]");
    if (pill && !t.closest("[data-be-remove-block], [data-be-remove-row], "
                           + "[data-be-duplicate-block], [data-be-duplicate-row]")) {
      write({ path: location.pathname, blockId: pill.dataset.pageBlockId, ts: Date.now() });
      return;
    }
    var trig = t.closest("[data-open-modal]");
    if (trig) {
      write({ path: location.pathname, modalId: trig.dataset.openModal,
              modalSrc: trig.dataset.modalSrc || "", ts: Date.now() });
    } else if (t.closest(".settings-tab[data-tab]")) {
      // Search and a few links open Settings without a [data-open-modal].
      write({ path: location.pathname, modalId: "settings-modal", ts: Date.now() });
    }
  }, true);

  // Leaving with Settings open: note its section, and whether a page
  // opened from it is still there. On a phone the list of sections is a
  // screen of its own, and stays the one shown.
  window.addEventListener("pagehide", function () {
    var state = read();
    if (!state || !isOpen(settings)) return;
    if (!isOpen(document.getElementById(state.modalId))) { state.modalId = "settings-modal"; state.modalSrc = ""; }
    state.tab = settingsTab().dataset.tab;
    state.onList = !settings.classList.contains("settings-show-pane");
    write(state);
  });

  // A modal's own form posting for real (not intercepted by a script)
  // finishes that modal: the page it lands on shouldn't open it again.
  // Bubble phase on window, so handlers that take the submit over have
  // already called preventDefault.
  window.addEventListener("submit", function (e) {
    if (e.defaultPrevented) return;
    var f = e.target;
    if (f && f.closest && f.closest(".modal")) write(null);
  });

  // Forget it once the last modal closes.
  if (window.MutationObserver) {
    new MutationObserver(function (records) {
      for (var i = 0; i < records.length; i++) {
        var el = records[i].target;
        if (!el.classList || !el.classList.contains("modal")) continue;
        if (!el.classList.contains("open") && !document.querySelector(".modal.open")) {
          write(null);
          return;
        }
      }
    }).observe(document.documentElement, { attributes: true, attributeFilter: ["class"], subtree: true });
  }

  function trigger(modalId, modalSrc) {
    return Array.from(document.querySelectorAll('[data-open-modal="' + CSS.escape(modalId) + '"]'))
      .find(function (t) { return !modalSrc || (t.dataset.modalSrc || "") === modalSrc; });
  }
  // Dispatch a click carrying the trigger's real on-screen position.
  // A bare element.click() reports clientX/Y = 0, and handlers that
  // reason about where a click landed (the collapsible card's
  // "was that the header?" check) would misread it. The click
  // re-records the same state, which is what we want — the modal is
  // open again, so a further reload restores it again.
  function press(target) {
    var r = target.getBoundingClientRect();
    target.dispatchEvent(new MouseEvent("click", {
      bubbles: true, cancelable: true, view: window,
      clientX: Math.round(r.left + r.width / 2), clientY: Math.round(r.top + r.height / 2),
    }));
  }
  function replaySettings(state) {
    var opener = trigger("settings-modal"), tab = settings && settingsTab(state.tab);
    if (!opener) return;
    press(opener);
    if (!tab) return;
    press(tab);
    if (state.onList) settings.classList.remove("settings-show-pane");
  }

  // Replay after everything that binds open handlers has run.
  function replay() {
    var state = read();
    if (!state || state.path !== location.pathname) return;
    if (!state.ts || Date.now() - state.ts > MAX_AGE_MS) { write(null); return; }
    if (document.querySelector(".modal.open")) return;  // something already open
    if (state.tab) replaySettings(state);
    if (state.tab && state.modalId === "settings-modal") return;
    var target = null;
    if (state.blockId) {
      target = document.querySelector('[data-page-block-id="' + CSS.escape(state.blockId) + '"]');
    } else if (state.modalId) {
      target = trigger(state.modalId, state.modalSrc);
    }
    if (target) press(target);
    else if (!state.tab) write(null);
  }
  window.addEventListener("load", function () {
    requestAnimationFrame(function () { requestAnimationFrame(replay); });
  });
})();

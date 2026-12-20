// SPDX-License-Identifier: AGPL-3.0-or-later
// Row editors in Settings: the sidebar order (drag, keys, A to Z) and the
// intergroup category rows.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
// ── SIDEBAR ORDER (Settings → Sidebar) ───────────────────────────────
// The sections and their rows (templates/_sidebar_order_manual.html).
// Manual: drag a row or a whole section by its grip with the pointer
// (the row lifts and follows it, the others slide out of the way) or
// move it with the arrow keys on the grip. Main and Intergroup rows and
// the section order go into the hidden JSON input and save with the
// form; external links save as soon as they land (/nav-links/reorder).
// A to Z / Z to A: the grips go and the rows slide into sorted order,
// shown with CSS `order` only, so the manual order underneath is kept
// for when Manual is chosen again. The list is re-rendered in place by
// the live refresh, so every lookup goes through the stable form.
(function feSidebarOrder() {
  const form = document.getElementById("sidebar-order-form");
  if (!form) return;
  const wrap = form.querySelector("[data-sidebar-manual]");
  if (!wrap) return;
  const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const sectionList = () => wrap.querySelector("[data-sidebar-section-list]");
  const orderInput = () => form.querySelector("[data-sidebar-order-json]");
  const mode = () => (form.querySelector('input[name="sidebar_sort_mode"]:checked') || {}).value || "auto-asc";
  const itemsOf = list => Array.from(list.children).filter(el => el.hasAttribute("data-so-item"));

  // ── Serialize ──────────────────────────────────────────────────────
  // The first pass only seeds the input, so the save bar doesn't latch
  // dirty before anything moved; later changes dispatch `change`.
  let seeded = false;
  function serialize() {
    const list = sectionList(), input = orderInput();
    if (!list || !input) return;
    const out = { sections: itemsOf(list).map(s => s.dataset.sectionKey) };
    ["main", "intergroup"].forEach(scope => {
      const ul = list.querySelector('[data-so-list="' + scope + '"]');
      if (ul) out[scope] = itemsOf(ul).map(li => li.dataset.itemKey);
    });
    const next = JSON.stringify(out);
    if (input.value === next) return;
    input.value = next;
    if (seeded) input.dispatchEvent(new Event("change", { bubbles: true }));
  }
  serialize();
  seeded = true;

  async function saveLinks(list) {
    const url = list.dataset.reorderUrl;
    if (!url) return;
    const order = itemsOf(list).map(li => li.dataset.itemId);
    const toast = window.tspShowToast || (() => {});
    try {
      const res = await fetch(url, {
        method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-Requested-With": "XMLHttpRequest" },
        body: JSON.stringify({ order }),
      });
      if (!res.ok) throw new Error();
      toast("Link order saved");
      // The live sidebar follows (the Settings refresh handler; this
      // form is skipped for its own list, so nothing is re-rendered).
      form.dispatchEvent(new CustomEvent("settings:saved", { bubbles: true, detail: null }));
    } catch (_) { toast("Save failed — retry", "error"); }
  }
  function changed(list) {
    if (list.dataset.soList === "links") saveLinks(list);
    else serialize();
  }

  // ── FLIP: slide whatever moved from where it was ───────────────────
  function flip(els, change) {
    const before = new Map(els.map(el => [el, el.getBoundingClientRect()]));
    change();
    if (reduced) return;
    els.forEach(el => {
      const a = before.get(el);
      if (!el.isConnected || !a) return;
      const b = el.getBoundingClientRect();
      const dx = a.left - b.left, dy = a.top - b.top;
      if (!dx && !dy) return;
      el.style.transition = "none";
      el.style.transform = "translate(" + dx + "px," + dy + "px)";
      el.getBoundingClientRect();
      el.style.transition = "transform 220ms cubic-bezier(.2,.8,.2,1)";
      el.style.transform = "";
      el.addEventListener("transitionend", function done() {
        el.style.transition = ""; el.removeEventListener("transitionend", done);
      });
    });
  }
  const allMovable = () => Array.from(wrap.querySelectorAll("[data-so-item], .sidebar-order-slot, .sidebar-order-add, .sidebar-order-empty"));

  // ── Auto modes: sorted view through CSS `order` ─────────────────────
  function applyMode(animate) {
    const m = mode();
    const auto = m !== "manual";
    const run = () => {
      wrap.classList.toggle("is-auto", auto);
      const list = sectionList();
      if (!list) return;
      itemsOf(list).forEach(sec => { sec.style.order = auto ? sec.dataset.soCanon : ""; });
      list.querySelectorAll("[data-so-list]").forEach(ul => {
        const rows = itemsOf(ul);
        if (!auto) { rows.forEach(r => { r.style.order = ""; }); return; }
        const sorted = rows.slice().sort((a, b) =>
          (a.dataset.soLabel || "").localeCompare(b.dataset.soLabel || "", undefined, { sensitivity: "base" }));
        if (m === "auto-desc") sorted.reverse();
        sorted.forEach((r, i) => { r.style.order = i; });
      });
    };
    if (animate) flip(allMovable(), run); else run();
  }
  form.addEventListener("change", e => {
    if (e.target.name === "sidebar_sort_mode") applyMode(true);
  });
  applyMode(false);
  // The live refresh swaps the list's HTML: put the view back.
  new MutationObserver(() => applyMode(false)).observe(wrap, { childList: true });

  // ── Pointer drag ───────────────────────────────────────────────────
  let drag = null;
  function scroller(el) {
    for (let p = el.parentElement; p; p = p.parentElement) {
      const oy = getComputedStyle(p).overflowY;
      if ((oy === "auto" || oy === "scroll") && p.scrollHeight > p.clientHeight) return p;
    }
    return document.scrollingElement;
  }
  function begin() {
    const d = drag, el = d.el, r = el.getBoundingClientRect();
    d.started = true;
    d.offY = d.y0 - r.top; d.offX = d.x0 - r.left;
    d.home = el.nextElementSibling;
    const slot = document.createElement(el.tagName === "LI" ? "li" : "div");
    slot.className = "sidebar-order-slot" + (el.tagName === "LI" ? "" : " is-section");
    slot.style.height = r.height + "px";
    slot.style.order = el.style.order;
    d.slot = slot;
    d.list.insertBefore(slot, el);
    // The lifted copy rides on <body>: the Settings panel is transformed,
    // which would make position: fixed relative to it.
    Object.assign(el.style, { left: r.left + "px", top: r.top + "px", width: r.width + "px", height: r.height + "px" });
    el.classList.add("so-lifted");
    document.body.appendChild(el);
    document.body.classList.add("so-dragging");
    d.scroll = scroller(d.list);
    tick();
  }
  // Keep scrolling while the pointer rests near the pane's top or bottom.
  function tick() {
    if (!drag || !drag.started) return;
    const s = drag.scroll, b = s.getBoundingClientRect(), edge = 56, y = drag.y;
    const top = Math.max(b.top, 0), bottom = Math.min(b.bottom, window.innerHeight);
    let v = 0;
    if (y < top + edge) v = -Math.ceil((top + edge - y) / 4);
    else if (y > bottom - edge) v = Math.ceil((y - (bottom - edge)) / 4);
    if (v) { s.scrollTop += v; place(); }
    drag.raf = requestAnimationFrame(tick);
  }
  function place() {
    const d = drag, el = d.el;
    el.style.top = (d.y - d.offY) + "px";
    el.style.left = (d.x - d.offX) + "px";
    // The slot goes before the first sibling whose middle is below the
    // pointer (rows outside its own list are never targets). The pointer,
    // not the lifted row's middle, so a tall section moves as readily as
    // a row.
    const mid = d.y;
    const sibs = itemsOf(d.list);
    let ref = null;
    for (const s of sibs) {
      const r = s.getBoundingClientRect();
      if (mid < r.top + r.height / 2) { ref = s; break; }
    }
    const cur = d.slot.nextElementSibling;
    if (ref === cur || (ref === null && d.slot === d.list.lastElementChild)) return;
    if (ref === null && cur && !cur.hasAttribute("data-so-item") && !sibs.includes(cur)) {
      // Trailing non-row children (the Add a link button) stay last.
      const lastRow = sibs[sibs.length - 1];
      if (lastRow && lastRow.nextElementSibling === d.slot) return;
    }
    flip(sibs.concat(Array.from(d.list.parentElement.querySelectorAll(".sidebar-order-add"))), () => {
      if (ref) d.list.insertBefore(d.slot, ref);
      else {
        const last = sibs[sibs.length - 1];
        d.list.insertBefore(d.slot, last ? last.nextElementSibling : d.list.firstChild);
      }
    });
  }
  function settle(cancel) {
    const d = drag; drag = null;
    if (!d) return;
    cancelAnimationFrame(d.raf);
    if (!d.started) return;
    const el = d.el, slot = d.slot;
    if (cancel) {
      flip(itemsOf(d.list), () => {
        if (d.home && d.home.parentElement === d.list) d.list.insertBefore(slot, d.home);
        else d.list.appendChild(slot);
      });
    }
    const target = slot.getBoundingClientRect();
    const land = () => {
      el.classList.remove("so-lifted", "is-landing");
      ["left", "top", "width", "height", "transition"].forEach(k => { el.style[k] = ""; });
      d.list.insertBefore(el, slot);
      slot.remove();
      document.body.classList.remove("so-dragging");
      const grip = el.querySelector("[data-so-grip]");
      if (grip) grip.focus({ preventScroll: true });
      const order = itemsOf(d.list);
      if (!cancel && order.indexOf(el) !== d.index) { changed(d.list); announce(el, d.list); }
    };
    if (reduced) { land(); return; }
    el.classList.add("is-landing");
    el.style.transition = "left 180ms ease, top 180ms ease, transform 180ms ease, box-shadow 180ms ease";
    el.style.left = target.left + "px";
    el.style.top = target.top + "px";
    setTimeout(land, 190);
  }
  wrap.addEventListener("pointerdown", e => {
    if (e.button !== 0 || drag || wrap.classList.contains("is-auto")) return;
    const grip = e.target.closest("[data-so-grip]");
    if (!grip) return;
    const el = grip.closest("[data-so-item]");
    const list = el && el.parentElement;
    if (!list || !list.hasAttribute("data-so-list")) return;
    e.preventDefault();
    drag = { el, list, x0: e.clientX, y0: e.clientY, x: e.clientX, y: e.clientY, started: false,
             index: itemsOf(list).indexOf(el) };
  });
  window.addEventListener("pointermove", e => {
    if (!drag) return;
    drag.x = e.clientX; drag.y = e.clientY;
    if (!drag.started) {
      if (Math.hypot(e.clientX - drag.x0, e.clientY - drag.y0) < 4) return;
      begin();
    }
    place();
  });
  window.addEventListener("pointerup", () => settle(false));
  window.addEventListener("pointercancel", () => settle(true));
  window.addEventListener("keydown", e => { if (e.key === "Escape" && drag && drag.started) { e.stopPropagation(); settle(true); } }, true);

  // ── Keyboard: arrows on a grip move its row one place ──────────────
  function announce(el, list) {
    const status = wrap.querySelector("[data-so-status]");
    const rows = itemsOf(list);
    if (status) status.textContent = (el.dataset.soLabel || "Row") + ", position " + (rows.indexOf(el) + 1) + " of " + rows.length;
  }
  wrap.addEventListener("keydown", e => {
    const grip = e.target.closest("[data-so-grip]");
    if (!grip || wrap.classList.contains("is-auto")) return;
    const up = e.key === "ArrowUp", down = e.key === "ArrowDown";
    const first = e.key === "Home", last = e.key === "End";
    if (!up && !down && !first && !last) return;
    const el = grip.closest("[data-so-item]"), list = el.parentElement;
    const rows = itemsOf(list), i = rows.indexOf(el);
    const j = first ? 0 : last ? rows.length - 1 : i + (up ? -1 : 1);
    e.preventDefault();
    if (j < 0 || j >= rows.length || j === i) return;
    flip(rows, () => {
      if (j < i) list.insertBefore(el, rows[j]);
      else list.insertBefore(el, rows[j].nextElementSibling);
    });
    grip.focus({ preventScroll: false });
    changed(list);
    announce(el, list);
  });

  form.addEventListener("submit", serialize);
})();

// Category editor on a library's settings page: row
// add/remove. New rows are cloned from a hidden template element so
// the markup stays in the Jinja template.
(function () {
  document.querySelectorAll("[data-ig-cat-editor]").forEach(editor => {
    const rows = editor.querySelector("[data-ig-cat-rows]");
    const tmpl = editor.querySelector("[data-ig-cat-template]");
    const addBtn = editor.querySelector("[data-ig-cat-add]");
    if (!rows || !tmpl || !addBtn) return;
    // Native <template> stores parsed children inside .content (a
    // DocumentFragment) where they're inert — required fields inside
    // it don't block form submit. Fall back to direct querySelector
    // for older bespoke setups that wrap the proto in a plain div.
    const source = tmpl.content || tmpl;
    const protoRow = source.querySelector("[data-ig-cat-row]");
    if (!protoRow) return;

    function bindRemove(row) {
      const rm = row.querySelector("[data-ig-cat-remove]");
      if (!rm) return;
      rm.addEventListener("click", () => row.remove());
    }

    rows.querySelectorAll("[data-ig-cat-row]").forEach(bindRemove);

    addBtn.addEventListener("click", () => {
      const fresh = protoRow.cloneNode(true);
      // Defensive clear — the template ships with empty values, but
      // cloneNode preserves whatever live state the source happens to
      // hold (older HTML editors sometimes prefill text inputs).
      fresh.querySelectorAll("input").forEach(i => {
        if (i.type === "hidden" || i.type === "text") i.value = "";
      });
      rows.appendChild(fresh);
      bindRemove(fresh);
      const text = fresh.querySelector("input[type='text']");
      if (text) text.focus();
    });
  });
})();

// SPDX-License-Identifier: AGPL-3.0-or-later
// The Dashboard and what polls in the background: widget reorder and
// masonry, server metrics, who is online, the live attention chips and
// the version watcher.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
(function () {
  const { onEachPage } = window.tspAdmin;

  // Dashboard reorder. Drag a widget by its head (any spot that isn't a
  // link or button) or by its grip: the card lifts and follows the
  // pointer, a dashed placeholder holds its place, and the others slide
  // to make room (the masonry re-packs at once and each card animates
  // from where it was). Dropping glides the card into the placeholder;
  // Escape puts it back. With the grip focused, the arrow keys move the
  // widget one place. The order is saved when it changes.
  onEachPage(function initDashboardReorder(){
    const grid = document.querySelector("[data-dashboard-reorder]");
    if (!grid || grid._tspReorder) return;
    grid._tspReorder = true;
    const url = grid.dataset.orderUrl;
    const HEADS = ".dash-widget-head, .user-log-online > .card-head";
    const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const widgets = () => Array.from(grid.querySelectorAll(":scope > .dash-widget"));
    const order = () => Array.from(grid.querySelectorAll(":scope > .dash-widget[data-widget-key]")).map(x => x.dataset.widgetKey);
    const relayout = () => { if (typeof window.__tspDashLayout === "function") window.__tspDashLayout(); };

    async function commit(before) {
      const now = order();
      if (!url || now.join("|") === before.join("|")) return;
      try {
        await fetch(url, {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Requested-With": "fetch" },
          credentials: "same-origin",
          body: JSON.stringify({ order: now }),
        });
      } catch (_) {}
    }

    // Move cards with a FLIP animation: note where each is, change the
    // DOM, re-pack, then slide each from its old spot to its new one.
    function animated(change, skip) {
      const before = new Map();
      widgets().forEach(el => { if (el !== skip) before.set(el, el.getBoundingClientRect()); });
      change();
      relayout();
      if (reduced) return;
      widgets().forEach(el => {
        const a = before.get(el);
        if (!a || el === skip) return;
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

    let drag = null;
    function begin(e) {
      const w = drag.w, r = w.getBoundingClientRect();
      drag.started = true;
      drag.before = order();
      drag.offX = drag.x0 - r.left;
      drag.offY = drag.y0 - r.top;
      drag.home = w.nextElementSibling;
      const ph = document.createElement("div");
      ph.className = "dash-widget dash-placeholder" + (w.classList.contains("dash-widget-wide") ? " dash-widget-wide" : "");
      ph.style.height = r.height + "px";
      ph.style.gridRowEnd = w.style.gridRowEnd;
      drag.ph = ph;
      grid.insertBefore(ph, w);
      Object.assign(w.style, { position: "fixed", left: r.left + "px", top: r.top + "px",
                               width: r.width + "px", height: r.height + "px", margin: "0" });
      w.classList.add("is-lifted");
      document.body.classList.add("dash-dragging");
      relayout();
    }
    function moveTo(e) {
      const w = drag.w;
      w.style.left = (e.clientX - drag.offX) + "px";
      w.style.top = (e.clientY - drag.offY) + "px";
      // Scroll when near the top or bottom of the window.
      const edge = 60;
      if (e.clientY < edge) window.scrollBy(0, -12);
      else if (e.clientY > window.innerHeight - edge) window.scrollBy(0, 12);
      // Where the slot goes: the masonry packs widgets into whichever gap
      // fits, so "after the card under the pointer" can land in the other
      // column. Instead, try the placeholder at each place in the order
      // (no paint happens in between), keep the one whose slot sits
      // nearest the lifted card, and slide everything there. At most
      // every 90ms, and only once the card has moved a little.
      const now = performance.now();
      const lr = w.getBoundingClientRect();
      const cx = lr.left + lr.width / 2, cy = lr.top + lr.height / 2;
      if (now - (drag.lastTry || 0) < 90 || Math.hypot(cx - (drag.lastX || 0), cy - (drag.lastY || 0)) < 12) return;
      drag.lastTry = now; drag.lastX = cx; drag.lastY = cy;
      const ph = drag.ph;
      const others = widgets().filter(el => el !== ph && el !== w);
      const start = ph.nextElementSibling;
      const dist = () => {
        const r = ph.getBoundingClientRect();
        return Math.hypot(r.left + r.width / 2 - cx, r.top + r.height / 2 - cy);
      };
      let best = start, bestD = dist();
      others.concat([null]).forEach(ref => {
        if (ref === start) return;
        grid.insertBefore(ph, ref);
        const d = dist();
        if (d < bestD - 4) { best = ref; bestD = d; }
      });
      grid.insertBefore(ph, start);
      if (best !== start) animated(() => grid.insertBefore(ph, best), w);
    }
    function settle(cancel) {
      const d = drag; drag = null;
      if (!d || !d.started) return;
      const w = d.w, ph = d.ph;
      if (cancel) {
        animated(() => { if (d.home && d.home.parentElement === grid) grid.insertBefore(ph, d.home); else grid.appendChild(ph); }, w);
      }
      const target = ph.getBoundingClientRect();
      const land = () => {
        w.classList.remove("is-lifted", "is-landing");
        ["position", "left", "top", "width", "height", "margin", "transition"].forEach(k => { w.style[k] = ""; });
        grid.insertBefore(w, ph);
        ph.remove();
        document.body.classList.remove("dash-dragging");
        relayout();
        if (!cancel) commit(d.before);
      };
      if (reduced) { land(); return; }
      w.classList.add("is-landing");
      w.style.transition = "left 180ms ease, top 180ms ease";
      w.style.left = target.left + "px";
      w.style.top = target.top + "px";
      setTimeout(land, 190);
    }

    grid.addEventListener("pointerdown", e => {
      if (e.button !== 0 || drag) return;
      const grip = e.target.closest(".dash-drag-handle");
      const head = e.target.closest(HEADS);
      if (!grip && !head) return;
      // Touch drags only from the grip, so swiping a head still scrolls.
      if (!grip && e.pointerType === "touch") return;
      if (!grip && e.target.closest("a, button, input, select, textarea, label, .heading-help")) return;
      const w = e.target.closest(".dash-widget");
      if (!w || w.parentElement !== grid) return;
      e.preventDefault();
      drag = { w, x0: e.clientX, y0: e.clientY, started: false };
    });
    window.addEventListener("pointermove", e => {
      if (!drag) return;
      if (!drag.started) {
        if (Math.hypot(e.clientX - drag.x0, e.clientY - drag.y0) < 6) return;
        begin(e);
      }
      moveTo(e);
    });
    window.addEventListener("pointerup", () => settle(false));
    window.addEventListener("pointercancel", () => settle(true));
    window.addEventListener("keydown", e => { if (e.key === "Escape" && drag && drag.started) settle(true); });

    // Keyboard: arrow keys on a grip move its widget one place.
    grid.addEventListener("keydown", e => {
      const grip = e.target.closest(".dash-drag-handle");
      if (!grip) return;
      const back = e.key === "ArrowUp" || e.key === "ArrowLeft";
      const fwd = e.key === "ArrowDown" || e.key === "ArrowRight";
      if (!back && !fwd) return;
      e.preventDefault();
      const w = grip.closest(".dash-widget");
      const before = order();
      const sib = back ? w.previousElementSibling : w.nextElementSibling;
      if (!sib || !sib.classList.contains("dash-widget")) return;
      animated(() => grid.insertBefore(w, back ? sib : sib.nextElementSibling));
      grip.focus();
      commit(before);
    });
  });

  // Dashboard masonry layout. Companion to the CSS-Grid setup in
  // `.dash-grid` (admin/15-dashboard-setup-icon-picker.css). The grid uses fine 8px row tracks plus
  // `grid-auto-flow: row dense`; here we measure each widget's
  // rendered outer height and assign `grid-row: span N` so the grid
  // engine packs widgets against each other with no awkward gaps
  // when one column's content is much taller than the other's.
  //
  // The vertical visual gap between widgets is folded INTO the span
  // (not implemented as a row-gap) because row-gap would multiply
  // across every fine row track and explode the layout. Instead the
  // span calculation adds `VISUAL_GAP` worth of empty tracks below
  // each widget's content — those tracks remain unfilled because
  // dense auto-flow only back-fills tracks that fit an entire item.
  //
  // Recompute triggers:
  //   * initial load (DOMContentLoaded — this IIFE runs at that point)
  //   * window resize (debounced)
  //   * ResizeObserver on each widget (server-metrics sparkline
  //     redraws change height; currently-online widget grows/shrinks
  //     as users sign in/out; visitor-metrics sparkline animates in)
  //   * after a drag/drop reorder commits (wired in the reorder block
  //     above via window.__tspDashLayout).
  onEachPage(function initDashboardMasonry(){
    const grid = document.querySelector(".dash-grid");
    if (!grid || grid._tspMasonry) return;
    grid._tspMasonry = true;
    if (window.matchMedia && window.matchMedia("(max-width: 720px)").matches) {
      // Single-column layout — CSS handles spacing via normal row-gap.
      // Still expose the layout function so the resize handler can
      // re-enable masonry if the viewport widens past the breakpoint.
    }
    const ROW_HEIGHT = 8;
    const VISUAL_GAP = 16;

    function layout() {
      const single = window.matchMedia && window.matchMedia("(max-width: 720px)").matches;
      grid.querySelectorAll(".dash-widget").forEach(w => {
        if (single) { w.style.gridRowEnd = ""; return; }
        // Reset before measuring so a previously-set span from a
        // shorter render doesn't clip the new measurement.
        w.style.gridRowEnd = "";
        const h = w.getBoundingClientRect().height;
        if (!h) return;
        const span = Math.max(1, Math.ceil((h + VISUAL_GAP) / ROW_HEIGHT));
        w.style.gridRowEnd = "span " + span;
      });
    }

    window.__tspDashLayout = layout;
    // First measurement: defer one frame so the browser has applied
    // the initial CSS spans + computed each widget's natural height
    // before we read getBoundingClientRect.
    requestAnimationFrame(layout);
    // Re-run after window.load so late-arriving fonts / images / lazy
    // SVG icons can't leave a widget with a stale-tall span (icon
    // swap can shrink card-head height; we want masonry to repack).
    window.addEventListener("load", () => requestAnimationFrame(layout));

    // Debounced resize.
    let rt = null;
    window.addEventListener("resize", () => {
      if (rt) cancelAnimationFrame(rt);
      rt = requestAnimationFrame(layout);
    });

    // Per-widget ResizeObserver — covers widgets whose content height
    // changes after first render (live polling widgets, image lazy
    // loads, fonts swapping in). Coalesce into one rAF so a burst of
    // observer callbacks doesn't trigger N layouts in one frame.
    if (typeof ResizeObserver !== "undefined") {
      let pending = false;
      const ro = new ResizeObserver(() => {
        if (pending) return;
        pending = true;
        requestAnimationFrame(() => { pending = false; layout(); });
      });
      grid.querySelectorAll(".dash-widget").forEach(w => ro.observe(w));
    }
  });

  // Server metrics widget
  onEachPage(function initServerMetrics(){
    const widget = document.getElementById("server-metrics-widget");
    if (!widget || widget._tspMetrics) return;
    widget._tspMetrics = true;
    if (!widget.querySelector(".server-metrics-column")) return;
    const endpoint = widget.dataset.endpoint;
    const MAX_SAMPLES = 60;
    const series = { cpu: [], mem: [], disk: [] };
    const DISK_ALERT_PCT = 85;
    const accent = getComputedStyle(document.documentElement).getPropertyValue("--brand").trim() || "#0b5cff";

    function fmtBytes(n) {
      if (!n || n < 0) return "0 B";
      const units = ["B","KB","MB","GB","TB"];
      let i = 0, v = n;
      while (v >= 1024 && i < units.length - 1) { v /= 1024; i++; }
      return v.toFixed(v >= 10 ? 0 : 1) + " " + units[i];
    }
    function fmtUptime(sec) {
      if (sec < 60) return sec + "s";
      const days = Math.floor(sec / 86400); sec %= 86400;
      const hours = Math.floor(sec / 3600); sec %= 3600;
      const mins = Math.floor(sec / 60);
      if (days) return days + "d " + hours + "h";
      if (hours) return hours + "h " + mins + "m";
      return mins + "m";
    }

    function drawSpark(canvas, values) {
      const ctx = canvas.getContext("2d");
      const dpr = window.devicePixelRatio || 1;
      const cssW = canvas.clientWidth || canvas.width;
      const cssH = canvas.clientHeight || canvas.height;
      if (canvas.width !== cssW * dpr || canvas.height !== cssH * dpr) {
        canvas.width = cssW * dpr;
        canvas.height = cssH * dpr;
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, cssW, cssH);
      if (!values.length) return;
      const n = values.length;
      const step = n > 1 ? cssW / (MAX_SAMPLES - 1) : 0;
      const startX = cssW - (n - 1) * step;
      const y = v => cssH - (Math.max(0, Math.min(100, v)) / 100) * cssH;
      const path = new Path2D();
      path.moveTo(startX, y(values[0]));
      for (let i = 1; i < n; i++) path.lineTo(startX + i * step, y(values[i]));
      const fill = new Path2D();
      fill.moveTo(startX, cssH);
      fill.lineTo(startX, y(values[0]));
      for (let i = 1; i < n; i++) fill.lineTo(startX + i * step, y(values[i]));
      fill.lineTo(startX + (n - 1) * step, cssH);
      fill.closePath();
      const grad = ctx.createLinearGradient(0, 0, 0, cssH);
      grad.addColorStop(0, accent + "40");
      grad.addColorStop(1, accent + "00");
      ctx.fillStyle = grad;
      ctx.fill(fill);
      ctx.strokeStyle = accent;
      ctx.lineWidth = 1.5;
      ctx.lineJoin = "round";
      ctx.stroke(path);
    }

    function setField(name, value) {
      widget.querySelectorAll('[data-field="' + name + '"]').forEach(el => { el.textContent = value; });
    }

    async function tick() {
      // Replaced along with the page: stop polling for it.
      if (!widget.isConnected) { clearInterval(h); return; }
      try {
        const r = await fetch(endpoint, { credentials: "same-origin", headers: { "X-Requested-With": "fetch" }});
        if (!r.ok) return;
        const d = await r.json();
        series.cpu.push(d.cpu_percent);
        series.mem.push(d.memory_percent);
        series.disk.push(d.disk_percent);
        if (series.cpu.length > MAX_SAMPLES) series.cpu.shift();
        if (series.mem.length > MAX_SAMPLES) series.mem.shift();
        if (series.disk.length > MAX_SAMPLES) series.disk.shift();
        setField("os", d.os + (d.host_mode ? "" : " (container)"));
        setField("cpu_percent", d.cpu_percent.toFixed(0));
        setField("memory_percent", d.memory_percent.toFixed(0));
        setField("memory_detail", fmtBytes(d.memory_used) + " / " + fmtBytes(d.memory_total));
        setField("disk_percent", (d.disk_percent || 0).toFixed(0));
        setField("disk_detail", fmtBytes(d.disk_used) + " / " + fmtBytes(d.disk_total));
        const diskTile = document.getElementById("disk-metric-tile");
        if (diskTile) diskTile.classList.toggle("metric-tile-alert", (d.disk_percent || 0) >= DISK_ALERT_PCT);
        setField("load_1", d.load_avg[0].toFixed(2));
        setField("load_rest", "5m " + d.load_avg[1].toFixed(2) + " · 15m " + d.load_avg[2].toFixed(2));
        setField("uptime", fmtUptime(d.uptime_seconds));
        setField("cpu_count", d.cpu_count + " core" + (d.cpu_count === 1 ? "" : "s") + " · " + d.hostname);
        widget.querySelectorAll(".metric-spark").forEach(c => {
          drawSpark(c, series[c.dataset.series] || []);
        });
      } catch (_) {}
    }

    const h = setInterval(tick, 5000);
    tick();
    window.addEventListener("beforeunload", () => clearInterval(h));
  });

  onEachPage(function initOnlineUsers(){
    const tile = document.getElementById("online-users-tile");
    if (!tile || tile._tspOnline) return;
    tile._tspOnline = true;
    const endpoint = tile.dataset.endpoint;
    const countEl = tile.querySelector('[data-field="online_count"]');
    const labelEl = tile.querySelector('[data-field="online_label"]');

    function render(count, users) {
      if (countEl) countEl.textContent = count;
      if (labelEl) labelEl.textContent = (count === 1 ? "user" : "users") + " · last 5 min";
      tile.title = users.length
        ? users.map(u => (u.name ? u.name + " <" + u.email + ">" : u.username) + " (" + u.role + ")").join(", ")
        : "No one online right now.";
    }

    async function tick() {
      if (!tile.isConnected) { clearInterval(h); return; }
      try {
        const r = await fetch(endpoint, { credentials: "same-origin", headers: { "X-Requested-With": "fetch" }});
        if (!r.ok) return;
        const d = await r.json();
        render(d.count || 0, d.users || []);
      } catch (_) {}
    }

    const h = setInterval(tick, 30000);
    window.addEventListener("beforeunload", () => clearInterval(h));
  });
})();

// ── LIVE ATTENTION CHIPS ────────────────────────────────────────────────────
// Poll /tspro/_live/counts and reconcile every [data-live-chip] number chip in
// place — sidebar nav badges, the Watchtower quicknav chips, the Notifications
// bell, and the dashboard widget badges — so new access requests / submissions
// / locked accounts surface their counts without a page reload. Chips always
// exist in the DOM (hidden at 0); we only flip the number + the hidden flag,
// never replacing elements, so bound listeners (dashboard drag handles, the
// notifications button's open handler) stay intact.
(function () {
  if (!document.querySelector("[data-live-chip]")) return;
  const POLL_MS = 20000;
  // Ask for the dashboard-only chips (failed backups, forms attention) only
  // while the dashboard grid is on screen, so every other page's poll stays
  // cheap.
  // Checked on every poll: the page behind a modal can become the
  // dashboard (tspSwapPage).
  const endpoint = () => "/tspro/_live/counts" +
    (document.querySelector(".dash-widget[data-widget-key]") ? "?dash=1" : "");

  function setChip(el, n) {
    el.textContent = n;
    el.hidden = !n;
  }
  function apply(counts) {
    if (!counts || typeof counts !== "object") return;
    Object.keys(counts).forEach(key => {
      const n = counts[key] | 0;
      document.querySelectorAll('[data-live-chip="' + key + '"]')
              .forEach(el => setChip(el, n));
      // A chip's word ("pending" in the Watchtower tooltip) goes with it.
      document.querySelectorAll('[data-live-chip-label="' + key + '"]')
              .forEach(el => { el.hidden = !n; });
    });
    // Sum chips (the Watchtower pip in the sidebar dock) show the total of
    // their keys, colored by the first key present: "key:tone" pairs, most
    // urgent first.
    document.querySelectorAll("[data-live-chip-sum]").forEach(el => {
      const pairs = (el.getAttribute("data-live-chip-sum") || "")
                      .split(/\s+/).filter(Boolean).map(p => p.split(":"));
      let total = 0, tone = "";
      pairs.forEach(([k, t]) => {
        const n = counts[k] | 0;
        total += n;
        if (n && !tone) tone = t || "";
      });
      ["danger", "warn", "muted"].forEach(t =>
        el.classList.toggle("nav-badge-" + t, t === (tone || "muted")));
      setChip(el, total);
    });
    // Group wrappers (the Watchtower quicknav chips) reveal themselves when the
    // sum of their listed keys is non-zero and mirror that total in aria-label.
    document.querySelectorAll("[data-live-chip-group]").forEach(group => {
      const keys = (group.getAttribute("data-live-chip-group") || "")
                     .split(/\s+/).filter(Boolean);
      const total = keys.reduce((s, k) => s + (counts[k] | 0), 0);
      group.hidden = !total;
      group.setAttribute("aria-label",
        total + (total === 1 ? " item" : " items") + " need attention");
    });
  }

  async function tick() {
    if (document.hidden) return;
    try {
      const r = await fetch(endpoint(), {
        credentials: "same-origin",
        headers: { "X-Requested-With": "fetch" },
      });
      if (!r.ok) return;
      apply(await r.json());
    } catch (_) {}
  }

  const h = setInterval(tick, POLL_MS);
  window.addEventListener("beforeunload", () => clearInterval(h));
  // Reconcile the moment a backgrounded tab regains focus, so the operator
  // doesn't wait up to POLL_MS to see counts that changed while they were away.
  document.addEventListener("visibilitychange", () => { if (!document.hidden) tick(); });
})();

// ── VERSION WATCHER ─────────────────────────────────────────────────────────
// Polls /api/version once a minute. If the deployed APP_VERSION has moved
// past the version this page was served with, a non-blocking banner appears
// offering a reload. We never auto-reload — the user clicks Reload when
// they're at a safe stopping point.
(function () {
  const meta = document.querySelector('meta[name="app-version"]');
  const bootVersion = meta ? (meta.content || "").trim() : "";
  const bootBuildId = meta ? (meta.getAttribute("data-build-id") || "").trim() : "";
  const checkUrl = meta ? (meta.getAttribute("data-check-url") || "/api/version") : "/api/version";
  if (!bootVersion) return;

  const CHECK_INTERVAL_MS = 60 * 1000;
  const REPROMPT_AFTER_MS = 10 * 60 * 1000;
  let bannerShown = false;

  async function check() {
    if (bannerShown) return;
    try {
      const r = await fetch(checkUrl, { cache: "no-store", credentials: "same-origin" });
      if (!r.ok) return;
      const data = await r.json();
      const serverVersion = (data && data.version) || "";
      const serverBuildId = (data && data.build_id) || "";
      const versionChanged = serverVersion && serverVersion !== bootVersion;
      const buildChanged = serverBuildId && bootBuildId && serverBuildId !== bootBuildId;
      if (versionChanged || buildChanged) showBanner(serverVersion);
    } catch (_) { /* silent — try again next tick */ }
  }

  function showBanner(newVersion) {
    if (bannerShown) return;
    bannerShown = true;
    const esc = (s) => String(s).replace(/[&<>"']/g, (c) => (
      {"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]
    ));
    const el = document.createElement("div");
    el.id = "tsp-version-banner";
    el.className = "version-update-banner";
    el.setAttribute("role", "status");
    el.setAttribute("aria-live", "polite");
    el.innerHTML =
      '<div class="version-update-banner-title">Update available <span class="version-update-banner-ver">v' + esc(newVersion) + '</span></div>' +
      '<div class="version-update-banner-actions">' +
        '<button type="button" class="btn btn-sm" data-version-dismiss>Later</button>' +
        '<button type="button" class="btn btn-sm btn-primary" data-version-reload>Reload now</button>' +
      '</div>';
    document.body.appendChild(el);
    el.querySelector("[data-version-dismiss]").addEventListener("click", () => {
      el.remove();
      setTimeout(() => { bannerShown = false; check(); }, REPROMPT_AFTER_MS);
    });
    el.querySelector("[data-version-reload]").addEventListener("click", () => {
      window.location.reload();
    });
  }

  setTimeout(check, 10000);
  setInterval(check, CHECK_INTERVAL_MS);
})();

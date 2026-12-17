// SPDX-License-Identifier: AGPL-3.0-or-later
// The admin shell: the CSRF header on fetches, light or dark, the phone
// menu and the Hide main sidebar switch, sidebar sections, floating help
// tooltips and the branding logo preview. It starts window.tspAdmin, the
// namespace the admin/ files share helpers through.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
(function installCsrfFetch() {
  // Auto-attach X-CSRFToken header to all same-origin state-changing fetches.
  const meta = document.querySelector('meta[name="csrf-token"]');
  if (!meta) return;
  const token = meta.content;
  const safe = new Set(["GET", "HEAD", "OPTIONS", "TRACE"]);
  const orig = window.fetch;
  window.fetch = function (input, init) {
    init = init || {};
    const method = String(init.method || (input && input.method) || "GET").toUpperCase();
    if (!safe.has(method)) {
      init.headers = new Headers(init.headers || {});
      if (!init.headers.has("X-CSRFToken")) init.headers.set("X-CSRFToken", token);
    }
    return orig.call(this, input, init);
  };
})();

// Helpers one admin/ file shares with the files after it.
window.tspAdmin = {};

(function () {
  // ── Light or dark ──
  // Each account chooses Follow system, Light or Dark (Settings →
  // Appearance, or the sidebar's sun/moon button); it's saved to the
  // account (/tspro/account/theme) and kept in localStorage for the
  // signed-out pages. The <head> script has already applied it.
  const root = document.documentElement;
  const darkQuery = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  const PREFS = ["system", "light", "dark"];
  const fromBrowser = () => {
    let t = null;
    try { t = localStorage.getItem("tsp-theme"); } catch (_) {}
    if (!t) return "system";
    if (PREFS.includes(t)) return t;
    return /dark|cyberpunk/.test(t) ? "dark" : "light";  // the old theme names
  };
  let themePref = root.dataset.themePref || fromBrowser();
  const resolveTheme = p => (p === "dark" || (p === "system" && darkQuery && darkQuery.matches)) ? "dark" : "light";
  function applyTheme() {
    root.setAttribute("data-theme", resolveTheme(themePref));
    document.querySelectorAll("[data-theme-pref-value]").forEach(b => {
      b.setAttribute("aria-checked", b.dataset.themePrefValue === themePref ? "true" : "false");
    });
  }
  function saveTheme(p) {
    if (!PREFS.includes(p)) return;
    themePref = p;
    root.dataset.themePref = p;
    try { localStorage.setItem("tsp-theme", p); } catch (_) {}
    applyTheme();
    if (window.tspUser && window.tspUser.role) {
      fetch("/tspro/account/theme", {
        method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-Requested-With": "fetch" },
        body: JSON.stringify({ pref: p }),
      }).catch(() => {});
    }
  }
  if (darkQuery) {
    const onDevice = () => { if (themePref === "system") applyTheme(); };
    if (darkQuery.addEventListener) darkQuery.addEventListener("change", onDevice);
    else if (darkQuery.addListener) darkQuery.addListener(onDevice);
  }
  document.addEventListener("click", e => {
    const b = e.target.closest("[data-theme-pref-value]");
    if (b) saveTheme(b.dataset.themePrefValue);
  });
  const sidebarToggle = document.getElementById("theme-toggle");
  if (sidebarToggle) sidebarToggle.addEventListener("click", () => {
    saveTheme(root.getAttribute("data-theme") === "dark" ? "light" : "dark");
  });
  // Signed in but never chosen on the account: keep what this browser
  // had (an old theme becomes light or dark) by saving it once.
  if (!root.dataset.themePref && window.tspUser && window.tspUser.role) {
    try { if (localStorage.getItem("tsp-theme")) saveTheme(themePref); } catch (_) {}
  }
  applyTheme();

  const menu = document.getElementById("menu-toggle");
  const side = document.querySelector(".sidebar");

  // Hide main sidebar switch in the Web Frontend subnav: hides or shows the
  // main app sidebar at once, then saves the per-user pref. A failed
  // save puts the switch and the layout back.
  document.addEventListener("change", e => {
    const box = e.target.closest && e.target.closest("[data-fe-wide]");
    if (!box) return;
    const html = document.documentElement;
    const apply = on => {
      document.body.classList.toggle("fe-admin-autohide", on);
      document.querySelectorAll("[data-fe-wide]").forEach(b => { b.checked = on; });
      if (side) side.classList.remove("open");
    };
    const flip = on => {
      const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (!document.startViewTransition || still) { apply(on); return; }
      html.classList.add("fe-wide-flip");
      const vt = document.startViewTransition(() => apply(on));
      vt.finished.finally(() => html.classList.remove("fe-wide-flip"));
    };
    const on = box.checked;
    flip(on);
    const fd = new FormData();
    if (on) fd.append("fe_admin_autohide_sidebar", "1");
    fetch(box.dataset.feWide, { method: "POST", body: fd,
                                headers: { "X-Requested-With": "fetch" } })
      .then(r => { if (!r.ok) throw new Error(r.status); })
      .catch(() => flip(!on));
  });
  if (menu && side) {
    menu.addEventListener("click", e => {
      e.stopPropagation();
      side.classList.toggle("open");
    });
    document.addEventListener("click", e => {
      if (!side.classList.contains("open")) return;
      if (side.contains(e.target) || (menu && menu.contains(e.target))) return;
      side.classList.remove("open");
    });
    side.querySelectorAll("nav a").forEach(a =>
      a.addEventListener("click", () => {
        // Auto-hide context (body.fe-admin-autohide): when the click
        // is leaving the Web Frontend admin entirely (i.e. the link
        // does not go to another /frontend/… page), keep the sidebar
        // open through the navigation. The destination page won't
        // carry the auto-hide body class so its own sidebar will be
        // statically visible anyway — sliding the current one away
        // before the reload only produces a distracting flash.
        if (document.body.classList.contains("fe-admin-autohide")) {
          const href = a.getAttribute("href") || "";
          if (href && !href.includes("/frontend/")) return;
        }
        side.classList.remove("open");
      }));
  }

  // ── Sidebar section collapse/expand ───────────────────────────────
  // The labelled sections in #sidebar-nav (Intergroup / External /
  // Admin) render with a toggle button as their divider. Click flips
  // aria-expanded + hides the items wrapper; per-section state is
  // persisted in localStorage so it survives reloads and the AJAX
  // nav refresh fired after Settings saves.
  const SIDEBAR_COLLAPSE_KEY = "tsp-sidebar-collapsed";
  function readCollapsed() {
    try {
      const raw = localStorage.getItem(SIDEBAR_COLLAPSE_KEY);
      if (!raw) return {};
      const v = JSON.parse(raw);
      return (v && typeof v === "object") ? v : {};
    } catch (_) { return {}; }
  }
  function writeCollapsed(map) {
    try { localStorage.setItem(SIDEBAR_COLLAPSE_KEY, JSON.stringify(map)); }
    catch (_) {}
  }
  function applySidebarSectionState() {
    const state = readCollapsed();
    document.querySelectorAll(".sidebar-section-toggle").forEach(btn => {
      const key = btn.dataset.sidebarSection;
      if (!key) return;
      const collapsed = !!state[key];
      btn.setAttribute("aria-expanded", collapsed ? "false" : "true");
      const items = document.getElementById(btn.getAttribute("aria-controls"));
      if (items) items.hidden = collapsed;
    });
    // The pre-paint preload <style> (injected in <head> to stop collapsed
    // sections flashing open on load) has done its job now that the
    // `hidden` attributes carry the same state — drop it so toggling a
    // section open isn't blocked by a lingering `display:none` rule.
    const preload = document.getElementById("tsp-sidebar-collapse-preload");
    if (preload) preload.remove();
  }
  document.addEventListener("click", e => {
    const btn = e.target.closest(".sidebar-section-toggle");
    if (!btn) return;
    e.preventDefault();
    const key = btn.dataset.sidebarSection;
    if (!key) return;
    const state = readCollapsed();
    const nowCollapsed = !state[key];
    if (nowCollapsed) state[key] = true; else delete state[key];
    writeCollapsed(state);
    btn.setAttribute("aria-expanded", nowCollapsed ? "false" : "true");
    const items = document.getElementById(btn.getAttribute("aria-controls"));
    if (items) slideSection(items, nowCollapsed);
  });
  // Slide a section's rows open or shut. A click mid-slide reverses from
  // where the rows are. Only the height clips (overflow-y: clip), so the
  // current page's bar beside its row stays visible while it moves.
  function slideSection(items, collapse) {
    const from = items.getBoundingClientRect().height;
    if (items._tspSlide) { items._tspSlide.cancel(); items._tspSlide = null; }
    if (!items.animate || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      items.hidden = collapse;
      return;
    }
    items.hidden = false;
    const to = collapse ? 0 : items.scrollHeight;
    items.style.overflowY = "clip";
    const anim = items.animate(
      [{ height: from + "px", opacity: collapse ? 1 : 0 },
       { height: to + "px", opacity: collapse ? 0 : 1 }],
      { duration: 220, easing: "cubic-bezier(.2, .7, .3, 1)", fill: "forwards" });
    items._tspSlide = anim;
    anim.onfinish = () => {
      if (items._tspSlide !== anim) return;
      items._tspSlide = null;
      items.hidden = collapse;
      items.style.overflowY = "";
      anim.cancel();
    };
  }
  applySidebarSectionState();

  // A tooltip that a scrolling or clipping box would cut off (a list
  // page's sidebar, a card) floats instead: moved to <body>, fixed beside
  // its button, and put back when it closes. Scrolling closes it, since
  // it no longer moves with the page.
  function clipsTip(tip) {
    const r = tip.getBoundingClientRect();
    for (let el = tip.parentElement; el && el !== document.body; el = el.parentElement) {
      const cs = getComputedStyle(el);
      if (cs.overflowX === "visible" && cs.overflowY === "visible") continue;
      const b = el.getBoundingClientRect();
      if (r.left < b.left - 1 || r.right > b.right + 1 || r.top < b.top - 1 || r.bottom > b.bottom + 1) return true;
    }
    return false;
  }
  function floatTip(wrap, tip) {
    const btnR = wrap.querySelector(".help-btn").getBoundingClientRect();
    tip._home = wrap;
    tip.classList.add("is-floating");
    document.body.appendChild(tip);
    const pad = 8, w = tip.offsetWidth, h = tip.offsetHeight;
    let left = Math.min(btnR.left, window.innerWidth - pad - w);
    left = Math.max(pad, left);
    let top = btnR.bottom + 6;
    if (top + h > window.innerHeight - pad && btnR.top - 6 - h >= pad) top = btnR.top - 6 - h;
    tip.style.left = Math.round(left) + "px";
    tip.style.top = Math.round(top) + "px";
  }
  function closeTips() {
    document.querySelectorAll(".help-tooltip.is-floating").forEach(tip => {
      tip.classList.remove("is-floating");
      tip.style.left = tip.style.top = "";
      if (tip._home && tip._home.isConnected) tip._home.appendChild(tip); else tip.remove();
    });
    document.querySelectorAll(".heading-help.open").forEach(el => el.classList.remove("open"));
  }
  window.addEventListener("scroll", () => {
    if (document.querySelector(".help-tooltip.is-floating")) closeTips();
  }, true);
  window.addEventListener("resize", () => {
    if (document.querySelector(".help-tooltip.is-floating")) closeTips();
  });

  document.addEventListener("click", (e) => {
    const btn = e.target.closest(".help-btn");
    if (btn) {
      const wrap = btn.closest(".heading-help");
      const wasOpen = wrap.classList.contains("open");
      closeTips();
      if (!wasOpen) {
        wrap.classList.add("open");
        // Inline field chips sit wherever their label does, including
        // the right-hand column of a two-up row and, on a phone, a spot
        // where a 360px panel can't fit on either side of the anchor.
        // So nudge rather than flip: measure once opened, then slide the
        // panel back inside the viewport. Right edge first, left second,
        // so a tooltip wider than the gap lands flush left rather than
        // half off-screen.
        const tip = wrap.querySelector(".help-tooltip");
        if (tip) {
          tip.style.transform = "";
          const r = tip.getBoundingClientRect();
          const pad = 8;
          let shift = 0;
          if (r.right > window.innerWidth - pad) shift = window.innerWidth - pad - r.right;
          if (r.left + shift < pad) shift = pad - r.left;
          if (shift) tip.style.transform = "translateX(" + Math.round(shift) + "px)";
          if (clipsTip(tip)) { tip.style.transform = ""; floatTip(wrap, tip); }
        }
      }
      // Chips live inside <label> and <summary> elements; without this
      // the click would also focus the field or collapse the section.
      e.preventDefault();
      e.stopPropagation();
    } else if (!e.target.closest(".help-tooltip")) {
      closeTips();
    }
  });
  // Capture phase, so Escape with a tooltip open closes only the
  // tooltip and not the modal or drawer the chip sits in.
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || !document.querySelector(".heading-help.open")) return;
    closeTips();
    e.stopPropagation();
  }, true);

  // Branding: live-preview the sidebar logo's width + selected file
  const bWidth = document.getElementById("branding-width-slider");
  const bValue = document.getElementById("branding-width-value");
  const bImg = document.getElementById("branding-preview-img");
  const bFile = document.getElementById("branding-file-input");
  if (bWidth && bImg && bValue) {
    const sync = () => {
      bImg.style.width = bWidth.value + "px";
      bValue.textContent = bWidth.value + "px";
    };
    bWidth.addEventListener("input", sync);
    sync();
  }
  // The preview's faux sidebar shows the logo, or TS Pro without one.
  function showPreviewLogo(has) {
    const fellowship = document.getElementById("branding-preview-fellowship");
    const app = document.getElementById("branding-preview-app");
    if (fellowship) fellowship.hidden = !has;
    if (app) app.hidden = !!has;
  }
  if (bFile && bImg) {
    bFile.addEventListener("change", () => {
      const f = bFile.files && bFile.files[0];
      if (!f) return;
      const url = URL.createObjectURL(f);
      bImg.src = url;
      showPreviewLogo(true);
    });
  }

  const bForm = document.querySelector("form.appearance-branding-form");
  if (bForm) {
    bForm.addEventListener("settings:saved", (e) => {
      const d = e.detail;
      if (!d) return;
      // The top of the sidebar: the fellowship's logo, or the app's
      // own icon and name when there is none.
      const sidebarImg = document.getElementById("sidebar-brand-logo");
      const sidebarLink = document.getElementById("sidebar-brand-link");
      const sidebarApp = document.getElementById("sidebar-brand-app");
      if (sidebarImg) {
        sidebarImg.src = d.footer_logo_src || "";
        if (d.footer_logo_width) sidebarImg.style.width = d.footer_logo_width + "px";
      }
      if (sidebarLink) {
        if (d.footer_logo_link) {
          sidebarLink.href = d.footer_logo_link;
          sidebarLink.target = "_blank"; sidebarLink.rel = "noopener";
        } else {
          sidebarLink.removeAttribute("href");
        }
        sidebarLink.hidden = !d.has_custom_logo;
      }
      if (sidebarApp) sidebarApp.hidden = !!d.has_custom_logo;
      if (bImg) bImg.src = d.footer_logo_src || "";
      showPreviewLogo(d.has_custom_logo);
      if (bFile) bFile.value = "";
      const clearLabel = bForm.querySelector(".branding-clear-label");
      if (clearLabel) {
        const cb = clearLabel.querySelector('input[name="clear_logo"]');
        if (cb) cb.checked = false;
        clearLabel.hidden = !d.has_custom_logo;
      }
    });
  }

  Object.assign(window.tspAdmin, { applySidebarSectionState });
})();

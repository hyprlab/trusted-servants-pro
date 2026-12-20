// SPDX-License-Identifier: AGPL-3.0-or-later
// Watchtower lists: Show more on ranked lists and the uniques or views
// toggle.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
// ── Expandable rank lists ─────────────────────────────────────────
// Generic "Show N more" expander for `.wt-rank-list--expandable`.
// Server pre-renders the full pool; rows past the initial cap carry
// `wt-rank-row--hidden`. Each button click strips that class from
// the next `data-step` rows and triggers a quick fade/slide keyframe.
// When no hidden rows remain, the button is removed.
//
// Markup contract:
//   <ul class="wt-rank-list wt-rank-list--expandable"
//       data-wt-expand="<key>" data-step="30" data-total="N">
//     <li class="wt-rank-row [wt-rank-row--hidden]"> ... </li>
//   </ul>
//   <button data-wt-expand-btn="<key>">Show 30 more</button>
//   <span data-wt-expand-meta="<key>">base · meta</span>   (optional)
// Runs again on a page brought in by tspSwapPage (Watchtower's tabs).
(window.tspOnEachPage || (f => f()))(function () {
  document.querySelectorAll('[data-wt-expand]').forEach(list => {
    if (list.dataset.wtExpandBound) return;
    list.dataset.wtExpandBound = '1';
    const key = list.dataset.wtExpand;
    const step = parseInt(list.dataset.step, 10) || 30;
    const total = parseInt(list.dataset.total, 10) || 0;
    const btn = document.querySelector(`[data-wt-expand-btn="${key}"]`);
    const meta = document.querySelector(`[data-wt-expand-meta="${key}"]`);
    if (!btn) return;
    const metaBase = meta ? meta.textContent : '';

    function updateMeta() {
      if (!meta) return;
      const shown = list.querySelectorAll('.wt-rank-row:not(.wt-rank-row--hidden)').length;
      meta.textContent = `${metaBase} · showing ${shown} of ${total}`;
    }
    updateMeta();

    btn.addEventListener('click', () => {
      const hidden = list.querySelectorAll('.wt-rank-row--hidden');
      const toReveal = Array.from(hidden).slice(0, step);
      toReveal.forEach((row, i) => {
        row.classList.remove('wt-rank-row--hidden');
        row.classList.add('wt-rank-row--revealing');
        // Tiny per-row stagger turns the batch reveal into a wave
        // rather than a single jarring jump.
        row.style.animationDelay = (i * 8) + 'ms';
        row.addEventListener('animationend', () => {
          row.classList.remove('wt-rank-row--revealing');
          row.style.animationDelay = '';
        }, { once: true });
      });
      updateMeta();
      const remaining = list.querySelectorAll('.wt-rank-row--hidden').length;
      if (remaining === 0) {
        btn.parentElement.remove();
      } else {
        // First text node holds the label; preserve the trailing icon.
        btn.firstChild.textContent = `Show ${Math.min(step, remaining)} more `;
      }
    });
  });
});

// ── Metric mode toggle (Unique visitors ⇄ Hits) ────────────────────
// Shared toggle for the Visitor Metrics + Watchtower Visitors pages.
// Page renders both metric sides (views + uniques); JS just flips a
// class on <html> and lets CSS show the right one. KPI tiles that
// only carry a single number swap can use `data-uniques="..."` +
// `data-views="..."` attributes — JS swaps textContent in place so
// the page doesn't have to render the same tile twice.
//
// Default mode = "uniques" (the more meaningful number for reach;
// hits are inflated by reloads and sub-resource navigations).
// Preference persists in localStorage so it sticks across pages and
// across sessions. The pre-paint apply (in the head of base.html)
// reads localStorage before any markup mounts so the page never
// flashes the wrong side.
(function () {
  const KEY = "tsp-metric-mode";
  function getMode() {
    const v = localStorage.getItem(KEY);
    return v === "views" ? "views" : "uniques";
  }
  function applyMode(mode) {
    document.documentElement.classList.toggle("metric-mode-views", mode === "views");
    // Tile swaps — element holds both values in data attrs; show the active one.
    document.querySelectorAll("[data-uniques][data-views]").forEach(el => {
      el.textContent = el.dataset[mode] || "";
    });
    // The chosen part of each toggle (the shared segmented control).
    document.querySelectorAll(".metric-toggle").forEach(group => {
      group.querySelectorAll("button[data-metric]").forEach(btn => {
        btn.setAttribute("aria-checked",
          btn.dataset.metric === mode ? "true" : "false");
      });
    });
  }

  // Delegated, and applied again to a page brought in by tspSwapPage.
  document.addEventListener("click", e => {
    const btn = e.target.closest(".metric-toggle button[data-metric]");
    if (!btn) return;
    localStorage.setItem(KEY, btn.dataset.metric);
    applyMode(btn.dataset.metric);
  });
  (window.tspOnEachPage || (f => f()))(() => {
    if (document.querySelector(".metric-toggle, [data-uniques][data-views]")) applyMode(getMode());
  });
})();

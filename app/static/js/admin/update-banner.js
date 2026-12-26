// SPDX-License-Identifier: AGPL-3.0-or-later
// The "Update available" banner: asks once a minute which version runs, and
// offers a reload once it isn't the one this page came from. The page never
// reloads by itself.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
"use strict";
{
  const CHECK_MS = 60 * 1000, FIRST_CHECK_MS = 10 * 1000, ASK_AGAIN_MS = 10 * 60 * 1000;
  const RELOAD_WAIT_MS = 8000; // still here after this: the button works again
  const meta = document.querySelector('meta[name="app-version"]');
  const served = { version: meta?.content.trim(), build: meta?.dataset.buildId?.trim() };
  let shown = false;

  /** A save bar on the page or in a dialog says there are unsaved edits. */
  const unsaved = () => [...document.querySelectorAll(".fe-save-bar")].some(bar =>
    !bar.classList.contains("is-leaving") && bar.checkVisibility({ visibilityProperty: true }));

  /** Reload, over unsaved edits only after asking. The question is ours: the
      browser's own can be missed or switched off, and the button then does
      nothing. `tspLeaving` tells the page's guard (fe_studio.js) it was asked. */
  async function reload(banner, button) {
    if (unsaved()) {
      banner.hidden = true; // it would lie over the question
      const yes = await window.tspConfirm({
        title: "Reload without saving?", tone: "neutral", confirmLabel: "Reload",
        message: "This page has unsaved changes. Reloading drops them.",
      });
      banner.hidden = false;
      if (!yes) return;
    }
    button.disabled = true;
    button.textContent = "Reloading…";
    window.tspLeaving = true;
    location.reload();
    setTimeout(() => {
      window.tspLeaving = false;
      button.disabled = false;
      button.textContent = "Reload now";
    }, RELOAD_WAIT_MS);
  }
  function show(version) {
    shown = true;
    const banner = document.createElement("div");
    banner.id = "tsp-version-banner";
    banner.className = "version-update-banner";
    banner.setAttribute("role", "status");
    banner.innerHTML = `
      <div class="version-update-banner-title">Update available <span class="version-update-banner-ver"></span></div>
      <div class="version-update-banner-actions">
        <button type="button" class="btn btn-sm" data-version-dismiss>Later</button>
        <button type="button" class="btn btn-sm btn-primary" data-version-reload>Reload now</button>
      </div>`;
    banner.querySelector(".version-update-banner-ver").textContent = `v${version}`;
    banner.querySelector("[data-version-dismiss]").addEventListener("click", () => {
      banner.remove();
      setTimeout(() => { shown = false; check(); }, ASK_AGAIN_MS);
    });
    banner.querySelector("[data-version-reload]").addEventListener("click", e => reload(banner, e.currentTarget));
    document.body.append(banner);
  }
  /** Another version, or the same one with other code. */
  const changed = now => Boolean((now.version && now.version !== served.version) ||
    (now.build_id && served.build && now.build_id !== served.build));
  async function check() {
    if (shown) return;
    try {
      const answer = await fetch(meta.dataset.checkUrl || "/api/version", { cache: "no-store", credentials: "same-origin" });
      if (!answer.ok) return;
      const now = await answer.json();
      if (changed(now) && !shown) show(now.version);
    } catch { /* offline: the next check tries again */ }
  }

  if (served.version) {
    setTimeout(check, FIRST_CHECK_MS);
    setInterval(check, CHECK_MS);
  }
}

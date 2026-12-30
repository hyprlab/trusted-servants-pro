// SPDX-License-Identifier: AGPL-3.0-or-later
// The "Update available" banner: asks once a minute which version runs, and
// offers a reload once it isn't the one this page came from. The page never
// reloads by itself.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
"use strict";
{
  const CHECK_MS = 60 * 1000, FIRST_CHECK_MS = 10 * 1000, ASK_AGAIN_MS = 10 * 60 * 1000;
  const PARAM = "reloaded"; // makes the reload link's address a new one
  const meta = document.querySelector('meta[name="app-version"]');
  const served = { version: meta?.content.trim(), build: meta?.dataset.buildId?.trim() };
  let shown = false;

  /** A save bar on the page or in a dialog, the page builder, or an open side
      pane says there are unsaved edits. */
  const unsaved = () => Boolean(window.tspBuilderHost?.unsaved) || window.tspAdmin.dialogEdited() ||
    [...document.querySelectorAll(".fe-save-bar")].some(bar =>
      !bar.classList.contains("is-leaving") && bar.checkVisibility({ visibilityProperty: true }));

  /** This page's address, with a mark so the browser loads it anew even
      when it ends in a #tab. */
  function freshAddress() {
    const url = new URL(location.href);
    url.searchParams.set(PARAM, Date.now().toString(36));
    return url.href;
  }
  function tidyAddress() {
    const url = new URL(location.href);
    if (!url.searchParams.has(PARAM)) return;
    url.searchParams.delete(PARAM);
    history.replaceState(history.state, "", url);
  }

  /** Reload now is a link the browser follows by itself: location.reload()
      was seen to do nothing. Over unsaved edits the first click asks, in the
      banner, where nothing can cover the question. */
  function onReload(e, banner) {
    if (unsaved() && !banner.dataset.asked) {
      e.preventDefault();
      banner.dataset.asked = "1";
      banner.querySelector(".version-update-banner-title").textContent = "Unsaved changes will be lost";
      banner.querySelector("[data-version-dismiss]").textContent = "Cancel";
      e.currentTarget.textContent = "Reload anyway";
      return;
    }
    e.currentTarget.href = freshAddress();
    window.tspBuilderHost?.reopenNext();
    window.tspLeaving = true; // the page's own guard (fe_studio.js) needn't ask again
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
        <a class="btn btn-sm btn-primary" data-version-reload>Reload now</a>
      </div>`;
    banner.querySelector(".version-update-banner-ver").textContent = `v${version}`;
    const link = banner.querySelector("[data-version-reload]");
    link.href = freshAddress();
    link.addEventListener("click", e => onReload(e, banner));
    banner.querySelector("[data-version-dismiss]").addEventListener("click", () => {
      banner.remove();
      if (banner.dataset.asked) { show(version); return; }
      setTimeout(() => { shown = false; check(); }, ASK_AGAIN_MS);
    });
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

  tidyAddress();
  if (served.version) {
    setTimeout(check, FIRST_CHECK_MS);
    setInterval(check, CHECK_MS);
  }
}

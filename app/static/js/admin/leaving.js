// SPDX-License-Identifier: AGPL-3.0-or-later
// Asks before a page with unsaved changes is left: while a yellow save bar
// shows, or a side pane has edits (unsaved.js). A link, or a form that isn't
// what is being edited, gets a question with Save in it. Closing the tab, Back
// and Reload get the browser's own. page-swap.js asks here too, before it
// replaces the page.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
"use strict";
{
  const LEFT_MS = 1000; // time enough for the browser to start leaving
  const { dialogEdited, isTracked } = window.tspAdmin;
  let editedAt = location.href, asking = false;

  const isUp = bar => !bar.hidden && !bar.classList.contains("is-leaving");
  /** The save bars that say something is unsaved, seen or not: Settings keeps
      its edits when it is closed. */
  const savebars = () => [...document.querySelectorAll(".fe-save-bar")].filter(isUp);
  const inSettings = bar => Boolean(bar.closest("#settings-modal"));

  // ———— Saving first ————

  /** The bar's main button, which is off while it saves, and the one to press:
      Save Draft rather than Publish, where there are both. */
  const mainButton = bar => bar.querySelector(".fe-save-bar-btn:not(.fe-save-bar-btn-draft)");
  const saveButton = bar => bar.querySelector(".fe-save-bar-btn-draft") || mainButton(bar);

  /** Save with the bar's own button. Resolves true once saved; false when it
      failed, or when the page has a question of its own first. */
  function save(bar) {
    const button = mainButton(bar);
    saveButton(bar).click();
    return new Promise(resolve => {
      const look = () => {
        if (isUp(bar) && !button.disabled) resolve(false);
        else if (!isUp(bar)) resolve(true);
        else return;
        watcher.disconnect();
      };
      const watcher = new MutationObserver(look);
      watcher.observe(bar, { attributes: true, subtree: true });
      look();
    });
  }

  // ———— The questions ————

  function askToSave(bars) {
    const button = saveButton(bars[0]);
    return window.tspConfirm({
      title: "Save your changes?",
      message: `Changes ${bars.every(inSettings) ? "in Settings" : "on this page"} haven't been saved.`,
      confirmLabel: bars.length > 1 || button.disabled ? "Save" : button.textContent.trim(),
      otherLabel: "Don't save",
      tone: "neutral",
    });
  }
  const askToDrop = () => window.tspConfirm({
    title: "Leave without saving?",
    message: "Changes in the open panel haven't been saved.",
    confirmLabel: "Leave",
    tone: "neutral",
  });

  /** From here on nothing else asks, and a save doesn't reload the page. */
  function leaving() {
    window.tspLeaving = true;
    setTimeout(() => { window.tspLeaving = false; }, LEFT_MS); // it was a download, or the page was swapped
    return true;
  }
  async function settle(bars, sending) {
    const answer = bars.length ? await askToSave(bars) : true;
    if (!answer) return false;
    if (answer === "other") return leaving();
    window.tspLeaving = true;
    for (const bar of bars) {
      if (await save(bar)) continue;
      window.tspLeaving = false;
      return false;
    }
    window.tspLeaving = false;
    return !dialogEdited(sending) || await askToDrop() ? leaving() : false;
  }
  /** Whether the page may be left: nothing is unsaved, or someone has answered.
      `swap`: only its content is replaced, and Settings stays.
      `sending`: the form that leaves it, whose own edits are being saved. */
  async function mayLeave({ swap = false, sending = null } = {}) {
    if (asking) return false;
    const bars = savebars().filter(bar => !swap || !inSettings(bar));
    if (!bars.length && !dialogEdited(sending)) return true;
    asking = true;
    document.querySelector(":popover-open")?.hidePopover(); // it would cover the question
    try { return await settle(bars, sending); } finally { asking = false; }
  }

  // ———— Ways out ————

  const unsaved = sending => savebars().length > 0 || dialogEdited(sending);
  const isPlain = e => e.button === 0 && !(e.metaKey || e.ctrlKey || e.shiftKey || e.altKey);
  /** Another page, in this tab. */
  function leads(link) {
    if (!["", "_self"].includes(link.target) || link.hasAttribute("download")) return false;
    const [to, here] = [link.href, location.href].map(address => address.split("#"));
    return /^https?:/.test(link.href) && !(to.length > 1 && to[0] === here[0]);
  }
  // On the window, after everything that may have taken the click for itself.
  window.addEventListener("click", async e => {
    const link = e.target.closest?.("a[href]");
    if (e.defaultPrevented || window.tspLeaving || !isPlain(e) || !link || !leads(link) || !unsaved()) return;
    e.preventDefault();
    if (await mayLeave()) location.assign(link.href);
  });

  const opensElsewhere = (form, button) => !["", "_self"].includes(button?.formTarget || form.target);
  /** The form being edited is saved by posting it, and one that asked its own
      question has its answer. */
  const isSettled = form => isTracked(form) || form.hasAttribute("data-confirm");
  window.addEventListener("submit", async e => {
    const form = e.target, button = e.submitter;
    if (e.defaultPrevented || opensElsewhere(form, button)) return;
    if (window.tspLeaving || isSettled(form) || !unsaved(form)) { leaving(); return; }
    e.preventDefault();
    if (await mayLeave({ sending: form })) form.requestSubmit(button?.form === form ? button : undefined);
  });

  const inBuilder = () => document.body.classList.contains("tsp-builder-open") && Boolean(window.tspBuilderHost?.unsaved);
  window.addEventListener("beforeunload", e => {
    if (!window.tspLeaving && (savebars().length || inBuilder())) e.preventDefault();
  });

  // Brought back as it was left (the browser's own page cache).
  window.addEventListener("pageshow", () => { window.tspLeaving = false; });

  // Back changes the address before anyone is asked: this is the one to restore.
  for (const kind of ["input", "change"]) document.addEventListener(kind, () => { editedAt = location.href; }, true);

  Object.assign(window.tspAdmin, { mayLeave, unsaved, editedAt: () => editedAt });
}

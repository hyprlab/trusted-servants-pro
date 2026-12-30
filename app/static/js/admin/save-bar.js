// SPDX-License-Identifier: AGPL-3.0-or-later
// The website admin's yellow save bar (_frontend_subnav.html): it shows once
// any form on the page has unsaved edits, leaves once they are undone
// (form-state.js), and Save posts each of those forms
// and reloads, so the fields show what the server made of them.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
"use strict";
{
  const FIELDS = "input, select, textarea";
  const FADE_MS = 360; // a little longer than fe-save-leave
  const bar = document.getElementById("fe-save-bar");
  const main = document.querySelector(".fe-admin-main");
  const btn = document.getElementById("fe-save-bar-btn");
  const msg = bar?.querySelector(".fe-save-bar-msg");
  const dirty = new Set();
  const states = new Map(); // form -> what form-state.js knows of it
  let saving = false, reloading = false, label = "Save", turn = 0;

  // ———— Showing and hiding ————

  /** Ready for the next save, whatever the last one left. */
  function rest() {
    turn += 1;
    bar.classList.remove("is-leaving");
    btn.disabled = false;
    btn.textContent = label;
  }
  /** Stop the bar from leaving, and the page from reloading over an edit
      made since the save. The reload may also have been called off, and then
      nothing else brings the bar back. */
  function stay() {
    if (reloading) window.stop();
    reloading = false;
    rest();
  }
  function show() {
    if (bar.classList.contains("is-leaving")) stay();
    bar.hidden = false;
    if (!saving) msg.textContent = dirty.size > 1 ? `Unsaved changes (${dirty.size} sections)` : "Unsaved changes";
  }
  /** Fade the bar out, then `done`, once: at the end of the animation, or by
      the clock where none runs (reduced motion, a tab in the background). */
  function leave(done) {
    const mine = ++turn;
    const once = () => { if (mine === turn) { turn += 1; done(); } };
    msg.textContent = "Saved";
    bar.addEventListener("animationend", once, { once: true });
    bar.classList.add("is-leaving");
    setTimeout(once, FADE_MS);
  }
  function hide() {
    bar.hidden = true;
    rest();
    msg.textContent = "Unsaved changes";
  }

  // ———— Which forms, and when they change ————

  /** Forms in dialogs have buttons of their own, unless they ask for the bar
      with [data-fe-savebar]; so do those in a [data-fe-skip-save-bar]. */
  function trackable(form) {
    if (form.method?.toLowerCase() !== "post" || form.closest("[data-fe-skip-save-bar], [data-fe-auto-submit]")) return false;
    return !form.closest(".modal") || form.matches("[data-fe-savebar]");
  }
  const holdsField = n => n.nodeType === 1 && (n.matches(FIELDS) || n.querySelector(FIELDS));
  /** Rows added and removed are edits too, and fire no input event. */
  const fieldsMoved = records => records.some(r => [...r.addedNodes, ...r.removedNodes].some(holdsField));
  function track(form) {
    if (form.__feSaveBound || !trackable(form)) return;
    form.__feSaveBound = true;
    // Back and Reload would bring unsaved text into the fields with no bar.
    form.setAttribute("autocomplete", "off");
    const state = window.tspAdmin.trackForm(form);
    states.set(form, state);
    const edited = event => {
      if (state.edited(event)) { dirty.add(form); show(); return; }
      dirty.delete(form);
      // While it saves, or leaves after a save, the bar is not ours to hide.
      if (saving || bar.classList.contains("is-leaving")) return;
      if (dirty.size) show(); else hide();
    };
    form.addEventListener("input", edited);
    form.addEventListener("change", edited);
    new MutationObserver(records => { if (fieldsMoved(records)) edited(null); }).observe(form, { childList: true, subtree: true });
    // A form just made can be saved as it is.
    if (form.matches("[data-fe-savebar-force]")) { state.force(); edited(null); }
  }
  /** Forms put in later, such as a mega menu's blocks. */
  function trackNew(records) {
    for (const n of records.flatMap(r => [...r.addedNodes])) {
      if (n.nodeType !== 1) continue;
      if (n.tagName === "FORM") track(n);
      n.querySelectorAll("form").forEach(track);
    }
  }

  // ———— Saving ————

  const filesOf = forms => forms.flatMap(f => [...f.querySelectorAll("input[type=file]")]).map(i => [i, i.files[0]]);
  async function post(form) {
    const answer = await fetch(form.action || location.href, { method: "POST", credentials: "same-origin", body: new FormData(form) });
    if (!answer.ok) throw new Error(`save failed: ${answer.status}`);
  }
  /** A dialog or the page builder that is open stays in front. */
  const staysOpen = forms => forms.every(f => f.closest(".modal")) ||
    Boolean(document.querySelector(".modal.open")) || document.body.classList.contains("pb-on");
  function reload() {
    reloading = true;
    location.reload();
  }
  function begin() {
    saving = true;
    label = btn.textContent;
    btn.disabled = true;
    btn.textContent = "Saving…";
    dirty.clear(); // from here on: what is edited while this saves
  }
  async function save() {
    if (!dirty.size) { bar.hidden = true; return; }
    const forms = [...dirty], files = filesOf(forms);
    const takeBack = forms.map(f => states.get(f).sending());
    begin();
    try {
      for (const form of forms) await post(form);
    } catch {
      saving = false;
      takeBack.forEach(back => back());
      forms.forEach(f => dirty.add(f));
      rest();
      msg.textContent = "Save failed — try again";
      return;
    }
    saving = false;
    if (!dirty.size) { leave(window.tspLeaving || staysOpen(forms) ? hide : reload); return; }
    // Edited meanwhile: the page stays, without the files that are now sent.
    files.forEach(([input, file]) => { if (file && input.files[0] === file) input.value = ""; });
    rest();
    show();
  }

  if (bar && main) {
    document.body.classList.add("has-fe-save-bar");
    main.querySelectorAll("form").forEach(track);
    new MutationObserver(trackNew).observe(main, { childList: true, subtree: true });
    btn.addEventListener("click", save);
  }
}

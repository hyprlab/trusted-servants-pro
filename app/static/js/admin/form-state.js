// SPDX-License-Identifier: AGPL-3.0-or-later
// Says whether a form differs from what was saved, so a yellow save bar can
// leave again once its last edit is undone (save-bar.js, settings-dialog.js,
// content_editor.js, users/_save_bar_script.html).
//
// It compares the fields that would be posted. Some editors keep what is
// typed to themselves until it is saved (a page's blocks, a meeting's queued
// changes): an edit that shows in no field of the form is one of those, and
// from then on the form counts as edited until it is saved.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
"use strict";
{
  const BUTTONS = ["submit", "button", "reset", "image"];

  const posted = field => field.name && !BUTTONS.includes(field.type) && !field.matches(":disabled") &&
    !field.closest("[data-editor-ignore]") && (!["checkbox", "radio"].includes(field.type) || field.checked);
  function valueOf(field) {
    if (field.type === "file") return [...field.files].map(f => [f.name, f.size, f.lastModified]);
    if (field.type === "select-multiple") return [...field.selectedOptions].map(o => o.value);
    return field.value;
  }
  const tracked = new WeakSet();
  const stateOf = form => JSON.stringify([...form.elements].filter(posted).map(f => [f.name, valueOf(f)]));

  /** Follows one form. Its fields as they are now, or when someone first
      touches it (scripts may still fill it in until then), count as saved. */
  function trackForm(form) {
    tracked.add(form);
    let saved = stateOf(form), last = saved, unseen = false, seenIn = null;
    const settle = () => { saved = last = stateOf(form); unseen = false; };
    const TOUCH = ["pointerdown", "keydown", "focusin"];
    const touch = () => {
      TOUCH.forEach(kind => form.removeEventListener(kind, touch, true));
      if (last === saved && !unseen) settle();
    };
    TOUCH.forEach(kind => form.addEventListener(kind, touch, true));
    const differs = () => unseen || stateOf(form) !== saved;
    return {
      differs,
      /** After an edit: its event, or nothing when fields came or went.
          Says whether the form differs now. */
      edited(event) {
        const now = stateOf(form), field = event?.target;
        const own = field?.form === form && Boolean(field.name);
        // A change event repeats the input event before it.
        const repeats = event?.type === "change" && field === seenIn;
        if (now === last && !own && !repeats) unseen = true;
        if (!repeats) seenIn = now === last ? null : field;
        last = now;
        return unseen || now !== saved;
      },
      /** What is there now is being sent: later edits are compared with that.
          Returns what to call when it couldn't be saved. */
      sending() {
        const before = saved, wasUnseen = unseen;
        settle();
        return () => { saved = before; unseen ||= wasUnseen; };
      },
      /** What is there now is what was saved. */
      settle,
      /** Never the same as what was saved, whatever its fields say. */
      force() { unseen = true; },
    };
  }
  Object.assign(window.tspAdmin, { trackForm, isTracked: form => tracked.has(form) });
}

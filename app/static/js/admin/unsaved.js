// SPDX-License-Identifier: AGPL-3.0-or-later
// Says whether an open side pane or dialog has edits that aren't saved, for
// the questions before a reload (update-banner.js) and before leaving
// (leaving.js). Its fields are noted when
// someone first touches it, after it was filled in, and compared when asked.
// Settings itself has a save bar for that; the dialogs in it count.
// Part of the admin script; base.html loads the admin/ files in order (_admin_scripts.html).
"use strict";
{
  const DIALOG = ".modal.open:not(#settings-modal)";
  const FIELDS = "input:not([type=search], [type=submit], [type=button]), select, textarea";
  const asFilled = new WeakMap();

  const stateOf = field => (field.type === "file" ? field.files.length : [field.value, field.checked]);
  const fieldsOf = dialog => JSON.stringify([...dialog.querySelectorAll(FIELDS)].map(stateOf));

  /** Once it closes there is nothing left to lose. */
  const closing = new MutationObserver(records => {
    for (const { target } of records) if (!target.classList.contains("open")) asFilled.delete(target);
  });
  function touch(e) {
    const dialog = e.isTrusted && e.target.closest?.(DIALOG);
    if (!dialog || asFilled.has(dialog)) return;
    asFilled.set(dialog, fieldsOf(dialog));
    closing.observe(dialog, { attributes: true, attributeFilter: ["class"] });
  }
  // beforeinput is for dictation, which has neither of the others.
  for (const kind of ["pointerdown", "keydown", "beforeinput"]) document.addEventListener(kind, touch, true);

  /** Also asks the pages in frames: a section of Settings can be one. */
  function dialogEdited() {
    const edited = dialog => asFilled.has(dialog) && asFilled.get(dialog) !== fieldsOf(dialog);
    if ([...document.querySelectorAll(DIALOG)].some(edited)) return true;
    return [...document.querySelectorAll(".modal.open iframe")].some(frame => {
      try {
        return Boolean(frame.contentWindow.tspAdmin?.dialogEdited?.());
      } catch {
        return false; // another site's page
      }
    });
  }
  window.tspAdmin.dialogEdited = dialogEdited;
}

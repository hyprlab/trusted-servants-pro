/* What on the page has changes that aren't saved: a form, or the schedule. */
import { $ } from "./dom.js";
import { offer, settled } from "./savebar.js";

let holder = null;
export const unsaved = {
  get in() { return holder; },
  set in(box) {
    holder = box;
    if (box) offer(box); else settled();
  },
};
addEventListener("beforeunload", e => { if (unsaved.in) e.preventDefault(); });

const note = (box, text) => {
  const says = $("[data-dirty]", box) ?? $(`[data-dirty="${box.id}"]`);
  if (says) says.textContent = text;
};
export function touch(box) {
  unsaved.in = box;
  note(box, "Not saved yet");
}
/** What came of saving `box`: it is stored, or why it isn't. */
export function stored(box) {
  unsaved.in = null;
  note(box, "Saved");
}
export function refused(box, why) {
  offer(box, why);
  note(box, why);
}

/** Whether what isn't saved may go. `but`: a form that is being sent. */
export async function mayLeave(but) {
  if (!unsaved.in?.isConnected || unsaved.in === but) return true;
  const message = "You have changes here that aren't saved.";
  if (window.tspConfirm) return window.tspConfirm({ title: "Leave without saving?", message, confirmLabel: "Leave" });
  return window.confirm(`${message} Leave without saving them?`);
}

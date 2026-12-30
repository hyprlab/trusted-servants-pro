/* What on the page has changes that aren't saved: forms, and the schedule. */
import { $ } from "./dom.js";
import { offer, settled } from "./savebar.js";

const boxes = new Set();
export const unsaved = {
  /** What has changes, the latest last: one form, or in TS Pro admin several. */
  all() { return [...boxes].filter(box => box.isConnected); },
  get in() { return unsaved.all().at(-1) ?? null; },
  /** `box` has changes, or with null nothing has. */
  set in(box) {
    if (box) { boxes.add(box); offer(box); } else { boxes.clear(); settled(); }
  },
  /** One of them hasn't any more. */
  drop(box, done = true) {
    boxes.delete(box);
    if (done && !unsaved.in) settled();
  },
};
// In TS Pro admin js/admin/leaving.js asks before that, and says so.
addEventListener("beforeunload", e => { if (unsaved.in && !window.tspLeaving) e.preventDefault(); });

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
  unsaved.drop(box);
  note(box, "Saved");
}
/** `box` is as it was: its changes were undone. */
export function untouched(box) {
  unsaved.drop(box);
  note(box, "");
}
export function refused(box, why) {
  offer(box, why);
  note(box, why);
}

/** Whether what isn't saved may go. `but`: a form that is being sent. */
export function mayLeave(but) {
  return unsaved.all().every(box => box === but) || window.confirm("You have changes here that aren't saved. Leave without saving them?");
}

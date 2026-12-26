/* What on the page has changes that aren't saved: a form, or the schedule. */
import { $ } from "./dom.js";

export const unsaved = { in: null };
addEventListener("beforeunload", e => { if (unsaved.in) e.preventDefault(); });

export function touch(box) {
  unsaved.in = box;
  const says = $("[data-dirty]", box) ?? $(`[data-dirty="${box.id}"]`);
  if (says) says.textContent = "Not saved yet";
}

/** Whether what isn't saved may go. `but`: a form that is being sent. */
export async function mayLeave(but) {
  if (!unsaved.in?.isConnected || unsaved.in === but) return true;
  const message = "You have changes here that aren't saved.";
  if (window.tspConfirm) return window.tspConfirm({ title: "Leave without saving?", message, confirmLabel: "Leave" });
  return window.confirm(`${message} Leave without saving them?`);
}

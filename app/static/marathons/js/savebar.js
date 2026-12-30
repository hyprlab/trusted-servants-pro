/* In TS Pro admin the yellow save bar over the sidebar's account card stands in
   for the buttons under a form (.ac-save), which are hidden there
   (35-marathon-admin.css): pressing one of its buttons presses the original.
   On the groups' own pages there is no such bar, and all of this does nothing. */
import { $, all } from "./dom.js";

const bar = $(".mxa-editor") && $("#fe-save-bar");
const says = bar && $(".fe-save-bar-msg", bar);
const FADE_MS = 280; // as long as fe-save-leave
let sending = false, fading;

const rowOf = box => $(".ac-save", box) ?? $(`[data-dirty="${box.id}"]`)?.closest(".ac-save");
const twins = () => all("button", bar);

function twin(button, i, list) {
  const label = button.textContent.trim(), on = label === "Save and continue";
  const made = Object.assign(document.createElement("button"), { type: "button", className: "btn fe-save-bar-btn", textContent: on ? "Continue" : label });
  if (on) made.title = label;
  if (i < list.length - 1) made.classList.add("fe-save-bar-btn-draft");
  made.addEventListener("click", () => button.click());
  return made;
}
function appear() {
  clearTimeout(fading);
  bar.classList.remove("is-leaving");
  bar.hidden = false;
}

/** `box` has changes: show the bar, with the buttons that go with it. */
export function offer(box, text = "Unsaved changes") {
  const row = bar && rowOf(box);
  if (!row) return;
  sending = false;
  bar.classList.add("mxa-bar");
  const focused = twins().indexOf(document.activeElement);
  bar.replaceChildren(says, ...all("button:not([hidden])", row).map(twin));
  twins()[focused]?.focus();
  says.textContent = text;
  appear();
}
/** What was changed is on its way: nothing to press until the answer. */
export function saving() {
  if (!bar) return;
  sending = true;
  says.textContent = "Saving…";
  twins().forEach(button => { button.disabled = true; });
  appear();
}
/** Nothing is left to save. */
export function settled() {
  if (!bar || bar.hidden) return;
  if (sending) says.textContent = "Saved";
  sending = false;
  bar.classList.add("is-leaving");
  clearTimeout(fading);
  fading = setTimeout(() => { bar.hidden = true; }, FADE_MS);
}
// Back brings the page as it was left, on its way to being saved.
addEventListener("pageshow", e => { if (e.persisted && sending) settled(); });

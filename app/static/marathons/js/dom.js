/* Small helpers the Marathon website's scripts share. */
export const $ = (sel, root = document) => root.querySelector(sel);
export const all = (sel, root = document) => Array.from(root.querySelectorAll(sel));

let toastTimer;
/** Say something small at the bottom of the page for a moment: in TS Pro
    admin, the way its other screens do. */
export function say(text) {
  if (window.tspShowToast) return window.tspShowToast(text);
  const box = $("[data-mx-toast]");
  box.textContent = text;
  box.classList.add("is-on");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => box.classList.remove("is-on"), 2200);
}

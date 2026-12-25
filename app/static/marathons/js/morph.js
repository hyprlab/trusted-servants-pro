/* Bring part of a page up to date without replacing it: what is already there
   stays, so it keeps its focus and can move to its new state. Elements with a
   data-key come and go by growing and shrinking. */
import { all } from "./dom.js";

const KEPT = new Set(["aria-expanded"]); // what the visitor opened stays open
const LESS = matchMedia("(prefers-reduced-motion: reduce)");
const leaving = new WeakSet();

function grow(el, back) {
  if (LESS.matches || !el.offsetWidth) return Promise.resolve();
  const { width, paddingLeft, paddingRight } = getComputedStyle(el);
  const full = { width, paddingLeft, paddingRight, marginRight: 0, opacity: 1 };
  const none = { width: 0, paddingLeft: 0, paddingRight: 0, marginRight: "-8px", opacity: 0 };
  el.style.overflow = "hidden";
  const move = el.animate(back ? [full, none] : [none, full], { duration: 320, easing: "cubic-bezier(.3, .8, .3, 1)" });
  return move.finished.catch(() => {}).then(() => { el.style.overflow = ""; });
}
function leave(node) {
  if (!node.dataset?.key) return node.remove();
  leaving.add(node);
  node.classList.add("is-leaving");
  grow(node, true).then(() => node.remove());
}

function syncAttributes(now, next) {
  for (const { name, value } of next.attributes) {
    if (!KEPT.has(name) && now.getAttribute(name) !== value) now.setAttribute(name, value);
  }
  for (const { name } of [...now.attributes]) {
    if (!KEPT.has(name) && !next.hasAttribute(name)) now.removeAttribute(name);
  }
}
function syncValue(now, next) {
  if (["checkbox", "radio"].includes(now.type)) now.checked = next.checked;
  else if (now !== document.activeElement) now.value = next.value;
}

function syncElement(now, next) {
  // A segmented control carries its sliding shape: only the choice changes.
  if (now.matches(".mx-seg")) {
    const wanted = all("input", next);
    all("input", now).forEach((input, i) => { input.checked = wanted[i].checked; });
    now.dispatchEvent(new Event("change"));
    return;
  }
  syncAttributes(now, next);
  morph(now, next);
  if (now.matches("input, select")) syncValue(now, next);
}

/** Make the children of `now` like those of `next`. */
export function morph(now, next) {
  const left = new Set([...now.childNodes].filter(n => !leaving.has(n)));
  let last = null;
  for (const node of [...next.childNodes]) {
    let match = [...left].find(n => n.nodeName === node.nodeName && n.dataset?.key === node.dataset?.key);
    if (match) {
      left.delete(match);
      if (match.nodeType === Node.ELEMENT_NODE) syncElement(match, node);
      else match.data = node.data;
    } else {
      match = node;
      if (last) last.after(node); else now.prepend(node);
      if (node.dataset?.key) grow(node);
    }
    last = match;
  }
  left.forEach(leave);
}

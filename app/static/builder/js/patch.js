/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Puts new HTML of an element on the page by changing only what differs.

   `was` and `now` are the element as the server drew it before and after;
   `live` is what stands on the page, which scripts may have changed since.
   Where the page no longer matches `was`, or where a script would have to
   start again, nothing is touched and the caller replaces the element. */

// Attributes that take effect when changed, with no script to run again.
const PLAIN_ATTR = /^(class|style|href|src|srcset|sizes|alt|title|width|height|id|target|rel|role|aria-[\w-]+)$/;
const NEEDS_SCRIPT = /^(SCRIPT|STYLE|CANVAS|VIDEO|AUDIO|IFRAME|FORM)$/;

const tokens = (el) => new Set((el.getAttribute("class") || "").split(/\s+/).filter(Boolean));
const isElement = (n) => n.nodeType === 1;

function sameKind(a, b) {
  return a.nodeType === b.nodeType && a.nodeName === b.nodeName;
}

/* Text and markup a script has no part in. */
function isPlain(node) {
  if (!isElement(node)) return true;
  const inside = [node, ...node.querySelectorAll("*")];
  return inside.every((el) => !NEEDS_SCRIPT.test(el.nodeName) && ![...el.attributes].some((a) => a.name.startsWith("data-")));
}

function planClass(live, was, now, steps) {
  const [before, after] = [tokens(was), tokens(now)];
  steps.push(() => {
    // Classes a script added stay.
    for (const c of before) if (!after.has(c)) live.classList.remove(c);
    for (const c of after) if (!before.has(c)) live.classList.add(c);
  });
}

function planAttributes(live, was, now, steps) {
  const names = new Set([...was.attributes, ...now.attributes].map((a) => a.name));
  for (const name of names) {
    const value = now.getAttribute(name);
    if (value === was.getAttribute(name)) continue;
    if (!PLAIN_ATTR.test(name)) return false;
    if (name === "class") planClass(live, was, now, steps);
    else steps.push(() => (value === null ? live.removeAttribute(name) : live.setAttribute(name, value)));
  }
  return true;
}

function planText(live, was, now, steps) {
  if (live.data !== was.data) return false;
  steps.push(() => { live.data = now.data; });
  return true;
}

function planChildren(live, was, now, steps) {
  const [on, before, after] = [live, was, now].map((n) => [...n.childNodes]);
  if (on.length !== before.length) return false;
  if (before.length !== after.length) {
    // Something was added or taken out, such as a paragraph.
    if (![...on, ...before, ...after].every(isPlain)) return false;
    steps.push(() => live.replaceChildren(...after.map((n) => live.ownerDocument.importNode(n, true))));
    return true;
  }
  return on.every((child, i) => plan(child, before[i], after[i], steps));
}

function plan(live, was, now, steps) {
  if (!sameKind(live, was)) return false;
  if (was.isEqualNode(now)) return true;
  if (!sameKind(was, now)) {
    if (![live, was, now].every(isPlain)) return false;
    steps.push(() => live.replaceWith(live.ownerDocument.importNode(now, true)));
    return true;
  }
  if (!isElement(live)) return planText(live, was, now, steps);
  if (NEEDS_SCRIPT.test(live.nodeName)) return false;
  return planAttributes(live, was, now, steps) && planChildren(live, was, now, steps);
}

/* The one element in a piece of HTML, or null. */
function only(html) {
  const t = document.createElement("template");
  t.innerHTML = html.trim();
  return t.content.childNodes.length === 1 && isElement(t.content.firstChild) ? t.content.firstChild : null;
}

/* True when `live` now shows `now`; false when it is as it was. */
export function patch(live, was, now) {
  const [before, after] = [only(was), only(now)];
  const steps = [];
  if (!before || !after || !plan(live, before, after, steps)) return false;
  steps.forEach((step) => step());
  return true;
}

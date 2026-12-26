/* The day's timeline above a schedule: under the mouse, a meeting's details
   show at once in a popover that points at it, taken from its row below. */
import { $, all } from "./dom.js";

const GAP = 12; // from the timeline to the popover, its arrow in between
const CORNER = 18; // the arrow stays this far from the popover's ends

function part(tag, name, ...inside) {
  const el = document.createElement(tag);
  el.className = name;
  el.append(...inside);
  return el;
}

function fill(card, link, row) {
  const live = row.matches(".is-now") && part("span", "mx-badge mx-badge--live", part("i", ""), "On now");
  card.replaceChildren(
    part("p", "mx-peek-time", link.dataset.span, ...(live ? [live] : [])),
    part("b", "", $("h4", row).firstChild.textContent.trim()),
    ...all(".mx-mt-meta, .mx-mt-note", row).filter(p => p.textContent.trim()).map(p => p.cloneNode(true)),
  );
}

/** Over the meeting, or under it when the site's header is in the way. */
function place(card, link, strip) {
  const middle = link.offsetLeft + link.offsetWidth / 2;
  const left = Math.max(0, Math.min(middle - card.offsetWidth / 2, strip.clientWidth - card.offsetWidth));
  const head = $(".mx-header")?.getBoundingClientRect().bottom || 0;
  const below = strip.getBoundingClientRect().top - card.offsetHeight - GAP < head + 4;
  card.classList.toggle("is-below", below);
  card.style.setProperty("--x", `${left}px`);
  card.style.setProperty("--tip", `${Math.max(CORNER, Math.min(middle - left, card.offsetWidth - CORNER))}px`);
}

function peekOn(strip, box) {
  const card = part("div", "mx-pop mx-peek");
  strip.append(card);
  const hide = () => card.classList.remove("is-on");
  // The browser's own tooltip is for where there are no scripts.
  all("a", strip).forEach(link => link.removeAttribute("title"));
  strip.addEventListener("pointerover", e => {
    const link = e.target.closest("a");
    const row = link && $(link.hash, box);
    if (!row || e.pointerType === "touch") return hide();
    fill(card, link, row);
    place(card, link, strip);
    // It opens in place, and only then glides from one meeting to the next.
    void card.offsetWidth;
    card.classList.add("is-on");
  });
  strip.addEventListener("pointerleave", hide);
  strip.addEventListener("click", hide);
}

export const peek = box => all(".mx-strip", box).forEach(strip => peekOn(strip, box));

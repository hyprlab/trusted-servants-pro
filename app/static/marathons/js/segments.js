/* Segmented controls and the days of a schedule: the shape behind the chosen
   part slides to the next one. Whatever chooses a part only has to mark it. */
import { all } from "./dom.js";

const CHOSEN = ':is([aria-current], [aria-selected="true"], label:has(> input:checked))';
const TIME = 560;
const LESS = matchMedia("(prefers-reduced-motion: reduce)");
// The last slide of each control, by its label: results that are swapped in
// bring a new copy of the control, which carries on where the old one was.
const slides = new Map();

function spot(nav) {
  const on = nav.querySelector(`:scope > ${CHOSEN}`);
  if (!on?.offsetWidth) return null;
  return { transform: `translate(${on.offsetLeft}px, ${on.offsetTop}px)`, width: `${on.offsetWidth}px`, height: `${on.offsetHeight}px` };
}
const same = (a, b) => a.transform === b.transform && a.width === b.width;

function run(thumb, slide) {
  if (LESS.matches) return;
  thumb.getAnimations().forEach(a => a.cancel());
  const move = thumb.animate([slide.from, slide.to], { duration: TIME, easing: "cubic-bezier(.3, 1.12, .32, 1)" });
  move.currentTime = performance.now() - slide.at;
}

/** Where the shape is now: on its way, at rest, or where the old copy left it. */
function here(thumb, last) {
  if (!thumb.style.width) return last?.to;
  const { transform, width, height } = getComputedStyle(thumb);
  return { transform, width, height };
}
const underway = slide => performance.now() - slide.at < TIME;

function place(nav, thumb, animate) {
  const name = nav.getAttribute("aria-label");
  const to = spot(nav);
  thumb.hidden = !to;
  if (!to) return;
  let slide = slides.get(name);
  if (!slide || !same(slide.to, to)) {
    const from = animate && here(thumb, slide);
    slide = from ? { from, to, at: performance.now() } : { from: to, to, at: -TIME };
    slides.set(name, slide);
    if (from) run(thumb, slide);
  } else if (animate && underway(slide) && !thumb.getAnimations().length) run(thumb, slide);
  Object.assign(thumb.style, to);
}

function setup(nav) {
  if (nav.classList.contains("has-thumb")) return;
  const thumb = document.createElement("span");
  thumb.className = "mx-thumb";
  thumb.setAttribute("aria-hidden", "true");
  nav.append(thumb);
  nav.classList.add("has-thumb");
  place(nav, thumb, true);
  new MutationObserver(() => place(nav, thumb, true))
    .observe(nav, { attributes: true, attributeFilter: ["aria-current", "aria-selected"], subtree: true });
  nav.addEventListener("change", () => place(nav, thumb, true));
  // A link is marked at once; the page it asks for follows.
  nav.addEventListener("click", e => {
    const link = e.target.closest("a");
    if (!link || e.metaKey || e.ctrlKey || e.shiftKey) return;
    all("[aria-current]", nav).forEach(a => a.removeAttribute("aria-current"));
    link.setAttribute("aria-current", "true");
  });
  const sizes = new ResizeObserver(() => place(nav, thumb, false));
  [nav, ...nav.children].forEach(el => { if (el !== thumb) sizes.observe(el); });
}

export function startSegments(root) {
  all(".mx-seg, .mx-days", root).forEach(setup);
}

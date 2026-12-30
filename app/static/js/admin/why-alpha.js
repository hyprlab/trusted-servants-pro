// SPDX-License-Identifier: AGPL-3.0-or-later
/* "Why alpha?" (templates/_site_part_builder.html): places its popover beside
   the link, where there is room, with the triangle pointing at the link. */
"use strict";
{
  const EDGE = 12;   // the least space to the window's edge, px
  const GAP = 14;    // from the link to the popover, the triangle between them
  const CORNER = 18; // how near a corner the triangle may sit

  const clamp = (v, low, high) => Math.max(low, Math.min(v, high));

  const sideFor = (link, w, wide) => {
    const y = link.top + link.height / 2, reach = EDGE + CORNER;
    // At the window's top or bottom edge the triangle couldn't reach the link.
    if (y < reach || y > innerHeight - reach) return innerHeight - link.bottom >= link.top ? "below" : "above";
    if (link.right + GAP + w + EDGE <= wide) return "right";
    if (link.left - GAP - w >= EDGE) return "left";
    return innerHeight - link.bottom >= link.top ? "below" : "above";
  };

  const place = (pop) => {
    const link = document.querySelector(`[popovertarget="${pop.id}"]`).getBoundingClientRect();
    const wide = document.documentElement.clientWidth, w = pop.offsetWidth;
    const side = sideFor(link, w, wide), beside = side === "right" || side === "left";
    const room = { below: innerHeight - link.bottom, above: link.top }[side];
    pop.style.setProperty("--room", (beside ? innerHeight - 2 * EDGE : room - GAP - EDGE) - 2 + "px");
    const h = pop.offsetHeight, x = link.left + link.width / 2, y = link.top + link.height / 2;
    const left = { right: link.right + GAP, left: link.left - GAP - w }[side] ?? clamp(x - w / 2, EDGE, wide - EDGE - w);
    const top = { below: link.bottom + GAP, above: link.top - GAP - h }[side] ?? clamp(y - h / 2, EDGE, innerHeight - EDGE - h);
    pop.style.left = left + "px";
    pop.style.top = top + "px";
    pop.style.setProperty("--at", (beside ? clamp(y - top, CORNER, h - CORNER) : clamp(x - left, CORNER, w - CORNER)) + "px");
    pop.dataset.side = side;
  };

  const replace = (e) => {
    const pop = document.querySelector(".pb-why-pop:popover-open");
    if (pop && !(e.target instanceof Node && pop.contains(e.target))) place(pop);
  };

  // `toggle` doesn't bubble, so it is caught on the way down.
  document.addEventListener("toggle", (e) => {
    if (!e.target.matches?.(".pb-why-pop")) return;
    if (e.newState === "open") place(e.target);
    else delete e.target.dataset.side;
  }, true);
  addEventListener("scroll", replace, true);
  addEventListener("resize", replace);
}

// SPDX-License-Identifier: AGPL-3.0-or-later
/* The info icons beside labels and headings (templates/_help_chip.html).
   Pointing at one with a mouse shows its help until the pointer leaves
   the icon and the help; a click or a tap keeps it open until the next
   one, or Escape. */
"use strict";
{
  const EDGE = 8;       // the least space to the window's edge, px
  let pinned = false;   // opened by a click, so leaving it doesn't close it
  let leaving = 0;

  const openWrap = () => document.querySelector(".heading-help.open");
  // Not innerWidth: on a phone an overflowing tooltip widens that.
  const pageWidth = () => document.documentElement.clientWidth;
  const floating = () => document.querySelector(".help-tooltip.is-floating");

  // A tooltip that a scrolling or clipping box would cut off (a list
  // page's sidebar, a card) floats instead: moved to <body>, fixed beside
  // its button, and put back when it closes. Scrolling closes it, since
  // it no longer moves with the page.
  const clipsTip = (tip) => {
    const r = tip.getBoundingClientRect();
    for (let el = tip.parentElement; el && el !== document.body; el = el.parentElement) {
      const cs = getComputedStyle(el);
      if (cs.overflowX === "visible" && cs.overflowY === "visible") continue;
      const b = el.getBoundingClientRect();
      if (r.left < b.left - 1 || r.right > b.right + 1 || r.top < b.top - 1 || r.bottom > b.bottom + 1) return true;
    }
    return false;
  };

  const floatTip = (wrap, tip) => {
    const btnR = wrap.querySelector(".help-btn").getBoundingClientRect();
    tip._home = wrap;
    tip.classList.add("is-floating");
    document.body.appendChild(tip);
    const w = tip.offsetWidth, h = tip.offsetHeight;
    const left = Math.max(EDGE, Math.min(btnR.left, pageWidth() - EDGE - w));
    let top = btnR.bottom + 6;
    if (top + h > window.innerHeight - EDGE && btnR.top - 6 - h >= EDGE) top = btnR.top - 6 - h;
    tip.style.left = Math.round(left) + "px";
    tip.style.top = Math.round(top) + "px";
  };

  const closeTips = () => {
    clearTimeout(leaving);
    document.querySelectorAll(".help-tooltip.is-floating").forEach((tip) => {
      tip.classList.remove("is-floating");
      tip.style.left = tip.style.top = "";
      if (tip._home && tip._home.isConnected) tip._home.appendChild(tip); else tip.remove();
    });
    document.querySelectorAll(".heading-help.open").forEach((el) => el.classList.remove("open"));
  };

  // Inline field chips sit wherever their label does, including the
  // right-hand column of a two-up row and, on a phone, a spot where a
  // 360px panel can't fit on either side of the anchor. So nudge rather
  // than flip: measure once opened, then slide the panel back inside the
  // viewport. Right edge first, left second, so a tooltip wider than the
  // gap lands flush left rather than half off-screen.
  const openTip = (wrap) => {
    closeTips();
    wrap.classList.add("open");
    const tip = wrap.querySelector(".help-tooltip");
    if (!tip) return;
    tip.style.transform = "";
    const r = tip.getBoundingClientRect();
    let shift = Math.min(0, pageWidth() - EDGE - r.right);
    if (r.left + shift < EDGE) shift = EDGE - r.left;
    if (shift) tip.style.transform = "translateX(" + Math.round(shift) + "px)";
    if (clipsTip(tip)) { tip.style.transform = ""; floatTip(wrap, tip); }
  };

  // The icon a spot on the page belongs to: its button, or its open help.
  const wrapAt = (target) => {
    const tip = target.closest(".help-tooltip");
    if (tip) return tip.classList.contains("is-floating") ? tip._home : tip.closest(".heading-help");
    const btn = target.closest(".help-btn");
    return btn && btn.closest(".heading-help");
  };

  document.addEventListener("pointerover", (e) => {
    if (e.pointerType !== "mouse" || e.buttons || !e.target.closest) return;
    const wrap = wrapAt(e.target), open = openWrap();
    clearTimeout(leaving);
    if (wrap && wrap !== open) { openTip(wrap); pinned = false; }
    // A moment's grace, to cross the gap between the icon and its help.
    else if (!wrap && open && !pinned) leaving = setTimeout(closeTips, 150);
  });

  document.addEventListener("click", (e) => {
    const btn = e.target.closest(".help-btn");
    if (!btn) {
      if (!e.target.closest(".help-tooltip")) closeTips();
      return;
    }
    const wrap = btn.closest(".heading-help");
    if (wrap === openWrap() && pinned) closeTips();
    else {
      if (wrap !== openWrap()) openTip(wrap);
      pinned = true;
    }
    // Chips live inside <label> and <summary> elements; without this
    // the click would also focus the field or collapse the section.
    e.preventDefault();
    e.stopPropagation();
  });

  window.addEventListener("scroll", () => { if (floating()) closeTips(); }, true);
  window.addEventListener("resize", () => { if (floating()) closeTips(); });

  // Capture phase, so Escape with a tooltip open closes only the
  // tooltip and not the modal or drawer the chip sits in.
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || !openWrap()) return;
    closeTips();
    e.stopPropagation();
  }, true);
}

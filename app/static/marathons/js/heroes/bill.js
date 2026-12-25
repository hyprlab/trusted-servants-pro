/* Playbill: a stage light follows the mouse and turns the words it falls on
   to the other ink, over a row of blocks that rise and fall. */
import { clamp, ease, near, stage } from "./stage.js";

/** The words a second time, in the light's colors: shown only inside it,
    where the first copy is cut away. */
function inLight(el) {
  const copy = document.createElement("span");
  copy.className = "mx-lit";
  copy.setAttribute("aria-hidden", "true");
  copy.append(...[...el.childNodes].map(n => n.cloneNode(true)));
  const words = document.createElement("span");
  words.className = "mx-unlit";
  words.append(...el.childNodes);
  el.dataset.mxLit = "";
  el.append(words, copy);
  let home = { x: 0, y: 0 };
  return {
    size(hero) {
      const box = el.getBoundingClientRect(), whole = hero.getBoundingClientRect();
      home = { x: box.left - whole.left, y: box.top - whole.top };
    },
    light(x, y, r) {
      const at = `${(x - home.x).toFixed(1)}px ${(y - home.y).toFixed(1)}px`;
      copy.style.clipPath = `circle(${r.toFixed(1)}px at ${at})`;
      words.style.maskImage = `radial-gradient(circle at ${at}, transparent ${(r - .5).toFixed(1)}px, #000 ${(r + .5).toFixed(1)}px)`;
    },
  };
}

function risers(nav) {
  const blocks = nav ? [...nav.children].map(el => ({ el, up: 0, x: 0, w: 1 })) : [];
  let inRow = true;
  return {
    size() {
      blocks.forEach(b => Object.assign(b, { x: b.el.offsetLeft + b.el.offsetWidth / 2, w: b.el.offsetWidth }));
      inRow = new Set(blocks.map(b => b.el.offsetTop)).size < 2;
      if (!inRow) blocks.forEach(b => { b.el.style.translate = ""; });
    },
    move(time, dt, p, height) {
      if (!inRow) return;
      const low = clamp((p.y / height - .35) * 1.8, .25, 1);
      blocks.forEach((b, i) => {
        const wave = 11 + 11 * Math.sin(time * 1.25 - i * .75);
        b.up = ease(b.up, wave + near(b.x - p.x, b.w * 1.05) * 62 * low * p.on, 9, dt);
        b.el.style.translate = `0 ${-b.up.toFixed(1)}px`;
      });
    },
  };
}

export default function bill(hero) {
  const disc = Object.assign(document.createElement("i"), { className: "mx-light" });
  disc.setAttribute("aria-hidden", "true");
  hero.prepend(disc);
  const words = [...hero.querySelectorAll(".mx-eyebrow, .mx-hero-title, .mx-bill-foot .mx-lead")].map(inLight);
  const row = risers(hero.querySelector(".mx-bill-blocks"));
  const view = { w: 0, h: 0 }, spot = { x: null, y: 0, r: 0 };

  stage(hero, {
    size(w, h) {
      Object.assign(view, { w, h });
      words.forEach(el => el.size(hero));
      row.size();
    },
    frame(time, dt, p) {
      const full = clamp(view.w * .115, 78, 190);
      const want = p.over ? p : { x: view.w * (.52 + .36 * Math.sin(time * .42)), y: view.h * (.42 + .2 * Math.sin(time * .67)) };
      const quick = p.over ? 11 : 1.6;
      spot.x = spot.x === null ? want.x : ease(spot.x, want.x, quick, dt);
      spot.y = ease(spot.y || want.y, want.y, quick, dt);
      // It swells while the mouse is moving fast.
      spot.r = ease(spot.r, full * (1 + clamp(Math.hypot(p.vx, p.vy) / 5200, 0, .4)), 6, dt);
      disc.style.transform = `translate(${spot.x.toFixed(1)}px, ${spot.y.toFixed(1)}px) scale(${(spot.r / 100).toFixed(3)})`;
      words.forEach(el => el.light(spot.x, spot.y, spot.r));
      row.move(time, dt, p, view.h);
    },
  });
}

/* Noticeboard: the flyers hang on their pins. The mouse is a draft that sets
   them swinging, and one can be taken by its corner and let go. */
import { clamp, near, stage } from "./stage.js";

const TURN = Math.PI * 2;
/** The nearest way around from one angle to another. */
const between = a => ((a % TURN) + TURN * 1.5) % TURN - Math.PI;

function flyer(el, i) {
  const tilt = parseFloat(getComputedStyle(el).getPropertyValue("--r")) * Math.PI / 180 || 0;
  const pin = { x: 0, y: 0 }, tall = { is: 1 };
  let angle = tilt, speed = 0, held = null, bend = 0, lift = 0;
  return {
    el,
    size() {
      Object.assign(pin, { x: el.offsetLeft + el.offsetWidth / 2, y: el.offsetTop + 16 });
      tall.is = el.offsetHeight;
    },
    hold(p) { held = angle - Math.atan2(p.y - pin.y, p.x - pin.x); },
    drop() { held = null; },
    get held() { return held !== null; },
    swing(time, dt, p) {
      const before = speed;
      if (held !== null) {
        const want = between(held + Math.atan2(p.y - pin.y, p.x - pin.x));
        speed += (between(want - angle) * 260 - speed * 24) * dt;
      } else {
        // The draft pushes across the sheet, most at its foot.
        const middle = { x: pin.x - Math.sin(angle) * tall.is * .55, y: pin.y + Math.cos(angle) * tall.is * .55 };
        const reach = near(Math.hypot(middle.x - p.x, middle.y - p.y), 170) * p.on;
        const draft = clamp((-p.vx * Math.cos(angle) - p.vy * Math.sin(angle)) / 190, -9, 9) * reach;
        const breeze = .05 * Math.sin(time * .9 + i * 1.7) + .03 * Math.sin(time * 2.3 + i);
        speed += (-Math.sin(angle - tilt - breeze) * 24 - speed * 1.5 + draft * 5) * dt;
      }
      angle = clamp(angle + speed * dt, -2.6, 2.6);
      // A sheet that is being moved lifts off the wall and bows.
      bend += (clamp(Math.abs(speed) * 9 + Math.abs(speed - before) * 14, 0, 26) - bend) * Math.min(1, dt * 7);
      el.style.transform = `rotate(${angle.toFixed(4)}rad) rotateX(${bend.toFixed(2)}deg)`;
      // Its shadow has to be drawn anew, so it changes in steps.
      if (Math.abs(bend / 26 - lift) > .12) {
        lift = bend / 26;
        el.style.setProperty("--lift", lift.toFixed(2));
      }
    },
  };
}

/** Taking a flyer by hand. One that was moved doesn't open its page. */
function hands(hero, flyers) {
  let from = null, taken = null, moved = false;
  const at = e => {
    const box = hero.getBoundingClientRect();
    return { x: e.clientX - box.left, y: e.clientY - box.top };
  };
  hero.addEventListener("pointerdown", e => {
    if (e.pointerType !== "mouse" || e.button) return;
    taken = flyers.find(f => f.el.contains(e.target)) || null;
    moved = false;
    from = at(e);
    taken?.hold(from);
  });
  hero.addEventListener("pointermove", e => {
    if (taken && Math.hypot(at(e).x - from.x, at(e).y - from.y) > 6) moved = true;
  }, { passive: true });
  addEventListener("pointerup", () => { taken?.drop(); taken = null; });
  hero.addEventListener("click", e => { if (moved) { e.preventDefault(); moved = false; } }, true);
}

export default function wall(hero) {
  const flyers = [...hero.querySelectorAll(".mx-flyer")].map(flyer);
  hands(hero, flyers);
  stage(hero, {
    size() { flyers.forEach(f => f.size()); },
    frame(time, dt, p) {
      flyers.forEach(f => {
        if (f.held && !p.over) f.drop();
        f.swing(time, dt, p);
      });
    },
  });
}

/* Lights On: moving the mouse across the street moves the sun, and with it the
   hour. The windows with a meeting at that hour glow, and each building says
   which marathon it is. Left alone, the day passes by itself. */
import { clamp, ease, pointer, stage } from "./stage.js";

const hourName = h => `${h % 12 || 12} ${h < 12 ? "AM" : "PM"}`;
/** How dark it is, 0 at noon to 1 at midnight. */
const night = hour => .5 + .5 * Math.cos(hour / 24 * Math.PI * 2);

function house(el) {
  const panes = [...el.querySelectorAll(".mx-pane")];
  const { name, url } = el.dataset, own = getComputedStyle(el);
  let up = 0, box = null;
  return {
    panes,
    size(hero) {
      const r = el.getBoundingClientRect();
      box = { left: r.left - hero.left, right: r.right - hero.left, top: r.top - hero.top };
    },
    thing: url ? { name, url, color: own.getPropertyValue("--c"), ink: own.getPropertyValue("--ci") } : null,
    under: p => box && p.x > box.left && p.x < box.right && p.y > box.top,
    /** It stands up a little under the mouse, and its neighbors with it. */
    rise(p, dt) {
      const middle = (box.left + box.right) / 2, wide = box.right - box.left;
      const close = Math.exp(-(((p.x - middle) / wide) ** 2) * 1.5);
      up = ease(up, close * 17 * p.on, 7, dt);
      el.style.transform = `translateY(${(-up).toFixed(1)}px)`;
    },
  };
}

function clock(hero, houses) {
  const says = hero.querySelector(".mx-street-says"), name = hero.querySelector(".mx-sun b");
  const whole = says?.innerHTML;
  let shown = -1, telling = false;
  function lights(hour) {
    for (const h of houses) h.panes.forEach(pane => pane.classList.toggle("is-hour", pane.dataset.hour === String(hour)));
    name.textContent = hourName(hour);
  }
  function tell(hour) {
    const n = houses.filter(h => h.panes[hour].classList.contains("is-on")).length;
    const count = Object.assign(document.createElement("b"), { textContent: n || "No" });
    says.replaceChildren(count, ` marathon${n === 1 ? " has" : "s have"} a meeting at ${hourName(hour)}`);
  }
  return (at, over) => {
    const hour = Math.floor(at) % 24;
    if (hour === shown && over === telling) return;
    if (hour !== shown) lights(hour);
    if (says && over) tell(hour); else if (says) says.innerHTML = whole;
    shown = hour;
    telling = over;
  };
}

export default function street(hero) {
  const houses = [...hero.querySelectorAll(".mx-building")].map(house);
  const far = [...hero.querySelectorAll(".mx-far")], sun = hero.querySelector(".mx-sun");
  const say = pointer(hero), tell = clock(hero, houses);
  const view = { w: 0, h: 0, from: 0, to: 0 };
  let hour = parseFloat(sun.dataset.hour) || 0, look = .5;

  stage(hero, {
    size(w, h) {
      // Beside the words where there is room, else over them.
      const wide = w > 900, r = sun.offsetWidth / 2;
      Object.assign(view, { w, h, from: wide ? w * .56 : r + 14, to: w - r - (wide ? 60 : 14) });
      far.forEach(el => { el.style.transform = ""; });
      const box = hero.getBoundingClientRect();
      houses.forEach(b => b.size(box));
    },
    frame(time, dt, p) {
      if (p.over) hour = ease(hour, clamp(p.x / view.w, 0, .999) * 24, 6, dt);
      else hour = (hour + dt * .55) % 24;
      const dark = night(hour), way = hour / 24;
      hero.style.setProperty("--night", dark.toFixed(3));
      const arc = Math.sin(way * Math.PI), x = view.from + (view.to - view.from) * way;
      sun.style.transform = `translate(${x.toFixed(1)}px, ${((1 - arc) * view.h * .13).toFixed(1)}px)`;
      look = ease(look, p.over ? p.x / view.w : .5, 3, dt);
      far.forEach((el, i) => { el.style.transform = `translateX(${((.5 - look) * (26 + i * 34)).toFixed(1)}px)`; });
      houses.forEach(b => b.rise(p, dt));
      tell(hour, p.over);
      say(p, p.over ? houses.find(b => b.thing && b.under(p))?.thing || null : null);
    },
  });
}

/* Night Shift: the hours swell as the mouse passes them, and say how many
   meetings they hold. Each leads to its meetings (_dial.html). Rings of marks turn around the dial like a clockwork. */
import { canvas, clamp, ease, near, rgbOf, stage } from "./stage.js";

const TURN = Math.PI * 2;
// [size in dials, how many marks, turns a minute, length]
const RINGS = [[1.36, 60, .5, 16], [1.72, 48, -.36, 34], [2.16, 120, .26, 12], [2.62, 72, -.2, 46], [3.2, 144, .15, 18]];

/** How far apart two angles are, 0 to pi. */
const apart = (a, b) => Math.abs(((a - b) % TURN + TURN * 1.5) % TURN - Math.PI);
const hourName = h => `${h % 12 || 12} ${h < 12 ? "AM" : "PM"}`;

/** A red and a cyan copy of a mark behind it, for the split of its colors
    under the mouse. */
function fringes(el) {
  return ["red", "cyan"].map(name => {
    const copy = el.cloneNode();
    copy.setAttribute("class", `mx-fringe mx-fringe--${name}`);
    el.before(copy);
    return copy;
  });
}

/** One stop for the Tab key; the arrow keys go around. */
function oneStop(links) {
  const now = new Date().getHours();
  links.forEach((a, i) => a.setAttribute("tabindex", i === now ? 0 : -1));
  links[0].parentNode.addEventListener("keydown", e => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key], at = links.indexOf(document.activeElement);
    if (!step || at < 0) return;
    e.preventDefault();
    const next = links[(at + step + 24) % 24];
    links[at].setAttribute("tabindex", -1);
    next.setAttribute("tabindex", 0);
    next.focus();
  });
}

function hours(svg, says) {
  const marks = [...svg.querySelectorAll("rect")].map((el, i) => ({ el, fringes: fringes(el), at: (i + .5) / 24 * TURN, size: 1, tint: el.matches(".is-on") ? .5 : .25 }));
  const links = marks.map(m => m.el.parentNode), whole = says?.innerHTML;
  function say(e) {
    const hour = links.indexOf(e?.target.closest("a"));
    if (!says) return;
    if (hour < 0) { says.innerHTML = whole; return; }
    const n = Number(marks[hour].el.dataset.n);
    const count = Object.assign(document.createElement("b"), { textContent: n || "No" });
    says.replaceChildren(count, ` meeting${n === 1 ? "" : "s"} at ${hourName(hour)}`);
  }
  svg.addEventListener("pointerover", say);
  svg.addEventListener("pointerleave", () => say());
  svg.addEventListener("focusin", say);
  svg.addEventListener("focusout", () => say());
  oneStop(links);
  return {
    move(time, dt, angle, pull, split) {
      for (const m of marks) {
        const wave = .09 * Math.sin(m.at * 3 - time * 1.6);
        m.size = ease(m.size, 1 + wave + near(apart(m.at, angle), .3) * 1.05 * pull, 12, dt);
        const scale = m.el.style.scale = `${(1 + (m.size - 1) * .22).toFixed(3)} ${m.size.toFixed(3)}`;
        const apartBy = split * (.6 + 1.7 * near(apart(m.at, angle), .42));
        m.fringes.forEach((copy, i) => {
          copy.style.scale = scale;
          copy.style.translate = `${((i ? 1 : -1) * apartBy).toFixed(2)}px 0`;
          copy.style.opacity = (Math.min(1, split * 1.4) * m.tint).toFixed(2);
        });
      }
    },
  };
}

function hand(svg) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", "path");
  el.setAttribute("d", "M0 -96V-140");
  el.setAttribute("class", "mx-dial-seek");
  svg.append(el);
  return (angle, pull) => {
    el.style.opacity = pull.toFixed(2);
    el.setAttribute("transform", `rotate(${(angle / TURN * 360).toFixed(2)})`);
  };
}

/** Whether a mark would lie behind the search box, the type links or the
    menu, where it would only be in the way of reading. */
function covered(x, y, words) {
  return y < words.menu || (y > words.top && y < words.bottom && x > words.left && x < words.right);
}

function drawRings(pen, time, p, { middle, radius, words }, colors) {
  const angle = Math.atan2(p.y - middle.y, p.x - middle.x), far = Math.hypot(p.x - middle.x, p.y - middle.y);
  RINGS.forEach(([size, count, pace, length], i) => {
    const r = radius * size, start = time * pace / 60 * TURN, close = near(far - r, 120) * p.on;
    for (let k = 0; k < count; k++) {
      const a = start + k / count * TURN;
      const lit = close > .02 ? close * near(apart(a, angle) * r, 110) : 0;
      const x = Math.cos(a), y = Math.sin(a);
      if (covered(middle.x + x * r, middle.y + y * r, words)) continue;
      const long = length * (1 + lit * .9);
      pen.strokeStyle = `rgba(${lit > .12 ? colors.accent : colors.ink}, ${(.15 - i * .018 + lit).toFixed(3)})`;
      pen.lineWidth = (length > 30 ? 5 : 3) * (1 + lit * .5);
      pen.beginPath();
      pen.moveTo(middle.x + x * (r - long / 2), middle.y + y * (r - long / 2));
      pen.lineTo(middle.x + x * (r + long / 2), middle.y + y * (r + long / 2));
      pen.stroke();
    }
  });
}

export default function dial(hero) {
  const box = hero.querySelector(".mx-dial-box"), svg = box.querySelector(".mx-dial");
  const { pen, fit } = canvas(hero, "mx-rings");
  const ticks = hours(svg, hero.querySelector(".mx-dial-says")), seek = hand(svg);
  const colors = { ink: rgbOf(hero, "currentcolor"), accent: rgbOf(hero, "var(--mx-accent)") };
  const foot = hero.querySelector(".mx-dial-foot"), view = { middle: { x: 0, y: 0 }, radius: 0, words: {} };
  const { middle } = view, tilt = { x: 0, y: 0 };
  let radius = 0, angle = 0, split = 0;

  stage(hero, {
    size(w, h) {
      fit(w, h);
      radius = box.offsetWidth / 2;
      view.radius = radius;
      Object.assign(middle, { x: box.offsetLeft + radius, y: box.offsetTop + radius });
      Object.assign(view.words, {
        menu: 86, left: foot.offsetLeft - 26, right: foot.offsetLeft + foot.offsetWidth + 26, top: foot.offsetTop - 16, bottom: foot.offsetTop + foot.offsetHeight + 18,
      });
    },
    frame(time, dt, p) {
      const dx = p.x - middle.x, dy = p.y - middle.y, far = Math.hypot(dx, dy);
      if (p.moved) angle = Math.atan2(dx, -dy);
      const pull = p.on * clamp(far / (radius * .4) - .4, 0, 1) * (1 - clamp((far - radius * 1.25) / (radius * 1.6), 0, .75));
      split = ease(split, p.over && far < radius * 1.12 ? 1 : 0, 7, dt);
      ticks.move(time, dt, angle, pull, split);
      seek(angle, far < radius * 1.2 ? pull : pull * .35);
      tilt.x = ease(tilt.x, clamp(-dy / hero.clientHeight, -.5, .5) * 13 * p.on, 4, dt);
      tilt.y = ease(tilt.y, clamp(dx / hero.clientWidth, -.5, .5) * 17 * p.on, 4, dt);
      box.style.transform = `perspective(1100px) rotateX(${tilt.x.toFixed(2)}deg) rotateY(${tilt.y.toFixed(2)}deg)`;
      pen.clearRect(0, 0, hero.clientWidth, hero.clientHeight);
      pen.lineCap = "round";
      drawRings(pen, time, p, view, colors);
    },
  });
}

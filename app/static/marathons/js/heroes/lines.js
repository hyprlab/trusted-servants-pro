/* Transit: trains run on the lines, and the mouse plucks the lines like
   strings. Pointing at one names its fellowship; a click opens it. */
import { clamp, near, stage } from "./stage.js";

const SVG = "http://www.w3.org/2000/svg";
const STEP = 1 / 120, POINTS = 190;

/** One line as a string of points that swing across its own direction. */
function string(path) {
  const length = path.getTotalLength();
  const at = Array.from({ length: POINTS }, (_, i) => path.getPointAtLength(length * i / (POINTS - 1)));
  const across = at.map((_, i) => {
    const a = at[Math.max(0, i - 3)], b = at[Math.min(POINTS - 1, i + 3)], l = Math.hypot(b.x - a.x, b.y - a.y);
    return { x: -(b.y - a.y) / l, y: (b.x - a.x) / l };
  });
  const off = new Float32Array(POINTS), speed = new Float32Array(POINTS);
  const place = i => [at[i].x + across[i].x * off[i], at[i].y + across[i].y * off[i]];
  return {
    path, length, at, off, place,
    pluck(p, dt) {
      for (let i = 0; i < POINTS; i++) {
        const close = near(Math.hypot(at[i].x - p.x, at[i].y - p.y), 34);
        if (close > .02) speed[i] += (p.vx * across[i].x + p.vy * across[i].y) * close * 11 * dt;
      }
    },
    swing() {
      for (let i = 1; i < POINTS - 1; i++) {
        speed[i] += ((off[i - 1] + off[i + 1] - 2 * off[i]) * 2600 - off[i] * 26 - speed[i] * 2.1) * STEP;
      }
      for (let i = 1; i < POINTS - 1; i++) off[i] = clamp(off[i] + speed[i] * STEP, -70, 70);
    },
    between(from, to) {
      let d = "";
      for (let i = clamp(from, 0, POINTS - 1); i <= Math.min(to, POINTS - 1); i++) {
        const [x, y] = place(i);
        d += `${d ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`;
      }
      return d || "M-50 -50";
    },
    distance: p => Math.min(...at.map((_, i) => { const [x, y] = place(i); return Math.hypot(x - p.x, y - p.y); })),
  };
}

function train(line, i) {
  const el = document.createElementNS(SVG, "path");
  el.setAttribute("class", "mx-train");
  line.path.after(el);
  const pace = 17 + (i * 7) % 11;
  let head = (i * 67) % POINTS;
  return {
    el,
    run(dt) {
      head += pace * dt;
      if (head > POINTS + 24) head = -10;
      const first = Math.round(head) - 13;
      el.setAttribute("d", line.between(Math.max(first, 0), Math.round(head)));
    },
  };
}

/** The stops along the foot move with the lines that run under them. */
function stops(svg, lines) {
  const marks = [...svg.querySelectorAll(".mx-stop")].map(el => {
    const x = el.x.baseVal.value + 7;
    const spots = lines.map(line => line.at.reduce((best, q, i) => {
      const far = Math.abs(q.x - x) + (q.y < 700 ? 9999 : 0);
      return far < best.far ? { i, far } : best;
    }, { i: 0, far: Infinity }).i);
    return { el, spots };
  });
  return () => marks.forEach(({ el, spots }) => {
    const swing = spots.reduce((sum, spot, n) => sum + lines[n].place(spot)[1] - lines[n].at[spot].y, 0) / spots.length;
    el.setAttribute("transform", `translate(0 ${swing.toFixed(1)})`);
  });
}

/** The sign beside the mouse, while it is on a line. */
function sign(hero, lines) {
  const el = Object.assign(document.createElement("span"), { className: "mx-line-sign" });
  el.setAttribute("aria-hidden", "true");
  hero.append(el);
  const editing = document.body.hasAttribute("data-hw-canvas");
  let on = null;
  hero.addEventListener("click", e => {
    if (on && !editing && !e.target.closest("a, button, input, form")) location.assign(on.path.dataset.url);
  });
  return (p, q) => {
    const close = p.over ? lines.map(line => ({ line, far: line.distance(q) })).sort((a, b) => a.far - b.far)[0] : null;
    const next = close && close.far < 12 && close.line.path.dataset.url ? close.line : null;
    if (next !== on) {
      on = next;
      lines.forEach(l => l.path.classList.toggle("is-on", l === on));
      hero.style.cursor = on ? "pointer" : "";
      el.classList.toggle("is-on", Boolean(on));
      if (on) {
        el.textContent = on.path.dataset.name;
        el.style.setProperty("--c", on.path.getAttribute("stroke"));
        el.style.setProperty("--ci", on.path.dataset.ink);
      }
    }
    const left = clamp(p.x, el.offsetWidth / 2 + 10, hero.clientWidth - el.offsetWidth / 2 - 10);
    if (on) el.style.translate = `${left}px ${p.y}px`;
  };
}

export default function lines(hero) {
  const svg = hero.querySelector(".mx-lines-map");
  const strings = [...svg.querySelectorAll("path")].map(string);
  const trains = strings.map(train);
  const moveStops = stops(svg, strings), point = sign(hero, strings);
  let left = 0, back = null, corner = { x: 0, y: 0 };

  stage(hero, {
    size() {
      const map = svg.getScreenCTM(), box = hero.getBoundingClientRect();
      if (!map) return;
      back = map.inverse();
      corner = { x: box.left, y: box.top };
    },
    frame(time, dt, p) {
      const q = back ? new DOMPoint(p.x + corner.x, p.y + corner.y).matrixTransform(back) : { x: -999, y: -999 };
      const scale = back ? back.a : 1, over = { x: q.x, y: q.y, vx: p.vx * scale, vy: p.vy * scale };
      for (const line of strings) if (p.over) line.pluck(over, dt);
      for (left += dt; left > STEP; left -= STEP) strings.forEach(line => line.swing());
      strings.forEach(line => line.path.setAttribute("d", line.between(0, POINTS - 1)));
      trains.forEach(t => t.run(dt));
      moveStops();
      point(p, q);
    },
  });
}

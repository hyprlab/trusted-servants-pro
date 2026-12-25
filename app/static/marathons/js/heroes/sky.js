/* Daybreak: stars that fade as the sun comes up behind the horizon. The sun
   follows the mouse, and the tiles drift out of its way. */
import { canvas, clamp, ease, near, rgbOf, stage } from "./stage.js";

const REACH = 190;

/** The stars, denser toward the top. */
function scatter(count) {
  return Array.from({ length: count }, () => ({
    x: Math.random(), y: Math.random() ** 1.5 * .72, size: .5 + Math.random() ** 3 * 1.9,
    deep: .3 + Math.random() * .7, beat: .5 + Math.random() * 1.6, phase: Math.random() * 6.3,
  }));
}

function tileMover(el) {
  const own = getComputedStyle(el);
  // Blurred tiles are far away and move less.
  const deep = 1 - Math.min(.75, parseFloat(own.getPropertyValue("--b")) / 8 || 0);
  const t = { x: 0, y: 0, vx: 0, vy: 0, turn: 0 };
  let home = { x: 0, y: 0 };
  return {
    size() { home = { x: el.offsetLeft + el.offsetWidth / 2, y: el.offsetTop + el.offsetHeight / 2 }; },
    move(dt, p, middle) {
      const dx = home.x + t.x - p.x, dy = home.y + t.y - p.y, far = Math.hypot(dx, dy) || 1;
      const push = near(far, REACH) * 5200 * deep * p.on;
      const wantX = (middle.x - p.x) * .05 * deep * p.on, wantY = (middle.y - p.y) * .05 * deep * p.on;
      t.vx += (dx / far * push - (t.x - wantX) * 26 - t.vx * 5) * dt;
      t.vy += (dy / far * push - (t.y - wantY) * 26 - t.vy * 5) * dt;
      t.x += t.vx * dt;
      t.y += t.vy * dt;
      t.turn = ease(t.turn, clamp(t.vx * .07, -26, 26), 7, dt);
      el.style.translate = `${t.x.toFixed(1)}px ${t.y.toFixed(1)}px`;
      el.style.rotate = `${t.turn.toFixed(2)}deg`;
    },
  };
}

function drawStars(pen, stars, view, time, p, night) {
  for (const s of stars) {
    const x = s.x * view.w + (view.w / 2 - p.x) * .035 * s.deep * p.on;
    const y = s.y * view.h + (view.h / 2 - p.y) * .035 * s.deep * p.on;
    const lit = near(Math.hypot(x - p.x, y - p.y), 130) * p.on;
    const low = 1 - s.y / .74;
    pen.globalAlpha = clamp((.34 + .3 * Math.sin(time * s.beat + s.phase)) * low * night * 1.7 + lit * .9, 0, 1);
    pen.beginPath();
    pen.arc(x, y, s.size * (1 + lit * 1.3), 0, 7);
    pen.fill();
  }
  pen.globalAlpha = 1;
}

/** The sun, cut off by the curved horizon the theme draws (daybreak.css). */
function drawSun(pen, view, sun, colors) {
  const r = clamp(view.w * .06, 52, 96);
  pen.save();
  pen.beginPath();
  pen.rect(0, 0, view.w, view.h);
  pen.ellipse(view.w / 2, view.h, view.w * .82, 119, 0, 0, 7);
  pen.clip("evenodd");
  const glow = pen.createRadialGradient(sun.x, sun.y, r * .5, sun.x, sun.y, r * 7);
  glow.addColorStop(0, `rgba(${colors.warm}, ${.7 + sun.up * .25})`);
  glow.addColorStop(.3, `rgba(${colors.far}, ${.32 + sun.up * .22})`);
  glow.addColorStop(1, `rgba(${colors.far}, 0)`);
  pen.fillStyle = glow;
  pen.fillRect(sun.x - r * 7, sun.y - r * 7, r * 14, r * 14);
  pen.fillStyle = `rgb(${colors.light})`;
  pen.beginPath();
  pen.arc(sun.x, sun.y, r, 0, 7);
  pen.fill();
  pen.restore();
}

export default function sky(hero) {
  const { pen, fit } = canvas(hero, "mx-stars");
  const stars = scatter(170);
  const tiles = [...hero.querySelectorAll(".mx-tile")].map(tileMover);
  const colors = {
    light: rgbOf(hero, "color-mix(in oklab, var(--mx-accent) 26%, #fff6e4)"),
    warm: rgbOf(hero, "color-mix(in oklab, var(--mx-accent) 62%, #ffd08a)"),
    far: rgbOf(hero, "var(--mx-accent)"),
  };
  const view = { w: 0, h: 0 }, sun = { x: null, y: 0, up: .3 };
  let ownGround = false;

  stage(hero, {
    size(w, h) {
      Object.assign(view, { w, h });
      fit(w, h);
      tiles.forEach(t => t.size());
      const look = getComputedStyle(hero);
      ownGround = look.backgroundImage === "none" || look.getPropertyValue("--mx-own-layers").trim() === "1";
    },
    frame(time, dt, p) {
      const middle = { x: view.w / 2, y: view.h / 2 };
      tiles.forEach(t => t.move(dt, p, middle));
      pen.clearRect(0, 0, view.w, view.h);
      if (ownGround) return;
      const alone = { x: view.w * (.5 + .16 * Math.sin(time * .11)), up: .36 + .16 * Math.sin(time * .23) };
      const wantX = p.over ? p.x : alone.x, wantUp = p.over ? 1 - p.y / view.h : alone.up;
      sun.x = sun.x === null ? wantX : ease(sun.x, wantX, 1.9, dt);
      sun.up = ease(sun.up, wantUp, 1.9, dt);
      sun.y = view.h - 72 - sun.up * 118 + ((sun.x - middle.x) / view.w) ** 2 * 60;
      pen.fillStyle = "#fff";
      drawStars(pen, stars, view, time, p, 1 - sun.up * .7);
      drawSun(pen, view, sun, colors);
    },
  });
}

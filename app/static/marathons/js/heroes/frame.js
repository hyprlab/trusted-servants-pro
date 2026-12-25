/* Evergreen: fir boughs around the panel that sway in a slow wind. Moving
   the mouse is a gust: it bends the boughs, parts the needles and carries off
   the snow. The picture beside the words shifts with it. */
import { canvas, clamp, ease, near, rgbOf, stage } from "./stage.js";

const JOINTS = 30;
// [root x, root y, angle in degrees, length, curl], in parts of the panel;
// lengths are of its height.
const BOUGHS = [
  [-.02, .1, 14, .5, -.7], [-.03, .02, 34, .62, -.5], [.16, -.03, 66, .3, .9], [.62, -.04, 116, .3, -.9],
  [.86, -.04, 104, .4, .8], [-.03, .98, -28, .62, .6], [.12, 1.04, -52, .4, .7], [.4, 1.05, -118, .26, -.8],
  [.62, 1.05, -64, .34, .8], [.9, 1.04, -112, .46, -.7], [1.04, .92, -150, .46, .5],
];

function bough([rx, ry, angle, length, curl], i) {
  const root = { x: 0, y: 0 };
  let long = 1, bend = 0, speed = 0;
  return {
    front: i % 3 !== 1,
    size(w, h) {
      Object.assign(root, { x: rx * w, y: ry * h });
      long = length * Math.min(h, w * 1.15);
    },
    sway(time, dt, p) {
      const a = angle * Math.PI / 180, tip = { x: root.x + Math.cos(a) * long * .6, y: root.y + Math.sin(a) * long * .6 };
      const reach = near(Math.hypot(tip.x - p.x, tip.y - p.y), 210) * p.on;
      const gust = clamp((-Math.sin(a) * p.vx + Math.cos(a) * p.vy) / 260, -7, 7) * reach;
      const wind = .24 * Math.sin(time * .7 + i * 1.3) + .1 * Math.sin(time * 1.9 + i * 2.1);
      speed += ((wind - bend) * 17 - speed * 2.6 + gust * 15) * dt;
      bend = clamp(bend + speed * dt, -1.1, 1.1);
    },
    draw(pen, p) {
      const step = long / JOINTS;
      let { x, y } = root, a = angle * Math.PI / 180;
      pen.beginPath();
      for (let k = 0; k < JOINTS; k++) {
        const t = k / JOINTS, nextX = x + Math.cos(a) * step, nextY = y + Math.sin(a) * step;
        pen.moveTo(x, y);
        pen.lineTo(nextX, nextY);
        // The mouse parts the needles next to it.
        const dx = x - p.x, dy = y - p.y, part = near(Math.hypot(dx, dy), 70) * p.on;
        const size = long * .15 * (1 - t) ** .55 * Math.min(1, .35 + t * 5) + 5;
        for (const side of [-1, 1]) {
          const lean = a + side * (.92 - t * .35) + part * .9 * Math.sign(Math.cos(a) * dy - Math.sin(a) * dx);
          pen.moveTo(x, y);
          pen.lineTo(x + Math.cos(lean) * size, y + Math.sin(lean) * size);
        }
        a += (curl + bend * (.4 + t * 1.3)) / JOINTS;
        x = nextX;
        y = nextY;
      }
      pen.stroke();
    },
  };
}

function snow(count) {
  const flakes = Array.from({ length: count }, () => ({
    x: Math.random(), y: Math.random(), size: .9 + Math.random() * 2, fall: 12 + Math.random() * 22, vx: 0, vy: 0, phase: Math.random() * 6.3,
  }));
  return (pen, time, dt, p, w, h) => {
    pen.beginPath();
    for (const f of flakes) {
      const close = near(Math.hypot(f.x * w - p.x, f.y * h - p.y), 95) * p.on;
      f.vx += (p.vx * .55 * close - f.vx * 1.4) * dt * 3;
      f.vy += (p.vy * .55 * close - f.vy * 1.4) * dt * 3;
      f.x = (f.x + (f.vx + 7 * Math.sin(time * .6 + f.phase)) * dt / w + 1) % 1;
      f.y = (f.y + (f.vy + f.fall) * dt / h + 1) % 1;
      pen.moveTo(f.x * w + f.size, f.y * h);
      pen.arc(f.x * w, f.y * h, f.size, 0, 7);
    }
    pen.fill();
  };
}

export default function frame(hero) {
  const panel = hero.querySelector(".mx-frame"), words = hero.querySelector(".mx-hero-in");
  const { pen, fit } = canvas(panel, "mx-boughs");
  const boughs = BOUGHS.map(bough), fall = snow(46);
  const picture = hero.querySelector(".mx-frame-art > *"), wreath = hero.querySelector(".mx-wreath");
  const back = rgbOf(panel, "color-mix(in oklab, var(--mx-on-brand) 11%, var(--mx-brand))");
  const front = rgbOf(panel, "color-mix(in oklab, var(--mx-on-brand) 22%, var(--mx-brand))");
  const flake = rgbOf(panel, "color-mix(in oklab, var(--mx-on-brand) 82%, var(--mx-brand))");
  const view = { w: 0, h: 0 }, shift = { x: 0, y: 0 };
  let edge = { x: 0, y: 0 };

  stage(hero, {
    size() {
      // Beside the words only; stacked on a phone, the panel's whole width.
      const beside = picture && hero.querySelector(".mx-frame-next").offsetTop < words.offsetTop + words.offsetHeight;
      Object.assign(view, { w: beside ? hero.querySelector(".mx-frame-next").offsetLeft : panel.clientWidth, h: panel.clientHeight });
      edge = { x: panel.offsetLeft, y: panel.offsetTop };
      fit(view.w, view.h);
      pen.canvas.style.width = `${view.w}px`;
      boughs.forEach(b => b.size(view.w, view.h));
    },
    frame(time, dt, p) {
      const q = { ...p, x: p.x - edge.x, y: p.y - edge.y };
      pen.clearRect(0, 0, view.w, view.h);
      pen.lineCap = "round";
      pen.lineWidth = 2;
      for (const b of boughs) {
        b.sway(time, dt, q);
        pen.strokeStyle = `rgb(${b.front ? front : back})`;
        b.draw(pen, q);
      }
      pen.fillStyle = `rgba(${flake}, .5)`;
      fall(pen, time, dt, q, view.w, view.h);
      shift.x = ease(shift.x, (p.x / hero.clientWidth - .5) * -p.on, 3, dt);
      shift.y = ease(shift.y, (p.y / hero.clientHeight - .5) * -p.on, 3, dt);
      if (picture) picture.style.translate = `${(shift.x * 34).toFixed(1)}px ${(shift.y * 26).toFixed(1)}px`;
      if (wreath) wreath.style.rotate = `${(time * 1.5 + shift.x * 40).toFixed(2)}deg`;
    },
  });
}

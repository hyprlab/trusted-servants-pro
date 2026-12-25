/* Patchwork: every square of the quilt is two triangles of cotton. A wave
   turns them into the next traditional pattern, starting at the mouse; the
   squares it passes over turn by themselves and settle back. */
import { canvas, ease, near, rgbOf, stage } from "./stage.js";

const QUARTER = Math.PI / 2;
/* Which corner of a square its dark triangle fills, clockwise from the top
   left, for a block of squares. */
const PATTERNS = [
  [[2, 3], [1, 0]], // Broken dishes
  [[1, 2], [0, 3]], // Pinwheel
  [[2, 3], [2, 3]], // Flying geese
  [[2, 3, 2, 3], [1, 2, 3, 0], [2, 1, 0, 3], [1, 0, 1, 0]], // Diamond in a square
  [[2, 3], [0, 1]], // Zigzag
  "barn", // Barn raising: rings around where it began
];
const DARKS = ["var(--mx-brand)", "#b5462c", "#35543f", "#7e2d50", "#8a4b23"];
const LIGHTS = ["var(--mx-accent)", "#fde6e0", "#c3d3b4", "#f6b995", "#fff6ef"];

/** The dark corner of a square: `from` is the square the change began at. */
function corner(pattern, col, row, from) {
  if (pattern !== "barn") {
    const line = pattern[row % pattern.length];
    return line[col % line.length];
  }
  const right = col >= from.col, low = row >= from.row;
  const away = right ? (low ? 0 : 3) : (low ? 1 : 2);
  const ring = Math.floor((Math.abs(col - from.col + .5) + Math.abs(row - from.row + .5)) / 2);
  return ring % 2 ? away : (away + 2) % 4;
}

// ———— Cotton ————

const PRINTS = {
  dots(pen, s) { for (let y = 0; y < s; y += 14) for (let x = (y / 14 % 2) * 7; x < s; x += 14) { pen.moveTo(x + 2, y); pen.arc(x, y, 2, 0, 7); } pen.fill(); },
  stripes(pen, s) { for (let x = 0; x < s; x += 9) pen.rect(x, 0, 2.5, s); pen.fill(); },
  gingham(pen, s) { for (let k = 0; k < s; k += 20) { pen.fillRect(k, 0, 10, s); pen.fillRect(0, k, s, 10); } },
  sprigs(pen, s) {
    for (let y = 9; y < s; y += 24) for (let x = 9 + (y - 9) / 24 % 2 * 12; x < s; x += 24) {
      for (let k = 0; k < 5; k++) { const a = k / 5 * Math.PI * 2; pen.moveTo(x, y); pen.arc(x + Math.cos(a) * 3.4, y + Math.sin(a) * 3.4, 1.9, 0, 7); }
    }
    pen.fill();
  },
  plain() {},
};
const NAMES = Object.keys(PRINTS);

/** A triangle of cloth with the right angle at the top left, its seams
    stitched and a little puffed up. */
function cut(size, sharp, color, ink, print) {
  const el = document.createElement("canvas"), pen = el.getContext("2d");
  el.width = el.height = Math.ceil(size * sharp);
  pen.scale(sharp, sharp);
  pen.beginPath();
  pen.moveTo(0, 0);
  pen.lineTo(size, 0);
  pen.lineTo(0, size);
  pen.clip();
  pen.fillStyle = `rgb(${color})`;
  pen.fillRect(0, 0, size, size);
  pen.fillStyle = `rgba(${ink}, .2)`;
  pen.beginPath();
  PRINTS[print](pen, size);
  const puff = pen.createRadialGradient(size * .3, size * .28, 0, size * .3, size * .3, size * .62);
  puff.addColorStop(0, "rgba(255, 255, 255, .17)");
  puff.addColorStop(.6, "rgba(0, 0, 0, 0)");
  puff.addColorStop(1, "rgba(0, 0, 0, .17)");
  pen.fillStyle = puff;
  pen.fillRect(0, 0, size, size);
  const edge = size * .085;
  pen.strokeStyle = `rgba(${ink}, .62)`;
  pen.lineWidth = 1.5;
  pen.setLineDash([5, 4]);
  pen.beginPath();
  pen.moveTo(edge, edge);
  pen.lineTo(size - edge * 2.45, edge);
  pen.lineTo(edge, size - edge * 2.45);
  pen.closePath();
  pen.stroke();
  return el;
}

function wardrobe(hero, size, sharp) {
  const dark = rgbOf(hero, "#fff"), light = rgbOf(hero, "var(--mx-brand)");
  const some = (colors, ink) => colors.flatMap((c, i) => [0, 2].map(k => cut(size, sharp, rgbOf(hero, c), ink, NAMES[(i + k) % NAMES.length])));
  return { darks: some(DARKS, dark), lights: some(LIGHTS, light) };
}

// ———— The quilt ————

function sew(cols, rows) {
  const squares = [];
  for (let row = 0; row < rows; row++) for (let col = 0; col < cols; col++) {
    // A block of two by two shares its cottons, so the pattern can be read.
    const a = col >> 1, b = row >> 1;
    squares.push({ col, row, dark: (a * 3 + b * 7 + a * b) % 10, light: (a * 7 + b * 3 + (a ^ b)) % 10, turn: 0, speed: 0, want: 0, nudge: 0 });
  }
  return squares;
}

/** Turn toward `want` by the nearest way, with a little overshoot. */
function settle(q, dt) {
  const goal = (q.want + q.nudge) * QUARTER;
  const gap = Math.atan2(Math.sin(goal - q.turn), Math.cos(goal - q.turn));
  q.speed += (gap * 62 - q.speed * 9.5) * dt;
  q.turn += q.speed * dt;
  q.nudge = ease(q.nudge, 0, 2.2, dt);
}

function draw(pen, q, size, cloth) {
  const lift = Math.min(1, Math.abs(q.speed) * .16), k = 1 - lift * .1;
  pen.save();
  pen.translate((q.col + .5) * size, (q.row + .5) * size);
  q.drawn = q.turn;
  if (lift > .04) {
    pen.fillStyle = `rgba(30, 10, 8, ${lift * .4})`;
    pen.fillRect(-size / 2 + 4, -size / 2 + 7, size, size);
  }
  pen.rotate(q.turn);
  pen.scale(k, k);
  pen.drawImage(cloth.darks[q.dark], -size / 2, -size / 2, size + .6, size + .6);
  pen.rotate(Math.PI);
  pen.drawImage(cloth.lights[q.light], -size / 2, -size / 2, size + .6, size + .6);
  pen.restore();
}

/** The squares that turned since they were drawn, and the ones their corners
    reach over; everything else is left as it is on the canvas. */
function changed(squares, cols) {
  const found = new Set();
  for (const q of squares) {
    if (Math.abs(q.turn - q.drawn) < .002) continue;
    for (let y = -1; y < 2; y++) for (let x = -1; x < 2; x++) {
      if (q.col + x >= 0 && q.col + x < cols && squares[(q.row + y) * cols + q.col + x]) found.add(squares[(q.row + y) * cols + q.col + x]);
    }
  }
  return [...found];
}

export default function quilt(hero) {
  const ground = hero.querySelector(".mx-quilt"), words = hero.querySelector(".mx-hero-in");
  const { pen, fit } = canvas(ground, "mx-quilt-top");
  const view = { size: 100, cols: 1, top: 0, w: 0, h: 0 }, wave = { which: 0, from: { col: 0, row: 0 }, far: 1e4, rest: 5 };
  let squares = [], cloth = null;

  function begin(p) {
    wave.which = (wave.which + 1) % PATTERNS.length;
    wave.from = p.over
      ? { col: Math.floor(p.x / view.size), row: Math.floor((p.y - view.top) / view.size) }
      : { col: Math.floor(view.w / view.size * .7), row: 3 };
    Object.assign(wave, { far: 0, rest: 6.5 });
  }
  function reach(q) {
    if (Math.hypot(q.col - wave.from.col, q.row - wave.from.row) <= wave.far) q.want = corner(PATTERNS[wave.which], q.col, q.row, wave.from);
  }
  hero.addEventListener("click", e => { if (!words.contains(e.target)) wave.rest = 0; });

  stage(hero, {
    size(w) {
      const cols = parseInt(getComputedStyle(hero).getPropertyValue("--cols"), 10) || 14, size = w / cols;
      words.style.minHeight = "";
      words.style.minHeight = `${Math.ceil(words.offsetHeight / size) * size}px`;
      Object.assign(view, { size, cols, w, h: ground.clientHeight, top: ground.offsetTop });
      fit(w, view.h);
      cloth = wardrobe(hero, size, Math.min(2, devicePixelRatio || 1));
      squares = sew(cols, Math.ceil(view.h / size));
      for (const q of squares) { q.want = corner(PATTERNS[wave.which], q.col, q.row, wave.from); q.turn = q.want * QUARTER; draw(pen, q, size, cloth); }
    },
    frame(time, dt, p) {
      const { size, top } = view;
      wave.far += dt * 9;
      wave.rest -= dt;
      if (wave.rest <= 0) begin(p);
      const quick = Math.min(1, Math.hypot(p.vx, p.vy) / 500) * p.on;
      for (const q of squares) {
        reach(q);
        const close = near(Math.hypot((q.col + .5) * size - p.x, (q.row + .5) * size + top - p.y), size * .55);
        if (quick > .05 && close > .3) q.nudge = Math.min(1.6, q.nudge + close * quick * dt * 26);
        settle(q, dt);
      }
      // The ones in the air are drawn over the others.
      const redraw = changed(squares, view.cols).sort((a, b) => Math.abs(a.speed) - Math.abs(b.speed));
      redraw.forEach(q => draw(pen, q, size, cloth));
    },
  });
}

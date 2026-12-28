// SPDX-License-Identifier: AGPL-3.0-or-later
// Plays a sign-in transition on a sign-in screen: the real one (sign_in.js),
// a card in Settings or its full-screen preview (picker.js). The screen is a
// .login-split with its two panes and a .login-warp behind them.
//
//   TSPTransitions.stage(split, 'veil').then(stage => stage.play()).then(...)
//
// The panes swing open like doors, each time. 'spectrum' has a rainbow behind
// them and runs anywhere. The others are flights on from there (engine.js);
// stage() rejects where they can't run.
const T = window.TSPTransitions = window.TSPTransitions || {};
const HUES = [45, 60, 90, 130, 175, 210, 250, 290, 325];  // clear of red

const wait = ms => new Promise(done => setTimeout(done, ms));

function rgbOf(hue) {
  const f = n => {
    const k = (n + hue / 30) % 12;
    return Math.round(255 * (0.5 - 0.5 * Math.max(-1, Math.min(k - 3, 9 - k, 1))));
  };
  return [f(0), f(8), f(4)];
}

// The rainbow's bands, bent by two waves, at one moment.
function paintWarp(img, W, H, t, w) {
  const colors = T.warpColors || (T.warpColors = HUES.map(rgbOf));
  const last = colors.length - 1, side = Math.max(W, H), d = img.data;
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      const cx = x - W / 2, cy = y - H / 2;
      const nx = (cx * w.cos - cy * w.sin) / side + 0.5;
      const ny = ((cx * w.sin + cy * w.cos) / side + 0.5) * 0.5 + 0.25;
      const bend = Math.sin(nx * w.f1 + t * w.s1) * w.a1 + Math.sin(nx * w.f2 + t * w.s2 + 1.3) * w.a2;
      const p = Math.max(0, Math.min(1, ny + bend)) * last;
      const i = Math.floor(p), f = p - i, u = f * f * (3 - 2 * f);
      const a = colors[i], b = colors[Math.min(last, i + 1)], at = (y * W + x) * 4;
      for (let c = 0; c < 3; c++) d[at + c] = a[c] + (b[c] - a[c]) * u;
      d[at + 3] = 255;
    }
  }
}

function warp(canvas) {
  const ctx = canvas.getContext('2d');
  const W = canvas.width = Math.max(1, Math.round(canvas.clientWidth / 2));
  const H = canvas.height = Math.max(1, Math.round(canvas.clientHeight / 2));
  const img = ctx.createImageData(W, H), r = Math.random, angle = r() * Math.PI * 2;
  const w = {
    cos: Math.cos(angle), sin: Math.sin(angle),
    f1: r() * 3 + 1.5, f2: r() * 5 + 2.5, a1: 0.25 + r() * 0.15, a2: 0.1 + r() * 0.1,
    s1: 0.4 + r() * 0.4, s2: -0.6 - r() * 0.35,
  };
  let raf = 0, start = 0;
  const frame = now => {
    start = start || now;
    paintWarp(img, W, H, (now - start) / 1000, w);
    ctx.putImageData(img, 0, 0);
    raf = requestAnimationFrame(frame);
  };
  raf = requestAnimationFrame(frame);
  return () => cancelAnimationFrame(raf);
}

class Stage {
  constructor(split) {
    this.split = split;
    this.canvas = split.querySelector('.login-warp-canvas');
  }

  classes(on, ...names) { names.forEach(n => this.split.classList.toggle(n, on)); }

  /** Back to the sign-in screen, at once. */
  reset() {
    this.halt();
    this.classes(true, 'login-still');
    this.classes(false, 'logging-in', 'flying', 'fading-white');
    void this.split.offsetWidth;  // settle before transitions are back
    this.classes(false, 'login-still');
  }

  destroy() { this.halt(); }
}

class Spectrum extends Stage {
  halt() { if (this.stop) this.stop(); this.stop = null; }

  async play() {
    this.stop = warp(this.canvas);
    this.classes(true, 'logging-in');
    await wait(1500);
    this.classes(true, 'fading-white');
    await wait(450);
    this.halt();
  }
}

class Flight extends Stage {
  constructor(split, player) {
    super(split);
    this.player = player;
    player.draw(0);  // so the first frame has nothing left to prepare
  }

  halt() { this.player.stop(); }

  async play() {
    this.player.setBackground(getComputedStyle(this.split).backgroundColor);
    this.classes(true, 'logging-in', 'flying');
    // Whatever becomes of the graphics, the way in is not held up.
    await Promise.race([new Promise(onEnd => this.player.play({ onEnd })), wait(T.DURATION + 700)]);
  }

  destroy() { this.player.destroy(); }
}

/** A transition ready to play on a sign-in screen. */
T.stage = async function (split, key, opts) {
  if (key === 'spectrum') return new Spectrum(split);
  if (!T.create) throw new Error('The transition is not loaded');
  const canvas = split.querySelector('.login-warp-canvas');
  return new Flight(split, await T.create(canvas, key, opts));
};

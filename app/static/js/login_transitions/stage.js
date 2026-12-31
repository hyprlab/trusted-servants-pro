// SPDX-License-Identifier: AGPL-3.0-or-later
// Plays a sign-in transition on a sign-in screen: the real one (sign_in.js),
// a card in Settings or its full-screen preview (picker.js). The screen is a
// .login-split with its two panes and a .login-warp behind them.
//
//   TSPTransitions.stage(split, 'strata').then(stage => stage.play()).then(...)
//
// The panes swing open like doors, each time, and a flight goes on from there
// (engine.js). stage() rejects where the graphics are missing or too slow.
const T = window.TSPTransitions = window.TSPTransitions || {};
const wait = ms => new Promise(done => setTimeout(done, ms));

class Stage {
  constructor(split) { this.split = split; }

  classes(on, ...names) { names.forEach(n => this.split.classList.toggle(n, on)); }

  /** Back to the sign-in screen, at once. */
  reset() {
    this.halt();
    this.classes(true, 'login-still');
    this.classes(false, 'logging-in', 'flying');
    void this.split.offsetWidth;  // settle before transitions are back
    this.classes(false, 'login-still');
  }

  destroy() { this.halt(); }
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
    this.split.style.setProperty('--lt-hold', this.player.hold + 'ms');
    this.classes(true, 'logging-in', 'flying');
    // Whatever becomes of the graphics, the way in is not held up.
    await Promise.race([new Promise(onEnd => this.player.play({ onEnd })), wait(T.DURATION + this.player.hold + 700)]);
  }

  destroy() { this.player.destroy(); }
}

/** A transition ready to play on a sign-in screen. opts.anyway: however slow
    the graphics are. */
T.stage = async function (split, key, opts) {
  if (!T.create) throw new Error('The transition is not loaded');
  const player = await T.create(split.querySelector('.login-warp-canvas'), key, opts);
  try {
    if (!opts || !opts.anyway) await player.pace();
  } catch (e) {
    player.destroy();
    throw e;
  }
  return new Flight(split, player);
};

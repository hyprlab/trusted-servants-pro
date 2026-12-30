// SPDX-License-Identifier: AGPL-3.0-or-later
// Settings > Login Screen > After signing in: the cards play their
// transition for as long as they can be seen, and a button plays the chosen
// one over the whole window. login_appearance.js says when the pane is seen.
const T = window.TSPTransitions = window.TSPTransitions || {};
const form = document.getElementById('login-appearance-form');
const grid = form && form.querySelector('[data-lt-picker]');
const wait = ms => new Promise(done => setTimeout(done, ms));

// The scripts come when the pane is first opened: Settings is on every page.
let loaded = null;
function addScript(src) {
  return new Promise((done, failed) => {
    const el = document.createElement('script');
    el.type = 'module';
    el.src = src;
    el.onload = done;
    el.onerror = failed;
    document.head.appendChild(el);
  });
}
function load() {
  const files = grid.dataset.ltPicker.trim().split(/\s+/);
  return loaded || (loaded = files.reduce((before, src) => before.then(() => addScript(src)), Promise.resolve()));
}

// Why the chosen transition is not the one that plays.
function explain() {
  form.querySelector('[data-lt-note]').hidden = false;
}

// ── The cards ──────────────────────────────────────────────────────
class Card {
  constructor(el) {
    this.el = el;
    this.key = el.dataset.ltCard;
    this.split = el.querySelector('.login-split');
    this.run = 0;
  }

  still() { this.el.classList.add('lt-poster'); }

  async ready() {
    await load();
    if (!this.stage) this.stage = await T.stage(this.split, this.key, { quality: 2, maxPixels: 400 * 225 });
    return this.stage;
  }

  // Over and over, until start() or stop() is called again.
  async start(delay) {
    const run = ++this.run;
    try {
      const stage = await this.ready();
      await wait(delay);
      while (this.run === run) {
        await stage.play();
        if (this.run === run) await wait(350);
        if (this.run === run) stage.reset();
        await wait(900);
      }
    } catch (e) {
      if (this.key !== 'spectrum') explain();
      this.still();
    }
  }

  stop() {
    this.run++;
    if (this.stage) this.stage.reset();
  }
}

// ── The whole window ───────────────────────────────────────────────
// The panel as the preview above shows it, saved or not.
function screen() {
  const el = form.querySelector('[data-lt-screen]').content.firstElementChild.cloneNode(true);
  const preview = document.getElementById('la-preview');
  const hero = el.querySelector('.login-hero');
  preview.classList.forEach(name => { if (/^(on-light|logo-adapt)/.test(name)) hero.classList.add(name); });
  preview.querySelectorAll('[data-la-bg], [data-la-dyn], .la-preview-inner, .la-preview-foot').forEach(part => hero.append(part.cloneNode(true)));
  document.body.append(el);
  return el;
}

/** Play a transition over the window; Escape or a click ends it early. */
async function playFull(key) {
  const el = screen();
  let left;
  const leave = new Promise(done => { left = done; });
  const onKey = e => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); left(); } };
  document.addEventListener('keydown', onKey, true);
  el.addEventListener('click', left);
  let stage = null, over = false;
  const show = async () => {
    await load();
    stage = await T.stage(el, key).catch(() => { explain(); return T.stage(el, 'spectrum'); });
    if (over) stage.destroy();  // closed before it was there
    else await wait(700);
    if (!over) await stage.play();
  };
  await Promise.race([leave, show().catch(() => {})]);
  over = true;
  document.removeEventListener('keydown', onKey, true);
  el.classList.add('lt-leaving');
  await wait(420);
  if (stage) stage.destroy();
  el.remove();
}

// ── Wiring ─────────────────────────────────────────────────────────
function wire() {
  const cards = Array.from(grid.querySelectorAll('[data-lt-card]')).map(el => new Card(el));
  const moving = cards.filter(card => card.key !== 'off');
  const full = form.querySelector('[data-lt-full]');
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const chosen = () => grid.querySelector('input:checked').value;
  let inView = false, going = false, covered = false;

  function sync() {
    const go = 'laSeen' in form.dataset && inView && !covered && !document.hidden;
    if (go === going) return;
    going = go;
    if (calm) moving.forEach(card => card.still());
    else moving.forEach((card, i) => { if (go) card.start(250 + i * 420); else card.stop(); });
  }

  new MutationObserver(sync).observe(form, { attributes: true, attributeFilter: ['data-la-seen'] });
  new IntersectionObserver(entries => { inView = entries[entries.length - 1].isIntersecting; sync(); }).observe(grid);
  document.addEventListener('visibilitychange', sync);
  grid.addEventListener('change', () => {
    cards.forEach(card => card.el.classList.toggle('active', card.key === chosen()));
    full.disabled = chosen() === 'off';
  });
  full.addEventListener('click', async () => {
    if (covered) return;
    covered = true;
    sync();
    await playFull(chosen());
    covered = false;
    sync();
    full.focus();
  });
}

if (grid) wire();

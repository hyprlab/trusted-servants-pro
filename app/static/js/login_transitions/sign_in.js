// SPDX-License-Identifier: AGPL-3.0-or-later
// The sign-in form (templates/login.html): signs in, then plays the
// transition chosen in Settings > Login Screen on the way into the app.
const T = window.TSPTransitions;
const form = document.getElementById('login-form');
const split = document.querySelector('.login-split');
const chosen = split ? split.dataset.transition : 'off';
const moves = !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const plays = chosen !== 'off' && moves;
const keep = (key, value) => { try { sessionStorage.setItem(key, value); } catch (_) {} };
// Whatever plays here, the first page's parts come in one by one (admin/entrance.js).
const markEntrance = () => { if (moves) keep('tsp-login-enter', '1'); };

// Pick up a flash stashed by a previous failed login so the user sees
// the error even though we did a full reload to refresh Turnstile/CSRF.
function surfaceStashedFlash() {
  let msg = null;
  try {
    msg = sessionStorage.getItem('tsp-login-flash');
    sessionStorage.removeItem('tsp-login-flash');
  } catch (_) {}
  const flashes = document.querySelector('.login-form .flashes');
  if (!msg || !flashes) return;
  // Only add our own if the server hasn't already rendered a matching flash.
  const existing = flashes.querySelector('.flash-danger, .flash-warning');
  if (existing && existing.textContent.trim() === msg) return;
  const el = document.createElement('div');
  el.className = 'flash flash-danger';
  el.textContent = msg;
  flashes.appendChild(el);
}

// Prepared while the password is typed. Where the chosen one can't run or
// isn't ready in time, Spectrum plays instead.
const ready = form && plays ? T.stage(split, chosen).catch(() => null) : null;

async function enter(url) {
  let stage = await Promise.race([ready, new Promise(done => setTimeout(done, 600, null))]);
  if (!stage) {
    // A canvas that has been used for WebGL draws nothing else.
    const canvas = split.querySelector('.login-warp-canvas');
    canvas.replaceWith(canvas.cloneNode(false));
    stage = await T.stage(split, 'spectrum');
  }
  await stage.play();
  markEntrance();
  window.location.assign(url);
}

// Stash the server's flash message so a full reload can surface it on the
// next page load, where Turnstile and the CSRF form render fresh. Trying to
// re-use the in-place DOM via document.write left the old single-use
// Turnstile token visible and the widget stuck.
function refused(html, loginUrl) {
  let msg = 'Sign in failed';
  try {
    const doc = new DOMParser().parseFromString(html, 'text/html');
    const flash = doc.querySelector('.flash-danger, .flash-warning');
    if (flash && flash.textContent.trim()) msg = flash.textContent.trim();
  } catch (_) {}
  keep('tsp-login-flash', msg);
  // The reloaded page fades in (base/_first_paint.html) instead of
  // painting unstyled for a frame while CSS is still applying, and hide this
  // one so it doesn't flash while navigating.
  keep('tsp-login-fade', '1');
  document.body.style.opacity = '0';
  document.body.style.transition = 'opacity 120ms ease-out';
  setTimeout(() => window.location.assign(loginUrl), 80);
}

async function signIn() {
  // The fetch IS the real login, so credentials (and the Turnstile token,
  // when present) are only sent once. Animate only on confirmed success:
  // Flask redirecting away from the login URL.
  const loginUrl = new URL(form.action || window.location.href, window.location.origin).href;
  const resp = await fetch(loginUrl, {
    method: 'POST', body: new FormData(form), credentials: 'same-origin', redirect: 'follow',
  });
  const finalUrl = new URL(resp.url, window.location.origin).href;
  if (!resp.ok || finalUrl === loginUrl) return refused(await resp.text(), loginUrl);
  return enter(finalUrl).catch(() => window.location.assign(finalUrl));
}

// Left by a sign-in that was refused, or stopped at its two-factor code.
try { sessionStorage.removeItem('tsp-login-enter'); } catch (_) {}
surfaceStashedFlash();
if (form) form.addEventListener('submit', e => {
  const button = form.querySelector('.login-submit');
  if (button) button.classList.add('is-loading');
  if (!plays) { markEntrance(); return; }
  e.preventDefault();
  signIn().catch(() => { form.submit(); });
});

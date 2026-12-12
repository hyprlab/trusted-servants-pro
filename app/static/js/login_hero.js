// SPDX-License-Identifier: AGPL-3.0-or-later
// Paints the sign-in panel (templates/_login_hero.html): the wave
// background when that is the chosen type, then the particle layer.
(function () {
  const hero = document.querySelector('.login-hero');
  const canvas = hero && hero.querySelector('.login-hero-bg');
  if (!hero || !canvas || !window.initLoginFX) return;
  if (hero.dataset.bgColors && window.loginFxUtils) {
    try { window.loginFxUtils.applyBackground(hero, JSON.parse(hero.dataset.bgColors)); } catch (e) {}
  }
  const effect = hero.dataset.effect || 'stars';
  if (effect === 'off') { canvas.remove(); return; }
  if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  window.initLoginFX(canvas, {
    effect: effect,
    speed: parseInt(hero.dataset.speed, 10) || 100,
    size: parseInt(hero.dataset.size, 10) || 100,
    color: hero.dataset.ink || '#ffffff',
    opacity: hero.dataset.opacity == null ? 100 : parseInt(hero.dataset.opacity, 10),
  });
})();

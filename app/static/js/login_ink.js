// SPDX-License-Identifier: AGPL-3.0-or-later
// Settings > Login Screen: whether the preview's text is white or near-black
// on the chosen background. Mirrors "Text contrast" in app/login_bg.py, which
// decides it for the real sign-in screen. Used by login_appearance.js.
"use strict";
{
  const HEX = /^#[0-9a-fA-F]{6}$/;
  const INK_SPLIT = 0.30;
  const DYN_BASE = { light: '#f8fafc', dark: '#0b1220' };
  const DYN_BRAND = '#0b5cff';
  const DYN_COVER = { 'aurora-blobs': 0.6, 'mesh-gradient': 0.7, 'aurora-bands': 0.5 };
  const DYN_RND_LIGHT = { light: 55, dark: 26 };
  const CLASSES = ['on-light', 'on-light-lt', 'on-light-dk'];

  // Of red, green and blue from 0 to 1.
  function ofChannels(rgb) {
    const c = rgb.map(v => (v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4)));
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
  }
  const ofHex = hex => ofChannels([1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255));
  function mean(colors) {
    const v = (colors || []).filter(c => HEX.test(c || '')).map(ofHex);
    return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null;
  }

  // Where the panel's text stands on a picture: the lower two thirds of what
  // an upright panel shows of it.
  function ofImage(img) {
    const W = 18, H = 24, canvas = document.createElement('canvas');
    canvas.width = W;
    canvas.height = H;
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    const k = Math.max(W / img.naturalWidth, H / img.naturalHeight);
    const w = img.naturalWidth * k, h = img.naturalHeight * k;
    ctx.drawImage(img, (W - w) / 2, (H - h) / 2, w, h);
    const d = ctx.getImageData(0, 8, W, H - 8).data;
    let sum = 0;
    for (let i = 0; i < d.length; i += 4) sum += ofChannels([d[i] / 255, d[i + 1] / 255, d[i + 2] / 255]);
    return sum / (d.length / 4);
  }

  const share = (v, d) => { const n = parseFloat(v); return isNaN(n) ? d : Math.max(0, Math.min(100, n)) / 100; };
  function ofPalette(block, m) {
    // The real roll happens per page load; its lightness band is known.
    if (block.randomize_colors) return Math.pow(share(block.rnd_light, DYN_RND_LIGHT[m] / 100), 2.2);
    return mean(block.colors) ?? ofHex(DYN_BRAND);
  }
  function ofDynamic(key, block, m) {
    let pal = ofPalette(block, m);
    pal += (1 - pal) * share(block.pastel, 0);
    const cover = DYN_COVER[key.replace(/-classic$/, '')] || 0.15;
    const w = cover + (1 - cover) * share(block.fill, 0);
    return ofHex(DYN_BASE[m]) * (1 - w) + pal * w;
  }

  // These two say which theme modes the background is light in.
  const same = lum => { const on = lum != null && lum > INK_SPLIT; return { light: on, dark: on }; };
  function dynamic(key, json) {
    if (!key) return { light: true, dark: false };  // the empty preview is var(--panel-2)
    let modes = {};
    try { modes = JSON.parse(json || '{}') || {}; } catch (e) {}
    const on = m => ofDynamic(key, modes[m] || {}, m) > INK_SPLIT;
    return { light: on('light'), dark: on('dark') };
  }

  function apply(el, on) {
    el.classList.remove(...CLASSES);
    if (on.light && on.dark) el.classList.add('on-light');
    else if (on.light) el.classList.add('on-light-lt');
    else if (on.dark) el.classList.add('on-light-dk');
  }

  window.tspLoginInk = { mean, ofImage, same, dynamic, apply };
}

/* The header takes the color of whatever it lies on at the top of the page,
   and shrinks over the first stretch of scrolling. The logo there and in the
   footer is the version that reads best on its background, and a group's
   see-through logo gets a backing where it wouldn't show. Loaded right after
   <main>, so all of it is right the first time the page is drawn. */
"use strict";
{
  const find = () => document.querySelector("[data-mx-header]");
  let header = find();
  const main = document.querySelector("main");
  const SHRUNK_AT = 140;
  const COLOR = /rgba?\([^)]*\)|(?:oklab|oklch|lab|lch|color)\([^)]*\)/g;
  const pen = Object.assign(document.createElement("canvas"), { width: 1, height: 1 })
    .getContext("2d", { willReadFrequently: true });
  let asked = 0;

  const pixel = () => [...pen.getImageData(0, 0, 1, 1).data];
  const clear = () => pen.clearRect(0, 0, 1, 1);
  const paint = color => { pen.fillStyle = color; pen.fillRect(0, 0, 1, 1); };
  function rgba(color) {
    clear();
    paint(color);
    return pixel();
  }

  // ———— The color of one element's own background ————

  /** `a, b(c, d), e` in its parts. */
  function layers(value) {
    const out = [""];
    let depth = 0;
    for (const ch of value) {
      if (ch === "(") depth += 1;
      if (ch === ")") depth -= 1;
      if (ch === "," && !depth) out.push("");
      else out[out.length - 1] += ch;
    }
    return out.map(s => s.trim());
  }
  /** The color a gradient has at the top. */
  function gradientTop(layer) {
    const colors = layer.match(COLOR) || [];
    return /^linear-gradient\((0deg|to top)/.test(layer) ? colors.at(-1) : colors[0];
  }
  function picture(layer) {
    const src = layer.match(/^url\(["']?(.*?)["']?\)$/)?.[1];
    if (!src) return Promise.resolve(null);
    return new Promise(done => {
      const img = new Image();
      img.onload = () => done(img);
      img.onerror = () => done(null);
      img.src = src;
    });
  }
  /** A picture chosen in the page builder: the average of its top strip,
      with the overlays above it. */
  async function layered(style) {
    const all = layers(style.backgroundImage);
    const pictures = await Promise.all(all.map(picture));
    clear();
    paint(style.backgroundColor);
    for (let i = all.length - 1; i >= 0; i--) {
      const img = pictures[i];
      if (img) pen.drawImage(img, 0, 0, img.naturalWidth, Math.max(1, img.naturalHeight / 6), 0, 0, 1, 1);
      else if (gradientTop(all[i])) paint(gradientTop(all[i]));
    }
    return pixel();
  }

  // ———— What the header lies on ————

  /** An element's own background: `{color}`, `{style}` for a picture or a
      gradient, or null. The theme's own bands say their color as
      background-color, under whatever gradient they draw; --mx-own-layers
      marks one an admin changed. */
  function ground(el) {
    const style = getComputedStyle(el), drawn = style.backgroundImage !== "none";
    if (drawn && style.getPropertyValue("--mx-own-layers").trim() === "1") return { style };
    const color = rgba(style.backgroundColor);
    if (color[3] > 127) return { color };
    return drawn ? { style } : null;
  }
  function covers(el, x, y) {
    const r = el.getBoundingClientRect(), top = r.top + scrollY;
    return r.left <= x && r.right >= x && top <= y && top + r.height >= y;
  }
  /** The deepest background at a point of the page. */
  function under(el, x, y) {
    let found = ground(el);
    for (const child of el.children) {
      if (child.getAttribute("aria-hidden") !== "true" && covers(child, x, y)) found = under(child, x, y) || found;
    }
    return found;
  }
  const light = ([r, g, b]) => {
    const [x, y, z] = [r, g, b].map(v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
    return .2126 * x + .7152 * y + .0722 * z;
  };

  // ———— The logo's version for light or for dark backgrounds ————

  const WHITE_TEXT_UNTIL = .3;
  /** How well the parts of a logo that are hardest to see stand out: 1 is not
      at all, and past 4.5 more makes no difference. */
  function reads(tones, ground) {
    const ratios = tones.split(" ")
      .map(tone => (Math.max(tone, ground) + .05) / (Math.min(tone, ground) + .05)).sort((a, b) => a - b);
    return Math.min(4.5, (ratios[0] + ratios[1]) / 2);
  }
  /** The version made for this kind of background, unless the other one reads
      clearly better on it. */
  function showLogo(logo, color) {
    const both = [...logo.querySelectorAll("[data-made-for]")];
    if (both.length < 2) return;
    const ground = light(color);
    const side = ground > WHITE_TEXT_UNTIL ? "light" : "dark";
    const made = both.find(img => img.dataset.madeFor === side), other = both.find(img => img !== made);
    const [own, others] = [made.dataset.tones, other.dataset.tones];
    const swap = own && others && reads(others, ground) > 1.25 * reads(own, ground);
    made.hidden = Boolean(swap);
    other.hidden = !swap;
  }
  const colorOf = spot => spot.color || layered(spot.style);
  /** The nearest background behind an element. */
  function behind(el) {
    let spot = null;
    for (let at = el.parentElement; at && !spot; at = at.parentElement) spot = ground(at);
    return spot ? colorOf(spot) : [255, 255, 255];
  }
  /** The logos outside the header. */
  async function matchLogos() {
    for (const logo of document.querySelectorAll("[data-mx-logo]")) {
      if (header?.contains(logo)) continue;
      const color = behind(logo);
      showLogo(logo, color instanceof Promise ? await color : color);
    }
  }
  window.mxMatchLogos = matchLogos;

  // ———— A group's see-through logo ————

  const BACKINGS = { "#fff": 1, "#17131a": .007 };
  /** White or near black behind one that is hard to see where it lies. */
  async function back(img) {
    const { groupTones: tones } = img.dataset, here = reads(tones, light(await behind(img)));
    const [best] = Object.keys(BACKINGS).sort((a, b) => reads(tones, BACKINGS[b]) - reads(tones, BACKINGS[a]));
    const needs = here < 2 && reads(tones, BACKINGS[best]) > 1.25 * here;
    img.style.setProperty("--back", needs ? best : "transparent");
  }
  const backAll = () => document.querySelectorAll("[data-group-tones]").forEach(back);
  // Lists grow and are searched in place.
  document.addEventListener("load", e => { if (e.target.dataset?.groupTones) back(e.target); }, true);
  addEventListener("mx:swap", backAll);

  async function match() {
    if (!header) return;
    const mine = ++asked;
    const top = main.getBoundingClientRect().top + scrollY;
    const over = parseFloat(getComputedStyle(main).marginTop) < 0;
    header.classList.toggle("is-solid", !over);
    const spot = under(main, innerWidth / 2, top + (over ? header.offsetHeight / 2 : 2));
    const page = rgba(getComputedStyle(document.body).backgroundColor);
    // Set at once, so a page never starts with the wrong text color.
    const color = !spot ? page : spot.color || await layered(spot.style);
    if (mine !== asked) return;
    header.style.setProperty("--mx-head-bg", `rgb(${color.slice(0, 3)})`);
    header.style.setProperty("--mx-head-ink", light(color) > WHITE_TEXT_UNTIL ? "#17131a" : "#fff");
    header.querySelectorAll("[data-mx-logo]").forEach(logo => showLogo(logo, color));
  }
  const matchAll = () => { match(); matchLogos(); backAll(); };

  const shrink = () => header?.style.setProperty("--p", Math.min(1, Math.max(0, scrollY / SHRUNK_AT)).toFixed(3));
  addEventListener("scroll", shrink, { passive: true });
  addEventListener("resize", match);
  /** Again once the backgrounds have eased to their new color. */
  async function matchMode() {
    matchAll();
    const easing = document.getAnimations().filter(a => a.transitionProperty === "background-color");
    await Promise.allSettled(easing.map(a => a.finished));
    matchAll();
  }
  new MutationObserver(matchMode).observe(document.documentElement, { attributeFilter: ["data-theme"] });
  shrink();
  match();
  backAll();
  // In the page builder the first element and the header can change at any
  // moment.
  if (document.body.hasAttribute("data-hw-canvas")) setInterval(() => { header = find(); matchAll(); }, 900);
}

/* The header takes the color of whatever it lies on at the top of the page,
   and shrinks over the first stretch of scrolling. Loaded right after <main>,
   so the color is right the first time the page is drawn. */
"use strict";
{
  const header = document.querySelector("[data-mx-header]");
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
  async function match() {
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
    header.style.setProperty("--mx-head-ink", light(color) > .3 ? "#17131a" : "#fff");
  }

  const shrink = () => header.style.setProperty("--p", Math.min(1, Math.max(0, scrollY / SHRUNK_AT)).toFixed(3));
  addEventListener("scroll", shrink, { passive: true });
  addEventListener("resize", match);
  addEventListener("mx:theme", match);
  shrink();
  match();
  // In the page builder the first element can change at any moment.
  if (document.body.hasAttribute("data-hw-canvas")) setInterval(match, 900);
}

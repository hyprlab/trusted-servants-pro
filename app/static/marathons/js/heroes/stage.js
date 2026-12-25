/* What the moving heroes share: the mouse or finger over the hero, and a
   loop that runs only while the hero can be seen. Each theme's own movement
   is in <hero>.js, named in the hero's data-mx-motion (site.js loads it).
   Visitors who ask their device for less motion get the still hero. */

const LESS = matchMedia("(prefers-reduced-motion: reduce)");

export const clamp = (v, low, high) => Math.min(high, Math.max(low, v));
/** 1 at the middle, fading to 0 about two and a half widths away. */
export const near = (distance, width) => Math.exp(-(distance * distance) / (2 * width * width));
/** Move `from` toward `to` by the same feel at any frame rate. */
export const ease = (from, to, speed, dt) => from + (to - from) * (1 - Math.exp(-speed * dt));

/** Where the pointer is on the hero. `on` rises to 1 while it is over the
    hero and falls to 0 after it leaves; `vx`, `vy` are its speed in pixels a
    second. */
function follow(hero) {
  const p = { x: hero.clientWidth / 2, y: hero.clientHeight / 2, vx: 0, vy: 0, on: 0, over: false, moved: false };
  let last = null;
  const at = e => {
    const box = hero.getBoundingClientRect();
    return { x: e.clientX - box.left, y: e.clientY - box.top, t: e.timeStamp };
  };
  hero.addEventListener("pointermove", e => {
    const now = at(e), passed = last ? (now.t - last.t) / 1000 : 0;
    if (passed > 0 && passed < .12) {
      p.vx = clamp((now.x - last.x) / passed, -4000, 4000);
      p.vy = clamp((now.y - last.y) / passed, -4000, 4000);
    }
    Object.assign(p, { x: now.x, y: now.y, over: true, moved: true });
    last = now;
  }, { passive: true });
  hero.addEventListener("pointerdown", e => Object.assign(p, at(e), { over: true, moved: true }), { passive: true });
  for (const type of ["pointerleave", "pointercancel"]) {
    hero.addEventListener(type, () => { p.over = false; last = null; });
  }
  hero.addEventListener("pointerup", e => { if (e.pointerType !== "mouse") p.over = false; });
  return p;
}

/** Call `frame(seconds, dt, pointer)` on every drawn frame, and `size(width,
    height)` first and whenever the hero changes size. */
export function stage(hero, { frame, size = () => {} }) {
  const pointer = follow(hero);
  let seen = false, room = false, running = 0, before = 0, clock = 0;

  function tick(now) {
    running = 0;
    if (!hero.isConnected || !seen || !room || document.hidden || LESS.matches) return;
    const dt = Math.min(.05, (now - before) / 1000);
    before = now;
    clock += dt;
    pointer.on = ease(pointer.on, pointer.over ? 1 : 0, 5, dt);
    frame(clock, dt, pointer);
    pointer.vx *= Math.exp(-9 * dt);
    pointer.vy *= Math.exp(-9 * dt);
    running = requestAnimationFrame(tick);
  }
  function wake() {
    if (running) return;
    before = performance.now();
    running = requestAnimationFrame(tick);
  }
  // Without a size, as while the builder's canvas opens, nothing can be drawn.
  function measure() {
    room = hero.clientWidth > 0 && hero.clientHeight > 0;
    size(hero.clientWidth, hero.clientHeight);
    if (room) wake();
  }
  new ResizeObserver(measure).observe(hero);
  new IntersectionObserver(([entry]) => { seen = entry.isIntersecting; if (seen) wake(); }).observe(hero);
  document.addEventListener("visibilitychange", wake);
  LESS.addEventListener("change", wake);
  measure();
}

/** A canvas behind the hero's words, as sharp as the screen up to twice. */
export function canvas(parent, name) {
  const el = document.createElement("canvas");
  el.className = name;
  el.setAttribute("aria-hidden", "true");
  parent.prepend(el);
  const pen = el.getContext("2d");
  return {
    pen,
    fit(width, height) {
      const sharp = Math.min(2, devicePixelRatio || 1);
      el.width = Math.round(width * sharp);
      el.height = Math.round(height * sharp);
      pen.setTransform(sharp, 0, 0, sharp, 0, 0);
    },
  };
}
/** A color written any way CSS allows, as "r, g, b" on an element. */
export function rgbOf(el, color) {
  const probe = document.createElement("i");
  probe.style.color = color;
  el.append(probe);
  const pen = Object.assign(document.createElement("canvas"), { width: 1, height: 1 }).getContext("2d");
  pen.fillStyle = getComputedStyle(probe).color;
  pen.fillRect(0, 0, 1, 1);
  probe.remove();
  return pen.getImageData(0, 0, 1, 1).data.slice(0, 3).join(", ");
}

/** A sign beside the mouse that names what it points at: call the result with
    the pointer and `{ name, url, color, ink }`, or null. A click opens it. */
export function pointer(hero, changed = () => {}) {
  const el = Object.assign(document.createElement("span"), { className: "mx-line-sign" });
  el.setAttribute("aria-hidden", "true");
  hero.append(el);
  const editing = document.body.hasAttribute("data-hw-canvas");
  let on = null;
  hero.addEventListener("click", e => {
    if (on && !editing && !e.target.closest("a, button, input, form")) location.assign(on.url);
  });
  return (p, thing) => {
    if (thing?.url !== on?.url) {
      on = thing;
      changed(on);
      hero.style.cursor = on ? "pointer" : "";
      el.classList.toggle("is-on", Boolean(on));
      if (on) el.textContent = on.name;
      if (on) el.style.cssText = `--c: ${on.color}; --ci: ${on.ink}`;
    }
    const left = clamp(p.x, el.offsetWidth / 2 + 10, hero.clientWidth - el.offsetWidth / 2 - 10);
    if (on) el.style.translate = `${left}px ${p.y}px`;
  };
}

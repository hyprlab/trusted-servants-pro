/* Lava Lamp: drops of wax rise while they are warm and sink when they cool.
   The mouse is a hand on the glass: the wax near it warms up and gathers
   there. Drawn on the graphics card; without one the still wax stays. */
import { clamp, ease, near, rgbOf, stage } from "./stage.js";

const DROPS = 16;
const VERTEX = "attribute vec2 at; void main() { gl_Position = vec4(at, 0., 1.); }";
/* The wax is where the drops' pulls add up to more than one, so two that come
   near melt together. A drop alone is a ball: its height falls off with the
   square of the way from its middle, and its slope gives it its light. */
const FRAGMENT = `
precision highp float;
uniform vec2 view; uniform float sharp; uniform vec4 drops[${DROPS}]; uniform vec4 words;
uniform vec3 cool; uniform vec3 warm; uniform vec3 hot;
void main() {
  vec2 p = vec2(gl_FragCoord.x, view.y * sharp - gl_FragCoord.y) / sharp;
  float pull = 0., heat = 0., size = 0.; vec2 slope = vec2(0.);
  for (int i = 0; i < ${DROPS}; i++) {
    vec2 d = p - drops[i].xy;
    float r = drops[i].z * drops[i].z * 1.54, far = dot(d, d) + .35 * r;
    float one = r / far; one *= one;
    pull += one; heat += one * drops[i].w; size += one * drops[i].z;
    slope += -4. * r * r * d / (far * far * far);
  }
  heat /= max(pull, 1e-4);
  float edge = (pull - 1.) / max(length(slope), 1e-5);
  float soft = .8 / min(sharp, 1.);
  float wax = smoothstep(-soft, soft, edge);
  size /= max(pull, 1e-4);
  float high = clamp((1. - 1. / sqrt(max(pull, 1.))) / .65, 0., 1.);
  vec2 lean = -.25 * size * slope / (pull * sqrt(pull) + 1e-4);
  vec3 normal = normalize(vec3(lean, .16 + sqrt(high)));
  float below = clamp(p.y / view.y, 0., 1.);
  vec3 color = mix(cool, warm, clamp(heat * .72 + below * .5 - .16, 0., 1.));
  color = mix(color, hot, clamp(heat * 1.1 + below * .6 - .82, 0., 1.) * .8);
  color *= .74 + .4 * max(dot(normal, normalize(vec3(-.3, .62, .7))), 0.);
  color += hot * pow(1. - normal.z, 2.4) * .34;
  color += vec3(1., .93, .86) * pow(max(dot(normal, normalize(vec3(-.42, -.62, .66))), 0.), 34.) * .62;
  /* Quieter behind the words. */
  vec2 out_ = max(max(words.xy - p, p - words.zw), 0.);
  float quiet = 1. - smoothstep(0., 240., length(out_));
  color = mix(color, cool * .55, quiet * .72);
  float glow = clamp(pull, 0., 1.); glow *= glow * .42 * (1. - wax) * (1. - quiet * .6);
  float grain = (fract(sin(dot(gl_FragCoord.xy, vec2(12.98, 78.23))) * 43758.5) - .5) / 90.;
  gl_FragColor = vec4((color + grain) * wax + warm * glow, wax + glow * .4);
}`;

function program(gl) {
  const made = gl.createProgram();
  for (const [kind, source] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) {
    const shader = gl.createShader(kind);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(made, shader);
  }
  gl.linkProgram(made);
  return gl.getProgramParameter(made, gl.LINK_STATUS) ? made : null;
}

/** The glass: a sheet to draw on, or null where there is no graphics card. */
function glass(parent) {
  const el = Object.assign(document.createElement("canvas"), { className: "mx-glass" });
  const gl = el.getContext("webgl", { alpha: true, premultipliedAlpha: true, antialias: false });
  const made = gl && program(gl);
  if (!made) return null;
  parent.append(el);
  gl.useProgram(made);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.bindAttribLocation(made, 0, "at");
  gl.vertexAttribPointer(gl.getAttribLocation(made, "at"), 2, gl.FLOAT, false, 0, 0);
  const place = name => gl.getUniformLocation(made, name);
  const spots = { view: place("view"), sharp: place("sharp"), drops: place("drops"), words: place("words") };
  let view = [1, 1, []], sharp = Math.min(1.25, devicePixelRatio || 1), slow = 0;
  function fit(w, h, words) {
    view = [w, h, words];
    el.width = Math.round(w * sharp);
    el.height = Math.round(h * sharp);
    gl.viewport(0, 0, el.width, el.height);
    gl.uniform2f(spots.view, w, h);
    gl.uniform1f(spots.sharp, sharp);
    gl.uniform4fv(spots.words, words);
  }
  return {
    fit,
    /** Wax is soft: a computer that can't keep up draws it coarser. */
    spare(dt) {
      slow = dt > .03 ? slow + 1 : Math.max(0, slow - 1);
      if (slow < 12 || sharp < .5) return;
      slow = 0;
      sharp *= .7;
      fit(...view);
    },
    color(name, value) { gl.uniform3fv(place(name), value.split(",").map(v => v / 255)); },
    draw(data) {
      gl.uniform4fv(spots.drops, data);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    },
  };
}

// ———— Wax ————

function pour() {
  return Array.from({ length: DROPS }, (_, i) => ({
    // The first few are the pools it rises from and gathers in.
    pool: i < 5, x: i < 5 ? .52 + i * .13 : .5 + Math.random() * .5, y: Math.random(),
    r: i < 5 ? .13 + (i % 2) * .035 : .055 + Math.random() ** 1.6 * .085,
    heat: Math.random(), vx: 0, vy: 0, phase: Math.random() * 6.3,
  }));
}

function drift(d, view, words, time, dt, p) {
  const { w, h } = view, x = d.x * w, y = d.y * h;
  if (d.pool) {
    d.y = 1.1 + .02 * Math.sin(time * .4 + d.phase) - near(x - p.x, w * .12) * .07 * p.on;
    d.heat = .95;
    return;
  }
  const dx = p.x - x, dy = p.y - y, far = Math.hypot(dx, dy) || 1, hand = near(far, h * .22) * p.on;
  d.heat = clamp(d.heat + ((y / h - .42) * .34 + hand * .55) * dt, 0, 1);
  d.vy += ((.5 - d.heat) * h * .19 - d.vy * .9 + dy * hand * 1.3) * dt;
  d.vx += (Math.sin(time * .3 + d.phase) * w * .012 - d.vx * 1.1 + dx * hand * 1.3) * dt;
  // The wax keeps to the side of the words where there is room for it.
  const over = words[2] + d.r * h * .9 - x;
  if (words[2] < w * .8 && over > 0) d.vx += Math.min(over, 260) * .9 * dt;
  if (x > w - d.r * h * .4) d.vx -= (x - w + d.r * h * .4) * 1.4 * dt;
  d.x += d.vx * dt / w;
  d.y = clamp(d.y + d.vy * dt / h, -.12, 1.14);
}

/** Drops lean on each other, or a hand would pack them into one. */
function part(drops, view, scale, dt) {
  for (const a of drops) {
    for (const b of drops) {
      if (a === b || a.pool || a.follows) continue;
      const dx = (a.x - b.x) * view.w, dy = (a.y - b.y) * view.h, far = Math.hypot(dx, dy) || 1;
      const push = Math.max(0, (a.r + b.r) * scale * 1.2 - far) * 6 * dt;
      a.vx += dx / far * push;
      a.vy += dy / far * push;
    }
  }
}

export default function lamp(hero) {
  const ground = hero.querySelector(".mx-lava"), inner = hero.querySelector(".mx-hero-in");
  const sheet = glass(ground);
  if (!sheet) return;
  ground.classList.add("is-melted");
  sheet.color("cool", rgbOf(hero, "color-mix(in oklab, #d01c58 72%, var(--mx-brand))"));
  sheet.color("warm", rgbOf(hero, "color-mix(in oklab, var(--mx-accent) 66%, #f0225c)"));
  sheet.color("hot", rgbOf(hero, "color-mix(in oklab, var(--mx-accent) 62%, #ffd9a0)"));
  const drops = pour(), data = new Float32Array(DROPS * 4), view = { w: 1, h: 1 };
  let words = [0, 0, 0, 0], hand = 0;
  drops.at(-1).follows = true;

  stage(hero, {
    size(w, h) {
      Object.assign(view, { w, h });
      const box = inner.getBoundingClientRect(), whole = hero.getBoundingClientRect(), left = box.left - whole.left;
      words = [left, box.top - whole.top, left + Math.min(box.width, w * .5), box.bottom - whole.top];
      sheet.fit(w, h, words);
    },
    frame(time, dt, p) {
      hand = ease(hand, p.over ? 1 : 0, 2.6, dt);
      const scale = Math.min(view.h, view.w * .9);
      part(drops, view, scale, dt);
      drops.forEach((d, i) => {
        if (d.follows && hand > .01) {
          d.x = ease(d.x, p.x / view.w, 5, dt * hand);
          d.y = ease(d.y, p.y / view.h, 5, dt * hand);
          d.heat = ease(d.heat, 1, 2, dt);
        } else drift(d, view, words, time, dt, p);
        const r = d.r * scale * (d.follows ? .8 : 1 + .05 * Math.sin(time * .8 + d.phase));
        data.set([d.x * view.w, d.y * view.h, r, d.heat], i * 4);
      });
      sheet.draw(data);
      sheet.spare(dt);
    },
  });
}

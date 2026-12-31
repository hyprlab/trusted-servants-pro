// SPDX-License-Identifier: AGPL-3.0-or-later
// Draws the 3D sign-in transitions, with WebGL 2. A scene (scene_*.js) adds
// itself to TSPTransitions.scenes and draws one moment of its flight into a
// linear HDR picture; lens.js turns that into what is seen, and opens the way
// out unless the scene says it `fades` into the next page by itself. A frame depends
// only on its moment, 0 to 1, so the same code plays the transition, loops
// it in Settings and draws a still.
//
//   TSPTransitions.create(canvas, 'strata', { background: '#fff' })
//     .then(player => player.play({ onEnd }))
//
// create() rejects where the graphics can't do it, and player.pace() where
// they are too slow for it: nothing plays then. WebGL and not WebGPU: browsers offer that one on HTTPS only, and
// Firefox not everywhere.
const T = window.TSPTransitions = window.TSPTransitions || {};
T.scenes = T.scenes || {};
T.DURATION = 2800;  // ms
T.CLOCK = 1.05;  // seconds of a scene's own motion in that: slowed down

const MAX_PIXELS = 1920 * 1080;
// How long a frame may take (ms), and how small its picture may get for that.
const PACE = 12, LEAST = 0.6;
// Drawn by the processor, which is far too slow. The option against it is not
// always followed, so the name has to tell. Firefox gives that right away; the
// others say "WebKit WebGL" and have it in an extension.
const SOFTWARE = /llvmpipe|softpipe|swiftshader|software|basic render/i;
function isSoftware(gl) {
  const name = gl.getParameter(gl.RENDERER);
  const real = /webkit/i.test(name) && gl.getExtension('WEBGL_debug_renderer_info');
  return SOFTWARE.test(real ? gl.getParameter(real.UNMASKED_RENDERER_WEBGL) : name);
}

const HEAD = `#version 300 es
precision highp float;
precision highp int;
precision highp sampler2D;
layout(std140) uniform Frame {
  vec2 size;      // of the picture, in pixels
  float aspect;
  float p;        // moment, 0 to 1
  float time;     // of the scene's own motion, 0 to T.CLOCK, and on while held
  float travel;   // distance flown, 0 to 1
  float speed;    // of the flight, 0 to 1
  float open;     // radius of the way out, in half heights
  vec3 ground;    // color of the page that follows, as displayed
  float seed;
  float appear;   // the scene comes up out of black
  float light;    // 1 when that page is light
  float held;     // how long the flight has been held, counted like p
} F;
mat2 turn(float a) { float c = cos(a), s = sin(a); return mat2(c, s, -s, c); }
`;
const FRAME_FLOATS = 16;
// Where a scene that asks for a `hold` (ms) stays that long before going on.
const HOLD_AT = 0.25;

// ── The flight ─────────────────────────────────────────────────────
// Slow at first, then ever faster. The way out opens during the last
// half and has passed the corners of the screen by the end.
const A = 0.2, B = 0.8, N = 2.9;
const smooth = (a, b, x) => {
  const t = Math.max(0, Math.min(1, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};
function flight(p) {
  return {
    travel: A * p + B * Math.pow(p, N),
    speed: (A + B * N * Math.pow(p, N - 1)) / (A + B * N),
    open: 2.5 * Math.pow(smooth(0.46, 1.02, p), 2.6),
    appear: smooth(0, 0.16, p),
  };
}
/** The travel() of flight(), for a shader that needs another moment's. */
T.TRAVEL = `float travel(float p) { return ${A} * p + ${B} * pow(p, ${N}); }\n`;

// ── Programs ───────────────────────────────────────────────────────
// Covers the picture with one triangle.
T.COVER = `
out vec2 uv;
void main() {
  uv = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
  gl_Position = vec4(uv * 2.0 - 1.0, 0.0, 1.0);
}
`;

/** The start of a shader that paints what is behind a scene. outward() is
    the distance from the middle, in half heights. */
T.BEHIND = `
in vec2 uv;
out vec4 color;
float outward() { return length((uv - 0.5) * vec2(F.aspect, 1.0) * 2.0); }
`;

/** What a shader draws from the seed of a flight, so that no two are alike:
    random numbers by their place in a row, and a wheel of colors. */
T.RANDOM = `
const float PI = 3.14159265, TAU = 6.28318531;

// The nth random number of this flight.
float pick(float n) {
  vec3 q = fract(vec3(F.seed * 71.31 + n * 0.731, F.seed * 37.17 + n * 0.293, F.seed * 13.7 + n * 0.519));
  q += dot(q, q.yzx + 19.19);
  return fract((q.x + q.y) * q.z * 7.3);
}
float between(float n, float a, float b) { return mix(a, b, pick(n)); }
float either(float n) { return pick(n) < 0.5 ? -1.0 : 1.0; }

// The colors as displayed, around and around: gold, yellow, green, mint, cyan,
// azure, blue, violet, magenta, rose, coral. Clear of red.
const float MANY = 11.0;
const vec3 HUES[11] = vec3[11](
  vec3(1.00, 0.68, 0.00), vec3(0.92, 0.95, 0.00), vec3(0.25, 0.95, 0.10), vec3(0.00, 0.95, 0.60), vec3(0.00, 0.90, 1.00), vec3(0.00, 0.50, 1.00),
  vec3(0.14, 0.10, 1.00), vec3(0.50, 0.00, 1.00), vec3(0.90, 0.00, 1.00), vec3(1.00, 0.00, 0.58), vec3(1.00, 0.36, 0.20));
vec3 hue(float x) {
  x = mod(x, MANY);
  int i = int(x);
  float f = fract(x);
  return mix(HUES[i % 11], HUES[(i + 1) % 11], f * f * (3.0 - 2.0 * f));
}
// The same as light, about as strong from color to color: blue is a dark one.
vec3 glow(float x) {
  vec3 c = pow(hue(x), vec3(2.2));
  return c * 0.6 / (0.3 + dot(c, vec3(0.2126, 0.7152, 0.0722)));
}
// Where on the wheel a flight begins, n says which random number: from mint
// to rose. The others turn to mud in the dark; they come in farther on.
float start(float n) { return between(n, 3.2, 9.8); }
`;

/** A program under way; T.create waits for all of them. feedback: outputs
    of the vertex shader to keep in a buffer. */
T.program = function (gl, vertex, fragment, feedback) {
  const program = gl.createProgram();
  [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]].forEach(([type, code]) => {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, HEAD + code);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  });
  if (feedback) gl.transformFeedbackVaryings(program, feedback, gl.INTERLEAVED_ATTRIBS);
  gl.linkProgram(program);
  return program;
};

const pause = ms => new Promise(done => setTimeout(done, ms));

// Asking for the result makes the page wait for the compiler: where the
// browser can't say when it is done, give it a head start.
async function linked(gl, programs) {
  const says = gl.getExtension('KHR_parallel_shader_compile');
  if (!says) await pause(250);
  for (const program of programs) {
    while (says && !gl.isContextLost() && !gl.getProgramParameter(program, says.COMPLETION_STATUS_KHR)) await pause(20);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
      const logs = gl.getAttachedShaders(program).map(shader => gl.getShaderInfoLog(shader));
      throw new Error('Shader: ' + [gl.getProgramInfoLog(program), ...logs].join(' '));
    }
    const frame = gl.getUniformBlockIndex(program, 'Frame');
    if (frame !== gl.INVALID_INDEX) gl.uniformBlockBinding(program, frame, 0);
  }
}

function rgb(color) {
  const c = document.createElement('canvas');
  c.width = c.height = 1;
  const ctx = c.getContext('2d', { willReadFrequently: true });
  ctx.fillStyle = color || '#fff';
  ctx.fillRect(0, 0, 1, 1);
  return Array.from(ctx.getImageData(0, 0, 1, 1).data).slice(0, 3).map(v => v / 255);
}

// Resolves when the graphics card is done with everything asked so far; false
// when it takes longer than any that can keep up.
async function done(gl) {
  const fence = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0), start = performance.now();
  gl.flush();
  while (!gl.isContextLost() && gl.clientWaitSync(fence, 0, 0) === gl.TIMEOUT_EXPIRED) {
    if (performance.now() - start > 700) return false;
    await pause(1);
  }
  gl.deleteSync(fence);
  return !gl.isContextLost();
}

// A page in the background gets no time to measure anything.
const seen = () => new Promise(go => {
  if (!document.hidden) return go();
  document.addEventListener('visibilitychange', () => go(), { once: true });
});

// ── A player: one canvas, one scene ────────────────────────────────
class Player {
  constructor(gl, canvas, key, opts) {
    this.gl = gl;
    this.canvas = canvas;
    this.scene = T.scenes[key];
    this.hold = this.scene.hold || 0;
    this.programs = Object.assign(T.lens.programs(gl), this.scene.programs(gl));
    this.quality = opts.quality || 1;
    this.maxPixels = opts.maxPixels || MAX_PIXELS;
    this.reseed = () => { this.seed = opts.seed ?? Math.random(); };
    this.reseed();
    this.raf = 0;
    this.setBackground(opts.background);
    this.frame = gl.createBuffer();
    gl.bindBuffer(gl.UNIFORM_BUFFER, this.frame);
    gl.bufferData(gl.UNIFORM_BUFFER, FRAME_FLOATS * 4, gl.DYNAMIC_DRAW);
    gl.bindBufferBase(gl.UNIFORM_BUFFER, 0, this.frame);
  }

  async ready() {
    await linked(this.gl, Object.values(this.programs));
    this.state = this.scene.start ? this.scene.start(this) : null;
    return this;
  }

  setBackground(color) {
    this.ground = rgb(color);
    this.light = 0.2126 * this.ground[0] + 0.7152 * this.ground[1] + 0.0722 * this.ground[2] > 0.5 ? 1 : 0;
  }

  // The picture follows the canvas on the page, up to maxPixels.
  fit() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.max(16, this.canvas.clientWidth * dpr);
    const h = Math.max(16, this.canvas.clientHeight * dpr);
    const k = this.quality * Math.min(1, Math.sqrt(this.maxPixels / (w * h)));
    const W = Math.max(16, Math.round(w * k)), H = Math.max(16, Math.round(h * k));
    if (this.sizes && W === this.canvas.width && H === this.canvas.height) return;
    this.canvas.width = W;
    this.canvas.height = H;
    (this.kept || []).forEach(drop => drop());
    this.kept = [];
    const scale = this.scene.scale || 1;
    this.picture = this.target(W * scale, H * scale);
    this.sizes = T.lens.sizes(this, W, H);
  }

  /** An HDR picture to draw on and to read. */
  target(width, height) {
    const { gl } = this;
    const w = Math.max(1, Math.round(width)), h = Math.max(1, Math.round(height));
    const texture = gl.createTexture(), fbo = gl.createFramebuffer();
    gl.bindTexture(gl.TEXTURE_2D, texture);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA16F, w, h);
    [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR],
      [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]
      .forEach(([name, value]) => gl.texParameteri(gl.TEXTURE_2D, name, value));
    gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, 0);
    this.kept.push(() => { gl.deleteTexture(texture); gl.deleteFramebuffer(fbo); });
    return { texture, fbo, width: w, height: h };
  }

  /** Draw on a target from here on; null is the canvas. */
  onto(target) {
    const { gl, canvas } = this;
    gl.bindFramebuffer(gl.FRAMEBUFFER, target ? target.fbo : null);
    gl.viewport(0, 0, target ? target.width : canvas.width, target ? target.height : canvas.height);
  }

  /** Cover a target with a program, reading these textures by name. */
  cover(program, target, textures) {
    const { gl } = this;
    this.onto(target);
    gl.useProgram(program);
    Object.entries(textures || {}).forEach(([name, picture], unit) => {
      gl.activeTexture(gl.TEXTURE0 + unit);
      gl.bindTexture(gl.TEXTURE_2D, picture.texture);
      gl.uniform1i(gl.getUniformLocation(program, name), unit);
    });
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  /** Draw one moment of the flight, or of its hold. */
  draw(p, held = 0) {
    const { gl } = this;
    if (this.gone || gl.isContextLost()) return;
    this.fit();
    const f = flight(p), W = this.canvas.width, H = this.canvas.height;
    gl.bindBuffer(gl.UNIFORM_BUFFER, this.frame);
    gl.bufferSubData(gl.UNIFORM_BUFFER, 0, new Float32Array([
      W, H, W / H, p,
      (p + held) * T.CLOCK, f.travel, f.speed, this.scene.fades ? 0 : f.open,
      ...this.ground, this.seed,
      f.appear, this.light, held, 0,
    ]));
    this.scene.draw(this, this.picture);
    T.lens.draw(this);
  }

  /** Settle on a size this computer can draw in time, by drawing a few frames
      nobody sees. Rejects where that would be too small. */
  async pace() {
    const FRAMES = 4;
    let best = Infinity;
    for (let round = 0; round < 3; round++) {
      await seen();
      const start = performance.now();
      for (let i = 0; i < FRAMES; i++) this.draw(0.3 + 0.15 * i);
      if (!await done(this.gl)) break;
      best = Math.min(best, (performance.now() - start) / FRAMES);
    }
    const quality = Math.sqrt(PACE / best);
    if (!(quality >= LEAST)) throw new Error('Too slow for the transition: ' + best.toFixed(1) + ' ms a frame');
    this.quality = Math.min(this.quality, quality);
  }

  /** Play from the start, each time another one. */
  play({ onEnd } = {}) {
    this.stop();
    this.reseed();
    let start = 0, last = 0, slow = 0;
    const step = now => {
      start = start || now;
      // A computer that can't keep up gets a smaller picture.
      if (last && now - last > 24 && ++slow === 5 && this.quality > 0.4) {
        this.quality *= 0.7;
        slow = 0;
      }
      last = now;
      const past = (now - start) / T.DURATION;
      const held = Math.max(0, Math.min(this.hold / T.DURATION, past - HOLD_AT));
      const p = Math.min(1, past - held);
      this.draw(p, held);
      this.raf = p < 1 ? requestAnimationFrame(step) : 0;
      if (p === 1 && onEnd) onEnd();
    };
    this.raf = requestAnimationFrame(step);
  }

  stop() {
    cancelAnimationFrame(this.raf);
    this.raf = 0;
  }

  destroy() {
    this.stop();
    this.gone = true;
    const end = this.gl.getExtension('WEBGL_lose_context');
    if (end) end.loseContext();  // a page has only so many
  }
}

/** A player for a scene, once its shaders are ready to run. */
T.create = async function (canvas, key, opts) {
  if (!T.scenes[key]) throw new Error('Unknown transition: ' + key);
  const gl = canvas.getContext('webgl2', {
    alpha: false, antialias: false, depth: false, stencil: false,
    powerPreference: 'high-performance', failIfMajorPerformanceCaveat: true,
  });
  if (!gl || isSoftware(gl)) throw new Error('No graphics for WebGL 2');
  if (!gl.getExtension('EXT_color_buffer_float') && !gl.getExtension('EXT_color_buffer_half_float')) {
    throw new Error('No HDR pictures');
  }
  return new Player(gl, canvas, key, opts || {}).ready();
};

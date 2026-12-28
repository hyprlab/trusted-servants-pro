// SPDX-License-Identifier: AGPL-3.0-or-later
// The camera of the 3D sign-in transitions (engine.js): glow, the colors a
// lens pulls apart as the flight speeds up, and the way out, which opens
// onto the color of the page that follows.
const T = window.TSPTransitions = window.TSPTransitions || {};
const GLOW_LEVELS = 5;

const READ = `
uniform sampler2D source;
in vec2 uv;
out vec4 color;
vec3 at(vec2 d) { return textureLod(source, uv + d, 0.0).rgb; }
`;

const SHRINK = READ + `
vec3 shrink() {
  vec2 s = 1.0 / vec2(textureSize(source, 0));
  vec3 c = at(vec2(0.0)) * 0.125;
  c += (at(s * vec2(-1, -1)) + at(s * vec2(1, -1)) + at(s * vec2(-1, 1)) + at(s * vec2(1, 1))) * 0.125;
  c += (at(s * vec2(-2, 0)) + at(s * vec2(2, 0)) + at(s * vec2(0, -2)) + at(s * vec2(0, 2))) * 0.0625;
  c += (at(s * vec2(-2, -2)) + at(s * vec2(2, -2)) + at(s * vec2(-2, 2)) + at(s * vec2(2, 2))) * 0.03125;
  return c;
}
`;

// Only what is bright glows, and the brightest is held back or it flickers.
const FIRST = SHRINK + `
void main() {
  vec3 c = max(shrink(), vec3(0.0));
  float peak = max(c.r, max(c.g, c.b));
  color = vec4(c * smoothstep(0.35, 1.3, peak) / (1.0 + peak * 0.3), 1.0);
}
`;
const DOWN = SHRINK + 'void main() { color = vec4(shrink(), 1.0); }';

const UP = READ + `
void main() {
  vec2 s = 1.0 / vec2(textureSize(source, 0));
  vec3 c = at(vec2(0.0)) * 4.0;
  c += (at(s * vec2(-1, 0)) + at(s * vec2(1, 0)) + at(s * vec2(0, -1)) + at(s * vec2(0, 1))) * 2.0;
  c += at(s * vec2(-1, -1)) + at(s * vec2(1, -1)) + at(s * vec2(-1, 1)) + at(s * vec2(1, 1));
  color = vec4(c / 16.0, 1.0);
}
`;

const SEEN = `
uniform sampler2D scene, glow;
in vec2 uv;
out vec4 color;

const int STEPS = 14;

float hash(vec2 p) {
  vec3 q = fract(vec3(p.xyx) * 0.1031);
  q += dot(q, q.yzx + 33.33);
  return fract((q.x + q.y) * q.z);
}

// How much of each channel a wavelength carries, red (0) to violet (1).
vec3 spectrum(float f) {
  vec3 d = (vec3(f) - vec3(0.16, 0.5, 0.84)) / 0.24;
  return exp(-d * d);
}

vec3 filmic(vec3 x) {
  return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
}

void main() {
  vec2 c = (uv - 0.5) * vec2(F.aspect, 1.0) * 2.0;   // half heights from the middle
  float r = length(c);
  float grain = hash(gl_FragCoord.xy + fract(F.time) * 97.0);

  // The picture bulges with speed, and each wavelength by its own amount:
  // colors part along the direction of travel, most at the edges.
  float bulge = 1.0 - F.speed * 0.10 * (1.0 - r * r * 0.22);
  float part = (0.035 + 0.19 * pow(F.speed, 1.6)) * smoothstep(0.0, 1.5, r + 0.12);
  vec3 sum = vec3(0.0), halo = vec3(0.0), weight = vec3(0.0);
  for (int i = 0; i < STEPS; i++) {
    float f = (float(i) + grain) / float(STEPS);
    vec3 w = spectrum(f);
    vec2 from = 0.5 + (uv - 0.5) * bulge * (1.0 - part * (f - 0.35));
    sum += textureLod(scene, from, 0.0).rgb * w;
    halo += textureLod(glow, from, 0.0).rgb * w;
    weight += w;
  }
  vec3 shown = sum / weight + halo / weight * 0.11;
  shown *= F.appear;
  shown *= 1.0 - 0.28 * smoothstep(0.7, 2.1, r);
  shown = pow(filmic(shown), vec3(1.0 / 2.2));

  // The way out: a bright, parted rim ahead of the page's own color.
  float wide = 0.02 + F.open * 0.16;
  vec3 edge = F.open * (1.0 + vec3(0.10, 0.0, -0.10) * (0.35 + F.speed));
  vec3 rim = exp(-abs(vec3(r) - edge) / (wide * 0.55)) * smoothstep(0.0, 0.12, F.open);
  shown += rim * mix(0.75, 0.35, F.light) * (1.0 - smoothstep(1.6, 2.4, F.open));
  vec3 through = 1.0 - smoothstep(edge - wide, edge + wide * 0.35, vec3(r));
  shown = mix(shown, F.ground, through * smoothstep(0.0, 0.05, F.open));
  shown = mix(shown, F.ground, smoothstep(0.90, 0.995, F.p));

  shown += (grain - 0.5) / 255.0 * 1.5 * (1.0 - step(0.995, F.p));
  color = vec4(shown, 1.0);
}
`;

/** The passes after a scene. */
T.lens = {
  programs: gl => ({
    first: T.program(gl, T.COVER, FIRST),
    down: T.program(gl, T.COVER, DOWN),
    up: T.program(gl, T.COVER, UP),
    seen: T.program(gl, T.COVER, SEEN),
  }),

  /** The glow's pictures for a player of this size, each half the last. */
  sizes(player, width, height) {
    return Array.from({ length: GLOW_LEVELS }, (_, i) =>
      player.target(width / Math.pow(2, i + 1), height / Math.pow(2, i + 1)));
  },

  draw(player) {
    const { gl, programs, picture, sizes } = player;
    sizes.forEach((level, i) => {
      player.cover(i ? programs.down : programs.first, level, { source: i ? sizes[i - 1] : picture });
    });
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    for (let i = GLOW_LEVELS - 1; i > 0; i--) player.cover(programs.up, sizes[i - 1], { source: sizes[i] });
    gl.disable(gl.BLEND);
    player.cover(programs.seen, null, { scene: picture, glow: sizes[0] });
  },
};

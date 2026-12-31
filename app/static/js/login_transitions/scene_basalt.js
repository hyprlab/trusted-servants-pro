// SPDX-License-Identifier: AGPL-3.0-or-later
// "Basalt": a low flight between two fields of crystal cubes that rise and
// sink in slow waves. They float apart, with the dark behind them. Light bends
// through a cube, every color by its own amount, and leaves by another side.
// The stones, their size, how they are laid out and turned, and which way the
// fields lean are drawn anew each time it plays.
const T = window.TSPTransitions = window.TSPTransitions || {};
T.scenes = T.scenes || {};

const BASALT = `
in vec2 uv;
out vec4 color;

const int CELLS = 64;       // a ray passes at most
const float CELL = 0.96;    // a cube's share of a field
const float LENGTH = 8.5;   // of the flight
const float ROOM = 1.08;    // from the way to a field at rest
const float BEVEL = 0.032;   // cut off a cube's edges
const int PLANES = 18;

// Of this flight, set at the start of main().
float side;                 // of its largest cubes
float order;                // how the cubes are laid out
float spin;                 // how they are turned
vec3 gems[3];
// Of the cube at hand.
float halfway;              // from its middle to a side
mat2 turned;

float chance(vec2 cell, float n) { return fract(sin(dot(cell, vec2(127.1, 311.7)) + n * 17.3) * 43758.5453); }

// Whether a place holds a cube: about six in ten do. Mostly by turns like the
// squares of a chessboard, so that no large hole is left, or in rows.
bool held(vec2 cell, float s) {
  float by = order < 0.55 ? cell.x + cell.y : order < 0.75 ? cell.x : cell.y;
  return chance(cell, 9.0 + s) < (mod(by, 2.0) < 0.5 ? 0.95 : 0.25);
}

// How far a cube stands out toward the way. s: 1 above, -1 below.
float height(vec2 cell, float s) {
  vec2 q = cell * CELL * between(30.0, 0.6, 1.5);
  float wave = sin(q.x * 1.1 + s + pick(31.0) * TAU) * cos(q.y * 0.75 + F.time * 0.8 * s) + sin(q.x * 0.5 - q.y * 0.9 + F.time * 0.7);
  return wave * between(32.0, 0.06, 0.24) + chance(cell, s) * between(33.0, 0.10, 0.60) + between(34.0, 0.0, 0.45) * smoothstep(0.5, 2.8, abs(cell.x * CELL));
}

// A plane of a cube around 0, by the way it faces and how far out it is; y
// points toward the way. The top, sides, upright edges and top edges, then
// the bottom and its edges.
vec4 plane(int i) {
  if (i == 0 || i == 13) return vec4(0.0, i == 0 ? 1.0 : -1.0, 0.0, halfway);
  float a = float((i - 1) % 4) * 1.5707963;
  if (i < 5) return vec4(cos(a), 0.0, sin(a), halfway);
  float slope = (halfway * 2.0 - BEVEL) * 0.70710678;
  if (i < 9) { a += 0.7853982; return vec4(cos(a), 0.0, sin(a), slope); }
  if (i > 13) a = float(i - 14) * 1.5707963;
  return vec4(vec3(cos(a), i < 13 ? 1.0 : -1.0, sin(a)) * 0.70710678, slope);
}

// Where a ray enters a cube: distance, and the plane; -1 if it misses.
float enter(vec3 at, vec3 ray, out int which) {
  float from = 0.0, to = 1e3;
  which = -1;
  for (int i = 0; i < PLANES; i++) {
    vec4 f = plane(i);
    float toward = dot(f.xyz, ray), t = (f.w - dot(f.xyz, at)) / toward;
    if (toward < 0.0) { if (t > from) { from = t; which = i; } } else to = min(to, t);
  }
  return which >= 0 && from < to ? from : -1.0;
}

// Where a ray inside a cube meets its far side.
vec4 leave(vec3 at, vec3 ray) {
  vec4 found = vec4(0.0, 1.0, 0.0, 1.6);
  for (int i = 0; i < PLANES; i++) {
    vec4 f = plane(i);
    float toward = dot(f.xyz, ray);
    if (toward < 1e-4) continue;
    float t = (f.w - dot(f.xyz, at)) / toward;
    if (t > 1e-4 && t < found.w) found = vec4(f.xyz, t);
  }
  return found;
}

// The light around a cube: the end of the way, and rows of soft lamps,
// near enough that they shift across a side.
float lights(vec3 at, vec3 d) {
  at.xz = at.xz * turned;
  d.xz = d.xz * turned;
  float end = pow(max(d.z, 0.0), 22.0) * (1.4 + 2.4 * F.travel);
  vec2 h = at.xz * 2.6 + d.xz * 1.5 / (0.45 + abs(d.y));
  float lamp = sin(h.x * 2.3 + 1.0 + F.time * 0.5) * sin(h.y * 2.0 + pick(35.0) * TAU);
  return end + smoothstep(0.10, 0.75, lamp) * smoothstep(-0.7, 0.4, d.y) * 1.7 + 0.015 + 0.06 * max(d.y, 0.0);
}

// One color's way through a cube: in, off a far side, and out.
float through(vec3 at, vec3 ray, vec3 n, float bends, float dims) {
  vec3 d = refract(ray, n, 1.0 / bends);
  vec4 far = leave(at, d);
  float gone = far.w, sum = 0.0;
  vec3 out1 = refract(d, -far.xyz, bends);
  if (dot(out1, out1) > 0.0) sum += lights(at + d * far.w, out1) * exp(-gone * dims) * 0.6;
  at += d * far.w;
  d = reflect(d, far.xyz);
  far = leave(at, d);
  gone += far.w;
  vec3 out2 = refract(d, -far.xyz, bends);
  return sum + lights(at + d * far.w, dot(out2, out2) > 0.0 ? out2 : reflect(d, far.xyz)) * exp(-gone * dims) * 0.9;
}

// A cube where a ray meets it.
vec3 crystal(vec3 at, vec3 ray, vec2 cell, int which, float pixel) {
  vec3 n = plane(which).xyz;
  // A side is cut like an emerald: a flat table, and four slopes around it.
  vec3 on = at * (1.0 - abs(n)), size = abs(on);
  float most = max(size.x, max(size.y, size.z));
  bool bevel = which > 4 && which != 13;
  if (!bevel) n = normalize(n + sign(on) * step(vec3(most), size) * 0.22 * smoothstep(-pixel, pixel, most - halfway * 0.62));
  float fresnel = 0.05 + 0.95 * pow(1.0 - clamp(-dot(n, ray), 0.0, 1.0), 5.0);
  // One of three stones, more of one here and of another there.
  float kind = chance(cell, 5.0), stone = kind + 0.25 * sin(cell.y * 0.21 + pick(36.0) * TAU);
  vec3 hue = mix(mix(gems[0], gems[1], smoothstep(0.20, 0.60, stone)), gems[2], smoothstep(0.86, 0.98, stone));
  vec3 dims = (1.05 - hue) * 1.7;
  vec3 c = vec3(through(at, ray, n, 1.33, dims.r), through(at, ray, n, 1.47, dims.g), through(at, ray, n, 1.63, dims.b));
  c = c * (0.22 + hue) * 1.15;
  vec3 mirrored = reflect(ray, n), apart = n * 0.10;
  c += vec3(lights(at, mirrored - apart), lights(at, mirrored), lights(at, mirrored + apart)) * (0.25 + hue) * fresnel;

  // A light rises in each, in waves that run ahead.
  float run = pow(0.5 + 0.5 * sin(cell.y * 0.42 - F.time * 5.0 + kind * 1.6 + pick(37.0) * TAU), 5.0);
  c += hue * (0.02 + 0.30 * run) * exp((at.y - halfway) * 1.4);

  // Tops catch more light than sides, and the beveled edges the most, its
  // colors parted.
  c *= which == 0 ? 1.0 : 0.62;
  float edge = bevel ? 0.0 : halfway - BEVEL - most;
  vec3 line = (vec3(edge) - vec3(0.0, 1.0, 2.0) * 0.006) / (0.007 + pixel);
  float fine = min(BEVEL / (pixel * 3.0), 1.0);
  return c + exp(-max(line, 0.0) * 1.6) * (0.18 + 0.70 * run) * (bevel ? 1.0 : 0.55) * fine * mix(hue, vec3(0.9), 0.35);
}

// The wheel without its yellows and greens, there and back.
vec3 gem(float x) {
  const float LOW = 2.8, WIDE = 8.2;
  vec3 c = glow(LOW + WIDE - abs(WIDE - mod(x - LOW, 2.0 * WIDE)));
  return min(c / max(c.r, max(c.g, c.b)) + 0.05, 1.0);
}
// What this flight is made of. Its colors: two that are near each other on
// the wheel, and a few cubes in one from farther off.
void draw_lots() {
  order = pick(1.0);
  spin = pick(2.0);
  side = spin < 0.4 ? between(3.0, 0.58, 0.76) : between(3.0, 0.54, 0.66);
  float first = start(4.0), way = either(5.0);
  gems[0] = gem(first);
  gems[1] = gem(first + way * between(6.0, 1.0, 2.6));
  gems[2] = gem(first + way * between(7.0, 3.6, 6.0));
}

void main() {
  draw_lots();
  vec2 c = (uv - 0.5) * vec2(F.aspect, 1.0) * 2.0;
  // The fields lie below and above, stand left and right, or lean.
  float lean = pick(8.0);
  c = turn(either(9.0) * (lean < 0.4 ? 0.12 * pick(10.0) : lean < 0.6 ? 1.5707963 : between(10.0, 0.3, 1.1))) * c;
  float z0 = F.travel * LENGTH, r = length(c);
  vec3 from = vec3(sin(z0 * 0.25 + pick(11.0) * TAU) * 0.35, 0.0, z0);
  vec3 ray = normalize(vec3(turn(0.10 * cos(z0 * 0.25 + pick(11.0) * TAU) + F.travel * either(12.0) * between(13.0, 0.05, 0.5)) * c, 1.3 - F.speed * 0.19));
  ray += vec3(equal(ray, vec3(0.0))) * 1e-5;
  float s = ray.y < 0.0 ? -1.0 : 1.0;

  vec3 haze = mix(vec3(0.004, 0.005, 0.016) + gems[0] * 0.014, mix(gems[0], gems[1], 0.5) * 0.7, exp(-r * 2.4)) * (0.35 + 0.9 * F.travel);
  haze += mix(gems[1], vec3(1.0), 0.8) * exp(-r * (8.0 - 4.5 * F.travel)) * (0.45 + 2.4 * F.travel);

  vec2 cell = floor(from.xz / CELL), way = sign(ray.xz), stride = CELL / abs(ray.xz);
  vec2 next = ((cell + max(way, 0.0)) * CELL - from.xz) / ray.xz;
  // Between the cubes it is dark.
  vec3 seen = haze * mix(1.0, 0.10, smoothstep(0.03, 0.22, abs(ray.y))) + vec3(0.003, 0.004, 0.010) + gems[0] * 0.008, mirrored = vec3(ray.x, -abs(ray.y), ray.z);
  for (int i = 0; i < CELLS; i++) {
    float top = ROOM - height(cell, s), end = min(next.x, next.y);
    if (abs(ray.y) * end > top - 0.12 && held(cell, s)) {
      // Level with the way, at an angle to it, or each turning by itself.
      float angle = spin < 0.4 ? 0.0 : spin < 0.6 ? 0.7853982 : (chance(cell, 7.0 + s) - 0.5) * 3.0 + F.time * (chance(cell, 8.0 + s) - 0.5) * 2.4;
      halfway = side * 0.5 * mix(1.0, 0.72, pow(chance(cell, 11.0 + s), 2.0));
      turned = turn(angle);
      float spare = max(CELL - halfway * 2.0 * (abs(cos(angle)) + abs(sin(angle))), 0.0);
      vec2 middle = (cell + 0.5) * CELL + (vec2(chance(cell, 1.0 + s), chance(cell, 3.0 + s)) - 0.5) * spare;
      vec3 at = vec3(from.x - middle.x, top + halfway, from.z - middle.y), toward = mirrored;
      at.xz = turned * at.xz;
      toward.xz = turned * toward.xz;
      int which;
      float hit = enter(at, toward, which);
      if (hit > 0.0) {
        vec3 lit = crystal(at + toward * hit, toward, cell, which, 2.0 * hit / F.size.y);
        seen = mix(haze, lit, exp(-max(hit - 1.5, 0.0) * 0.15) * smoothstep(0.1, 0.9, hit));
        break;
      }
    }
    if (next.x < next.y) { next.x += stride.x; cell.x += way.x; } else { next.y += stride.y; cell.y += way.y; }
  }
  color = vec4(seen, 1.0);
}
`;

T.scenes.basalt = {
  programs: gl => ({ basalt: T.program(gl, T.COVER, T.RANDOM + BASALT) }),
  draw: (player, picture) => player.cover(player.programs.basalt, picture),
};

// SPDX-License-Identifier: AGPL-3.0-or-later
// "Spectrum": soft bands of color that bend, turn and stream past. What they
// run along, how they bend, how many there are and which colors are wide or
// narrow is drawn anew each time it plays.
const T = window.TSPTransitions = window.TSPTransitions || {};
T.scenes = T.scenes || {};

const SPECTRUM = `
in vec2 uv;
out vec4 color;

const float TAU = 6.28318;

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

// What the lens has to be given to show a color as it is: its film undone.
vec3 lit(vec3 shown) {
  vec3 y = pow(min(shown, vec3(0.96)), vec3(2.2));
  vec3 b = 0.59 * y - 0.03, a = 2.51 - 2.43 * y;
  return (b + sqrt(b * b + 0.56 * y * a)) / (2.0 * a);
}

// Bends a place, each wave on top of the last. n says which random numbers.
vec2 bend(vec2 at, float n, float time) {
  float much = between(n, 0.35, 1.15), size = between(n + 1.0, 0.8, 1.9);
  for (float i = 0.0; i < 3.0; i++) {
    float lean = pick(n + 2.0 + i) * TAU, pace = either(n + 6.0 + i) * between(n + 10.0 + i, 0.8, 1.9);
    vec2 along = vec2(cos(lean), sin(lean));
    at += vec2(-along.y, along.x) * sin(dot(at, along) * size + pick(n + 14.0 + i) * TAU + time * pace) * much / size;
    size *= between(n + 18.0 + i, 1.25, 1.7);
    much *= 0.72;
  }
  return at;
}

// What the bands run along: straight, an arc, rings, the lines between two
// points, or a saddle. n says which random numbers.
float form(vec2 at, float n) {
  float kind = pick(n) * 5.0, lean = pick(n + 1.0) * TAU;
  vec2 off = vec2(cos(lean), sin(lean));
  if (kind < 1.0) return at.x;
  if (kind < 1.8) return length(at - off * 2.6) * 1.1;
  if (kind < 3.0) return sqrt(dot(at - off * 0.6, at - off * 0.6) + 0.12) * 1.35;
  if (kind < 4.1) { vec2 a = at - off, b = at + off; return sqrt(dot(a, a) + 0.1) - sqrt(dot(b, b) + 0.1) + 0.4 * dot(at, off.yx); }
  return (at.x * at.x - at.y * at.y) * 0.55 + at.x * 0.4;
}

void main() {
  vec2 c = (uv - 0.5) * vec2(F.aspect, 1.0) * 2.0;
  float time = F.time * 2.0 + F.travel * 1.5;
  // Forward: what is ahead grows.
  vec2 at = turn(pick(1.0) * TAU + either(2.0) * between(3.0, 0.2, 0.9) * F.travel) * c * mix(1.25, 0.55, F.travel);

  vec2 bent = bend(at, 20.0, time);
  float x = form(bent, 50.0) * between(4.0, 1.3, 4.6) + pick(5.0) * MANY + either(6.0) * (F.travel * between(7.0, 1.5, 4.0) + F.time);
  // Some colors get wide and others narrow.
  x += between(8.0, 0.2, 0.8) * sin(x * between(9.0, 0.7, 1.3) + pick(10.0) * TAU);

  // Another part of the spectrum swells up here and there.
  vec2 over = bend(turn(pick(11.0) * TAU) * at * 0.8, 70.0, -time);
  float swell = smoothstep(-0.7, 1.0, sin(over.x * between(12.0, 0.9, 1.7) + pick(13.0) * TAU + time * 0.5));
  x += swell * between(14.0, 0.0, 4.0) * either(15.0);

  // Now and then only a part of it, there and back.
  float part = between(16.0, 5.0, 7.5);
  if (pick(17.0) < 0.25) x = pick(18.0) * MANY + part * (0.5 - 0.5 * cos(x * 0.55));

  // As bright in the corners, which the lens darkens.
  float r = length(c), corner = 1.0 - 0.28 * smoothstep(0.7, 2.1, r);
  vec3 shown = hue(x) * (0.96 + 0.04 * sin(over.y * 1.3 + bent.x + time * 0.7));
  // It melts into the page that follows, from the middle out.
  shown = mix(shown, F.ground, smoothstep(0.0, 1.0, (F.p - 0.60 - 0.07 * r) / 0.27));
  color = vec4(lit(shown) * 0.8 / corner, 1.0);
}
`;

T.scenes.spectrum = {
  fades: true,
  programs: gl => ({ spectrum: T.program(gl, T.COVER, SPECTRUM) }),
  draw: (player, picture) => player.cover(player.programs.spectrum, picture),
};

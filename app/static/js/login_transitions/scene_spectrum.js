// SPDX-License-Identifier: AGPL-3.0-or-later
// "Spectrum": a flight through panes of cut glass. White light comes from far
// ahead, and every facet on the way bends each wavelength by its own amount,
// so it arrives as rainbows that break at the facets' edges. The cut, the
// light's pattern, its colors and the turns are drawn anew each time it plays.
const T = window.TSPTransitions = window.TSPTransitions || {};
T.scenes = T.scenes || {};

const SPECTRUM = `
in vec2 uv;
out vec4 color;

const int PANES = 4;
const float GAP = 1.9;      // between panes
const float LENGTH = 7.5;   // of the flight
const float TAU = 6.28318;

// The nth random number of this flight.
float pick(float n) {
  vec3 q = fract(vec3(F.seed * 71.31 + n * 0.731, F.seed * 37.17 + n * 0.293, F.seed * 13.7 + n * 0.519));
  q += dot(q, q.yzx + 19.19);
  return fract((q.x + q.y) * q.z * 7.3);
}
vec2 chance(vec2 p) {
  vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973) + F.seed);
  q += dot(q, q.yzx + 33.33);
  return fract((q.xx + q.yz) * q.zy);
}

// Which facet of a cut a place is on (xy), and how far from its edge (z).
vec3 shards(vec2 at) {
  vec2 cell = floor(at), in_ = at - cell, near, own;
  float best = 9.0, edge = 9.0;
  for (int i = 0; i < 9; i++) {
    vec2 g = vec2(i % 3 - 1, i / 3 - 1), d = g + chance(cell + g) - in_;
    if (dot(d, d) < best) { best = dot(d, d); near = d; own = cell + g; }
  }
  for (int i = 0; i < 25; i++) {
    vec2 g = vec2(i % 5 - 2, i / 5 - 2), d = g + own - cell;
    d += chance(cell + d) - in_;
    vec2 apart = d - near;
    if (dot(apart, apart) > 1e-4) edge = min(edge, dot(0.5 * (d + near), normalize(apart)));
  }
  return vec3(own, edge);
}
vec3 triangles(vec2 at) {
  vec2 s = vec2(at.x - at.y * 0.57735, at.y * 1.1547), cell = floor(s), f = s - cell;
  float up = step(1.0, f.x + f.y);
  f = mix(f, 1.0 - f, up);
  return vec3(cell * 2.0 + up, min(min(f.x, f.y), 1.0 - f.x - f.y) * 0.866);
}
vec3 facet(vec2 at, float cut) {
  if (cut < 0.30) return shards(at * vec2(0.45, 1.25));
  if (cut < 0.65) return triangles(at * 0.85);
  // Slats, broken here and there.
  float row = floor(at.y * 1.4), run = at.x * 0.33 + chance(vec2(row, 3.0)).x * 7.0;
  vec2 f = vec2(fract(run) / 0.33, fract(at.y * 1.4) / 1.4);
  return vec3(floor(run), row, min(min(f.x, 1.0 / 0.33 - f.x), min(f.y, 1.0 / 1.4 - f.y)));
}

// Where in the spectrum a direction looks: along straight bands, or around the
// middle in rings or spirals, and always moving outward.
float place(vec2 at) {
  float r = length(at) + 0.08;
  float straight = at.y * mix(0.7, 1.4, pick(4.0)) - F.travel * 1.6;
  float around = 0.9 * log(r) - F.travel * 2.0 + atan(at.y, at.x) / TAU * floor(pick(4.0) * 3.0) * 2.0;
  return mix(straight, around, step(0.6, pick(3.0))) + pick(5.0) - F.time * 0.06;
}

// The lines in it, each of its own strength and width, like those a glowing
// gas has. x runs along the spectrum.
float emission(float x, float pixel) {
  float sum = 0.0;
  for (int i = -1; i <= 1; i++) {
    float n = floor(x) + float(i);
    vec2 own = chance(vec2(n, 23.0));
    float far = abs(x - n - own.x), wide = mix(0.015, 0.16, own.y * own.y * own.y);
    sum += exp(-far * far / (wide * wide + pixel * pixel)) * mix(1.6, 0.6, own.y) * (0.5 + 0.5 * sin(F.time * 5.0 + n * 2.3));
    sum += 0.12 * exp(-far * 5.0);
  }
  return sum;
}

// The spectrum, end to end and around: gold, rose, magenta, violet, blue,
// cyan, green, lime.
const vec3 HUES[8] = vec3[8](
  vec3(1.00, 0.46, 0.04), vec3(1.00, 0.10, 0.20), vec3(0.80, 0.04, 0.72), vec3(0.24, 0.05, 1.00),
  vec3(0.02, 0.20, 1.00), vec3(0.00, 0.56, 0.80), vec3(0.04, 0.72, 0.30), vec3(0.55, 0.78, 0.05));
vec3 hue(float w) {
  float x = fract(w * 0.5) * 8.0, f = fract(x);
  return mix(HUES[int(x) % 8], HUES[(int(x) + 1) % 8], f * f * (3.0 - 2.0 * f));
}

vec3 light(vec2 at, float pixel) {
  float w = place(at), dense = mix(3.0, 7.0, pick(9.0));
  float swell = 0.5 + 0.5 * sin(w * mix(3.0, 6.0, pick(11.0)) + pick(10.0) * TAU + F.time * 1.5);
  float shine = emission(w * dense, pixel * dense) + 0.45 * emission(w * dense * 3.1 + 40.0, pixel * dense * 3.1);
  return hue(w) * (0.06 + 0.62 * swell + shine * (0.45 + 0.85 * swell)) + 0.16 * shine * shine * swell;
}

void main() {
  vec2 c = (uv - 0.5) * vec2(F.aspect, 1.0) * 2.0;
  float r = length(c), eye = F.travel * LENGTH, lean = pick(1.0) * TAU, cut = pick(2.0);
  float roll = (pick(6.0) - 0.5) * 1.6;
  vec2 ray = turn(lean + roll * F.travel) * c / (1.25 - F.speed * 0.25);

  // Through the panes, near to far, adding up how much they bend the ray.
  vec2 bent = vec2(0.0);
  vec3 lines = vec3(0.0);
  float glass = 1.0;
  float first = floor(eye / GAP) + 1.0, size = mix(0.24, 0.42, pick(8.0));
  for (int i = 0; i < PANES; i++) {
    float k = first + float(i), ahead = k * GAP - eye;
    vec2 at = turn(k * 2.4 * pick(7.0)) * (ray * ahead + bent * 0.35) + chance(vec2(k, 5.0)) * 40.0;
    vec3 on = facet(at * size, cut);
    float there = smoothstep(0.0, 1.2, ahead) * smoothstep(float(PANES) * GAP, float(PANES - 2) * GAP, ahead);
    bent += (chance(on.xy + k * 17.0) - 0.5) * there * 0.85;
    float pixel = 2.0 * ahead * size / F.size.y;
    vec3 off = (vec3(on.z) - vec3(0.0, 1.0, 2.0) * 0.004) / (0.003 + pixel);
    lines += exp(-off * off) * there * chance(on.xy + 3.0).x;
    // Some facets let more light through than others, most of it near an edge.
    vec2 own = chance(on.xy + k * 5.0);
    glass *= mix(1.0, mix(0.35, 1.25, own.x) + 0.5 * own.y * exp(-on.z * 7.0), there);
  }

  // The colors part where the light was bent, each channel by its own amount.
  float pixel = 1.2 / F.size.y, part = 0.10 + 0.10 * F.speed;
  vec3 seen = vec3(
    light(ray + bent * (1.0 - part), pixel).r,
    light(ray + bent, pixel).g,
    light(ray + bent * (1.0 + part), pixel).b);

  vec3 ahead = vec3(0.9, 0.95, 1.0) * exp(-r * (7.0 - 3.0 * F.travel)) * (0.04 + 1.1 * F.travel * F.travel);
  color = vec4(seen * glass + lines * (0.05 + 0.8 * seen) + ahead, 1.0);
}
`;

T.scenes.spectrum = {
  programs: gl => ({ spectrum: T.program(gl, T.COVER, SPECTRUM) }),
  draw: (player, picture) => player.cover(player.programs.spectrum, picture),
};

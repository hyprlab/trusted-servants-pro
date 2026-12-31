// SPDX-License-Identifier: AGPL-3.0-or-later
// "Strata": a flight through sheets of glass, one close behind the other.
// Each has an opening, a little unlike the one before, and light runs in
// its cut edge, so together they read as the contours of a landscape. The
// shape of the openings, how they turn, how close the sheets stand and their
// colors are drawn anew each time it plays.
const T = window.TSPTransitions = window.TSPTransitions || {};
T.scenes = T.scenes || {};

const STRATA = `
in vec2 uv;
out vec4 color;

const int SHEETS = 44;
const float LENGTH = 9.5;   // of the flight
const float LENS = 1.3;

// Of this flight, set at the start of main().
float gap;                  // between sheets
float kind, sides, corner;  // of the opening
float twist, swing, facing; // how it turns from sheet to sheet
float first, sweep;         // its colors

vec2 way(float z) { return vec2(sin(z * 0.21 + pick(1.0) * TAU), cos(z * 0.17 + pick(2.0) * TAU)) * 0.26; }

// How far a place is from the edge of a shape, inside < 0. Even sides, r
// from the middle to each, with round corners.
float even(vec2 at, float r) {
  float part = PI / sides, a = mod(atan(at.y, at.x) + part, 2.0 * part) - part;
  vec2 q = length(at) * vec2(cos(a), abs(sin(a)));
  r -= corner;
  q -= vec2(r, clamp(q.y, 0.0, r * tan(part)));
  return length(q) * sign(q.x) - corner;
}
float box(vec2 at, vec2 size) {
  vec2 q = abs(at) - size + corner;
  return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - corner;
}
float star(vec2 at, float r) {
  float a = PI / sides, b = PI / mix(2.0, sides, 0.42);
  vec2 tip = r * vec2(cos(a), sin(a)), edge = vec2(cos(b), sin(b));
  float bn = mod(atan(at.x, at.y), 2.0 * a) - a;
  vec2 q = length(at) * vec2(cos(bn), abs(sin(bn))) - tip;
  q += edge * clamp(-dot(q, edge), 0.0, tip.y / edge.y);
  return length(q) * sign(q.x) - 0.14;
}

// The opening of a sheet: it turns and breathes from sheet to sheet.
float cut(vec2 at, float z, float k) {
  float s = pick(3.0) * TAU, breath = sin(z * 0.45 + s + F.time * 0.3);
  // On some flights every other sheet turns against the rest.
  float against = facing > 0.0 || mod(k, 2.0) < 0.5 ? 1.0 : -1.0;
  at = turn(s + against * (z * twist + swing * sin(z * 0.30 + s) + F.time * sign(twist) * 0.12)) * at;
  if (kind < 0.26) return box(at, vec2(1.02) + vec2(0.20, -0.16) * breath);
  if (kind < 0.62) return even(at, 1.0 + 0.12 * breath);
  if (kind < 0.72) return length(at * (1.0 + vec2(0.16, -0.10) * breath)) - 1.1;
  if (kind < 0.86) return box(at, vec2(1.75, 0.78) + vec2(0.14, -0.08) * breath);
  return star(at, 1.42 + 0.14 * breath);
}

// From near to far, around a part of the wheel.
vec3 tint(float x) { return glow(first + sweep * x) * mix(0.35, 1.0, smoothstep(0.0, 0.3, x)); }

void main() {
  gap = between(10.0, 0.30, 0.56);
  kind = pick(11.0);
  sides = floor(between(12.0, 3.0, 8.99));
  if (kind > 0.86) sides = sides < 6.0 ? 5.0 : 7.0;
  corner = between(13.0, 0.10, 0.50);
  twist = either(14.0) * between(15.0, 0.03, 0.26);
  swing = between(16.0, 0.0, 0.8);
  facing = pick(17.0) - 0.25;
  first = start(18.0);
  sweep = either(19.0) * between(20.0, 2.2, 6.5);
  vec2 c = (uv - 0.5) * vec2(F.aspect, 1.0) * 2.0;
  float r = length(c), eye = F.travel * LENGTH;
  vec3 ray = vec3(turn(F.travel * either(21.0) * between(22.0, 0.1, 0.6)) * c, LENS - F.speed * 0.19);

  float clear = 1.0;
  vec3 sum = vec3(0.0);
  float nearest = floor(eye / gap) + 1.0, waves = between(23.0, 0.25, 0.9), pace = between(24.0, 4.0, 8.0);
  for (int i = 0; i < SHEETS; i++) {
    float k = nearest + float(i), z = k * gap, ahead = z - eye, t = ahead / ray.z;
    vec2 at = ray.xy * t + way(eye) - way(z);
    float d = cut(at, z, k);
    float pixel = 2.0 * t / F.size.y;
    float wide = 0.007 + pixel * 0.8;
    if (d < -3.0 * wide) continue;  // through the opening
    float far = ahead / (float(SHEETS) * gap);
    float there = smoothstep(0.05, 0.9, ahead) * smoothstep(1.0, 0.8, far);
    float glass = smoothstep(-pixel, pixel, d);

    vec3 hue = tint(min(far * 1.75, 1.0) + 0.05 + 0.13 * sin(k * 0.42 + pick(25.0) * TAU));
    // Light enters at the cut and fades into the sheet.
    float inside = max(d, 0.0);
    vec3 lit = hue * (0.012 + 0.15 * exp(-inside * 3.4) + 0.42 * exp(-inside * 17.0));
    // A sheen slides over the glass.
    float slide = 0.5 + 0.5 * sin(dot(at, vec2(1.1, 1.7)) + k * 0.9 + F.time * 1.2);
    lit += mix(hue, vec3(0.8), 0.3) * pow(slide, 6.0) * 0.055;
    // The cut itself: a fine bright line, and a pulse that runs ahead.
    float run = pow(0.5 + 0.5 * sin(k * waves - F.time * pace + pick(26.0) * TAU), 8.0);
    float back = d - 0.05;  // its far side, seen through the glass
    float line = (exp(-d * d / (wide * wide)) + 0.30 * exp(-back * back / (wide * wide))) * 0.007 / wide * 1.6;
    vec3 edge = mix(hue, vec3(1.0), 0.22) * line * (0.55 + 2.6 * run) * mix(1.0, 0.45, far);

    sum += (lit * glass + edge) * there * clear;
    clear *= 1.0 - glass * there * 0.90;
    if (clear < 0.015) break;
  }
  // Light from the end of the way.
  float core = exp(-r * (6.5 - 3.5 * F.travel));
  vec3 end = glow(first + sweep);
  sum += (end * exp(-r * 2.4) * 0.35 + mix(end, vec3(1.0), 0.7) * core * 1.4) * (0.35 + 1.6 * F.travel) * clear;
  color = vec4(sum, 1.0);
}
`;

T.scenes.strata = {
  programs: gl => ({ strata: T.program(gl, T.COVER, T.RANDOM + STRATA) }),
  draw: (player, picture) => player.cover(player.programs.strata, picture),
};

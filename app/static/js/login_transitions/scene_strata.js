// SPDX-License-Identifier: AGPL-3.0-or-later
// "Strata": a flight through sheets of glass, one close behind the other.
// Each has an opening, a little unlike the one before, and light runs in
// its cut edge, so together they read as the contours of a landscape.
const T = window.TSPTransitions = window.TSPTransitions || {};
T.scenes = T.scenes || {};

const STRATA = `
in vec2 uv;
out vec4 color;

const int SHEETS = 44;
const float GAP = 0.42;     // between sheets
const float LENGTH = 9.5;   // of the flight
const float LENS = 1.3;

vec2 way(float z) { return vec2(sin(z * 0.21 + F.seed * 6.0), cos(z * 0.17 + F.seed * 4.0)) * 0.26; }

// How far a place on a sheet is from the edge of its opening, inside < 0:
// a rounded square that turns and breathes from sheet to sheet.
float cut(vec2 at, float z) {
  float s = F.seed * 6.283;
  at = turn(z * 0.12 + 0.55 * sin(z * 0.30 + s) + F.time * 0.12) * at;
  vec2 size = vec2(1.02) + vec2(0.20, -0.16) * sin(z * 0.45 + s + F.time * 0.3);
  float corner = 0.34 + 0.16 * sin(z * 0.27 + s);
  vec2 q = abs(at) - size + corner;
  return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - corner;
}

// From near to far: midnight, cobalt, azure, then rose and gold.
vec3 tint(float x) {
  vec3 c = mix(vec3(0.02, 0.05, 0.30), vec3(0.04, 0.16, 0.95), smoothstep(0.0, 0.22, x));
  c = mix(c, vec3(0.01, 0.40, 1.0), smoothstep(0.16, 0.38, x));
  c = mix(c, vec3(0.50, 0.05, 0.95), smoothstep(0.34, 0.54, x));
  c = mix(c, vec3(1.0, 0.14, 0.12), smoothstep(0.50, 0.72, x));
  return mix(c, vec3(1.0, 0.50, 0.10), smoothstep(0.68, 1.0, x));
}

void main() {
  vec2 c = (uv - 0.5) * vec2(F.aspect, 1.0) * 2.0;
  float r = length(c), eye = F.travel * LENGTH;
  vec3 ray = vec3(turn(F.travel * 0.30) * c, LENS - F.speed * 0.19);

  float clear = 1.0;
  vec3 sum = vec3(0.0);
  float first = floor(eye / GAP) + 1.0;
  for (int i = 0; i < SHEETS; i++) {
    float k = first + float(i), z = k * GAP, ahead = z - eye, t = ahead / ray.z;
    vec2 at = ray.xy * t + way(eye) - way(z);
    float d = cut(at, z);
    float pixel = 2.0 * t / F.size.y;
    float wide = 0.007 + pixel * 0.8;
    if (d < -3.0 * wide) continue;  // through the opening
    float far = ahead / (float(SHEETS) * GAP);
    float there = smoothstep(0.05, 0.9, ahead) * smoothstep(1.0, 0.8, far);
    float glass = smoothstep(-pixel, pixel, d);

    vec3 hue = tint(far * 1.75 + 0.05 + 0.13 * sin(k * 0.42 + F.seed * 6.0));
    // Light enters at the cut and fades into the sheet.
    float inside = max(d, 0.0);
    vec3 lit = hue * (0.012 + 0.15 * exp(-inside * 3.4) + 0.42 * exp(-inside * 17.0));
    // A sheen slides over the glass.
    float slide = 0.5 + 0.5 * sin(dot(at, vec2(1.1, 1.7)) + k * 0.9 + F.time * 1.2);
    lit += mix(hue, vec3(0.55, 0.75, 1.0), 0.4) * pow(slide, 6.0) * 0.055;
    // The cut itself: a fine bright line, and a pulse that runs ahead.
    float run = pow(0.5 + 0.5 * sin(k * 0.50 - F.time * 6.0 + F.seed * 6.0), 8.0);
    float back = d - 0.05;  // its far side, seen through the glass
    float line = (exp(-d * d / (wide * wide)) + 0.30 * exp(-back * back / (wide * wide))) * 0.007 / wide * 1.6;
    vec3 edge = mix(hue, vec3(1.0, 0.86, 0.80), 0.22) * line * (0.55 + 2.6 * run) * mix(1.0, 0.45, far);

    sum += (lit * glass + edge) * there * clear;
    clear *= 1.0 - glass * there * 0.90;
    if (clear < 0.015) break;
  }
  // Light from the end of the way.
  float core = exp(-r * (6.5 - 3.5 * F.travel));
  sum += (vec3(0.9, 0.30, 0.20) * exp(-r * 2.4) * 0.35 + vec3(1.0, 0.80, 0.62) * core * 1.4) * (0.35 + 1.6 * F.travel) * clear;
  color = vec4(sum, 1.0);
}
`;

T.scenes.strata = {
  programs: gl => ({ strata: T.program(gl, T.COVER, STRATA) }),
  draw: (player, picture) => player.cover(player.programs.strata, picture),
};

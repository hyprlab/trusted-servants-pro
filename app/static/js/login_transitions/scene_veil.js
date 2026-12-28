// SPDX-License-Identifier: AGPL-3.0-or-later
// "Veil": a flight between folded sheets of light. The sheets are a
// surface in space that turns and folds with depth. Each ray finds the sheets
// it passes through, front to back: nearly clear seen face on, bright where
// they turn away.
const T = window.TSPTransitions = window.TSPTransitions || {};
T.scenes = T.scenes || {};

const VEIL = `
in vec2 uv;
out vec4 color;

const int STEPS = 70;
const vec2 LEVELS = vec2(0.5, -0.62);  // the sheets, one behind the other

// The field the sheets are cut from.
float field(vec3 at) {
  vec3 q = vec3(turn(at.z * 0.13 + F.seed * 6.283) * at.xy, at.z);
  // Folds within folds.
  q += sin(q.yzx * vec3(0.8, 0.6, 0.7) + vec3(0.0, F.time * 0.45, 1.7)) * 0.72;
  q += sin(q.zxy * vec3(1.7, 1.9, 1.5) + vec3(F.time * 0.4, 0.0, 0.6)) * 0.27;
  return dot(sin(q * 0.92), cos(q.yzx * 1.13));
}

vec3 slope(vec3 at) {
  const vec2 e = vec2(0.012, 0.0);
  return vec3(field(at + e.xyy), field(at + e.yxy), field(at + e.yyx)) - field(at);
}

// Indigo, electric blue, ice and violet, with a glint of magenta.
vec3 tint(float x) {
  float k = fract(x + F.seed);
  vec3 c = mix(vec3(0.04, 0.08, 0.85), vec3(0.02, 0.45, 1.0), smoothstep(0.0, 0.24, k));
  c = mix(c, vec3(0.10, 0.90, 0.95), smoothstep(0.24, 0.44, k));
  c = mix(c, vec3(0.36, 0.16, 1.0), smoothstep(0.44, 0.66, k));
  c = mix(c, vec3(0.95, 0.12, 0.72), smoothstep(0.66, 0.82, k));
  return mix(c, vec3(0.04, 0.08, 0.85), smoothstep(0.82, 1.0, k));
}

// One sheet where a ray meets it: its light, and how much it hides.
vec4 sheet(vec3 at, vec3 ray, float t, float level) {
  vec3 n = normalize(slope(at));
  float facing = abs(dot(n, ray));
  float rim = pow(1.0 - facing, 2.6);
  float hue = at.z * 0.075 + level * 0.21 + facing * 0.34;
  // Light runs along the sheet, ahead of the flight.
  float lines = pow(0.5 + 0.5 * sin(at.z * 9.0 + n.x * 5.0 - F.time * 9.0), 14.0);
  float pulse = lines * pow(0.5 + 0.5 * sin(at.z * 0.9 - F.time * 5.0 + level * 4.0), 3.0);
  float shine = pow(max(dot(reflect(ray, n * -sign(dot(n, ray))), normalize(vec3(0.35, 0.55, 0.76))), 0.0), 26.0);
  vec3 lit = tint(hue) * (0.022 + 0.62 * rim) + tint(hue + 0.12) * pulse * 0.42;
  lit += vec3(0.55, 0.80, 1.0) * (shine * 0.22 + pow(rim, 6.0) * 0.9);
  // Nothing in the way itself, and nothing in the viewer's face.
  float there = smoothstep(0.30, 0.95, length(at.xy));
  return vec4(lit * there * smoothstep(0.25, 1.5, t) * exp(-t * 0.105), (0.26 + 0.70 * rim) * there);
}

void main() {
  vec2 c = (uv - 0.5) * vec2(F.aspect, 1.0) * 2.0;
  float z0 = F.travel * 9.0;
  vec2 sway = vec2(sin(z0 * 0.21), cos(z0 * 0.17)) * 0.2;
  mat2 roll = turn(F.travel * 0.49 + sin(F.time * 0.6) * 0.08);
  vec3 ray = normalize(vec3(roll * (c + sway * 0.18), 1.3 - F.speed * 0.19));
  vec3 start = vec3(sway, z0);

  float t = 0.1, before = field(start + ray * t), clear = 1.0;
  vec3 sum = vec3(0.0);
  for (int i = 0; i < STEPS; i++) {
    vec2 gap = abs(before - LEVELS);
    float stride = clamp(min(gap.x, gap.y) * 0.45, 0.07 + t * 0.012, 0.6);
    float now = field(start + ray * (t + stride));
    // The sheet between here and there. Two in one stride: the nearer level.
    float level = abs(before - LEVELS.x) < abs(before - LEVELS.y) ? LEVELS.x : LEVELS.y;
    if ((before - level) * (now - level) < 0.0) {
      float hit = t + stride * (before - level) / (before - now);
      vec4 s = sheet(start + ray * hit, ray, hit, level);
      sum += s.rgb * clear;
      clear *= 1.0 - s.a;
    }
    before = now;
    t += stride;
    if (t > 24.0 || clear < 0.02) break;
  }
  // Light from the end of the way.
  float end = exp(-length(c + sway * 0.4) * (5.0 - F.travel * 2.6));
  sum += mix(vec3(0.06, 0.22, 1.0), vec3(1.0, 0.86, 0.80), end) * end * (0.15 + 2.0 * F.travel) * (0.3 + 0.7 * clear);
  sum += vec3(0.006, 0.010, 0.032) * clear;
  color = vec4(sum * 1.2, 1.0);
}
`;

T.scenes.veil = {
  scale: 0.9,  // soft shapes: a smaller picture shows no less
  programs: gl => ({ veil: T.program(gl, T.COVER, VEIL) }),
  draw: (player, picture) => player.cover(player.programs.veil, picture),
};

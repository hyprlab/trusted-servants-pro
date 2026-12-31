// SPDX-License-Identifier: AGPL-3.0-or-later
// "Warp": a jump through space. The stars stand almost still for a while, then
// stretch into streaks, and clouds of dust rush past as a tunnel.
const T = window.TSPTransitions = window.TSPTransitions || {};
T.scenes = T.scenes || {};

const WARP = `
in vec2 uv;
out vec4 color;

const float TAU = 6.28318;
const int LAYERS = 12;     // of stars
const float APART = 5.0;   // between stars in line

float chance(vec3 p) {
  p = fract(p * vec3(0.1031, 0.1137, 0.0973) + F.seed);
  p += dot(p, p.yzx + 33.33);
  return fract((p.x + p.y) * p.z);
}
float noise(vec3 p) {
  vec3 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  vec2 o = vec2(0.0, 1.0);
  return mix(
    mix(mix(chance(i), chance(i + o.yxx), f.x), mix(chance(i + o.xyx), chance(i + o.yyx), f.x), f.y),
    mix(mix(chance(i + o.xxy), chance(i + o.yxy), f.x), mix(chance(i + o.xyy), chance(i + o.yyy), f.x), f.y), f.z);
}
float clouds(vec3 p) {
  return noise(p) * 0.55 + noise(p * 2.1 + 7.0) * 0.28 + noise(p * 4.3 + 19.0) * 0.17;
}

// How far the ship is, and how fast: it drifts, then jumps.
float far(float p, float held) { return 1.2 * (p + held) + 26.0 * pow(max(p - 0.25, 0.0) / 0.75, 3.4); }
float fast(float p) { return 1.2 + 118.0 * pow(max(p - 0.25, 0.0) / 0.75, 2.4); }

// One layer of stars. Each has a direction around the middle and a distance
// from the line of flight, so what is seen at r is as far ahead as wide / r.
vec3 stars(float around, float r, float layer, float eye, float streak) {
  float many = 26.0 + layer * 9.0, x = around / TAU * many;
  float n = floor(x);
  float own = chance(vec3(n, layer, 1.0)), wide = mix(0.5, 8.0, chance(vec3(n, layer, 2.0)));
  float off = (fract(x) - mix(0.3, 0.7, own)) * TAU / many * r;   // sideways, on screen
  float ahead = wide / r, start = chance(vec3(n, layer, 3.0)) * APART;
  float k = floor((ahead + eye - start) / APART);
  vec3 sum = vec3(0.0);
  for (float i = 0.0; i < 2.0; i++) {
    float head = max(start + (k + i) * APART - eye, 0.03), tail = head + streak;
    float beyond = max(max(wide / tail - r, r - wide / head), 0.0);
    float much = chance(vec3(n, layer, 4.0 + k + i)), size = (0.0009 + 0.0034 / (1.1 + head)) * mix(0.5, 1.7, much);
    float pixel = 1.4 / F.size.y, d = length(vec2(off, beyond)) / (size + pixel);
    float glow = exp(-d * d) * mix(0.25, 2.2, much * much * much) * (size / (size + pixel));
    // Its light is spread over the streak, and brightest at the head.
    float along = clamp((ahead - head) / streak, 0.0, 1.0);
    glow *= mix(1.0, 0.25, along * smoothstep(0.1, 1.0, streak)) * smoothstep(16.0, 4.0, head) / (1.0 + streak * 2.0);
    float warm = chance(vec3(n, layer, 9.0 + k + i));
    sum += glow * mix(vec3(0.30, 0.56, 1.0), mix(vec3(1.0), vec3(1.0, 0.72, 0.45), step(0.5, warm)), smoothstep(0.45, 1.0, warm));
  }
  return sum;
}

void main() {
  vec2 c = (uv - 0.5) * vec2(F.aspect, 1.0) * 2.0;
  c = turn((F.seed - 0.5) * (0.3 + 1.4 * (F.travel + 0.2 * F.held))) * c;
  float r = max(length(c), 0.004), around = atan(c.y, c.x) + TAU * 0.5;
  float eye = far(F.p, F.held), speed = fast(F.p), jump = smoothstep(0.34, 0.72, F.p);
  float streak = 0.004 * r + speed * 0.034 * jump;

  vec3 seen = vec3(0.0);
  for (int i = 0; i < LAYERS; i++) {
    float layer = float(i);
    seen += stars(mod(around + layer * 0.7, TAU), r, layer, eye, streak);
  }
  seen *= 2.2 + 1.2 * jump;

  // Dust in two colors: clouds far off, then a tunnel drawn out by the speed.
  vec2 dir = c / r;
  vec3 one = mix(vec3(0.05, 0.16, 1.0), vec3(0.00, 0.50, 0.75), fract(F.seed * 7.3));
  vec3 two = mix(vec3(0.55, 0.06, 0.95), vec3(1.0, 0.12, 0.35), fract(F.seed * 13.7));
  vec3 place = vec3(c * (1.5 - 0.5 * F.p), F.seed * 40.0 + F.time * 0.15);
  place.xy += vec2(clouds(place * 1.3 + 3.0), clouds(place * 1.3 + 11.0)) * 1.4;
  float mist = smoothstep(0.32, 0.95, clouds(place) * 0.8 + clouds(place * 5.0) * 0.28);
  seen += mix(one, two, smoothstep(0.35, 0.65, noise(place * 0.8 + 23.0))) * mist * mist * 0.75 * (1.0 - jump);
  for (float i = 0.0; i < 3.0; i++) {
    float wide = 0.8 + i * 1.1, ahead = wide / r;
    vec3 at = vec3(dir * (2.2 + i * 1.3) + i * 9.0, (ahead + eye) * mix(0.55, 0.16, jump));
    float thick = clouds(at), lean = noise(at * 0.7 + 31.0);
    float there = smoothstep(0.42, 0.85, thick) * exp(-ahead * 0.16) * smoothstep(0.0, 0.5, ahead);
    seen += mix(one, two, smoothstep(0.35, 0.65, lean)) * there * there * 1.1 * jump * (1.0 - i * 0.2);
    // Threads of light in it, once it is fast.
    float thread = noise(vec3(dir * (34.0 + i * 21.0) + i * 5.0, at.z * 0.8));
    seen += mix(one, vec3(0.7, 0.85, 1.0), 0.45) * pow(thread, 7.0) * jump * 1.5 * exp(-ahead * 0.10);
  }

  // The light it all comes from.
  seen += vec3(0.62, 0.78, 1.0) * exp(-r * mix(16.0, 4.5, jump)) * (0.03 + 1.3 * jump);
  color = vec4(seen, 1.0);
}
`;

T.scenes.warp = {
  hold: 1000,
  programs: gl => ({ warp: T.program(gl, T.COVER, WARP) }),
  draw: (player, picture) => player.cover(player.programs.warp, picture),
};

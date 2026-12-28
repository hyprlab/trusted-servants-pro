// SPDX-License-Identifier: AGPL-3.0-or-later
// "Lattice": a flight through an endless frame of thin beams. The frame
// bends and turns with depth, and light runs along the beams from joint to
// joint.
const T = window.TSPTransitions = window.TSPTransitions || {};
T.scenes = T.scenes || {};

const LATTICE = `
in vec2 uv;
out vec4 color;

const int STEPS = 80;
const float FAR = 24.0;
const float LENGTH = 9.0;   // of the flight
const float BEAM = 0.017;

// Space is bent, not the frame: a place in the straight one.
vec3 straight(vec3 at) {
  vec2 bend = vec2(sin(at.z * 0.19 + F.seed * 6.0), cos(at.z * 0.15)) * 0.5;
  return vec3(turn(at.z * 0.085 + F.seed * 3.0) * (at.xy - bend), at.z);
}

// Off the nearest corner of the frame, along x, y and z.
vec3 off(vec3 q) { return q - 1.0 - 2.0 * round((q - 1.0) * 0.5); }

// Distance to the beams, and to the joints where they meet.
vec2 frame(vec3 q) {
  vec3 e = abs(off(q));
  float beams = min(max(e.y, e.z), min(max(e.x, e.z), max(e.x, e.y))) - BEAM;
  return vec2(beams, max(e.x, max(e.y, e.z)) - BEAM * 2.4);
}

// Light in the beams: a pulse on its way from joint to joint.
float pulse(vec3 q) {
  vec3 e = abs(off(q)), corner = floor(q * 0.5);
  int axis = e.x > max(e.y, e.z) ? 0 : e.y > e.z ? 1 : 2;
  float luck = fract(sin(dot(corner, vec3(12.9, 78.2, 37.7)) - corner[axis] * vec3(12.9, 78.2, 37.7)[axis]) * 4375.85);
  float at = fract(q[axis] * 0.10 - F.time * (0.35 + 0.35 * luck) + luck * 7.0);
  return smoothstep(0.80, 0.98, at) * smoothstep(1.0, 0.985, at);
}

void main() {
  vec2 c = (uv - 0.5) * vec2(F.aspect, 1.0) * 2.0;
  float z0 = F.travel * LENGTH, r = length(c);
  vec2 bend = vec2(sin(z0 * 0.19 + F.seed * 6.0), cos(z0 * 0.15)) * 0.5;
  vec3 start = vec3(bend, z0), ray = normalize(vec3(turn(F.travel * 0.2) * c, 1.25 - F.speed * 0.19));
  vec3 haze = vec3(0.003, 0.012, 0.022) + vec3(0.02, 0.30, 0.36) * exp(-r * 2.6) * (0.3 + 0.8 * F.travel);
  haze += vec3(0.85, 1.0, 0.92) * exp(-r * (8.0 - 4.5 * F.travel)) * (0.35 + 2.2 * F.travel);

  float t = 0.08;
  vec3 seen = haze, glow = vec3(0.0);
  for (int i = 0; i < STEPS; i++) {
    vec3 q = straight(start + ray * t);
    vec2 d = frame(q);
    float near = min(d.x, d.y), fog = exp(-t * 0.17) * smoothstep(0.2, 1.3, t);
    float stride = max(near * 0.8, 0.004 + t * 0.001);
    vec3 hue = mix(vec3(0.02, 0.85, 0.62), vec3(0.06, 0.26, 1.0), smoothstep(1.0, 15.0, t));
    float lit = pulse(q);
    glow += mix(hue, vec3(0.8, 1.0, 0.8), lit * 0.5) * exp(-near * 16.0) * min(stride, 0.25) * fog * (0.20 + 1.5 * lit);
    glow += vec3(1.0, 0.36, 0.08) * exp(-max(d.y, 0.0) * 11.0) * min(stride, 0.25) * fog * 1.2;
    if (near < 0.0012 * t) {
      // Dark glass with a bright core, and a warm light in the joints.
      vec3 e = abs(off(q));
      float core = exp(-pow(max(max(min(e.x, e.y), min(e.y, e.z)), min(e.x, e.z)) / BEAM, 2.0) * 2.5);
      vec3 beam = hue * (0.05 + 0.50 * core) + mix(hue, vec3(0.9, 1.0, 0.85), 0.4) * lit * 1.3;
      seen = mix(haze, d.y < d.x ? vec3(1.0, 0.42, 0.10) * 1.1 : beam, fog);
      break;
    }
    t += stride;
    if (t > FAR) break;
  }
  color = vec4(seen + glow, 1.0);
}
`;

T.scenes.lattice = {
  programs: gl => ({ lattice: T.program(gl, T.COVER, LATTICE) }),
  draw: (player, picture) => player.cover(player.programs.lattice, picture),
};

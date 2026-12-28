// SPDX-License-Identifier: AGPL-3.0-or-later
// "Prism": a flight through shutters. Rings of dark, polished blades turn
// out of the way as they are reached, each ring a little later than the one
// before, and their beveled edges split the light.
const T = window.TSPTransitions = window.TSPTransitions || {};
T.scenes = T.scenes || {};

const RINGS = 30, BLADES = 14;

const BLADE = `
const float BLADES = ${BLADES}.0;
const float GAP = 1.0;       // between rings
const float LENGTH = 10.1;   // of the flight
const vec3 SIZE = vec3(0.98, 0.40, 0.045);

out vec3 at, face, across;   // place, the way it faces, the blade's width
out vec3 on;                 // on the blade, -1 to 1
flat out vec3 side;          // which of the blade's six sides
flat out vec2 id;            // ring, blade

// Where the way runs, at a depth.
vec2 way(float z) { return vec2(sin(z * 0.16 + F.seed * 6.0), cos(z * 0.13)) * 0.55; }

void box(int i, out vec3 place, out vec3 normal) {
  int axis = i / 12;
  float dir = float((i / 6) % 2) * 2.0 - 1.0;
  int k = i % 6;
  vec2 c = vec2(k == 1 || k == 2 || k == 4 ? 1.0 : -1.0, k == 2 || k == 4 || k == 5 ? 1.0 : -1.0);
  place = axis == 0 ? vec3(dir, c) : axis == 1 ? vec3(c.x, dir, c.y) : vec3(c, dir);
  normal = axis == 0 ? vec3(dir, 0, 0) : axis == 1 ? vec3(0, dir, 0) : vec3(0, 0, dir);
}

void main() {
  float ring = float(gl_InstanceID / ${BLADES}), k = float(gl_InstanceID % ${BLADES});
  float odd = mod(ring, 2.0);
  float z = ring * GAP + 1.5, eye = F.travel * LENGTH, ahead = z - eye;

  // Closed in the distance, open by the time it is reached.
  float opened = 1.0 - smoothstep(1.5, 13.0, ahead);
  float swing = opened * opened * (3.0 - 2.0 * opened);
  box(gl_VertexID, on, side);
  vec3 p = on * SIZE, m = side, w = vec3(0, 1, 0);

  // Tapered toward the middle, twisted along its length.
  float along = on.x * 0.5 + 0.5;
  p.y *= mix(0.42, 1.0, along);
  mat2 twist = turn(0.42 + swing * 0.95 + (along - 0.5) * 0.75);
  p.yz = twist * p.yz; m.yz = twist * m.yz; w.yz = twist * w.yz;

  // Out from the hinge, then round the ring.
  mat2 lean = turn(swing * 0.62);
  p.xy = lean * (p.xy - vec2(SIZE.x, 0)) + vec2(SIZE.x, 0);
  m.xy = lean * m.xy; w.xy = lean * w.xy;
  p.x += mix(0.92, 1.72, swing) + 0.10 * sin(ring * 0.7);
  mat2 around = turn(6.283185 * (k + 0.5 * odd) / BLADES + ring * 0.105 + F.time * 0.16 * (1.0 - 2.0 * odd));
  p.xy = around * p.xy; m.xy = around * m.xy; w.xy = around * w.xy;

  at = vec3(p.xy + way(z) - way(eye), p.z + ahead);
  face = m;
  across = w;
  id = vec2(ring, k);
  vec2 seen = turn(F.travel * 0.41) * at.xy * (1.22 - F.speed * 0.16);
  gl_Position = vec4(seen.x / F.aspect, seen.y, (at.z - 0.05) * 0.999, at.z);
}
`;

const GLASS = `
in vec3 at, face, across, on;
flat in vec3 side;
flat in vec2 id;
out vec4 color;

// The studio the blades reflect: soft strips of light around the way, a
// horizon, and the light at the end.
vec3 studio(vec3 d) {
  float strips = pow(0.5 + 0.5 * cos(atan(d.y, d.x) * 4.0 + d.z * 3.0 + F.time * 0.9), 10.0);
  float level = (d.z - 0.12) * 3.4;
  vec3 c = mix(vec3(0.010, 0.014, 0.040), vec3(0.06, 0.12, 0.34), smoothstep(-1.0, 0.8, d.z));
  c += vec3(0.80, 0.90, 1.0) * strips * 1.15;
  c += vec3(0.30, 0.36, 1.0) * exp(-level * level) * 0.42;
  c += vec3(1.0, 0.90, 0.82) * pow(max(d.z, 0.0), 14.0) * 1.6;
  return c;
}

// A thin film's colors by how far the light turns: rose gold, lilac, indigo, ice.
vec3 film(float x) {
  return vec3(0.56, 0.50, 0.80) + vec3(0.44, 0.34, 0.20) * cos(6.283185 * (vec3(x) + vec3(0.0, 0.13, 0.42)));
}

void main() {
  vec3 ray = normalize(at);
  // How near the blade's long edges and its ends; not on the narrow sides,
  // where one of the two is always 1.
  vec3 q = min(abs(on), vec3(1.0)) * (1.0 - abs(side));
  float edge = max(q.x, q.y);
  float bevel = smoothstep(0.84, 0.97, q.y);
  // Ground like a lens: the face rounds off over its width, then the bevel.
  vec3 n = normalize(face);
  if (dot(n, ray) > 0.0) n = -n;
  n = normalize(n + normalize(across) * on.y * (0.34 + 0.9 * bevel) + vec3(0.0, 0.0, -0.5 * bevel));
  float facing = clamp(abs(dot(n, ray)), 0.0, 1.0);
  float fresnel = 0.05 + 0.95 * pow(1.0 - facing, 3.0);

  vec3 c = studio(reflect(ray, n)) * film(facing * 0.95 + id.x * 0.020 + on.x * 0.14 + F.seed) * (0.34 + 1.15 * fresnel);
  // Light seen through the glass, more where it is thin.
  c += film(F.seed + 0.52 + id.x * 0.020) * vec3(0.10, 0.14, 0.42) * (0.10 + 0.30 * q.y * q.y);
  // The edge gathers it, and a pulse runs ahead through the rings.
  float blur = fwidth(edge);
  float line = smoothstep(0.955 - blur, 0.975 + blur, edge) / (1.0 + blur * 14.0);
  float run = 0.30 + 2.6 * pow(0.5 + 0.5 * sin(id.x * 0.62 - F.time * 8.0 + id.y * 0.449), 10.0);
  c += mix(vec3(0.80, 0.90, 1.0), film(id.x * 0.03 + on.x * 0.25 + F.seed), 0.6) * line * run * 0.8;

  // Away into the dark, toward the light at the end.
  vec3 haze = mix(vec3(0.006, 0.012, 0.050), vec3(0.20, 0.30, 0.85), exp(-length(ray.xy) * 6.0)) * (0.45 + 1.8 * F.travel);
  c = mix(haze, c, exp(-max(at.z - 1.5, 0.0) * 0.080));
  color = vec4(c * smoothstep(0.12, 0.75, at.z), 1.0);
}
`;

const BEHIND = T.BEHIND + `
void main() {
  float r = outward();
  float core = exp(-r * (9.0 - 5.5 * F.travel));
  color = vec4(vec3(0.008, 0.016, 0.055) + vec3(0.20, 0.38, 1.0) * exp(-r * 3.0) * (0.25 + F.travel)
    + vec3(1.0, 0.92, 0.88) * core * (0.4 + 3.2 * F.travel), 1.0);
}
`;

T.scenes.prism = {
  samples: 4,
  programs: gl => ({ behind: T.program(gl, T.COVER, BEHIND), blades: T.program(gl, BLADE, GLASS) }),
  draw(player, picture) {
    const { gl, programs } = player;
    player.cover(programs.behind, picture);
    gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);
    gl.useProgram(programs.blades);
    gl.drawArraysInstanced(gl.TRIANGLES, 0, 36, RINGS * BLADES);
    gl.disable(gl.DEPTH_TEST);
    player.resolve(picture);
  },
};

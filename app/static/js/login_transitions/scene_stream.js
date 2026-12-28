// SPDX-License-Identifier: AGPL-3.0-or-later
// "Stream": a flight down a current of light. Particles lie on the walls of
// a winding passage that waves run along; some drift free of it. A first
// pass places each one now and a moment ago and keeps the result, and it is
// drawn as the streak between the two.
const T = window.TSPTransitions = window.TSPTransitions || {};
T.scenes = T.scenes || {};

const COUNT = 140800;
const KEPT = [['now', 4], ['was', 2], ['tone', 3]];  // floats of a particle

const PLACE = `
out vec4 now;    // xy on screen, depth, size
out vec2 was;
out vec3 tone;

const float LENGTH = 34.0;   // of the flight
const float DEPTH = 27.0;    // how far ahead there are particles
` + T.TRAVEL + `
vec4 random(uint n) {
  uvec4 v = uvec4(n, n * 1664525u + 1013904223u, n ^ 0x9e3779b9u, n * 747796405u + 2891336453u);
  v = v * 1664525u + 1013904223u;
  v.x += v.y * v.w; v.y += v.z * v.x; v.z += v.x * v.y; v.w += v.y * v.z;
  v = v ^ (v >> 16u);
  v.x += v.y * v.w; v.y += v.z * v.x; v.z += v.x * v.y; v.w += v.y * v.z;
  return vec4(v) / 4294967295.0;
}

vec2 way(float z) {
  return vec2(sin(z * 0.17 + F.seed * 6.0) + 0.4 * sin(z * 0.41), cos(z * 0.14) + 0.4 * cos(z * 0.37)) * 0.62;
}

// Swirls with no sinks, so the drift never bunches up.
vec3 drift(vec3 p) {
  vec3 a = vec3(sin(p.y * 1.7 + p.z), sin(p.z * 1.3 + p.x * 1.1), sin(p.x * 1.9 + p.y));
  vec3 b = vec3(cos(p.z * 2.3 - p.y), cos(p.x * 2.1 - p.z), cos(p.y * 2.7 - p.x));
  return cross(a, b);
}

// A particle's place in the passage; w is the wave that passes it.
vec4 place(vec4 r, float time) {
  // Rows along the passage, evenly spaced around it: order that shows as
  // threads of light. One in six floats free.
  float loose = step(0.84, r.w);
  float z = r.y * (LENGTH + DEPTH);
  float around = (mix(floor(r.x * 176.0) / 176.0, r.x, loose) + z * 0.012) * 6.283185 + sin(z * 0.23) * 0.7;
  float w1 = sin(z * 1.15 - time * 6.5 + around * 3.0);
  float w2 = sin(z * 0.47 + time * 2.6 - around * 2.0 + F.seed * 5.0);
  float crest = pow(0.5 + 0.5 * w1, 3.0);
  float radius = mix(1.45 + 0.34 * w2 - 0.44 * crest, 0.45 + 2.3 * sqrt(r.z), loose);
  vec3 p = vec3(cos(around) * radius, sin(around) * radius * 0.86, z);
  p += drift(p * 0.55 + vec3(0.0, 0.0, time * 0.25)) * mix(0.10 + 0.13 * crest, 0.42, loose);
  return vec4(p.xy + way(z), p.z, mix(crest, 0.25, loose));
}

vec3 seen(vec3 at, float p) {
  float eye = travel(p) * LENGTH, z = at.z - eye;
  vec2 bend = (way(eye + 2.0) - way(eye)) * 0.175 * z;
  return vec3(turn(p) * (at.xy - way(eye) - bend) * (1.15 - F.speed * 0.4) / max(z, 0.02), z);
}

void main() {
  vec4 r = random(uint(gl_VertexID) + 1u);
  // The shutter stays open longer as the flight speeds up.
  float p0 = max(F.p - 0.006 - 0.010 * F.speed, 0.0);
  vec4 a = place(r, F.time);
  vec3 here = seen(a.xyz, F.p);
  was = seen(place(r, F.time - (F.p - p0) * ${T.DURATION / 1000}).xyz, p0).xy;
  now = vec4(here, (0.0030 + 0.0050 * r.z * r.z) * (1.0 + a.w * 0.7));

  float x = fract(a.z * 0.055 + a.w * 0.30 + r.w * 0.10 + F.seed);
  tone = mix(vec3(0.05, 0.20, 1.0), vec3(0.05, 0.75, 1.0), smoothstep(0.0, 0.35, x));
  tone = mix(tone, vec3(0.62, 0.18, 1.0), smoothstep(0.35, 0.65, x));
  tone = mix(tone, vec3(1.0, 0.36, 0.30), smoothstep(0.65, 0.85, x));
  tone = mix(tone, vec3(0.05, 0.20, 1.0), smoothstep(0.85, 1.0, x));
  tone = mix(tone, vec3(1.0), pow(a.w, 5.0) * 0.35);
  tone *= (0.12 + 0.95 * a.w) * smoothstep(0.10, 0.9, here.z) * (1.0 - smoothstep(DEPTH * 0.55, DEPTH, here.z));
}
`;
const NOTHING = 'out vec4 color; void main() { color = vec4(0.0); }';

const STREAK = `
layout(location = 0) in vec4 now;
layout(location = 1) in vec2 was;
layout(location = 2) in vec3 tone;
out vec2 on;            // along (in widths) and across
flat out vec3 lit;
flat out float reach;   // length in widths

void main() {
  on = vec2(0.0); lit = vec3(0.0); reach = 0.0;
  gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
  if (now.z < 0.1 || max(tone.r, max(tone.g, tone.b)) < 0.002) return;
  // Never thinner than a pixel: it fades instead.
  float wide = now.w * 1.6 / now.z;
  float girth = clamp(wide, 1.8 / F.size.y, 0.055);
  float fade = min(wide / girth, 1.0);
  vec2 along = now.xy - was;
  float far = length(along), span = min(far, 0.9);
  vec2 dir = far > 1e-5 ? along / far : vec2(1.0, 0.0);
  float end = float(gl_VertexID & 1), side = float(gl_VertexID >> 1) * 2.0 - 1.0;
  vec2 at = now.xy - dir * span * (1.0 - end) + dir * girth * (end * 2.0 - 1.0) + vec2(-dir.y, dir.x) * side * girth;
  gl_Position = vec4(at.x / F.aspect, at.y, 0.0, 1.0);
  reach = span / girth;
  on = vec2(mix(-1.0, reach + 1.0, end), side);
  // The same light over a longer streak.
  lit = tone * fade * fade * (1.9 / (1.0 + reach * 0.16));
}
`;

const LIGHT = `
in vec2 on;
flat in vec3 lit;
flat in float reach;
out vec4 color;
void main() {
  float x = on.x - clamp(on.x, 0.0, reach);
  float f = max(1.0 - x * x - on.y * on.y, 0.0);
  float tail = reach > 0.5 ? mix(0.15, 1.0, clamp(on.x / reach, 0.0, 1.0)) : 1.0;
  color = vec4(lit * f * f * tail, 1.0);
}
`;

const BEHIND = T.BEHIND + `
void main() {
  float r = outward();
  float core = exp(-r * (8.0 - 4.5 * F.travel));
  color = vec4(vec3(0.003, 0.006, 0.022) + vec3(0.05, 0.13, 0.55) * exp(-r * 2.6) * (0.25 + 0.8 * F.travel)
    + vec3(1.0, 0.86, 0.84) * core * 2.4 * F.travel, 1.0);
}
`;

T.scenes.stream = {
  programs: gl => ({
    place: T.program(gl, PLACE, NOTHING, KEPT.map(([name]) => name)),
    behind: T.program(gl, T.COVER, BEHIND),
    streak: T.program(gl, STREAK, LIGHT),
  }),

  start({ gl }) {
    const stride = KEPT.reduce((sum, [, floats]) => sum + floats * 4, 0);
    const sparks = gl.createBuffer(), layout = gl.createVertexArray();
    gl.bindVertexArray(layout);
    gl.bindBuffer(gl.ARRAY_BUFFER, sparks);
    gl.bufferData(gl.ARRAY_BUFFER, COUNT * stride, gl.DYNAMIC_COPY);
    KEPT.reduce((offset, [, floats], i) => {
      gl.enableVertexAttribArray(i);
      gl.vertexAttribPointer(i, floats, gl.FLOAT, false, stride, offset);
      gl.vertexAttribDivisor(i, 1);
      return offset + floats * 4;
    }, 0);
    gl.bindVertexArray(null);
    gl.bindBuffer(gl.ARRAY_BUFFER, null);
    return { sparks, layout };
  },

  draw(player, picture) {
    const { gl, programs, state } = player;
    player.onto(picture);
    gl.useProgram(programs.place);
    gl.bindBufferBase(gl.TRANSFORM_FEEDBACK_BUFFER, 0, state.sparks);
    gl.enable(gl.RASTERIZER_DISCARD);
    gl.beginTransformFeedback(gl.POINTS);
    gl.drawArrays(gl.POINTS, 0, COUNT);
    gl.endTransformFeedback();
    gl.disable(gl.RASTERIZER_DISCARD);
    gl.bindBufferBase(gl.TRANSFORM_FEEDBACK_BUFFER, 0, null);

    player.cover(programs.behind, picture);
    gl.useProgram(programs.streak);
    gl.bindVertexArray(state.layout);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, COUNT);
    gl.disable(gl.BLEND);
    gl.bindVertexArray(null);
  },
};

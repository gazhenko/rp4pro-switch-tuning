// GLSL for the frame-time archipelago. Three.js compiles ShaderMaterial as GLSL ES 3.0,
// so texelFetch and integer ops are available.

export const NOISE = /* glsl */ `
vec2 hash2(vec2 p) {
  p = vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)));
  return -1.0 + 2.0 * fract(sin(p) * 43758.5453123);
}
float gnoise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(mix(dot(hash2(i), f), dot(hash2(i + vec2(1.0, 0.0)), f - vec2(1.0, 0.0)), u.x),
             mix(dot(hash2(i + vec2(0.0, 1.0)), f - vec2(0.0, 1.0)), dot(hash2(i + vec2(1.0, 1.0)), f - vec2(1.0, 1.0)), u.x), u.y);
}
`;

// One island = one benchmark run. The disc holds every frame; a point at radius r stands
// for the frame at area fraction u = r^2 of the run sorted worst-first. Its height is how
// far that frame missed the deadline, so dry land = late frames and terraces = whole
// screen refreshes missed. uQ holds the excess (ms) at 65 quantiles per game row.
export const ISLAND = /* glsl */ `
uniform sampler2D uQ;
uniform float uK;
float qAt(int row, float u) {
  float x = clamp(u, 0.0, 1.0) * 64.0;
  int i0 = int(floor(x));
  int i1 = min(i0 + 1, 64);
  float f = x - float(i0);
  return mix(texelFetch(uQ, ivec2(i0, row), 0).r, texelFetch(uQ, ivec2(i1, row), 0).r, f);
}
float islandH(vec2 p, float seed, int row) {
  vec2 s = vec2(seed * 7.13, seed * 3.71);
  float r0 = length(p);
  vec2 lean = vec2(cos(seed * 2.17), sin(seed * 2.17)) * 0.28;   // peaks sit off-centre
  vec2 w = vec2(gnoise(p * 1.15 + s), gnoise(p * 1.15 + s + 19.7));
  vec2 q = p + 0.34 * w + lean * (1.0 - smoothstep(0.0, 1.0, r0))
         + 0.08 * vec2(gnoise(p * 4.3 + s), gnoise(p * 4.3 - s));
  float r = length(q);
  float ex = qAt(row, r * r);            // already blurred and compressed on the CPU
  // On-time frames form a submerged bank; land starts a few ms past the deadline.
  float h = mix(-0.24, ex * uK - 0.09, smoothstep(0.0, 8.0, ex));
  h += max(h, 0.0) * 0.16 * gnoise(p * 5.5 + s) + max(h, 0.0) * 0.06 * gnoise(p * 13.0 - s);
  float outer = smoothstep(0.86, 1.5, r);
  return mix(h, -0.85, outer);
}
`;

// Page-load reveal: the frame resolves in 16x16-pixel tiles in Morton (Z) order, the way
// a tile-based GPU like the Mali-G77 walks the screen.
export const REVEAL = /* glsl */ `
uniform float uReveal;
uniform float uTile;
uniform vec2 uTiles;
uniform vec3 uPaper;
uint part1by1(uint x) {
  x &= 0x0000ffffu;
  x = (x | (x << 8)) & 0x00ff00ffu;
  x = (x | (x << 4)) & 0x0f0f0f0fu;
  x = (x | (x << 2)) & 0x33333333u;
  x = (x | (x << 1)) & 0x55555555u;
  return x;
}
vec3 reveal(vec3 c) {
  if (uReveal >= 1.0) return c;
  uvec2 t = uvec2(gl_FragCoord.xy / uTile);
  float m = float(part1by1(t.x) | (part1by1(t.y) << 1));
  uvec2 mx = uvec2(uTiles);
  float total = float(part1by1(mx.x) | (part1by1(mx.y) << 1)) + 1.0;
  float k = m / total;
  float a = smoothstep(k, k + 0.002, uReveal * 1.002);
  return mix(uPaper, c, a);
}
`;

export const SKY = /* glsl */ `
uniform vec3 uSkyTop;
uniform vec3 uHorizon;
uniform vec3 uSunDir;
uniform vec3 uSunColor;
vec3 skyColor(vec3 dir) {
  float y = clamp(dir.y, 0.0, 1.0);
  vec3 c = mix(uHorizon, uSkyTop, pow(y, 0.55));
  float s = max(dot(normalize(dir), uSunDir), 0.0);
  c += uSunColor * (pow(s, 6.0) * 0.16 + pow(s, 64.0) * 0.22);
  return c;
}
`;

export const terrainVert = /* glsl */ `
${NOISE}
${ISLAND}
attribute vec4 iData;   // x, z, seed, row
varying vec3 vWorld;
varying float vH;
void main() {
  vec2 local = position.xz;
  float h = islandH(local, iData.z, int(iData.w + 0.5));
  vec3 wp = vec3(local.x + iData.x, h, local.y + iData.y);
  vWorld = wp;
  vH = h;
  gl_Position = projectionMatrix * viewMatrix * vec4(wp, 1.0);
}
`;

export const terrainFrag = /* glsl */ `
${NOISE}
${REVEAL}
${SKY}
uniform float uK;
uniform vec3 uSand, uT1, uT2, uT3, uT4, uInk;
uniform float uFog;
varying vec3 vWorld;
varying float vH;
void main() {
  if (vH < -0.06) discard;           // the water shades everything under the surface
  vec3 n = normalize(cross(dFdx(vWorld), dFdy(vWorld)));
  if (n.y < 0.0) n = -n;
  float exc = (vH + 0.09) / uK;
  float lv = (exc <= 33.333 ? exc : 33.333 + (exc - 33.333) / 0.6) / 16.667;   // screen refreshes missed

  vec3 col = uSand;
  col = mix(col, uT1, smoothstep(0.42, 0.58, lv));
  col = mix(col, uT2, smoothstep(1.42, 1.58, lv));
  col = mix(col, uT3, smoothstep(2.42, 2.58, lv));
  col = mix(col, uT4, smoothstep(3.42, 3.7, lv));
  col *= 0.95 + 0.1 * gnoise(vWorld.xz * 19.0 + vWorld.y * 23.0);

  float slope = 1.0 - n.y;
  col = mix(col, col * vec3(0.70, 0.68, 0.66), smoothstep(0.3, 0.75, slope));

  float diff = max(dot(n, uSunDir), 0.0);
  float hemi = 0.55 + 0.45 * n.y;
  vec3 lit = col * (hemi * mix(uHorizon, vec3(1.0), 0.35) * 0.55 + diff * uSunColor * 0.85);

  // Contours halfway between refreshes trace each terrace edge, like a survey sheet.
  float c = lv - 0.5;
  float fw = max(fwidth(c), 1e-4);
  float d = abs(fract(c + 0.5) - 0.5);
  float line = 1.0 - smoothstep(fw * 0.6, fw * 1.6, d);
  lit = mix(lit, uInk, line * 0.55 * smoothstep(0.4, 0.5, lv));

  // Wet shoreline
  lit *= mix(0.82, 1.0, smoothstep(0.0, 0.035, vH));

  float dist = length(vWorld - cameraPosition);
  float fog = 1.0 - exp(-pow(dist * uFog, 1.5));
  lit = mix(lit, skyColor(normalize(vWorld - cameraPosition) * vec3(1.0, 0.0, 1.0) + vec3(0.0, 0.02, 0.0)), fog);
  gl_FragColor = vec4(reveal(lit), 1.0);
  #include <colorspace_fragment>
}
`;

// Heights for the water: same island function, rendered top-down into a float target.
export const heightVert = /* glsl */ `
attribute vec4 iData;
varying vec2 vLocal;
varying vec4 vData;
void main() {
  vLocal = position.xz;
  vData = iData;
  vec3 wp = vec3(position.x + iData.x, 0.0, position.z + iData.y);
  gl_Position = projectionMatrix * viewMatrix * vec4(wp, 1.0);
}
`;
export const heightFrag = /* glsl */ `
${NOISE}
${ISLAND}
varying vec2 vLocal;
varying vec4 vData;
void main() {
  float h = islandH(vLocal, vData.z, int(vData.w + 0.5));
  gl_FragColor = vec4(h + 1.0, 0.0, 0.0, 1.0);
}
`;

export const waterVert = /* glsl */ `
varying vec3 vWorld;
void main() {
  vec4 wp = modelMatrix * vec4(position, 1.0);
  vWorld = wp.xyz;
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`;

export const waterFrag = /* glsl */ `
${NOISE}
${REVEAL}
${SKY}
uniform sampler2D uHeight;
uniform vec4 uBounds;
uniform float uTime;
uniform vec3 uDeep, uShoal, uFoam, uInk, uSignal;
uniform float uFog;
uniform float uCalm;
uniform vec4 uRipples[6];
uniform vec4 uRing;          // x, z, radius, strength: highlight around a selected island
varying vec3 vWorld;

float H(vec2 xz) {
  vec2 uv = (xz - uBounds.xy) / uBounds.zw;
  uv.y = 1.0 - uv.y;   // the height camera looks down with north (-z) up
  if (uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0) return -0.85;
  return texture2D(uHeight, uv).r - 1.0;
}
float wave(vec2 p, float t) {
  return gnoise(p + vec2(t * 0.22, t * 0.07)) + 0.5 * gnoise(p * 2.3 - vec2(t * 0.15, -t * 0.26));
}
void main() {
  vec2 xz = vWorld.xz;
  float h = H(xz);
  float depth = max(-h, 0.0);
  float t = uTime;

  vec2 p = xz * 1.7;
  float e = 0.04;
  float w0 = wave(p, t);
  float amp = 0.055 * uCalm;
  vec3 n = normalize(vec3(-(wave(p + vec2(e, 0.0), t) - w0) / e * amp, 1.0, -(wave(p + vec2(0.0, e), t) - w0) / e * amp));

  for (int i = 0; i < 6; i++) {
    vec4 r = uRipples[i];
    float age = t - r.z;
    if (r.w > 0.0 && age > 0.0 && age < 7.0) {
      vec2 dv = xz - r.xy;
      float dd = length(dv);
      float ring = dd - (1.25 + age * 1.1);
      float a = exp(-ring * ring * 5.0) * (1.0 - age / 7.0) * r.w;
      n.xz += (dv / max(dd, 1e-3)) * a * 0.22 * sin(ring * 9.0);
    }
  }
  n = normalize(n);

  vec3 V = normalize(cameraPosition - vWorld);
  float fres = 0.02 + 0.98 * pow(1.0 - max(dot(n, V), 0.0), 5.0);
  vec3 R = reflect(-V, n);
  R.y = abs(R.y);
  vec3 refl = skyColor(R);

  float shallow = exp(-depth * 3.0);
  vec3 base = mix(uDeep, uShoal, shallow);
  vec3 col = mix(base, refl, clamp(fres * 0.75, 0.0, 0.85));

  float spec = pow(max(dot(R, uSunDir), 0.0), 380.0);
  col += uSunColor * spec * 0.55;

  // Waves lapping at the coasts of late frames
  float coast = smoothstep(0.075, 0.0, depth) * step(1e-4, depth);
  float lap = 0.5 + 0.5 * sin(depth * 110.0 - t * 2.1 + gnoise(xz * 3.0) * 3.0);
  col = mix(col, uFoam, coast * (0.28 + 0.5 * lap * uCalm));

  // Selected island
  if (uRing.w > 0.0) {
    vec2 dv = xz - uRing.xy;
    float dr = abs(length(dv) - uRing.z);
    float fw = fwidth(dr);
    float dash = step(0.42, fract(atan(dv.y, dv.x) * 9.549 + uTime * 0.05));   // 60 dashes
    col = mix(col, uSignal, (1.0 - smoothstep(fw * 0.5, fw * 1.6 + 0.004, dr)) * uRing.w * 0.85 * dash);
  }

  float dist = length(vWorld - cameraPosition);
  float fog = 1.0 - exp(-pow(dist * uFog, 1.5));
  vec3 vd = normalize(vWorld - cameraPosition);
  col = mix(col, skyColor(normalize(vec3(vd.x, 0.02, vd.z))), fog);
  gl_FragColor = vec4(reveal(col), 1.0);
  #include <colorspace_fragment>
}
`;

export const skyVert = /* glsl */ `
varying vec3 vDir;
void main() {
  vec4 wp = modelMatrix * vec4(position, 1.0);
  vDir = wp.xyz - cameraPosition;
  gl_Position = projectionMatrix * viewMatrix * wp;
  gl_Position.z = gl_Position.w * 0.99999;
}
`;
export const skyFrag = /* glsl */ `
${REVEAL}
${SKY}
varying vec3 vDir;
void main() {
  vec3 d = normalize(vDir);
  vec3 c = skyColor(vec3(d.x, max(d.y, 0.02), d.z));
  gl_FragColor = vec4(reveal(c), 1.0);
  #include <colorspace_fragment>
}
`;

// Cartographic sea name lying on the water, shimmering with the waves.
export const seaLabelFrag = /* glsl */ `
${NOISE}
${REVEAL}
uniform sampler2D uMap;
uniform float uTime;
uniform vec3 uInk;
uniform float uOpacity;
varying vec2 vUv;
void main() {
  vec2 o = vec2(gnoise(vUv * vec2(18.0, 5.0) + uTime * 0.3), gnoise(vUv * vec2(18.0, 5.0) - uTime * 0.25)) * 0.0025;
  float a = texture2D(uMap, vUv + o).a * uOpacity;
  if (a < 0.01) discard;
  gl_FragColor = vec4(uInk, a * step(0.999, uReveal));
  #include <colorspace_fragment>
}
`;
export const seaLabelVert = /* glsl */ `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`;

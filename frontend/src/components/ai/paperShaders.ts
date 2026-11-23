/**
 * Shaders for the crumpled-paper transition. A flat plane (the chat modal's snapshot) is bent between two states:
 *   uCrumple = 0  -> perfectly flat, pixel-identical to the real modal
 *   uCrumple = 1  -> a crumpled paper ball
 * Corners crumple first and open last, creases come from layered simplex noise.
 */

// Ian McEwan / Ashima Arts 3D simplex noise (MIT).
const noise = /* glsl */ `
vec3 mod289(vec3 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
vec4 mod289(vec4 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
vec4 permute(vec4 x) { return mod289(((x * 34.0) + 10.0) * x); }
vec4 taylorInvSqrt(vec4 r) { return 1.79284291400159 - 0.85373472095314 * r; }

float snoise(vec3 v) {
  const vec2 C = vec2(1.0 / 6.0, 1.0 / 3.0);
  const vec4 D = vec4(0.0, 0.5, 1.0, 2.0);
  vec3 i = floor(v + dot(v, C.yyy));
  vec3 x0 = v - i + dot(i, C.xxx);
  vec3 g = step(x0.yzx, x0.xyz);
  vec3 l = 1.0 - g;
  vec3 i1 = min(g.xyz, l.zxy);
  vec3 i2 = max(g.xyz, l.zxy);
  vec3 x1 = x0 - i1 + C.xxx;
  vec3 x2 = x0 - i2 + C.yyy;
  vec3 x3 = x0 - D.yyy;
  i = mod289(i);
  vec4 p = permute(permute(permute(
            i.z + vec4(0.0, i1.z, i2.z, 1.0))
          + i.y + vec4(0.0, i1.y, i2.y, 1.0))
          + i.x + vec4(0.0, i1.x, i2.x, 1.0));
  float n_ = 0.142857142857;
  vec3 ns = n_ * D.wyz - D.xzx;
  vec4 j = p - 49.0 * floor(p * ns.z * ns.z);
  vec4 x_ = floor(j * ns.z);
  vec4 y_ = floor(j - 7.0 * x_);
  vec4 x = x_ * ns.x + ns.yyyy;
  vec4 y = y_ * ns.x + ns.yyyy;
  vec4 h = 1.0 - abs(x) - abs(y);
  vec4 b0 = vec4(x.xy, y.xy);
  vec4 b1 = vec4(x.zw, y.zw);
  vec4 s0 = floor(b0) * 2.0 + 1.0;
  vec4 s1 = floor(b1) * 2.0 + 1.0;
  vec4 sh = -step(h, vec4(0.0));
  vec4 a0 = b0.xzyw + s0.xzyw * sh.xxyy;
  vec4 a1 = b1.xzyw + s1.xzyw * sh.zzww;
  vec3 p0 = vec3(a0.xy, h.x);
  vec3 p1 = vec3(a0.zw, h.y);
  vec3 p2 = vec3(a1.xy, h.z);
  vec3 p3 = vec3(a1.zw, h.w);
  vec4 norm = taylorInvSqrt(vec4(dot(p0, p0), dot(p1, p1), dot(p2, p2), dot(p3, p3)));
  p0 *= norm.x; p1 *= norm.y; p2 *= norm.z; p3 *= norm.w;
  vec4 m = max(0.5 - vec4(dot(x0, x0), dot(x1, x1), dot(x2, x2), dot(x3, x3)), 0.0);
  m = m * m;
  return 105.0 * dot(m * m, vec4(dot(p0, x0), dot(p1, x1), dot(p2, x2), dot(p3, x3)));
}
`;

export const vertexShader = /* glsl */ `
${noise}
uniform float uCrumple;
uniform float uTime;
varying vec2 vUv;
varying float vShade;

void main() {
  vUv = uv;
  vec3 p = position;

  // pull everything towards the centre into a ball
  vec3 ball = normalize(vec3(p.xy, 0.0001)) * 32.0;

  // sharp paper creases from layered noise
  float n = snoise(p * 0.02) * 0.6 + snoise(p * 0.06) * 0.3 + abs(snoise(p * 0.12)) * 0.4;
  vec3 crumpled = ball + normal * n * 40.0
    + vec3(snoise(p * 0.03 + 1.0), snoise(p * 0.03 + 2.0), snoise(p * 0.03 + 3.0)) * 18.0;

  // corners fold first when closing and open last when opening
  float corner = smoothstep(0.0, 1.0, length(uv - 0.5) * 1.4);
  float k = clamp(uCrumple * (0.7 + 0.6 * corner), 0.0, 1.0);
  vec3 pos = mix(p, crumpled, k);

  vShade = n * k;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(pos, 1.0);
}
`;

export const fragmentShader = /* glsl */ `
uniform sampler2D uMap;
uniform float uCrumple;
uniform float uTime;
uniform float uFade;       // 0..1, fades the chat content out before crumpling (mixes towards the panel colour)
uniform vec3 uSurface;     // the modal's background colour
varying vec2 vUv;
varying float vShade;

void main() {
  vec4 tex = texture2D(uMap, vUv);
  if (tex.a < 0.02) discard;

  vec3 col = mix(tex.rgb, uSurface, uFade);

  // darken the creases
  col *= 1.0 - 0.35 * clamp(abs(vShade), 0.0, 1.0);

  // soft light travelling across the folds
  float band = sin(vUv.x * 5.0 + vUv.y * 3.0 + uTime * 2.6) * 0.5 + 0.5;
  col += band * 0.10 * (0.25 + uCrumple) * (0.4 + abs(vShade));

  // the further it crumples the more it looks like plain paper
  col = mix(col, vec3(0.965, 0.945, 0.918), smoothstep(0.45, 1.0, uCrumple) * 0.55);

  // the back of the paper is a little darker
  if (!gl_FrontFacing) col *= 0.88;

  gl_FragColor = vec4(col, tex.a);
}
`;

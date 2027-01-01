import { pinch } from './pinch';
import * as THREE from 'three'; import WCS from '../data/wcs.json'; import { SHAPES } from './shapes';
// Gas: ray-marched from the photographer's starless layer. Its depth is an interpretation.
// Stars: Gaia DR3 positions and distances, on a compressed (logarithmic) depth scale.
const DEPTH = 1.1;
function noise3D(n = 48) {
  const out = new Uint8Array(n * n * n), acc = new Float32Array(n * n * n); let s = 7;
  const rnd = () => ((s = (s * 16807) % 2147483647) / 2147483647), sm = (t: number) => t * t * (3 - 2 * t);
  for (const [f, a] of [[4, 0.5], [8, 0.3], [16, 0.2]]) {
    const g = Float32Array.from({ length: f * f * f }, rnd), at = (x: number, y: number, z: number) => g[(x % f) + f * ((y % f) + f * (z % f))];
    for (let z = 0, i = 0; z < n; z++) for (let y = 0; y < n; y++) for (let x = 0; x < n; x++, i++) {
      const X = (x * f) / n, Y = (y * f) / n, Z = (z * f) / n, a0 = X | 0, b0 = Y | 0, c0 = Z | 0, u = sm(X - a0), v = sm(Y - b0), w = sm(Z - c0), L = (p: number, q: number, t: number) => p + (q - p) * t;
      acc[i] += a * L(L(L(at(a0, b0, c0), at(a0 + 1, b0, c0), u), L(at(a0, b0 + 1, c0), at(a0 + 1, b0 + 1, c0), u), v), L(L(at(a0, b0, c0 + 1), at(a0 + 1, b0, c0 + 1), u), L(at(a0, b0 + 1, c0 + 1), at(a0 + 1, b0 + 1, c0 + 1), u), v), w);
    }
  }
  acc.forEach((v, i) => (out[i] = Math.max(0, Math.min(255, (v - 0.5) * 430 + 128))));
  const t = new THREE.Data3DTexture(out, n, n, n); t.format = THREE.RedFormat; t.minFilter = t.magFilter = THREE.LinearFilter; t.wrapS = t.wrapT = t.wrapR = THREE.RepeatWrapping; t.unpackAlignment = 1; t.needsUpdate = true; return t;
}
const frag = /* glsl */ `
precision highp float; precision highp sampler3D;
uniform sampler2D map; uniform sampler3D nz; uniform vec3 eye, box; uniform vec2 c; uniform float r, shell, thick, relief, gain, tilt, depth, steps, amt;
in vec3 p0; out vec4 o;
float N(vec3 p){ return texture(nz, p).r; }
void main(){
  vec3 d = normalize(p0 - eye), h = box * .5, a = (-h - eye) / d, b = (h - eye) / d, lo = min(a, b), hi = max(a, b);
  float t0 = max(max(max(lo.x, lo.y), lo.z), 0.), t1 = min(min(hi.x, hi.y), hi.z); if (t1 <= t0) discard;
  float dt = (t1 - t0) / steps, t = t0 + dt * fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))));
  vec3 col = vec3(0.); float T = 1., turn = smoothstep(.1, .75, 1. - abs(d.z)) * depth;
  for (float i = 0.; i < steps; i++, t += dt) {
    vec3 p = eye + d * t; vec2 uv = p.xy / box.xy + .5;
    float soft = dot(textureLod(map, uv, 5.).rgb, vec3(.45, .35, .2)), n1 = N(p * 1.35 + .13), n2 = N(p * 3.1 + .41), n3 = N(p * 7.3 + .2);
    vec2 q = (uv - c) * vec2(1., box.y / box.x); float k = max(0., 1. - dot(q, q) / (r * r)), wall = shell * sqrt(k);
    float z0 = (relief * (soft * 1.5 - .28) + relief * 1.25 * (n1 - .5) + turn * (.2 * (n2 - .5) + .07 * (n3 - .5)) + tilt * (uv.x - .5)) * depth, w = wall * depth;
    float th = mix(.02, thick * (.55 + 1.3 * n2), depth), za = p.z - z0, f = (za - w) / th, g = (za + w * .85) / th;
    float den = .55 * exp(-f * f) + .45 * exp(-g * g); if (den < .004) continue;
    float off = min(abs(f), abs(g));
    vec2 uw = uv + (vec2(n2, N(p.yzx * 3.1 + .77)) - .5) * (.05 * off * depth + .09 * turn);
    vec3 e = textureLod(map, uw, off * mix(2.2, 1.1, turn) * depth).rgb; e *= e;
    e *= den / (th * 1.7725) * mix(1., .35 + 1.3 * n2, depth * .8) * mix(1., 2.6 * smoothstep(.36, .82, n2 * .55 + n3 * .45), turn * .85);
    col += T * e * dt; T *= exp(-dot(e, vec3(.33)) * dt * .55);
  }
  col *= gain * amt; o = vec4(pow(col / (1. + col * .12), vec3(.5)), 1.);
}`;
const starColour = (c: number) => { const t = Math.max(0, Math.min(1, (c + 0.2) / 2.4)); return [0.62 + 0.38 * Math.min(1, t * 2.2), 0.76 + 0.1 * t, 1 - 0.55 * t]; };
export async function mountVolume(root: HTMLElement) {
  const key = root.dataset.volume!, base = root.dataset.base!, S = SHAPES[key], canvas = root.querySelector('canvas')!, tip = root.querySelector<HTMLElement>('.tip')!;
  const [rows, map] = await Promise.all([fetch(`${base}data/${key}.json`).then((r) => r.json()) as Promise<number[][]>, new THREE.TextureLoader().loadAsync(`${base}data/${key}.webp`)]);
  const gl = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' }); gl.outputColorSpace = THREE.LinearSRGBColorSpace; gl.autoClear = false;
  const small = matchMedia('(max-width:760px)').matches, still = matchMedia('(prefers-reduced-motion:reduce)').matches;
  map.generateMipmaps = true; map.minFilter = THREE.LinearMipmapLinearFilter; map.colorSpace = THREE.NoColorSpace; map.flipY = true;
  const asp = map.image.width / map.image.height, W = asp >= 1 ? 1.5 : 1.5 * asp, H = W / asp, box = new THREE.Vector3(W, H, DEPTH);
  const raw = (h: number) => new THREE.Color().setHex(h, THREE.LinearSRGBColorSpace), bgc = raw(0x07080c), cam = new THREE.PerspectiveCamera(26, 1, 0.05, 30), scene = new THREE.Scene(), gas = new THREE.Scene(), quad = new THREE.Scene(), qc = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const u = { map: { value: map }, nz: { value: noise3D() }, eye: { value: new THREE.Vector3() }, box: { value: box }, c: { value: new THREE.Vector2(S.c[0], S.c[1]) }, r: { value: S.r }, shell: { value: S.shell }, thick: { value: S.thick }, relief: { value: S.relief }, gain: { value: S.gain }, tilt: { value: S.tilt }, depth: { value: 0 }, steps: { value: small ? 44 : 80 }, amt: { value: 1 } };
  gas.add(new THREE.Mesh(new THREE.BoxGeometry(W, H, DEPTH), new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, side: THREE.BackSide, depthTest: false, uniforms: u, vertexShader: 'out vec3 p0; void main(){ p0 = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }', fragmentShader: frag })));
  const rt = new THREE.WebGLRenderTarget(4, 4, { type: THREE.UnsignedByteType });
  quad.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, blending: THREE.AdditiveBlending, transparent: true, uniforms: { t: { value: rt.texture } }, vertexShader: 'varying vec2 v; void main(){ v = uv; gl_Position = vec4(position.xy, 0., 1.); }', fragmentShader: 'varying vec2 v; uniform sampler2D t; void main(){ gl_FragColor = vec4(texture2D(t, v).rgb, 1.); }' })));
  // stars: in front of the nebula = towards the viewer
  const zOf = (ly: number) => (ly < S.ly ? 0.5 * Math.min(1, Math.log(S.ly / ly) / Math.log(S.ly / S.near)) : -0.5 * Math.min(1, Math.log(ly / S.ly) / Math.log(S.far / S.ly))) * DEPTH;
  const pos = new Float32Array(rows.length * 3), col = new Float32Array(rows.length * 3), size = new Float32Array(rows.length);
  rows.forEach(([x, y, ly, m, c], i) => { pos.set([(x - 0.5) * W, (0.5 - y) * H, zOf(ly)], i * 3); col.set(starColour(c), i * 3); size[i] = Math.min(26, 2.3 * Math.pow(1.36, Math.max(0, 12.6 - m))); });
  const sg = new THREE.BufferGeometry(); sg.setAttribute('position', new THREE.BufferAttribute(pos, 3)); sg.setAttribute('col', new THREE.BufferAttribute(col, 3)); sg.setAttribute('size', new THREE.BufferAttribute(size, 1));
  const su = { depth: u.depth, px: { value: 1 }, on: { value: 1 } };
  const stars = new THREE.Points(sg, new THREE.ShaderMaterial({ transparent: true, depthTest: false, blending: THREE.AdditiveBlending, uniforms: su, vertexShader: 'attribute vec3 col; attribute float size; uniform float depth, px; varying vec3 k; varying float s; void main(){ k = col; vec4 m = modelViewMatrix * vec4(position.xy, position.z * depth, 1.); gl_Position = projectionMatrix * m; s = size; gl_PointSize = max(2.2, size * 1.5) * px * 3.6 / -m.z; }', fragmentShader: 'varying vec3 k; varying float s; uniform float on; void main(){ vec2 q = gl_PointCoord * 2. - 1.; float r = length(q), core = smoothstep(.36, .1, r), halo = pow(max(0., 1. - r), 3.) * .55, sp = s > 9. ? (exp(-abs(q.x) * 42.) + exp(-abs(q.y) * 42.)) * pow(max(0., 1. - r), 2.) * .6 : 0.; gl_FragColor = vec4(mix(k, vec3(1.), core * .7) * (core + halo + sp) * on, 1.); }' }));
  stars.frustumCulled = false; scene.add(stars);
  // measured frame with ticks
  const frame = new THREE.Group(), pts: number[] = [], hx = W / 2, hy = H / 2, hz = DEPTH / 2;
  for (const a of [-1, 1]) for (const b of [-1, 1]) {
    pts.push(-hx, a * hy, b * hz, hx, a * hy, b * hz, a * hx, -hy, b * hz, a * hx, hy, b * hz, a * hx, b * hy, -hz, a * hx, b * hy, hz);
    for (let i = 1; i < 12; i++) { const t = i / 12 - 0.5, l = i % 6 ? 0.012 : 0.03; pts.push(t * W, a * hy, b * hz, t * W, a * hy + a * l, b * hz); }
  }
  const lg = new THREE.BufferGeometry(); lg.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3)); frame.add(new THREE.LineSegments(lg, new THREE.LineBasicMaterial({ color: raw(0x8d9099), transparent: true, opacity: 0.5 })));
  const cg = new THREE.BufferGeometry(), cp: number[] = []; for (const x of [-1, 1]) for (const y of [-1, 1]) for (const z of [-1, 1]) { const P = [x * hx, y * hy, z * hz]; cp.push(...P, x * (hx - 0.06), P[1], P[2], ...P, P[0], y * (hy - 0.06), P[2], ...P, P[0], P[1], z * (hz - 0.06)); }
  cg.setAttribute('position', new THREE.Float32BufferAttribute(cp, 3)); frame.add(new THREE.LineSegments(cg, new THREE.LineBasicMaterial({ color: raw(0xe8e6e1) }))); 
  // The measured layer. Every line stands for a number: distance planes, a sky grid from matching this photograph to Gaia, and one wire per bright star.
  const wc = (WCS as Record<string, { ra: number; dec: number; m: number[] }>)[key], M = wc.m, R0 = (wc.ra * Math.PI) / 180, D0 = (wc.dec * Math.PI) / 180, det = M[0] * M[3] - M[1] * M[2];
  const uvOf = (ra: number, dec: number) => { const a = (ra * Math.PI) / 180 - R0, d = (dec * Math.PI) / 180, k = Math.sin(D0) * Math.sin(d) + Math.cos(D0) * Math.cos(d) * Math.cos(a), xi = ((Math.cos(d) * Math.sin(a)) / k) * 3437.747, et = ((Math.cos(D0) * Math.sin(d) - Math.sin(D0) * Math.cos(d) * Math.cos(a)) / k) * 3437.747; return [xi * M[0] + et * M[2] + M[4], xi * M[1] + et * M[3] + M[5]]; };
  const skyOf = (u0: number, v0: number) => { const a = u0 - M[4], b = v0 - M[5], xi = (a * M[3] - b * M[2]) / det / 3437.747, et = (b * M[0] - a * M[1]) / det / 3437.747, k = Math.cos(D0) - et * Math.sin(D0); return [((R0 + Math.atan2(xi, k)) * 180) / Math.PI, (Math.atan2(Math.sin(D0) + et * Math.cos(D0), Math.hypot(xi, k)) * 180) / Math.PI]; };
  const line = (a: number[], hex: number, opacity: number) => { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(a, 3)); const l = new THREE.LineSegments(g, new THREE.LineBasicMaterial({ color: raw(hex), transparent: true, opacity, depthTest: false })); l.userData.o = opacity; l.frustumCulled = false; return l; };
  const deep = new THREE.Group(), fades: THREE.LineSegments[] = [], hms = (ra: number) => { const m = Math.round(ra * 4); return `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, '0')}m`; }, dms = (d: number) => { const m = Math.round(Math.abs(d) * 60); return `${d < 0 ? '-' : '+'}${Math.floor(m / 60)}° ${String(m % 60).padStart(2, '0')}′`; };
  { const G: number[] = [], stepD = 0.5, stepR = wc.dec > 53 ? 1 : 0.5, seg = (a: number[], b: number[]) => { if (Math.min(a[0], a[1], b[0], b[1]) < 0 || Math.max(a[0], a[1], b[0], b[1]) > 1) return; G.push((a[0] - 0.5) * W, (0.5 - a[1]) * H, -hz, (b[0] - 0.5) * W, (0.5 - b[1]) * H, -hz); };
    for (let d = Math.floor((wc.dec - 3) / stepD) * stepD; d < wc.dec + 3; d += stepD) for (let i = -120; i < 120; i++) seg(uvOf(wc.ra + i * 0.05, d), uvOf(wc.ra + (i + 1) * 0.05, d));
    for (let a = Math.floor((wc.ra - 6) / stepR) * stepR; a < wc.ra + 6; a += stepR) for (let i = -90; i < 90; i++) seg(uvOf(a, wc.dec + i * 0.03), uvOf(a, wc.dec + (i + 1) * 0.03));
    const g = line(G, 0x4fb3c4, 0.42); fades.push(g); frame.add(g);
    const P: number[] = [], rect = (z: number, a: number[]) => a.push(-hx, -hy, z, hx, -hy, z, hx, -hy, z, hx, hy, z, hx, hy, z, -hx, hy, z, -hx, hy, z, -hx, -hy, z); for (let e = 10; e < 1e5; e *= 10) for (const k of [1, 2, 3, 4, 5, 6, 7, 8, 9]) if (k * e > S.near && k * e < S.far) { const z = zOf(k * e); if (k === 1 || k === 2 || k === 5) rect(z, P); else for (const x of [-hx, hx]) for (const y of [-hy, hy]) P.push(x, y, z, x * 0.965, y, z, x, y, z, x, y * 0.945, z); }
    const N: number[] = []; rect(0, N); for (let i = 1; i < 24; i++) { const x = -hx + (i / 24) * W, l = i % 6 ? 0.012 : 0.026; N.push(x, -hy, 0, x, -hy + l, 0, x, hy, 0, x, hy - l, 0); } const a = line(P, 0x9aa0ab, 0.2), b = line(N, 0xe0a458, 0.6); fades.push(a, b); frame.add(a, b); }
  const wires = new THREE.Group(); deep.add(wires); scene.add(frame, deep);
  { const near: number[] = [], back: number[] = [], pick = rows.map((_, i) => i).sort((a, b) => rows[a][3] - rows[b][3]).slice(0, small ? 50 : 90); pick.forEach((i) => { const [x, y, z] = [pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2]], q = z > 0 ? near : back, c = 0.007; q.push(x, y, z, x, y, 0, x - c, y, 0, x + c, y, 0, x, y - c, 0, x, y + c, 0); }); const a = line(near, 0xe0a458, 0.4), b = line(back, 0x4fb3c4, 0.4); fades.push(a, b); wires.add(a, b); }
  const probe = line(new Array(18).fill(0), 0xffffff, 0.9); probe.visible = false; deep.add(probe);
  const aim = (k: number) => { probe.visible = k >= 0; if (k < 0) return; const [x, y, z] = [pos[k * 3], pos[k * 3 + 1], pos[k * 3 + 2]], p = probe.geometry.attributes.position as THREE.BufferAttribute; (p.array as Float32Array).set([x, y, z, x, y, 0, x, y, 0, x, -hy, 0, x, y, 0, -hx, y, 0]); p.needsUpdate = true; dirty = 3; };
  // The real sky behind the photograph, seen from Earth, so it has no depth of its own
  const dome = new THREE.Group(); dome.rotation.z = Math.atan2(-M[3], M[2]) - Math.PI / 2; scene.add(dome);
  const domeU = { a: { value: 0 }, px: su.px }; fetch(`${base}data/sky.json`).then((q) => q.json()).then((all: number[][]) => { const p: number[] = [], c: number[] = [], m: number[] = [], cr = Math.cos(R0), sr = Math.sin(R0), cd = Math.cos(D0), sd = Math.sin(D0); all.forEach(([ra, dec, , g, b]) => { const e = (ra * Math.PI) / 180, d = (dec * Math.PI) / 180, X = Math.cos(d) * Math.cos(e), Y = Math.cos(d) * Math.sin(e), Z = Math.sin(d), l = Math.min(1, 0.55 * Math.pow(1.45, 6 - g)); p.push(-(-sr * X + cr * Y) * 12, (-sd * cr * X - sd * sr * Y + cd * Z) * 12, -(cd * cr * X + cd * sr * Y + sd * Z) * 12); c.push(...starColour(b).map((v) => v * l)); m.push(2 + Math.max(0, 5.5 - g) * 1.1); });
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('col', new THREE.Float32BufferAttribute(c, 3)); g.setAttribute('m', new THREE.Float32BufferAttribute(m, 1)); const P = new THREE.Points(g, new THREE.ShaderMaterial({ transparent: true, depthTest: false, blending: THREE.AdditiveBlending, uniforms: domeU, vertexShader: 'attribute vec3 col; attribute float m; uniform float px, a; varying vec3 k; void main(){ k = col * a; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); gl_PointSize = m * px; }', fragmentShader: 'varying vec3 k; void main(){ gl_FragColor = vec4(k * smoothstep(1., .2, length(gl_PointCoord * 2. - 1.)), 1.); }' })); P.frustumCulled = false; P.renderOrder = -1; dome.add(P); dirty = 3; }).catch(() => {});
  const gl2 = [...root.querySelectorAll<HTMLElement>('.glab')].map((e) => ({ e, k: e.dataset.k!, p: new THREE.Vector3() })), turnOut = root.querySelector<HTMLElement>('[data-turn]');
  { // three labels on each axis of the grid, where the lines leave the picture
    const ds: [number, number[]][] = [], rs: [number, number[]][] = []; const side = Math.abs(M[0]) < Math.abs(M[1]), cd = Math.cos(D0); // side: a picture turned a quarter, so the two sets of lines swap edges
    const run = (a: number, d: number, ra: boolean, k: number, to: number) => { const step = k ? (ra ? M[1] * 60 * cd : M[3] * 60) : ra ? M[0] * 60 * cd : M[2] * 60; for (let i = 0; i < 6; i++) { const e = (to - uvOf(a, d)[k]) / step; if (ra) a += e; else d += e; } return uvOf(a, d); }, ok = (x: number) => x > 0.06 && x < 0.94, st = wc.dec > 53 ? 1 : 0.5;
    for (let d = Math.ceil((wc.dec - 1.5) * 2) / 2; d < wc.dec + 1.5; d += 0.5) { const q = run(wc.ra, d, true, side ? 1 : 0, side ? 0 : 1); if (ok(q[side ? 0 : 1])) ds.push([d, q]); }
    for (let a = Math.ceil((wc.ra - 5) / st) * st; a < wc.ra + 5; a += st) { const q = run(a, wc.dec, false, side ? 0 : 1, side ? 1 : 0); if (ok(q[side ? 1 : 0])) rs.push([a, q]); }
    let i = 0, j = 0; gl2.forEach((l) => { const src = l.k === 'd' ? ds[i++] : rs[j++]; if (!src) { l.e.hidden = true; return; } l.e.textContent = l.k === 'd' ? dms(src[0]) : hms(src[0]); l.p.set((src[1][0] - 0.5) * W + ((l.k === 'd') !== side ? 0.03 : 0), (0.5 - src[1][1]) * H + ((l.k === 'd') !== side ? 0 : 0.045), -hz); }); }
  const labels = [...root.querySelectorAll<HTMLElement>('.zlab')].map((e) => ({ e, z: zOf(+e.dataset.ly!) }));
  const staged = !!root.closest('[data-scroll]');
  let yaw = 0, pitch = 0, ty = 0, tp = 0, zoom = 1, tz = 1, td = still ? 1 : 0, spin = !still, vis = false, dirty = 3, scale = small ? 0.5 : 0.7, slow = 0, last = 0, cw = 1, ch = 1;
  if (still) { ty = yaw = -0.5; tp = pitch = 0.2; u.depth.value = 1; }
  const range = root.querySelector<HTMLInputElement>('[data-depth]')!, say = root.querySelector<HTMLElement>('[data-say]')!;
  const setDepth = (v: number) => { td = v; range.value = String(Math.round(v * 100)); dirty = 3; };
  const resize = () => { cw = root.clientWidth; ch = canvas.clientHeight; const pr = Math.min(devicePixelRatio, 2); gl.setPixelRatio(pr); gl.setSize(cw, ch, false); rt.setSize(Math.max(2, (cw * scale) | 0), Math.max(2, (ch * scale) | 0)); cam.aspect = cw / ch; if (staged) cam.setViewOffset(cw, ch, cw < 760 ? 0 : -cw * 0.13, ch * (cw < 760 ? 0.13 : 0.03), cw, ch); else cam.updateProjectionMatrix(); su.px.value = pr; dirty = 3; };
  new ResizeObserver(resize).observe(canvas); resize();
  const v3 = new THREE.Vector3(), project = (x: number, y: number, z: number) => { v3.set(x, y, z).project(cam); return [(v3.x * 0.5 + 0.5) * cw, (0.5 - v3.y * 0.5) * ch]; };
  const hold = () => { spin = false; dirty = 3; };
  let drag: [number, number] | null = null, moved = 0, manual = false; if (still) setDepth(1);
  const zoomBy = (k: number) => { tz = Math.min(1.5, Math.max(0.4, tz * k)); dirty = 3; }, two = pinch(root, zoomBy, () => { hold(); drag = null; tip.hidden = true; aim(-1); });
  canvas.addEventListener('pointerdown', (e) => { if (two.on) return; drag = [e.clientX, e.clientY]; moved = 0; canvas.setPointerCapture(e.pointerId); hold(); });
  canvas.addEventListener('pointermove', (e) => { if (two.on) return; if (drag) { const dx = e.clientX - drag[0], dy = e.clientY - drag[1]; moved += Math.abs(dx) + Math.abs(dy); ty -= dx * 0.006; tp = Math.max(-1.4, Math.min(1.4, tp + dy * 0.006)); drag = [e.clientX, e.clientY]; dirty = 3; if (!manual && td < 1 && moved > 8) setDepth(1); } else if (e.pointerType === 'mouse') pick(e); });
  const up = (e: PointerEvent) => { if (drag && moved < 6 && !two.on) pick(e); drag = null; }; canvas.addEventListener('pointerup', up); canvas.addEventListener('pointercancel', () => (drag = null)); canvas.addEventListener('pointerleave', () => { tip.hidden = true; aim(-1); });
  function pick(e: PointerEvent) {
    const b = canvas.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top; let best = 18, k = -1;
    if (su.on.value) rows.forEach((r, i) => { const [a, c] = project(pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2] * u.depth.value), d = Math.hypot(a - x, c - y) - (r[3] < 9 ? 5 : 0); if (d < best) { best = d; k = i; } });
    tip.hidden = k < 0; aim(k); if (k < 0) return; const r = rows[k], [ra, de] = skyOf(r[0], r[1]), gap = Math.round(Math.abs(r[2] - S.ly) / 10) * 10;
    tip.innerHTML = `<b>${r[2].toLocaleString('en')} light years</b><br>Magnitude ${r[3]}, colour ${r[4].toFixed(1)}<br>RA ${hms(ra)}  Dec ${dms(de)}<br>${gap < S.ly * 0.06 ? 'About as far as the ' + (key === 'm45' ? 'cluster' : 'nebula') : gap.toLocaleString('en') + ' ly ' + (r[2] < S.ly ? 'in front of' : 'behind') + (key === 'm45' ? ' the cluster' : ' the nebula')}`; tip.style.transform = `translate(${Math.min(cw - 250, x + 14)}px,${Math.max(8, y - 34)}px)`;
  }
  canvas.addEventListener('keydown', (e) => { const m: Record<string, [number, number]> = { ArrowLeft: [-0.15, 0], ArrowRight: [0.15, 0], ArrowUp: [0, 0.12], ArrowDown: [0, -0.12] }, a = m[e.key]; if ('+=-'.includes(e.key) && !e.metaKey && !e.ctrlKey) { e.preventDefault(); hold(); zoomBy(e.key === '-' ? 1.25 : 0.8); } if (!a) return; e.preventDefault(); hold(); ty += a[0]; tp = Math.max(-1.4, Math.min(1.4, tp + a[1])); if (!manual && td < 1) setDepth(1); });
  range.addEventListener('input', () => { hold(); manual = true; td = +range.value / 100; });
  root.querySelectorAll<HTMLButtonElement>('[data-act]').forEach((b) => b.addEventListener('click', () => {
    const a = b.dataset.act!; hold(); if (a === 'front' || a === 'side') manual = false;
    if (a === 'front') { ty = Math.round(ty / (2 * Math.PI)) * 2 * Math.PI; tp = 0; tz = 1; setDepth(0); say.textContent = 'Front view, as photographed'; }
    else if (a === 'side') { ty = -1.35; tp = 0.12; setDepth(1); say.textContent = 'Side view'; }
    else if (a === 'in') zoomBy(0.8); else if (a === 'out') zoomBy(1.25);
    else { const on = b.getAttribute('aria-pressed') !== 'true'; b.setAttribute('aria-pressed', String(on)); if (a === 'gas') u.amt.value = on ? 1 : 0; if (a === 'stars') su.on.value = on ? 1 : 0; if (a === 'wires') wires.visible = on; if (a === 'sky') dome.visible = on; if (a === 'frame') { frame.visible = on; [...labels, ...gl2].forEach((l) => (l.e.style.visibility = on ? '' : 'hidden')); } }
  }));
  // On the 3D page the scroll does the turning: flat photograph, then depth, then round to the side and back. A drag adds to it.
  const st = root.closest<HTMLElement>('[data-scroll]'); if (st && !still) { spin = false; const sm = (a: number, b: number, x: number) => { const y = Math.min(1, Math.max(0, (x - a) / (b - a))); return y * y * (3 - 2 * y); }, at = (p: number) => -0.75 * sm(0.12, 0.45, p) - 0.6 * sm(0.45, 0.72, p) + 1.95 * sm(0.72, 1, p), el = (p: number) => 0.24 * sm(0.12, 0.45, p) - 0.1 * sm(0.45, 0.72, p); let lp = -1; const go = () => { const b = st.getBoundingClientRect(), p = Math.min(1, Math.max(0, -b.top / Math.max(1, b.height - innerHeight))); if (p === lp) return; const o = lp < 0 ? 0 : (ty - at(lp)) * 0.94, q = lp < 0 ? 0 : (tp - el(lp)) * 0.94; lp = p; ty = at(p) + o; tp = el(p) + q; manual = false; setDepth(sm(0.06, 0.4, p)); tip.hidden = true; aim(-1); }; addEventListener('scroll', go, { passive: true }); go(); }
  let began = 0;
  new IntersectionObserver(([e]) => { vis = e.isIntersecting; if (vis) { dirty = 3; if (!began) began = performance.now(); requestAnimationFrame(tick); } }, { threshold: 0.05 }).observe(canvas);
  let queued = false;
  function tick(now: number) {
    if (!vis || queued) return; queued = true; requestAnimationFrame((n) => { queued = false; tick(n); });
    const dt = Math.min(0.05, (now - last) / 1000 || 0.016); if (now - last > 34 && now - last < 400 && dirty) { if (++slow > 25 && scale > 0.32) { slow = 0; scale *= 0.8; u.steps.value = Math.max(32, u.steps.value * 0.85); resize(); } } else slow = Math.max(0, slow - 1); last = now;
    if (spin && now - began > 1400) { if (td < 1) setDepth(Math.min(1, td + dt * 0.4)); ty = -0.62 * Math.sin((now - began - 1400) / 5200); tp = 0.2 * Math.sin((now - began - 1400) / 7000); dirty = 3; }
    const k = 1 - Math.exp(-dt * 7), e = Math.abs(ty - yaw) + Math.abs(tp - pitch) + Math.abs(tz - zoom) + Math.abs(td - u.depth.value); yaw += (ty - yaw) * k; pitch += (tp - pitch) * k; zoom += (tz - zoom) * k; u.depth.value += (td - u.depth.value) * k;
    if (e > 0.0005) dirty = 3; if (!dirty) return; dirty--;
    const sy = Math.abs(Math.sin(yaw)), hw = W * Math.abs(Math.cos(yaw)) + DEPTH * sy, fit = Math.max(H * 1.24 + sy * 0.16 + Math.abs(Math.sin(pitch)) * 1.1, (hw * 1.16) / (cam.aspect * (staged && cw >= 760 ? 0.72 : 1))) / (2 * Math.tan((cam.fov * Math.PI) / 360)) + DEPTH / 2, R = fit * zoom; cam.position.set(R * Math.sin(yaw) * Math.cos(pitch), R * Math.sin(pitch), R * Math.cos(yaw) * Math.cos(pitch)); cam.lookAt(0, 0, 0); cam.updateMatrixWorld(); u.eye.value.copy(cam.position); const dv = u.depth.value; deep.scale.z = Math.max(0.001, dv); dome.position.copy(cam.position); domeU.a.value = 0.9 * dv; fades.forEach((l) => ((l.material as THREE.LineBasicMaterial).opacity = l.userData.o * dv));
    gl.setRenderTarget(rt); gl.setClearColor(0, 1); gl.clear(); if (u.amt.value) gl.render(gas, cam); gl.setRenderTarget(null); gl.setClearColor(bgc, 1); gl.clear(); gl.render(quad, qc); gl.render(scene, cam);
    const side = Math.sin(yaw) > 0 ? 1 : -1, sh = Math.min(1, Math.max(0, (Math.abs(Math.sin(yaw)) - 0.18) * 5)); const used: number[][] = [], clear = (x: number, y: number) => cw < 760 ? y < ch - 330 || !staged : !(x < 460 && (y < 215 || y > ch - 330) && staged); labels.forEach((l) => { const [x, y] = project(side * hx, -hy - 0.05, l.z), ok = clear(x, y) && y < ch - (staged ? 90 : 18) && !used.some((q) => Math.abs(q[0] - x) < 82 && Math.abs(q[1] - y) < 18); if (ok && sh > 0.3) used.push([x, y]); l.e.style.transform = `translate(${x}px,${y}px) translate(-50%,0)`; l.e.style.opacity = String(ok ? sh : 0); });
    gl2.forEach((l) => { const [x, y] = project(l.p.x, l.p.y, l.p.z), ok = dv > 0.5 && clear(x, y) && x > 30 && x < cw - 60 && y > 70 && !used.some((q) => Math.abs(q[0] - x) < 70 && Math.abs(q[1] - y) < 16); if (ok) used.push([x, y]); l.e.style.transform = `translate(${x}px,${y}px) translate(${l.k === 'd' ? '0' : '-50%'},-50%)`; l.e.style.opacity = ok ? '1' : '0'; });
    if (turnOut) turnOut.textContent = `${Math.round(Math.abs(yaw * 57.3) % 360)}° round, ${Math.round(pitch * 57.3)}° up`;
  }
  root.classList.add('ready');
}

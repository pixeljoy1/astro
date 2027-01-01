import { pinch } from './pinch';
import { AdditiveBlending, BackSide, BufferAttribute, BufferGeometry, Color, Float32BufferAttribute, Group, LineBasicMaterial, LineLoop, LineSegments, LinearSRGBColorSpace, LinearFilter, LinearMipmapLinearFilter, Matrix4, Mesh, MeshBasicMaterial, PerspectiveCamera, BoxGeometry, Points, Quaternion, Scene, ShaderMaterial, SphereGeometry, Texture, TextureLoader, Vector3, WebGLRenderer } from 'three';

// World units: Earth has radius 1. Distances are logarithmic: every 22 units is ten times farther.
const R0 = 12, K = 22, radius = (ly: number) => R0 + K * Math.log10(Math.max(ly, 4) / 4), toLy = (r: number) => 4 * Math.pow(10, (r - R0) / K);
// Direction on the sky, seen from Earth. +Y is the north celestial pole.
const at = (ra: number, dec: number) => { const a = (ra * Math.PI) / 180, d = (dec * Math.PI) / 180; return new Vector3(Math.cos(d) * Math.cos(a), Math.sin(d), -Math.cos(d) * Math.sin(a)); };
const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x)), smooth = (a: number, b: number, x: number) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); }, mix = (a: number, b: number, t: number) => a + (b - a) * t;
const NAGGAR = { lon: 77.16, lat: 32.1 }, LST = 45, FOV = 48;
const raw = (h: number) => new Color().setHex(h, LinearSRGBColorSpace);

// Gas: a ray-marched box. Seen from Earth it is exactly the photograph; its depth is an interpretation.
const gasV = `varying vec3 vp; void main(){ vp = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`;
const gasF = `uniform sampler2D map; uniform float a, d0, steps; uniform vec3 box, eye; varying vec3 vp;
float h(vec3 p){ p = fract(p * .3183 + .1); p *= 17.; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float n(vec3 x){ vec3 i = floor(x), f = fract(x); f = f * f * (3. - 2. * f); return mix(mix(mix(h(i), h(i + vec3(1,0,0)), f.x), mix(h(i + vec3(0,1,0)), h(i + vec3(1,1,0)), f.x), f.y), mix(mix(h(i + vec3(0,0,1)), h(i + vec3(1,0,1)), f.x), mix(h(i + vec3(0,1,1)), h(i + vec3(1,1,1)), f.x), f.y), f.z); }
void main(){ vec3 rd = normalize(vp - eye), t0 = (-box - eye) / rd, t1 = (box - eye) / rd, lo = min(t0, t1), hi = max(t0, t1); float A = max(max(lo.x, max(lo.y, lo.z)), 0.), B = min(hi.x, min(hi.y, hi.z)); if (B <= A) discard;
 float ds = (B - A) / steps, j = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))), side = 1. - smoothstep(.55, .97, abs(rd.z)); vec3 sum = vec3(0.);
 for (float i = 0.; i < steps; i++) { vec3 p = eye + rd * (A + (i + j) * ds); float z = p.z / box.z; vec2 uv = p.xy / (1. - p.z / d0) / (2. * box.xy / 1.25) + .5; if (uv.x < 0. || uv.y < 0. || uv.x > 1. || uv.y > 1.) continue;
  float m = n(vec3(uv * 11., z * 2.6)); uv += side * (m - .5) * .05; vec3 c = textureLod(map, uv, side * 1.5).rgb; if (c.r + c.g + c.b < .012) continue; vec3 s = textureLod(map, uv, 4.5).rgb;
  float e = (z - clamp((max(s.r, max(s.g, s.b)) - .3) * 1.3 + (n(vec3(uv * 6., 1.)) - .5) * 1.1, -.55, .55)) / .3; sum += c * exp(-e * e) * (.55 + .9 * m); }
 gl_FragColor = vec4(sum * a * min(ds / box.z, 4. / steps) * 1.88, 1.); }`;
const ptF = 'varying vec3 k; void main(){ float r = length(gl_PointCoord * 2. - 1.); gl_FragColor = vec4(k * (smoothstep(.5, .1, r) + pow(max(0., 1. - r), 3.) * .5), 1.); }';

export async function mountJourney(root: HTMLElement) {
  const base = root.dataset.base! + 'data/', get = (f: string) => fetch(base + f).then((r) => { if (!r.ok) throw new Error(f); return r.json(); });
  const [sky, land]: [number[][], number[]] = await Promise.all([get('sky.json'), get('land.json')]);
  const $ = <T extends HTMLElement>(q: string) => [...root.querySelectorAll<T>(q)];
  const canvas = root.querySelector('canvas')!, panels = $('.jp'), labels = $<HTMLButtonElement>('[data-label]'), rings = $('[data-ring]'), home = $('[data-home]')[0], odo = $('[data-odo]')[0], range = root.querySelector('input')!, chips = $<HTMLButtonElement>('[data-stop]'), play = $<HTMLButtonElement>('[data-j=play]')[0];
  const bar = [...document.querySelectorAll<HTMLElement>('.sky>*')], still = matchMedia('(prefers-reduced-motion:reduce)').matches;
  const gl = new WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' }); gl.outputColorSpace = LinearSRGBColorSpace; gl.setClearColor(raw(0x07080c), 1);
  const scene = new Scene(), cam = new PerspectiveCamera(FOV, 1, 0.05, 900), px = { value: 1 }, add = { transparent: true, depthWrite: false, blending: AdditiveBlending } as const;

  // Stars, each at its measured distance
  { const n = sky.length, p = new Float32Array(n * 3), c = new Float32Array(n * 3), s = new Float32Array(n);
    sky.forEach(([ra, dec, ly, m, b], i) => { at(ra, dec).multiplyScalar(radius(ly)).toArray(p, i * 3); const t = clamp((b + 0.2) / 2.4); c.set([0.62 + 0.38 * Math.min(1, t * 2.2), 0.76 + 0.1 * t, 1 - 0.55 * t], i * 3); s[i] = 1.9 * Math.pow(1.42, Math.min(7.2, 6.3 - m)); });
    const g = new BufferGeometry(); g.setAttribute('position', new BufferAttribute(p, 3)); g.setAttribute('col', new BufferAttribute(c, 3)); g.setAttribute('s', new BufferAttribute(s, 1));
    const m = new Points(g, new ShaderMaterial({ ...add, uniforms: { px }, vertexShader: 'attribute vec3 col; attribute float s; uniform float px; varying vec3 k; void main(){ vec4 v = modelViewMatrix * vec4(position, 1.); float d = length(v.xyz); float q = s * pow(clamp(length(position) / d, .3, 6.), .55); k = col * min(1., q * .75) * smoothstep(.2, 2., d); gl_Position = projectionMatrix * v; gl_PointSize = max(1.5, q) * px; }', fragmentShader: ptF })); m.frustumCulled = false; scene.add(m); }

  // Earth, turned so that right ascension 45 stands over the Himalayas, lit by the December sun
  const geo = (lon: number, lat: number) => at(lon - NAGGAR.lon + LST, lat), N = geo(NAGGAR.lon, NAGGAR.lat), sun = at(262, -23);
  { scene.add(new Mesh(new SphereGeometry(0.992, 64, 40), new MeshBasicMaterial({ color: raw(0x0a0e15) })));
    const p: number[] = []; for (let i = 0; i < land.length; i += 2) p.push(...geo(land[i] / 10, land[i + 1] / 10).toArray());
    const g = new BufferGeometry(); g.setAttribute('position', new Float32BufferAttribute(p, 3));
    scene.add(new Points(g, new ShaderMaterial({ ...add, uniforms: { px, sun: { value: sun } }, vertexShader: 'uniform float px; uniform vec3 sun; varying vec3 k; void main(){ float d = smoothstep(-.12, .3, dot(position, sun)); k = mix(vec3(.42, .36, .29), vec3(.45, .86, .95), d); vec4 v = modelViewMatrix * vec4(position, 1.); gl_Position = projectionMatrix * v; gl_PointSize = clamp(15. / -v.z, .8, 7.) * px; }', fragmentShader: 'varying vec3 k; void main(){ gl_FragColor = vec4(k * smoothstep(1., .6, length(gl_PointCoord * 2. - 1.)), 1.); }' })));
    scene.add(new Mesh(new SphereGeometry(1.16, 64, 40), new ShaderMaterial({ ...add, side: BackSide, uniforms: { sun: { value: sun } }, vertexShader: 'varying vec3 w; varying float f; void main(){ w = normalize(position); vec4 v = modelViewMatrix * vec4(position, 1.); f = max(0., dot(normalize(normalMatrix * normal), normalize(v.xyz))); gl_Position = projectionMatrix * v; }', fragmentShader: 'uniform vec3 sun; varying vec3 w; varying float f; void main(){ float d = smoothstep(-.4, .7, dot(w, sun)); gl_FragColor = vec4(mix(vec3(.05, .09, .13), vec3(.22, .55, .68), d) * pow(f, 2.2) * 2.6, 1.); }' })));
    const gr: number[] = [], pt = (a: number, b: number) => gr.push(...geo(a, b).multiplyScalar(1.001).toArray()); for (let lo = -180; lo < 180; lo += 30) for (let la = -80; la < 80; la += 4) { pt(lo, la); pt(lo, la + 4); } for (let la = -60; la <= 60; la += 30) for (let lo = -180; lo < 180; lo += 4) { pt(lo, la); pt(lo + 4, la); }
    const gg = new BufferGeometry(); gg.setAttribute('position', new Float32BufferAttribute(gr, 3)); scene.add(new LineSegments(gg, new LineBasicMaterial({ color: raw(0x4fb3c4), transparent: true, opacity: 0.2 })));
    const pin = new BufferGeometry(); pin.setAttribute('position', new Float32BufferAttribute(N.clone().multiplyScalar(1.006).toArray(), 3));
    scene.add(new Points(pin, new ShaderMaterial({ ...add, uniforms: { px }, vertexShader: 'uniform float px; varying vec3 k; void main(){ k = vec3(1., .72, .4); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); gl_PointSize = 22. * px; }', fragmentShader: ptF }))); }

  // The photographs
  type Pic = { i: number; map: string; name: string; ly: number; ra: number; dec: number; dir: Vector3; pos: Vector3; up: Vector3; q: Quaternion; w: number; h: number; far: boolean; g: Group; gas: ShaderMaterial; pts: ShaderMaterial; asked: boolean; fr: LineBasicMaterial; beam: LineBasicMaterial; a: number; out: Vector3; half: number; out2: [number, number] };
  const look = (eye: Vector3, to: Vector3, up: Vector3) => new Quaternion().setFromRotationMatrix(new Matrix4().lookAt(eye, to, up)), NORTH = new Vector3(0, 1, 0), O = new Vector3();
  // The top of most pictures is north. A turned picture says where its top points, so it still sits right on the sky.
  const upOf = (ra: number, dec: number, turn: number) => { const t = (turn * Math.PI) / 180, e = at(ra + 90, 0), n = at(ra, dec + 90); return n.multiplyScalar(Math.cos(t)).addScaledVector(e, Math.sin(t)); };
  const pics: Pic[] = panels.filter((e) => e.dataset.map).map((e, i) => {
    const d = e.dataset, dir = at(+d.ra!, +d.dec!), ly = +d.ly!, pos = dir.clone().multiplyScalar(radius(ly)), far = ly > 1e5, w = far ? 7 : 3.4, h = w * 0.5625, g = new Group();
    const gas = new ShaderMaterial({ ...add, depthTest: false, side: BackSide, uniforms: { map: { value: null }, a: { value: 0 }, d0: { value: 1 }, steps: { value: 26 }, box: { value: new Vector3(w / 2, h / 2, w * (far ? 0.07 : 0.2)) }, eye: { value: new Vector3() } }, vertexShader: gasV, fragmentShader: gasF });
    const pts = new ShaderMaterial({ ...add, depthTest: false, uniforms: { px, a: { value: 0 }, d0: gas.uniforms.d0, big: { value: 1 } }, vertexShader: 'attribute vec3 col; attribute float s; uniform float px, a, d0, big; varying vec3 k; void main(){ vec3 p = position; p.xy *= 1. - p.z / d0; k = col * a * min(1., .35 + s); gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.); gl_PointSize = (1.6 + 7. * s) * big * px; }', fragmentShader: ptF });
    g.position.copy(pos); const up = upOf(+d.ra!, +d.dec!, +(d.turn ?? 0)); g.quaternion.copy(look(O, pos, up)); g.visible = false; scene.add(g);
    return { i: i + 1, map: d.map!, name: d.name!, ly, ra: +d.ra!, dec: +d.dec!, dir, pos, up, q: g.quaternion.clone(), w, h, far, g, gas, pts, asked: false, fr: new LineBasicMaterial({ color: raw(0x7fc8d6), transparent: true, opacity: 0, depthTest: false }), beam: new LineBasicMaterial({ color: raw(0xe0a458), transparent: true, opacity: 0, depthTest: false }), a: 0, out: pos.clone(), half: 0, out2: [0, 0] };
  });
  const LAST = pics.length + 1, loader = new TextureLoader();
  const ask = (P: Pic) => { if (P.asked) return; P.asked = true;
    Promise.all([new Promise<Texture>((ok, no) => loader.load(`${base}${P.map}_n.webp`, ok, undefined, no)), get(`${P.map}_p.json`)]).then(([t, s]: [Texture, number[]]) => {
      t.minFilter = LinearMipmapLinearFilter; t.magFilter = LinearFilter; t.generateMipmaps = true; const im = t.image as HTMLImageElement; P.h = (P.w * im.height) / im.width; P.gas.uniforms.map.value = t;
      const half = P.gas.uniforms.box.value as Vector3; half.y = P.h / 2; const mesh = new Mesh(new BoxGeometry(P.w * 1.25, P.h * 1.25, half.z * 2), P.gas); half.x *= 1.25; half.y *= 1.25; mesh.frustumCulled = false; P.g.add(mesh);
      const n = s.length / 6, p = new Float32Array(n * 3), c = new Float32Array(n * 3), b = new Float32Array(n);
      for (let k = 0; k < n; k++) { const o = k * 6, r = (Math.sin(k * 127.1 + 3) * 43758.5453) % 1; p.set([(s[o] / 1000 - 0.5) * P.w, (0.5 - s[o + 1] / 1000) * P.h, P.far ? 0.25 + Math.abs(r) * 1.8 : r * P.w * 0.32], k * 3); c.set([s[o + 3] / 100, s[o + 4] / 100, s[o + 5] / 100], k * 3); b[k] = s[o + 2] / 100; }
      const pg = new BufferGeometry(); pg.setAttribute('position', new BufferAttribute(p, 3)); pg.setAttribute('col', new BufferAttribute(c, 3)); pg.setAttribute('s', new BufferAttribute(b, 1)); const m = new Points(pg, P.pts); m.frustumCulled = false; P.g.add(m);
      // Measured frame around the photograph, and the telescope's line of sight to its corners, ticked at every tenfold step in distance
      { const x = P.w / 2, y = P.h / 2, f: number[] = [], b: number[] = [], o = P.pos.length(); for (const i of [-1, 1]) for (const j of [-1, 1]) { f.push(i * x, j * y, 0, i * x * 0.86, j * y, 0, i * x, j * y, 0, i * x, j * y * 0.76, 0); b.push(0, 0, o, i * x, j * y, 0); }
        for (let i = 1; i < 24; i++) for (const j of [-1, 1]) { const t = (i / 12 - 1) * x, l = i % 6 ? 0.018 : 0.045; f.push(t, j * y, 0, t, j * (y - P.w * l), 0); }
        for (let L = 10; L < P.ly; L *= 10) { const k = (o - radius(L)) / o, u = 1 - k, a = x * u, c = y * u, z = o * k; b.push(-a, -c, z, a, -c, z, a, -c, z, a, c, z, a, c, z, -a, c, z, -a, c, z, -a, -c, z); }
        for (const [q, w] of [[f, P.fr], [b, P.beam]] as const) { const g = new BufferGeometry(); g.setAttribute('position', new Float32BufferAttribute(q, 3)); const l = new LineSegments(g, w); l.frustumCulled = false; P.g.add(l); } }
      size(); dirty = 4;
    }).catch(console.error); };

  // Overview axes: Z points at the middle of all the pictures, U is the other axis of the map plane
  const Z = pics.reduce((v, P) => v.add(P.dir), new Vector3()).normalize(), U = NORTH.clone().addScaledVector(Z, -NORTH.dot(Z)).normalize(), SIDE = new Vector3().crossVectors(Z, U).normalize(), rMax = Math.max(...pics.map((P) => P.pos.length()));
  const lineMat = new LineBasicMaterial({ color: raw(0xe0a458), transparent: true, opacity: 0, depthWrite: false }), lg = new BufferGeometry(), lp = new Float32Array(pics.length * 6); lg.setAttribute('position', new BufferAttribute(lp, 3)); const lines = new LineSegments(lg, lineMat); lines.frustumCulled = false; scene.add(lines);
  const ringMat = new LineBasicMaterial({ color: raw(0x4fb3c4), transparent: true, opacity: 0, depthWrite: false }), ringG = new Group(); scene.add(ringG);
  rings.forEach((e) => { const r = radius(+e.dataset.ring!), v: number[] = []; for (let a = 0; a < 160; a++) { const t = (a / 160) * 2 * Math.PI; v.push(...Z.clone().multiplyScalar(Math.cos(t) * r).addScaledVector(U, Math.sin(t) * r).toArray()); } const g = new BufferGeometry(); g.setAttribute('position', new Float32BufferAttribute(v, 3)); ringG.add(new LineLoop(g, ringMat)); });

  // Camera stops
  let W = 1, H = 1, tall = false, dpr = 1, dirty = 4; type Stop = { p: Vector3; q: Quaternion; d: number }; let stops: Stop[] = [];
  const size = () => { W = canvas.clientWidth || 1; H = canvas.clientHeight || 1; tall = W < 760; gl.setPixelRatio(dpr); gl.setSize(W, H, false); px.value = dpr; cam.aspect = W / H;
    // On a wide screen the text sits left and the scene moves right; on a phone the text sits below and the scene moves up.
    cam.setViewOffset(W, H, tall ? 0 : -W * 0.15, tall ? H * 0.17 : H * 0.05, W, H);
    const tv = Math.tan((FOV * Math.PI) / 360), th = tv * cam.aspect, fit = (w: number, h: number) => Math.max(w / (2 * th * (tall ? 0.98 : 0.68)), h / (2 * tv * (tall ? 0.42 : 0.74)));
    let side = sun.clone().addScaledVector(N, -sun.dot(N)).normalize(); side = side.multiplyScalar(0.55).addScaledVector(new Vector3().crossVectors(N, side), 0.83).normalize();
    const s: Stop[] = [], e0 = N.clone().multiplyScalar(tall ? 3.4 : 2.7).addScaledVector(side, tall ? 3.8 : 2.7), t0 = N.clone().multiplyScalar(0.12); s.push({ p: e0, q: look(e0, t0, N), d: e0.distanceTo(t0) });
    pics.forEach((P) => { const d = fit(P.w, P.h), p = P.dir.clone().multiplyScalar(P.pos.length() - d); P.gas.uniforms.d0.value = d; s.push({ p, q: look(p, P.pos, P.up), d }); });
    const mid = Z.clone().multiplyScalar(rMax * (tall ? 0.52 : 0.56)), d = tall ? fit(112, 185) : fit(205, 128), p = mid.clone().addScaledVector(SIDE, d * 0.95).addScaledVector(tall ? Z : U, d * 0.24); s.push({ p, q: look(p, mid, tall ? Z : U), d }); stops = s; dirty = 4;
    // In the map, neighbours that would overlap on screen are nudged apart
    const oq = s[LAST].q, X = new Vector3(1, 0, 0).applyQuaternion(oq), Y = new Vector3(0, 1, 0).applyQuaternion(oq), F = new Vector3(0, 0, -1).applyQuaternion(oq), t = new Vector3(), at2 = (P: Pic) => { t.copy(P.out).sub(p); const z = t.dot(F) / d; return [t.dot(X) / z, t.dot(Y) / z]; }; pics.forEach((P) => P.out.copy(P.pos));
    for (let k = 0; k < 80; k++) pics.forEach((A, i) => pics.slice(i + 1).forEach((B) => { const a = at2(A), b = at2(B), dx = b[0] - a[0], dy = b[1] - a[1], ex = Math.abs(dx) / 29, ey = Math.abs(dy) / 22, m = Math.max(ex, ey); if (m >= 1) return; const l = Math.hypot(dx, dy) || 1, f = (1 - m) * 4; A.out.addScaledVector(X, (-dx / l) * f).addScaledVector(Y, (-dy / l) * f); B.out.addScaledVector(X, (dx / l) * f).addScaledVector(Y, (dy / l) * f); })); };
  dpr = Math.min(2, devicePixelRatio); new ResizeObserver(size).observe(canvas); size();

  // Input: the page scroll is the flight, dragging looks around, buttons do both
  let goal = 0, prog = -1, yaw = 0, pitch = 0, zoom = 1, ty = 0, tp = 0, tz = 1, seen = false, queued = false, last = 0, tour = 0, active = -1, slow = 0, hover = -1;
  const span = () => root.offsetHeight - innerHeight, top = () => root.getBoundingClientRect().top + scrollY;
  const read = () => { const g = clamp((-root.getBoundingClientRect().top / span()) * LAST, 0, LAST); if (g !== goal) { const keep = Math.exp(-Math.abs(g - goal) * 7); ty *= keep; tp *= keep; tz = 1 + (tz - 1) * keep; goal = g; dirty = 4; wake(); } };
  const stop = () => { if (!tour) return; tour = 0; play.textContent = 'Play'; play.setAttribute('aria-pressed', 'false'); };
  const seek = (p: number, soft = true) => { ty = tp = 0; tz = 1; scrollTo({ top: top() + (clamp(p, 0, LAST) / LAST) * span(), behavior: soft && !still ? 'smooth' : 'instant' }); };
  addEventListener('scroll', read, { passive: true }); addEventListener('wheel', stop, { passive: true }); addEventListener('touchstart', (e) => { if (!(e.target as Element).closest?.('[data-j=play]')) stop(); }, { passive: true });
  range.addEventListener('input', () => { stop(); seek(+range.value, false); }); chips.forEach((b, i) => b.addEventListener('click', () => { stop(); seek(i); })); labels.forEach((b, i) => b.addEventListener('click', () => { stop(); seek(i + 1); }));
  const zoomBy = (k: number) => { tz = clamp(tz * k, near() === LAST ? 0.35 : 0.52, 1.9); /* the whole map may go closer than one photograph, which would smear */ dirty = 4; wake(); }, turn = (x: number, y: number) => { const m = near() === LAST ? 9 : near() ? 1 : 1.5; ty = clamp(ty + x, -m, m); tp = clamp(tp + y, -0.9, 0.9); dirty = 4; wake(); }, near = () => Math.round(goal);
  if (still) play.hidden = true;
  $<HTMLButtonElement>('[data-j]').forEach((b) => b.addEventListener('click', () => { const j = b.dataset.j!;
    if (j === 'play') { if (tour) return stop(); if (goal > LAST - 0.05) seek(0, false); tour = 1; play.textContent = 'Pause'; play.setAttribute('aria-pressed', 'true'); wake(); return; }
    stop(); if (j === 'prev') seek(near() - 1); else if (j === 'next') seek(near() + 1); else if (j === 'in') zoomBy(0.8); else if (j === 'out') zoomBy(1.25); else { ty = tp = 0; tz = 1; dirty = 4; wake(); } }));
  const fingers = new Map<number, [number, number]>(); let moved = 0; const two = pinch(canvas.parentElement!, (k) => zoomBy(k), () => { stop(); moved = 99; });
  const hit = (x: number, y: number) => { let b = -1, bd = 1e9; pics.forEach((P, i) => { if (!P.g.visible || P.half <= 0 || (P.i === near() && near() !== LAST)) return; const d = Math.hypot(P.out2[0] - x, P.out2[1] - y); if (d < Math.max(24, P.half * 0.75) && d < bd) { bd = d; b = i; } }); return b; };
  const xy = (e: PointerEvent): [number, number] => { const r = canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
  canvas.addEventListener('pointerdown', (e) => { stop(); fingers.set(e.pointerId, xy(e)); moved = two.on ? 99 : 0; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener('pointermove', (e) => { const n = xy(e), o = fingers.get(e.pointerId); if (!o) { const h = hit(...n); if (h !== hover) { hover = h; canvas.style.cursor = h < 0 ? '' : 'pointer'; dirty = 4; wake(); } return; }
    fingers.set(e.pointerId, n); if (two.on || fingers.size > 1) { moved = 99; return; } moved += Math.abs(n[0] - o[0]) + Math.abs(n[1] - o[1]); turn(-(n[0] - o[0]) * 0.005, -(n[1] - o[1]) * 0.004); });
  const up = (e: PointerEvent) => { if (fingers.delete(e.pointerId) && e.type === 'pointerup' && moved < 6) { const h = hit(...xy(e)); if (h >= 0) seek(h + 1); } }; canvas.addEventListener('pointerup', up); canvas.addEventListener('pointercancel', up);
  canvas.addEventListener('keydown', (e) => { const m: Record<string, () => void> = { ArrowLeft: () => turn(-0.15, 0), ArrowRight: () => turn(0.15, 0), ArrowUp: () => turn(0, -0.12), ArrowDown: () => turn(0, 0.12), '+': () => zoomBy(0.8), '=': () => zoomBy(0.8), '-': () => zoomBy(1.25), Escape: () => { ty = tp = 0; tz = 1; dirty = 4; wake(); } }; if (m[e.key] && !e.metaKey && !e.ctrlKey) { e.preventDefault(); stop(); m[e.key](); } });

  const v = new Vector3(), pivot = new Vector3(), rt = new Vector3(), uy = new Vector3(), fw = new Vector3(), q = new Quaternion(), rq = new Quaternion(), q2 = new Quaternion(), fmt = (l: number) => { if (l >= 995e3) return `${(l / 1e6).toFixed(1)} million light years`; const m = Math.pow(10, Math.max(0, Math.floor(Math.log10(l)) - 2)); return `${(Math.round(l / m) * m).toLocaleString('en')} light years`; };
  let box: DOMRect | null = null; const tag = (e: HTMLElement, p: Vector3, on: boolean, dy = 0, mid = true) => { v.copy(p).project(cam); const x = (v.x * 0.5 + 0.5) * W, y = (0.5 - v.y * 0.5) * H + dy, w2 = e.offsetWidth; const ok = on && v.z < 1 && x > w2 / 2 && x < W - w2 / 2 && y > 80 && y < H - 120 && !(box && x - w2 / 2 < box.right + 8 && x + w2 / 2 > box.left && y > box.top - 40 && y < box.bottom + 8); e.style.visibility = ok ? 'visible' : 'hidden'; if (ok) e.style.transform = `translate(${x - (mid ? w2 / 2 : 0)}px,${y}px)`; };
  const wake = () => { if (seen && !queued) { queued = true; requestAnimationFrame(tick); } };
  function tick(now: number) {
    queued = false; if (!seen) return; const gapMs = now - last, dt = Math.min(0.05, gapMs / 1000 || 0.016); last = now;
    if (gapMs > 34 && gapMs < 200) { if (++slow > 45 && dpr > 0.8) { dpr = Math.max(0.8, dpr * 0.75); slow = 0; size(); } } else slow = Math.max(0, slow - 0.5);
    if (tour) { tour = goal; const n = goal + dt / 4.6; scrollTo({ top: top() + (Math.min(LAST, n) / LAST) * span() + 0.5, behavior: 'instant' }); if (n >= LAST) stop(); else tour = 1; }
    if (tz < 0.52 && near() !== LAST) tz = 0.52;
    const k = still || prog < 0 ? 1 : 1 - Math.exp(-dt * 6), aim = still ? Math.round(goal) : goal, e = Math.abs(aim - prog) + Math.abs(ty - yaw) + Math.abs(tp - pitch) + Math.abs(tz - zoom); if (prog < 0) prog = aim;
    prog += (aim - prog) * k; yaw += (ty - yaw) * k; pitch += (tp - pitch) * k; zoom += (tz - zoom) * k; if (e > 0.0005) dirty = 4; if (dirty > 0 || tour) { dirty--; draw(); } if (dirty > 0 || tour) wake();
  }
  function draw() {
    const i = Math.min(LAST - 1, Math.floor(prog)), f = smooth(0.16, 0.84, prog - i), A = stops[i], B = stops[i + 1], ov = i === LAST - 1 ? f : 0, onE = i === 0 ? 1 - f : 0;
    cam.position.lerpVectors(A.p, B.p, i === 0 ? f * f * f * 0.5 + f * 0.5 * f : f); q.slerpQuaternions(A.q, B.q, i === 0 ? smooth(0, 0.6, f) : f); let d = Math.exp(mix(Math.log(A.d), Math.log(B.d), f)); fw.set(0, 0, -1).applyQuaternion(q);
    if (i > 0 && i < LAST - 1) cam.position.addScaledVector(fw, -Math.sin(Math.PI * f) * Math.min(24, A.p.distanceTo(B.p) * 0.3));
    pivot.copy(cam.position).addScaledVector(fw, d); uy.set(0, 1, 0).applyQuaternion(q); rt.set(1, 0, 0).applyQuaternion(q); rq.setFromAxisAngle(uy, yaw).multiply(q2.setFromAxisAngle(rt, pitch));
    cam.position.sub(pivot).applyQuaternion(rq).multiplyScalar(zoom).add(pivot); cam.quaternion.copy(q).premultiply(rq); cam.updateMatrixWorld();
    const cur = Math.round(prog), rest = Math.abs(prog - cur) < 0.34; fw.set(0, 0, -1).applyQuaternion(cam.quaternion);
    pics.forEach((P, j) => { const dist = Math.abs(prog - P.i); if (dist < 1.7 || prog > LAST - 1.6) ask(P); P.g.position.lerpVectors(P.pos, P.out, ov); P.g.quaternion.copy(P.q).slerp(cam.quaternion, ov); const s = 1 + ov * (P.far ? 3.1 : 5.6) * (hover === j && ov ? 1.12 : 1); P.g.scale.setScalar(s); P.g.updateMatrixWorld(); P.g.worldToLocal((P.gas.uniforms.eye.value as Vector3).copy(cam.position)); P.gas.uniforms.steps.value = ov > 0.5 ? 14 : tall ? 20 : 26;
      const c = cam.position.distanceTo(P.g.position), a = Math.max(ov, smooth(1.5, 0.6, dist), 0.4 * smooth(3, 1.5, dist)) * smooth(0.25, 0.6, c / (P.w * s)) * (1 - onE); P.a = a; P.gas.uniforms.a.value = a; P.pts.uniforms.a.value = a * mix(1, 0.6, ov); P.pts.uniforms.big.value = mix(1, 0.4, ov) * clamp((P.gas.uniforms.d0.value * s) / c, 0.3, 1.8); P.fr.opacity = a * 0.62; P.beam.opacity = smooth(0.95, 0.5, dist) * smooth(0, 0.35, Math.abs(prog - P.i)) * (1 - ov) * (1 - onE) * 0.5 + Math.min(1, Math.abs(yaw) + Math.abs(pitch)) * 0.45 * smooth(0.6, 0.2, dist) * (1 - ov); P.g.visible = a > 0.01;
      P.g.position.toArray(lp, j * 6 + 3); v.copy(P.g.position).project(cam); P.out2 = [(v.x * 0.5 + 0.5) * W, (0.5 - v.y * 0.5) * H]; P.half = v.z < 1 ? ((P.w * s) / 2 / c / Math.tan((FOV * Math.PI) / 360)) * (H / 2) : 0; });
    lg.attributes.position.needsUpdate = true; lineMat.opacity = Math.max(ov * 0.42, onE * 0.5); ringMat.opacity = ov * 0.24; lines.visible = lineMat.opacity > 0.01; ringG.visible = ov > 0.01; gl.render(scene, cam);
    if (cur !== active) { active = cur; panels.forEach((p, j) => p.classList.toggle('on', j === cur)); chips.forEach((c, j) => c.setAttribute('aria-current', String(j === cur))); }
    panels[cur].classList.toggle('on', rest); const cr = canvas.getBoundingClientRect(), pr = rest ? panels[cur].getBoundingClientRect() : null; box = pr && new DOMRect(pr.left - cr.left, pr.top - cr.top, pr.width, pr.height);
    pics.forEach((P, j) => tag(labels[j], P.g.position, P.g.visible && (ov > 0.7 || (P.i !== cur && P.a > 0.2)), clamp(P.half * (P.far && !ov ? 0.6 : 0.5), 8, 170)));
    rings.forEach((r) => tag(r, v.copy(U).multiplyScalar(-radius(+r.dataset.ring!) * 0.94).addScaledVector(Z, radius(+r.dataset.ring!) * 0.34).clone(), ov > 0.7 && Math.abs(yaw) + Math.abs(pitch) < 0.5)); tag(home, ov ? O : N, onE > 0.5 || ov > 0.7, ov ? 8 : innerWidth < 760 ? 26 : -26, ov > 0); 
    const l = i === 0 ? toLy(cam.position.length() + d * f) * f : i === LAST - 1 ? mix(pics[LAST - 2].ly, pics[LAST - 2].ly, f) : Math.exp(mix(Math.log(pics[i - 1].ly), Math.log(pics[i].ly), f)), txt = l < 1 ? 'On the ground' : fmt(l); if (odo.textContent !== txt) odo.textContent = txt;
    if (document.activeElement !== range || Math.abs(+range.value - goal) > 0.02) range.value = String(goal); range.setAttribute('aria-valuetext', cur === 0 ? 'The Himalayas' : cur === LAST ? 'All targets' : pics[cur - 1].name);
    const r = root.getBoundingClientRect(); if (r.top <= innerHeight / 2 && r.bottom > innerHeight / 2) { const P = pics[cur - 1], t = cur === 0 ? ['The Himalayas', 'North India', ''] : cur === LAST ? ['The whole map', '8,400 stars, ESA Gaia and Hipparcos', ''] : [P.name, `RA ${P.ra.toFixed(2)}  Dec ${P.dec < 0 ? '' : '+'}${P.dec.toFixed(2)}`, '']; t.forEach((s, j) => { if (bar[j] && bar[j].textContent !== s) bar[j].textContent = s; }); }
  }
  const from = !location.hash.startsWith('#fly-') ? 0 : location.hash === '#fly-all' ? LAST : pics.findIndex((P) => panels[P.i].dataset.id === location.hash.replace('#fly-', '')) + 1; if (from > 0) seek(from, false); read(); new IntersectionObserver(([e]) => { seen = e.isIntersecting; if (seen) { dirty = 4; read(); wake(); } else stop(); }).observe(canvas); root.classList.add('ready');
}

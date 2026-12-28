import { AdditiveBlending, BufferAttribute, BufferGeometry, Color, Float32BufferAttribute, LineBasicMaterial, LineSegments, LinearSRGBColorSpace, PerspectiveCamera, Points, Scene, ShaderMaterial, Vector3, WebGLRenderer } from 'three';
const at = (ra: number, dec: number) => { const a = (ra * Math.PI) / 180, d = (dec * Math.PI) / 180; return new Vector3(Math.cos(d) * Math.cos(a), Math.sin(d), -Math.cos(d) * Math.sin(a)); };
const logr = (ly: number) => 0.04 + (0.96 * Math.log(Math.max(ly, 4) / 4)) / Math.log(2.7e6 / 4);
export async function mountSky(root: HTMLElement) {
  const canvas = root.querySelector('canvas')!, rows: number[][] = await fetch(root.dataset.src!).then((r) => r.json());
  const gl = new WebGLRenderer({ canvas, antialias: true }), raw = (h: number) => new Color().setHex(h, LinearSRGBColorSpace); gl.outputColorSpace = LinearSRGBColorSpace; gl.setClearColor(raw(0x07080c), 1);
  const scene = new Scene(), cam = new PerspectiveCamera(58, 1, 0.01, 20), still = matchMedia('(prefers-reduced-motion:reduce)').matches;
  const n = rows.length, p = new Float32Array(n * 3), c = new Float32Array(n * 3), s = new Float32Array(n), q = new Float32Array(n);
  rows.forEach(([ra, dec, ly, m, b], i) => { at(ra, dec).toArray(p, i * 3); const t = Math.max(0, Math.min(1, (b + 0.2) / 2.4)); c.set([0.62 + 0.38 * Math.min(1, t * 2.2), 0.76 + 0.1 * t, 1 - 0.55 * t], i * 3); s[i] = 1.5 * Math.pow(1.42, Math.min(7.5, 6.3 - m)); q[i] = logr(ly); });
  const g = new BufferGeometry(); g.setAttribute('position', new BufferAttribute(p, 3)); g.setAttribute('col', new BufferAttribute(c, 3)); g.setAttribute('s', new BufferAttribute(s, 1)); g.setAttribute('q', new BufferAttribute(q, 1));
  const u = { o: { value: 0 }, px: { value: 1 } };
  const stars = new Points(g, new ShaderMaterial({ transparent: true, depthTest: false, blending: AdditiveBlending, uniforms: u, vertexShader: 'attribute vec3 col; attribute float s, q; uniform float o, px; varying vec3 k; void main(){ k = col * mix(1., .8, o); gl_Position = projectionMatrix * modelViewMatrix * vec4(position * mix(1., q, o), 1.); gl_PointSize = max(1.6, s * mix(1.5, .75, o)) * px; }', fragmentShader: 'varying vec3 k; void main(){ float r = length(gl_PointCoord * 2. - 1.); gl_FragColor = vec4(k * (smoothstep(.55, .1, r) + pow(max(0., 1. - r), 3.) * .5), 1.); }' })); stars.frustumCulled = false; scene.add(stars);
  const l: number[] = []; for (let d = -60; d <= 60; d += 30) for (let r = 0; r < 360; r += 3) l.push(...at(r, d).toArray(), ...at(r + 3, d).toArray()); for (let r = 0; r < 360; r += 30) for (let d = -80; d < 80; d += 4) l.push(...at(r, d).toArray(), ...at(r, d + 4).toArray());
  const lg = new BufferGeometry(); lg.setAttribute('position', new Float32BufferAttribute(l, 3)); const lm = new LineBasicMaterial({ color: raw(0x4fb3c4), transparent: true, opacity: 0.13 }); scene.add(new LineSegments(lg, lm));
  const pins = [...root.querySelectorAll<HTMLElement>('.pin')].map((e) => ({ e, v: at(+e.dataset.ra!, +e.dataset.dec!), q: logr(+e.dataset.ly!), ra: +e.dataset.ra!, dec: +e.dataset.dec! })), btns = [...root.querySelectorAll<HTMLButtonElement>('[data-go]')], out = root.querySelector<HTMLButtonElement>('[data-out]')!;
  let yaw = 0.3, pitch = 0.3, ty = yaw, tp = pitch, to = 0, w = 1, h = 1, vis = false, tour = !still, next = 0, i = -1, queued = false, last = 0, dirty = 3, first = true;
  const go = (k: number) => { i = k; const y = (pins[k].ra * Math.PI) / 180; ty = y + Math.round((ty - y) / (2 * Math.PI)) * 2 * Math.PI; tp = (pins[k].dec * Math.PI) / 180; if (still || first) { yaw = ty - (still ? 0 : 0.5); pitch = tp; first = false; } btns.forEach((b, j) => b.setAttribute('aria-pressed', String(j === k))); pins.forEach((x, j) => x.e.classList.toggle('on', j === k)); dirty = 3; };
  btns.forEach((b, k) => b.addEventListener('click', () => { tour = false; go(k); }));
  out.addEventListener('click', () => { tour = false; to = to ? 0 : 1; if (to) { ty += 1.15; tp = 0.25; } else if (i >= 0) go(i); out.setAttribute('aria-pressed', String(!!to)); root.classList.toggle('outside', !!to); dirty = 3; if (still) u.o.value = to; });
  let drag: [number, number] | null = null; canvas.addEventListener('pointerdown', (e) => { drag = [e.clientX, e.clientY]; tour = false; canvas.setPointerCapture(e.pointerId); });
  const turn = (dx: number, dy: number) => { const k = to ? 0.005 : 0.0022; ty += dx * k; tp = Math.max(-1.5, Math.min(1.5, tp + dy * k)); dirty = 3; };
  canvas.addEventListener('pointermove', (e) => { if (!drag) return; turn(e.clientX - drag[0], e.clientY - drag[1]); drag = [e.clientX, e.clientY]; }); canvas.addEventListener('pointerup', () => (drag = null)); canvas.addEventListener('pointercancel', () => (drag = null));
  canvas.addEventListener('keydown', (e) => { const m: Record<string, [number, number]> = { ArrowLeft: [60, 0], ArrowRight: [-60, 0], ArrowUp: [0, 60], ArrowDown: [0, -60] }, a = m[e.key]; if (a) { e.preventDefault(); tour = false; turn(...a); } });
  const size = () => { w = canvas.clientWidth; h = canvas.clientHeight; const pr = Math.min(2, devicePixelRatio); gl.setPixelRatio(pr); gl.setSize(w, h, false); u.px.value = pr; cam.aspect = w / h; cam.fov = w < h ? 74 : 58; cam.updateProjectionMatrix(); dirty = 3; }; new ResizeObserver(size).observe(canvas); size(); go(0);
  const d = new Vector3(), t = new Vector3();
  function tick(now: number) {
    if (!vis || queued) return; queued = true; requestAnimationFrame((x) => { queued = false; tick(x); }); const dt = Math.min(0.05, (now - last) / 1000 || 0.016); last = now;
    if (tour && now > next) { if (next) go((i + 1) % pins.length); next = now + 4600; }
    const k = 1 - Math.exp(-dt * 2.6), e = Math.abs(ty - yaw) + Math.abs(tp - pitch) + Math.abs(to - u.o.value); yaw += (ty - yaw) * k; pitch += (tp - pitch) * k; u.o.value += (to - u.o.value) * k; if (e > 0.0004) dirty = 3; if (!dirty) return; dirty--;
    const o = u.o.value; d.set(Math.cos(pitch) * Math.cos(yaw), Math.sin(pitch), -Math.cos(pitch) * Math.sin(yaw)); cam.position.copy(d).multiplyScalar(-(w < h ? 3 : 1.75) * o); cam.setViewOffset(w, h, 0, h * 0.13, w, h); cam.lookAt(t.copy(cam.position).add(d)); cam.updateMatrixWorld(); lm.opacity = 0.13 * (1 - o); gl.render(scene, cam);
    pins.forEach((x) => { t.copy(x.v).multiplyScalar(1 + (x.q - 1) * o).project(cam); const on = t.z < 1 && Math.abs(t.x) < 1.1 && Math.abs(t.y) < 1.1; x.e.style.visibility = on ? 'visible' : 'hidden'; x.e.style.transform = `translate(${(t.x * 0.5 + 0.5) * w}px,${(0.5 - t.y * 0.5) * h}px)`; });
  }
  new IntersectionObserver(([e]) => { vis = e.isIntersecting; if (vis) { dirty = 3; requestAnimationFrame(tick); } }).observe(canvas); root.classList.add('ready');
}

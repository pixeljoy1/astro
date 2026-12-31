// The homepage loop: one full-screen shader that moves between the photographs. No video file.
// The gas is the starless layer of each photograph. Its own stars are drawn in front, each at its own depth, so they drift over the gas.
import { loadStars, GLOW } from './stars';
const V = '#version 300 es\nvoid main(){ vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); gl_Position = vec4(p * 2. - 1., 0., 1.); }';
const F = `#version 300 es
precision highp float; out vec4 o; uniform sampler2D A, B; uniform vec2 res, ptr; uniform vec4 pa, pb; uniform vec2 za, zb; uniform float m, t, fall, glow, melt;
float h(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
// p = focus x, focus y, place on screen x, y. z = width of the view in picture units, picture aspect
vec3 pic(sampler2D s, vec4 p, vec2 z){ vec2 q = gl_FragCoord.xy / res; q.y = 1. - q.y; vec2 d = (q - p.zw) * vec2(1., res.y / res.x) * z.x; d.y *= z.y; vec2 u = p.xy + d;
 float l = dot(textureLod(s, clamp(u, 0., 1.), 5.).rgb, vec3(.33)); u -= ptr * (.35 - l) * .035 * min(z.x, 1.2); vec2 e = smoothstep(0., .16, u) * smoothstep(0., .16, 1. - u);
 return mix(vec3(.027, .031, .047), texture(s, clamp(u, 0., 1.)).rgb, e.x * e.y); }
void main(){ vec2 q = gl_FragCoord.xy / res; q.y = 1. - q.y; vec3 a = pic(A, pa, za), c = a;
 if (m > 0.) { vec3 b = pic(B, pb, zb); float k = m; if (melt < .5) { float l = dot(textureLod(B, clamp(pb.xy + (q - pb.zw) * zb.x, 0., 1.), 4.).rgb, vec3(.33)); k = smoothstep(0., 1., clamp(m * 1.7 - (.7 - min(.7, l * 1.6)), 0., 1.)); } c = mix(a, b, k); }
 vec2 d = (q - pa.zw) * vec2(res.x / res.y, 1.); float r = length(d);
 if (fall > 0.) { float an = atan(d.y, d.x); vec3 s = vec3(0.);
  for (float i = 0.; i < 4.; i++) { float f = fract(t * .16 + i * .25), sc = mix(16., .7, f * f); vec2 g = d * sc + i * 17.3, id = floor(g), w = fract(g) - .5; float n = h(id); vec2 off = (vec2(n, fract(n * 37.7)) - .5) * .7; vec2 v = w - off; vec2 dir = normalize(d + 1e-4); float al = dot(v, dir), ac = dot(v, vec2(-dir.y, dir.x)); float st = smoothstep(.045, 0., length(vec2(al * .3, ac))) * step(.62, n); s += st * smoothstep(0., .3, f) * smoothstep(1., .75, f) * mix(vec3(1., .82, .66), vec3(.7, .84, 1.), fract(n * 91.)); }
  c += s * fall * smoothstep(.02, .3, r); }
 c += vec3(1., .93, .86) * glow * (.35 + .9 * exp(-r * 2.2)); c = mix(c, c / (1. + .75 * max(c.r, max(c.g, c.b))) * 1.05, clamp(fall, 0., 1.)); o = vec4(c, 1.); }`;
const SV = `#version 300 es
precision highp float; layout(location=0) in vec3 a; layout(location=1) in vec3 c; uniform vec2 res, ptr, z; uniform vec4 p; uniform float E, al, t, sp; out vec3 k; out float big;
void main(){ float h = fract(sin(float(gl_VertexID) * 12.9898) * 43758.5453), n = clamp(h * .65 + a.z * 130., 0., 1.), w = 1. + n * E;
 vec2 d = (a.xy - p.xy) * w + (ptr * (.008 + .05 * n) + .0035 * n * vec2(sin(t * .37 + h * 6.), cos(t * .29 + h * 9.))) * min(z.x, 1.2);
 vec2 q = p.zw + d / (z.x * vec2(1., res.y / res.x * z.y)); gl_Position = vec4(q.x * 2. - 1., 1. - q.y * 2., 0., 1.);
 float s = a.z / z.x * res.x * 8. * sqrt(w), m = max(s, 5.); big = 1.; gl_PointSize = min(m, 140.); if (sp > 0. && a.z > .0025) { float L = clamp(.13 / z.x * res.x, gl_PointSize, 460.); big = L / gl_PointSize; gl_PointSize = L; } k = c * al * min(1., s / m * 1.25) * (1. + .16 * sin(t * (1. + h * 2.) + h * 40.)); }`;
const SF = `#version 300 es
precision highp float; in vec3 k; in float big; uniform float sp; out vec4 o; ${GLOW} void main(){ vec2 v = gl_PointCoord * 2. - 1.; float b = glow(length(v) * big);
 // Diffraction spikes, only for the brightest stars of a photograph that has them
 if (big > 1.) { vec2 w = vec2(cos(sp) * v.x + sin(sp) * v.y, cos(sp) * v.y - sin(sp) * v.x); vec2 q = abs(w); b += .75 * (exp(-q.y * 85.) * pow(max(0., 1. - q.x), 2.5) + exp(-q.x * 85.) * pow(max(0., 1. - q.y), 2.5)); }
 o = vec4(min(vec3(1.), k * 1.25 * b), 1.); }`;
type S = { s?: string;  f: string; n: string; h: string; d: number; p: number[]; w: number; asp: number; spike?: number };
const ease = (x: number) => { x = Math.min(1, Math.max(0, x)); return x * x * (3 - 2 * x); };
export function mountBanner(root: HTMLElement) {
  const cv = root.querySelector('canvas')!, g0 = cv.getContext('webgl2', { antialias: false, powerPreference: 'high-performance' }); if (!g0) return; const g: WebGL2RenderingContext = g0;
  const sc: S[] = JSON.parse(root.dataset.scenes!), N = sc.length, T0 = sc.map((_, i) => sc.slice(0, i).reduce((a, s) => a + s.d, 0)), END = T0[N - 1] + sc[N - 1].d, base = root.dataset.src!, still = matchMedia('(prefers-reduced-motion:reduce)').matches, X = 2.4;
  const sh = (k: number, s: string) => { const x = g.createShader(k)!; g.shaderSource(x, s); g.compileShader(x); if (!g.getShaderParameter(x, g.COMPILE_STATUS)) throw new Error(g.getShaderInfoLog(x) ?? 'shader'); return x; };
  const P = g.createProgram()!; g.attachShader(P, sh(g.VERTEX_SHADER, V)); g.attachShader(P, sh(g.FRAGMENT_SHADER, F)); g.linkProgram(P); g.useProgram(P); const vao0 = g.createVertexArray();
  const Q = g.createProgram()!; g.attachShader(Q, sh(g.VERTEX_SHADER, SV)); g.attachShader(Q, sh(g.FRAGMENT_SHADER, SF)); g.linkProgram(Q); const W = Object.fromEntries(['res', 'ptr', 'z', 'p', 'E', 'al', 't', 'sp'].map((n) => [n, g.getUniformLocation(Q, n)])); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_COLOR);
  const field: Record<string, { n: number; v: WebGLVertexArrayObject; at: number } | null> = {}; const stars = (f?: string) => { if (!f || f in field) return; field[f] = null; loadStars(`${base}${f}.bin`).then((s) => { const v = g.createVertexArray()!; g.bindVertexArray(v); [s.pos, s.col].forEach((d, i) => { g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, d, g.STATIC_DRAW); g.enableVertexAttribArray(i); g.vertexAttribPointer(i, 3, g.FLOAT, false, 0, 0); }); field[f] = { n: s.n, v, at: 0 }; draw(); wake(); }).catch(console.error); };
  const U = (n: string) => g.getUniformLocation(P, n), u = Object.fromEntries(['A', 'B', 'res', 'ptr', 'pa', 'pb', 'za', 'zb', 'm', 't', 'fall', 'glow', 'melt'].map((n) => [n, U(n)])); g.uniform1i(u.A, 0); g.uniform1i(u.B, 1);
  const tex: (WebGLTexture | null | undefined)[] = []; const load = (i: number) => { i %= N; stars(sc[i].s); if (tex[i] !== undefined) return; tex[i] = null; const im = new Image(); im.onload = async () => { await im.decode().catch(() => {}); const x = g.createTexture()!; g.activeTexture(g.TEXTURE2); g.bindTexture(g.TEXTURE_2D, x); g.texImage2D(g.TEXTURE_2D, 0, g.RGB8, g.RGB, g.UNSIGNED_BYTE, im); g.generateMipmap(g.TEXTURE_2D); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, g.LINEAR_MIPMAP_LINEAR); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE); tex[i] = x; draw(); wake(); }; im.src = `${base}${sc[i].f}${sc[i].s ? '_n' : ''}.webp`; };
  const bars = [...root.querySelectorAll<HTMLButtonElement>('[data-seg]')], play = root.querySelector<HTMLButtonElement>('[data-play]')!, full = root.querySelector<HTMLButtonElement>('[data-full]')!, name = root.querySelector<HTMLElement>('[data-name]')!, how = root.querySelector<HTMLElement>('[data-how]')!;
  let T = 0, on = !still, seen = true, q = false, last = 0, px = 0, py = 0, tx = 0, ty = 0, cur = -1, slow = 0, dpr = Math.min(1.75, devicePixelRatio);
  const size = () => { cv.width = Math.round(cv.clientWidth * dpr); cv.height = Math.round(cv.clientHeight * dpr); g.viewport(0, 0, cv.width, cv.height); draw(); };
  // Width of the view, in picture widths. The three Rosettes share one slow push so only the colour changes.
  const wide = (i: number, l: number) => { const s = sc[i], tall = cv.clientWidth < cv.clientHeight, fit = tall ? (cv.clientWidth / cv.clientHeight) * s.asp * (s.asp > 1.2 ? 0.95 : 1.5) : s.w; if (still) return fit;
    if (i < 3) return fit * (1.06 - 0.011 * (T0[i] + l)); if (s.f === 'andromeda') return fit * Math.exp(-3.1 * Math.pow(Math.max(0, l - 1.6) / (s.d - 1.6), 2.1)) * (1.03 - 0.02 * l); if (i === 4) return fit * (0.98 - 0.62 * Math.exp(-(l + 0.9) * 1.1)); return fit * (1.04 - 0.012 * l); };
  // How far the stars have pulled apart in depth. The Rosettes share one long drift, so the same stars carry through all three palettes.
  const drift = (i: number, l: number) => (still ? 0 : i < 3 ? 0.028 * (T0[i] + l) : i === 4 ? 0.75 * Math.exp(-(l + 0.9) * 0.9) + 0.02 * l : 0.03 * l);
  function draw() {
    let i = N - 1; while (i > 0 && T < T0[i]) i--; const l = T - T0[i], j = (i + 1) % N, s = sc[i], left = s.d - l, A = tex[i], B = tex[j]; load(i); load(i + 1); if (!A || (s.s && !field[s.s])) return; g.useProgram(P); g.bindVertexArray(vao0); g.disable(g.BLEND);
    const m = B && !still ? ease(1 - left / (s.f === 'andromeda' ? 1 : X)) : 0, tall = cv.clientWidth < cv.clientHeight, pos = (k: number) => { const p = sc[k].p; return tall ? [p[0], p[1], 0.5, 0.36] : p; };
    g.activeTexture(g.TEXTURE0); g.bindTexture(g.TEXTURE_2D, A); g.activeTexture(g.TEXTURE1); g.bindTexture(g.TEXTURE_2D, B || A);
    g.uniform2f(u.res, cv.width, cv.height); g.uniform2f(u.ptr, px, py); g.uniform4fv(u.pa, pos(i)); g.uniform4fv(u.pb, pos(j)); g.uniform2f(u.za, wide(i, l), s.asp); g.uniform2f(u.zb, wide(j, l - s.d), sc[j].asp);
    const dive = s.f === 'andromeda' && !still ? ease((l - 2) / (s.d - 3)) : 0, out = i === 4 && !still ? Math.exp(-l * 1.5) : 0; g.uniform1f(u.m, m); g.uniform1f(u.t, T); g.uniform1f(u.fall, Math.max(dive, out * 0.9)); g.uniform1f(u.glow, Math.max(Math.pow(dive, 6) * 0.3, out * 0.3)); g.uniform1f(u.melt, i < 2 || s.f === 'andromeda' ? 1 : 0); g.drawArrays(g.TRIANGLES, 0, 3);
    const same = sc[j].s === s.s; g.useProgram(Q); g.enable(g.BLEND); g.uniform2f(W.res, cv.width, cv.height); g.uniform2f(W.ptr, px, py); g.uniform1f(W.t, still ? 0 : T);
    const put = (k: number, l: number, al: number) => { const f = field[sc[k].s ?? '']; if (!f || al <= 0) return; g.bindVertexArray(f.v); g.uniform4fv(W.p, pos(k)); g.uniform2f(W.z, wide(k, l), sc[k].asp); g.uniform1f(W.E, drift(k, l)); g.uniform1f(W.al, al); g.uniform1f(W.sp, sc[k].spike ?? 0); g.drawArrays(g.POINTS, 0, f.n); };
    put(i, l, same ? 1 : 1 - m); if (!same) put(j, l - s.d, m); root.classList.add('ready');
    bars.forEach((b, k) => b.style.setProperty('--f', String(k < i ? 1 : k === i ? (still ? 1 : l / s.d) : 0))); if (cur !== i) { cur = i; name.textContent = s.n; how.textContent = s.h; bars.forEach((b, k) => b.setAttribute('aria-current', String(k === i))); }
  }
  const wake = () => { if (!q && seen && !document.hidden) { q = true; requestAnimationFrame(tick); } };
  function tick(now: number) { q = false; const ms = now - last, dt = Math.min(0.05, ms / 1000); last = now; if (ms > 30 && ms < 200) { if (++slow > 60 && dpr > 1) { dpr = Math.max(1, dpr * 0.8); slow = 0; size(); } } else slow = Math.max(0, slow - 0.5);
    let i = N - 1; while (i > 0 && T < T0[i]) i--; const mv = Math.abs(tx - px) + Math.abs(ty - py); px += (tx - px) * 0.05; py += (ty - py) * 0.05; if (on && tex[(i + 1) % N] && (!sc[(i + 1) % N].s || field[sc[(i + 1) % N].s!])) T = (T + dt) % END; draw(); if (on || mv > 0.002) wake(); }
  const label = () => { play.setAttribute('aria-label', on ? 'Pause the loop' : 'Play the loop'); play.dataset.on = String(on); }; label();
  const jump = (i: number) => { i = (i + N) % N; load(i); T = T0[i] + 0.001; draw(); wake(); };
  play.addEventListener('click', () => { on = !on; label(); wake(); }); bars.forEach((b, i) => b.addEventListener('click', () => jump(i)));
  const view = (v: boolean) => { document.documentElement.classList.toggle('immerse', v); full.setAttribute('aria-pressed', String(v)); if (v) { scrollTo({ top: 0, behavior: 'instant' }); root.requestFullscreen?.().catch(() => {}); } else if (document.fullscreenElement) document.exitFullscreen(); };
  full.addEventListener('click', () => view(!document.documentElement.classList.contains('immerse'))); document.addEventListener('fullscreenchange', () => { if (!document.fullscreenElement) view(false); });
  root.addEventListener('keydown', (e) => { if (e.key === 'ArrowRight') jump(cur + 1); else if (e.key === 'ArrowLeft') jump(cur - 1); else if (e.key === 'Escape') view(false); });
  if (!still && matchMedia('(hover:hover)').matches) root.addEventListener('pointermove', (e) => { tx = (e.clientX / innerWidth) * 2 - 1; ty = (e.clientY / innerHeight) * 2 - 1; wake(); }, { passive: true });
  new ResizeObserver(size).observe(cv); new IntersectionObserver(([e]) => { seen = e.isIntersecting; last = performance.now(); wake(); }).observe(root); document.addEventListener('visibilitychange', wake); load(0); size();
}

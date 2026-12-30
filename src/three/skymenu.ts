// The Targets menu: a real sky to grab and spin. Each photograph is tied by a spring to its true place on the sky.
type Pt = [number, number]; type Data = { stars: number[][]; lines: Record<string, Pt[][]> };
const RAD = Math.PI / 180, clamp = (x: number, a: number, b: number) => Math.min(b, Math.max(a, x)), wrap = (d: number) => ((((d + 180) % 360) + 360) % 360) - 180;

export async function mountSky(menu: HTMLElement) {
  const data: Data = await fetch(menu.dataset.sky!).then((r) => { if (!r.ok) throw new Error('menu.json'); return r.json(); });
  const dd = menu.closest('details')!, stage = menu.querySelector<HTMLElement>('.mstage')!, cv = stage.querySelector('canvas')!, c = cv.getContext('2d')!, still = matchMedia('(prefers-reduced-motion:reduce)').matches;
  const rows = [...menu.querySelectorAll<HTMLAnchorElement>('.mlist a')], cap = stage.querySelector<HTMLElement>('.mcap')!, spin = stage.querySelector<HTMLButtonElement>('button')!;
  const T = [...stage.querySelectorAll<HTMLAnchorElement>('.disc')].map((el) => ({ el, img: el.querySelector('img')!, tag: el.querySelector<HTMLElement>('span')!, ra: +el.dataset.ra!, dec: +el.dataset.dec!, con: el.dataset.con!, name: el.dataset.name!, sub: el.dataset.sub!, x: 0, y: 0, vx: 0, vy: 0, r: 0, ax: 0, ay: 0, on: true }));
  // The resting view looks at the middle of all the targets
  const m = T.reduce((v, t) => [v[0] + Math.cos(t.dec * RAD) * Math.cos(t.ra * RAD), v[1] + Math.cos(t.dec * RAD) * Math.sin(t.ra * RAD), v[2] + Math.sin(t.dec * RAD)], [0, 0, 0]), HOME: Pt = [Math.atan2(m[1], m[0]) / RAD, Math.atan2(m[2], Math.hypot(m[0], m[1])) / RAD];
  let W = 1, H = 1, S = 1, ra = HOME[0], dec = HOME[1], vr = 0, vd = 0, act = -1, raf = 0, last = 0, time = 0, free = false;
  let go: { a: Pt; b: Pt; t: number; d: number; then?: () => void } | null = null;
  // Stereographic projection, north up and east left, as you see it lying on your back
  let s0 = 0, c0 = 1; const aim = () => { s0 = Math.sin(dec * RAD); c0 = Math.cos(dec * RAD); };
  const proj = (r: number, d: number): [number, number, number] => { const a = (r - ra) * RAD, sd = Math.sin(d * RAD), cd = Math.cos(d * RAD), ca = Math.cos(a), z = s0 * sd + c0 * cd * ca, k = 2 / (1 + Math.max(z, -0.9)); return [-k * cd * Math.sin(a), -k * (c0 * sd - s0 * cd * ca), z]; };
  const small = () => clamp(Math.min(W, H) * 0.08, 21, 50), big = () => clamp(Math.min(W, H) * 0.17, 46, 104);
  const size = () => { W = stage.clientWidth || 1; H = stage.clientHeight || 1; const p = Math.min(2, devicePixelRatio); cv.width = W * p; cv.height = H * p; c.setTransform(p, 0, 0, p, 0, 0);
    const keep: Pt = [ra, dec]; [ra, dec] = HOME; aim(); const mx = small() + 26, my = small() + (H < 420 ? 34 : W < 600 ? 88 : 62); S = Math.min(...T.map((t) => { const [x, y] = proj(t.ra, t.dec); return Math.min((W / 2 - mx) / Math.abs(x), (H / 2 - my) / Math.abs(y)); })); [ra, dec] = keep; wake(); };

  const pick = (i: number, swing = false) => {
    if (i !== act) { act = i; T.forEach((t, j) => t.el.classList.toggle('on', j === i)); rows.forEach((r, j) => r.classList.toggle('on', j === i)); const t = T[i]; cap.innerHTML = ''; if (t) { const b = document.createElement('b'), s = document.createElement('small'); b.textContent = t.name; s.textContent = t.sub; cap.append(b, s); } }
    if (swing && T[i]) { const t = T[i]; fly([HOME[0] + wrap(t.ra - HOME[0]) * 0.35, HOME[1] + (t.dec - HOME[1]) * 0.35], 0.9); } wake(); };
  const fly = (b: Pt, d: number, turns = 0, then?: () => void) => { vr = vd = 0; free = false; b = [ra + wrap(b[0] - ra) + turns * 360, b[1]]; if (still) { [ra, dec] = b; then?.(); wake(); return; } go = { a: [ra, dec], b, t: 0, d, then }; wake(); };

  function tick(now: number) {
    raf = 0; if (!dd.open) return; const dt = clamp((now - last) / 1000 || 0.016, 0.001, 0.034); last = now; time += dt;
    if (go) { go.t = Math.min(1, go.t + dt / go.d); const e = go.d > 1.5 ? 1 - Math.pow(1 - go.t, 3) : go.t * go.t * (3 - 2 * go.t); ra = go.a[0] + (go.b[0] - go.a[0]) * e; dec = go.a[1] + (go.b[1] - go.a[1]) * e; if (go.t === 1) { const f = go.then; go = null; f?.(); } }
    else if (free && !held) { ra += vr * dt; dec = clamp(dec + vd * dt, -50, 85); const f = Math.exp(-dt * 1.7); vr *= f; vd *= f; if (Math.hypot(vr, vd) < 5) settle(); }
    aim(); const R = small(), B = big(), n = still ? 60 : 1;
    T.forEach((t) => { const [x, y, z] = proj(t.ra, t.dec); t.ax = W / 2 + x * S; t.ay = H / 2 + y * S; t.on = z > -0.2 && t.ax > -80 && t.ax < W + 80 && t.ay > -80 && t.ay < H + 80; });
    for (let q = 0; q < n; q++) { const h = still ? 0.016 : dt;
      T.forEach((t, i) => { const w = i === act, tr = w ? B : R; t.r += (tr - t.r) * (1 - Math.exp(-h * 11)); let ax = t.ax, ay = t.ay; if (t.on && (w || (ax > 0 && ax < W && ay > 0 && ay < H))) { ax = clamp(ax, t.r + 14, W - t.r - 14); ay = clamp(ay, t.r + 14, H - t.r - 66); }
        t.vx += (ax - t.x) * 60 * h; t.vy += (ay - t.y) * 60 * h; });
      T.forEach((a, i) => T.slice(i + 1).forEach((b) => { if (!a.on || !b.on) return; const dx = b.x - a.x || 0.1, dy = b.y - a.y || 0.1, d = Math.hypot(dx, dy), g = a.r + b.r + (W < 500 ? 8 : 14) + (24 * Math.abs(dy)) / d - d; if (g <= 0) return; const f = g * 1300 * h, ma = a.r / (a.r + b.r); a.vx -= (dx / d) * f * (1 - ma); a.vy -= (dy / d) * f * (1 - ma); b.vx += (dx / d) * f * ma; b.vy += (dy / d) * f * ma; }));
      const k = Math.exp(-h * 9.5); T.forEach((t) => { t.vx *= k; t.vy *= k; t.x += t.vx * h; t.y += t.vy * h; }); }
    draw(); if (!still) wake();
  }
  function draw() {
    c.clearRect(0, 0, W, H); const A = T[act];
    // Constellation figures, the active one brighter
    for (const [k, L] of Object.entries(data.lines)) { const hot = A?.con === k; c.strokeStyle = hot ? '#e0a458d0' : '#4fb3c478'; c.lineWidth = hot ? 1.3 : 1; c.beginPath(); for (const l of L) { let up = true; for (const [r, d] of l) { const [x, y, z] = proj(r, d); if (z < 0) { up = true; continue; } const X = W / 2 + x * S, Y = H / 2 + y * S; if (up) c.moveTo(X, Y); else c.lineTo(X, Y); up = false; } } c.stroke(); }
    for (let i = 0; i < data.stars.length; i++) { const [r, d, mag, b] = data.stars[i], [x, y, z] = proj(r, d); if (z < -0.1) continue; const X = W / 2 + x * S, Y = H / 2 + y * S; if (X < -4 || Y < -4 || X > W + 4 || Y > H + 4) continue;
      const q = clamp(3.6 - mag * 0.54, 0.6, 4), tw = still ? 1 : 0.86 + 0.14 * Math.sin(time * (1.1 + (i % 7) * 0.33) + i); c.globalAlpha = clamp(1.25 - mag * 0.17, 0.3, 1) * tw; c.fillStyle = b < 0.2 ? '#bcd2ff' : b < 0.7 ? '#f3f3ff' : b < 1.2 ? '#ffe4bf' : '#ffc793'; if (q < 1) c.fillRect(X - q, Y - q, q * 2, q * 2); else { c.beginPath(); c.arc(X, Y, q, 0, 7); c.fill(); } }
    c.globalAlpha = 1;
    T.forEach((t, i) => { const w = i === act, d = Math.hypot(t.ax - t.x, t.ay - t.y), vis = t.on && t.x > -t.r && t.x < W + t.r;
      if (vis && d > t.r + 2) { c.strokeStyle = w ? '#e0a458' : '#4fb3c480'; c.lineWidth = 1; c.beginPath(); c.moveTo(t.ax, t.ay); c.lineTo(t.x + ((t.ax - t.x) / d) * t.r, t.y + ((t.ay - t.y) / d) * t.r); c.moveTo(t.ax - 5, t.ay); c.lineTo(t.ax + 5, t.ay); c.moveTo(t.ax, t.ay - 5); c.lineTo(t.ax, t.ay + 5); c.stroke(); }
      t.el.style.transform = `translate(${t.x.toFixed(1)}px,${t.y.toFixed(1)}px)`; t.el.style.visibility = vis ? 'visible' : 'hidden'; t.img.style.transform = `scale(${(t.r / 104).toFixed(4)})`; t.tag.style.transform = `translate(-50%,${(t.r + 7).toFixed(1)}px)`;
      if (w && vis) { c.save(); c.translate(t.x, t.y); c.rotate(still ? 0 : time * 0.12); c.strokeStyle = '#e0a458'; c.beginPath(); for (let k = 0; k < 72; k++) { const a = (k / 72) * 2 * Math.PI, l = k % 18 ? (k % 6 ? 4 : 8) : 14; c.moveTo(Math.cos(a) * (t.r + 6), Math.sin(a) * (t.r + 6)); c.lineTo(Math.cos(a) * (t.r + 6 + l), Math.sin(a) * (t.r + 6 + l)); } c.stroke(); c.restore(); } });
  }
  function wake() { if (!raf && dd.open) raf = requestAnimationFrame(tick); }
  // Let go, and the sky comes to rest on the nearest photograph
  function settle() { free = false; vr = vd = 0; let b = 0, bd = 1e9; T.forEach((t, i) => { const [x, y, z] = proj(t.ra, t.dec), d = Math.hypot(x, y) + (z < 0 ? 9 : 0); if (d < bd) { bd = d; b = i; } }); const [x, y, z] = proj(T[b].ra, T[b].dec), seen = z > 0 && Math.abs(x * S) < W / 2 - 40 && Math.abs(y * S) < H / 2 - 40; pick(b, !seen); }

  let held = false, px = 0, py = 0, far = 0, stamp = 0, id = -1, block = false;
  const hit = (e: PointerEvent) => { const b = stage.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top; return T.findIndex((t) => t.on && Math.hypot(t.x - x, t.y - y) < t.r + 4); };
  stage.addEventListener('pointerdown', (e) => { if (e.button || (e.target as Element).closest('button')) return; id = e.pointerId; px = e.clientX; py = e.clientY; far = 0; block = false; stamp = e.timeStamp; });
  stage.addEventListener('pointermove', (e) => {
    if (e.pointerId !== id) { if (e.pointerType === 'mouse' && !go && !free) { const h = hit(e); if (h >= 0) pick(h); } return; }
    const dx = e.clientX - px, dy = e.clientY - py; far += Math.abs(dx) + Math.abs(dy); if (!held && far < 7) return; if (!held) { held = block = true; go = null; stage.setPointerCapture(id); stage.classList.add('grab'); }
    px = e.clientX; py = e.clientY; const h = Math.max(0.004, (e.timeStamp - stamp) / 1000), k = 1 / (S * RAD), dr = (dx * k) / Math.max(0.35, Math.cos(dec * RAD)), de = dy * k; stamp = e.timeStamp; ra += dr; dec = clamp(dec + de, -50, 85); vr = vr * 0.6 + (dr / h) * 0.4; vd = vd * 0.6 + (de / h) * 0.4; wake(); });
  const drop = (e: PointerEvent) => { if (e.pointerId !== id) return; id = -1; if (!held) return; held = false; stage.classList.remove('grab'); if (e.timeStamp - stamp > 90) vr = vd = 0; vr = clamp(vr, -420, 420); vd = clamp(vd, -160, 160); if (still) settle(); else free = true; wake(); };
  stage.addEventListener('pointerup', drop); stage.addEventListener('pointercancel', drop);
  stage.addEventListener('click', (e) => { if (block) { e.preventDefault(); e.stopPropagation(); block = false; } }, true); stage.addEventListener('dragstart', (e) => e.preventDefault());
  spin.addEventListener('click', () => { let i = act; while (i === act) i = Math.floor(Math.random() * T.length); const t = T[i]; if (act >= 0) pick(-1); fly([HOME[0] + wrap(t.ra - HOME[0]) * 0.35, HOME[1] + (t.dec - HOME[1]) * 0.35], 2.4, 1, () => pick(i)); });
  rows.forEach((r, i) => { r.addEventListener('pointerenter', (e) => { if (e.pointerType === 'mouse') pick(i, true); }); r.addEventListener('focus', () => pick(i, true)); });
  menu.addEventListener('keydown', (e) => { const i = rows.indexOf(document.activeElement as HTMLAnchorElement), k = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key]; if (i < 0 || !k) return; e.preventDefault(); rows[(i + k + rows.length) % rows.length].focus(); });

  const start = () => { if (!dd.open) return; [ra, dec] = HOME; size(); aim(); go = null; free = held = false; T.forEach((t) => { const [x, y] = proj(t.ra, t.dec); t.x = W / 2 + x * S * 0.35; t.y = H / 2 + y * S * 0.35; t.vx = t.vy = 0; t.r = 4; }); act = -2; const here = rows.findIndex((r) => r.hasAttribute('aria-current')); pick(here, false); wake(); };
  new ResizeObserver(size).observe(stage); dd.addEventListener('toggle', start); size(); start(); menu.classList.add('ready');
}

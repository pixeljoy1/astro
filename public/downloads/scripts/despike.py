#!/usr/bin/env python3
"""SIRIL_GALAXY_PROCESS optional step: reduce diffraction spikes of bright stars on the stack BEFORE sky/noise steps (numpy only).
Per spiky star: measure its 4-fold spike angle from a ring, then along each of the 4 spike axes inpaint the thin strip from the two flanking
sides (never adds light), with a core guard so the round star stays. usage: despike.py in.fit out.fit [--min 0.85 peak] [--amp 0.04 spikiness] [--width 4] [--maxlen 700] [--strength 1.0]"""
import sys, numpy as np
src, dst = sys.argv[1], sys.argv[2]; o = dict(zip(sys.argv[3::2], sys.argv[4::2]))
PKMIN = float(o.get('--min', .85)); AMP = float(o.get('--amp', .03)); WID = float(o.get('--width', 4)); MAXLEN = int(o.get('--maxlen', 700)); STR = float(o.get('--strength', 1))
d = open(src, 'rb').read(); cards = []; i = 0
while True:
    s = d[i:i+80]; i += 80; cards.append(s)
    if s[:3] == b'END': break
hdr = {c[:8].decode('latin1').strip(): c[10:].decode('latin1').split('/')[0].strip() for c in cards if b'=' in c[:10]}
hl = ((i + 2879) // 2880) * 2880; W, H, C = int(hdr['NAXIS1']), int(hdr['NAXIS2']), int(hdr['NAXIS3']); assert C == 3
if int(hdr['BITPIX']) == 16:
    a = (np.frombuffer(d[hl:hl+W*H*C*2], dtype='>i2').reshape(C, H, W).astype(np.float64) + 32768) / 65535
    cards = [c for c in cards if c[:6] not in (b'BZERO ', b'BSCALE')]
    cards = [(b'BITPIX  =                  -32 / number of bits per data pixel'.ljust(80)) if c[:6] == b'BITPIX' else c for c in cards]; i = 80 * len(cards)
else:
    a = np.frombuffer(d[hl:hl+W*H*C*4], dtype='>f4').reshape(C, H, W).astype(np.float64)
out = a.copy(); L = a.mean(0); red_total = np.zeros((C, H, W))
def samp(img, y, x):      # bilinear, clamped
    x = np.clip(x, 0, W - 1.001); y = np.clip(y, 0, H - 1.001); x0 = x.astype(int); y0 = y.astype(int); fx = x - x0; fy = y - y0
    return (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0+1] * fx * (1 - fy) + img[y0+1, x0] * (1 - fx) * fy + img[y0+1, x0+1] * fx * fy)
mx = L.copy()
for ax in (0, 1):
    for s in range(1, 6): mx = np.maximum(mx, np.maximum(np.roll(L, s, ax), np.roll(L, -s, ax)))
ys, xs = np.where((L == mx) & (L > PKMIN) & (np.arange(H)[:, None] > 60) & (np.arange(H)[:, None] < H - 60) & (np.arange(W)[None, :] > 60) & (np.arange(W)[None, :] < W - 60))
order = np.argsort(-L[ys, xs], kind='stable'); ys, xs = ys[order], xs[order]
keep = []; taken = np.zeros((0, 2))
for y0, x0 in zip(ys, xs):      # saturated plateaus give many 'maxima': keep one candidate per 30 px, centred on the plateau centroid
    if len(taken) and (((taken[:, 0] - y0) ** 2 + (taken[:, 1] - x0) ** 2) < 900).any(): continue
    yy, xx = np.mgrid[max(y0-12, 0):y0+13, max(x0-12, 0):x0+13]; wgt = np.clip(L[yy, xx] - 0.9 * L[y0, x0], 0, None) ** 2
    cy_, cx_ = ((yy * wgt).sum() / wgt.sum(), (xx * wgt).sum() / wgt.sum()) if wgt.sum() > 0 else (y0, x0)
    keep.append((cy_, cx_)); taken = np.vstack([taken, [y0, x0]])
ys = np.array([k[0] for k in keep]); xs = np.array([k[1] for k in keep])
rr = np.arange(14, 41, 2.0); ph = np.arange(0, 360, 5.0) * np.pi / 180
nstar = 0; nax = 0
for y0, x0 in zip(ys, xs):
    # centroid refine (3x3) then ring measurement of 4-fold content
    ring = np.array([samp(L, y0 + r * np.sin(ph), x0 + r * np.cos(ph)) for r in rr]); ex = ring - np.median(ring, axis=1, keepdims=True)
    h4 = (ex * np.exp(4j * ph)[None, :]).mean(); amp = abs(h4) * 2 / max(ring.mean(), 1e-3) * ring.mean()
    if abs(h4) * 2 < AMP: continue
    th = np.angle(h4) / 4; nstar += 1
    for k in range(4):
        t0 = th + k * np.pi / 2; best = (-1e9, t0)
        for dt in np.radians(np.arange(-4, 4.1, 0.5)):      # refine each arm's own angle: maximise brightness along the arm minus its two sides
            ss = np.arange(30, 260, 2.0); tt = t0 + dt; cxs = x0 + ss * np.cos(tt); cys = y0 + ss * np.sin(tt)
            fx = -np.sin(tt) * 7; fy = np.cos(tt) * 7
            sc = (samp(L, cys, cxs) - 0.5 * (samp(L, cys + fy, cxs + fx) + samp(L, cys - fy, cxs - fx))).sum()
            if sc > best[0]: best = (sc, tt)
        t = best[1]; ux, uy = np.cos(t), np.sin(t); px, py = -uy, ux
        s = np.arange(8, MAXLEN, 0.5); p = np.arange(-16, 16.5, 0.5); S, P = np.meshgrid(s, p, indexing='ij')
        X = x0 + S * ux + P * px; Y = y0 + S * uy + P * py
        inside = (X > 1) & (X < W - 2) & (Y > 1) & (Y < H - 2); 
        for c in range(3):
            strip = samp(a[c], Y, X); lf = np.median(strip[:, (p >= -13) & (p <= -8)], axis=1); rf = np.median(strip[:, (p >= 8) & (p <= 13)], axis=1)
            xi = np.rint(X).astype(int); yi = np.rint(Y).astype(int); xi = np.clip(xi, 0, W - 1); yi = np.clip(yi, 0, H - 1); strip = a[c][yi, xi]    # exact pixel values from here on
            base = lf[:, None] + (rf - lf)[:, None] * (P - (-10.5)) / 21 if False else (lf[:, None] * (np.clip(P, -10.5, 10.5) * -1 + 10.5) + rf[:, None] * (np.clip(P, -10.5, 10.5) + 10.5)) / 21
            wp = np.clip((WID + 3 - np.abs(P)) / 3, 0, 1) ** 2 * (np.abs(P) <= WID + 3)          # strip core 1, tapers over 3 px
            core = np.clip((S - 11) / 7, 0, 1)                                                   # keep the round core
            dl = np.clip(strip - base, 0, None)
            stk = np.stack([np.roll(dl, k, axis=0) for k in range(-18, 19, 2)]); dl = np.minimum(dl, np.median(stk, axis=0))   # along-spike median: lines survive, compact stars sitting on the spike do not get erased
            delta = dl * wp * core * STR * inside
            # subtract with bilinear splat back onto the pixel grid (nearest pixel, max reduction wins)
            m = inside & (delta > 0)
            np.maximum.at(red_total[c], (yi[m], xi[m]), delta[m])
        nax += 1
out = np.clip(out - red_total, 0, None)
open(dst, 'wb').write(b''.join(cards) + b' ' * (hl - i) + out.astype('>f4').tobytes() + b'\0' * ((-out.size * 4) % 2880))
print('spiky stars treated: %d (%d axes), peak>%.2f, spikiness>%.3f' % (nstar, nax, PKMIN, AMP))

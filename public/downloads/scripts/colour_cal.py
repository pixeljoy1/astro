#!/usr/bin/env python3
"""Offline colour calibration on LINEAR data (used when the plate-solve catalogue server is unreachable, so Siril's PCC/SPCC cannot run).
Measures background-subtracted aperture flux of many unsaturated stars in R, G, B, takes the median R/G and B/G (sigma-clipped) and scales R and B
so that the average star is neutral; G is the reference. Pedestal-aware: gains apply to (x - ped) and the pedestal is kept.
usage: colour_cal.py in.fit out.fit [--ped 0.003] [--max 0.6] [--n 4000]
This is an 'average star = white' calibration, NOT photometric: a real SPCC (Gaia) needs the catalogue and a plate solve."""
import sys, numpy as np
src, dst = sys.argv[1], sys.argv[2]; o = dict(zip(sys.argv[3::2], sys.argv[4::2])); PED = float(o.get('--ped', .003)); MX = float(o.get('--max', .6)); NS = int(o.get('--n', 4000))
d = open(src, 'rb').read(); i = 0
while d[i:i+3] != b'END': i += 80
hl = ((i + 80 + 2879) // 2880) * 2880; hdr = d[:hl]
g = lambda k: int(hdr[hdr.find(k.encode().ljust(8)) + 10: hdr.find(k.encode().ljust(8)) + 30])
W, H, C, BP = g('NAXIS1'), g('NAXIS2'), g('NAXIS3'), g('BITPIX'); assert C == 3 and BP == -32
a = np.frombuffer(d[hl:hl+W*H*C*4], dtype='>f4').reshape(C, H, W).astype(np.float64)
L = a.mean(0)
mx = L.copy()
for dy in range(-3, 4):
    for dx in range(-3, 4):
        if dy or dx: mx = np.maximum(mx, np.roll(np.roll(L, dy, 0), dx, 1))
sg = 1.4826 * np.median(np.abs(L - np.median(L)))
peak = (L >= mx) & (L > np.median(L) + 12 * sg) & (L < MX)
ys, xs = np.nonzero(peak); ok = (ys > 8) & (ys < H - 8) & (xs > 8) & (xs < W - 8); ys, xs = ys[ok], xs[ok]
order = np.argsort(-L[ys, xs]); ys, xs = ys[order][:NS], xs[order][:NS]
def flux(c, y, x):
    core = a[c, y-2:y+3, x-2:x+3].sum(); ring = a[c, y-5:y+6, x-5:x+6].sum() - a[c, y-3:y+4, x-3:x+4].sum()
    return core - 25 * ring / (121 - 49)
rr, bb = [], []
for y, x in zip(ys, xs):
    if a[:, y-2:y+3, x-2:x+3].max() > MX + .2: continue
    f = [flux(c, y, x) for c in range(3)]
    if min(f) > 0: rr.append(f[0] / f[1]); bb.append(f[2] / f[1])
rr, bb = np.array(rr), np.array(bb)
def med(v):
    m = np.median(v)
    for _ in range(4):
        s = 1.4826 * np.median(np.abs(v - m)); m = np.median(v[np.abs(v - m) < 2.5 * s])
    return m
mr, mb = med(rr), med(bb)
print('stars measured: %d   median star R/G = %.3f   B/G = %.3f   -> gains R %.3f  B %.3f (G 1.000)' % (len(rr), mr, mb, 1 / mr, 1 / mb))
gain = np.array([1 / mr, 1.0, 1 / mb])
out = np.clip((a - PED) * gain[:, None, None] + PED, 0, None)
open(dst, 'wb').write(hdr + out.astype('>f4').tobytes() + b'\0' * ((-out.size * 4) % 2880))

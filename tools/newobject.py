#!/usr/bin/env python3
"""Newobject: turn one finished photograph into every image and data file the site needs.

  python3 tools/newobject.py --id horsehead --map ic434 --final F.png --starless N.png --stars S.png \
      --ra 85.2 --dec -2.4 --scale 2.75 --square 0 560 2280 2840 --wide 0 1080 2280 2600

--final, --starless, --stars  same size, same crop, no text. Never crop or turn one without the others.
--square  part used for the homepage and the 3D view, in pixels: left top right bottom
--wide    part used for the flight in the Gaia Atlas
--scale   arcseconds per pixel, roughly
--poster, --mark  optional: copy the signature from the published poster, box as fractions of the frame

Writes src/assets/MAP.webp, public/hero/ID_n.webp and ID.bin, public/data/MAP.webp, MAP.json, MAP_n.webp, MAP_p.json,
and adds MAP to src/data/wcs.json when enough stars match Gaia. If they do not, leave `volume` out of the target file.
"""
import argparse, csv, json, os, runpy, sys, tempfile
import numpy as np
from PIL import Image, ImageFilter
Image.MAX_IMAGE_PIXELS = None
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'
p = argparse.ArgumentParser(); [p.add_argument('--' + k, required=True) for k in ('id', 'map', 'final', 'starless', 'stars')]
p.add_argument('--ra', type=float, required=True); p.add_argument('--dec', type=float, required=True); p.add_argument('--scale', type=float, required=True)
p.add_argument('--square', type=int, nargs=4, required=True); p.add_argument('--wide', type=int, nargs=4, required=True)
p.add_argument('--extra', action='append', default=[], help='a bright star no catalogue file has: ra,dec,light years,magnitude,colour'); p.add_argument('--mag', type=float, default=14); p.add_argument('--catalog'); p.add_argument('--poster'); p.add_argument('--mark', type=float, nargs=4); p.add_argument('--width', type=int, default=1700)
o = p.parse_args(); T = tempfile.mkdtemp() + '/'
rgb = lambda f: Image.open(f).convert('RGB')
F, N, S = rgb(o.final), rgb(o.starless), rgb(o.stars); assert F.size == N.size == S.size, 'the three layers must be the same size'
def save(im, path, q): im.save(R + path, quality=q, method=6); print(path, im.size, os.path.getsize(R + path) // 1024, 'KB')

# 1. The photograph itself
f = F
if o.poster:
    P = rgb(o.poster).resize(F.size, Image.LANCZOS); W, H = F.size; b = [int(v * s) for v, s in zip(o.mark, (W, H, W, H))]; f = F.copy(); f.paste(P.crop(b), b[:2])
save(f.resize((min(o.width, f.width), round(f.height * min(o.width, f.width) / f.width)), Image.LANCZOS), f'src/assets/{o.map}.webp', 86)

# 2. Gas layers: sky taken out, edges faded where the 3D needs it
def gas(im, width, pct, mul, lo, span, fade):
    im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS); a = np.asarray(im, float) / 255; bg = np.percentile(a.reshape(-1, 3), pct, axis=0)
    a = np.clip(a - bg * mul, 0, 1) / (1 - bg.max()); a *= np.clip((a.max(2) - lo) / span, 0, 1)[..., None]
    if fade: h, w = a.shape[:2]; y, x = np.mgrid[0:h, 0:w]; t = np.clip(np.minimum(np.minimum(x, w - 1 - x) / w, np.minimum(y, h - 1 - y) / h) / fade, 0, 1); a *= (t * t * (3 - 2 * t))[..., None]
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype('uint8'))
nq, sq = N.crop(o.square), S.crop(o.square)
save(gas(nq, 1500, 8, 1, 0, 1e-6, 0), f'public/hero/{o.id}_n.webp', 84)
save(gas(nq, 1400, 12, 1.15, .015, .05, .07), f'public/data/{o.map}.webp', 86)
save(gas(N.crop(o.wide), 1100, 25, 1.2, .02, .08, .1), f'public/data/{o.map}_n.webp', 84)

# 3. Every star in the photograph, measured: place, size, brightness, colour. One entry for each star, bright ones included
def detect(d, cap, thr):
    H, W, _ = d.shape; D = d.max(2); mx = D.copy()
    for r in (1, 2, 3):
        for a, b in ((r, 0), (-r, 0), (0, r), (0, -r), (r, r), (-r, -r), (r, -r), (-r, r)): mx = np.maximum(mx, np.roll(D, (a, b), (0, 1)))
    ys, xs = np.where((D == mx) & (D > thr)); L = []; g = {}; K = []; Q = 14
    for y, x in zip(ys, xs):
        if not (Q < y < H - Q and Q < x < W - Q): continue
        q = D[y - 6:y + 7, x - 6:x + 7]; c = d[y - 2:y + 3, x - 2:x + 3].mean((0, 1)); L.append((q.sum(), x + .5, y + .5, np.sqrt(q.sum() / np.pi), D[y, x], *(c / max(c.max(), 1e-4))))
    for l in sorted(L, key=lambda t: -t[0]):
        _, x, y, r = l[:4]; ci, cj = int(x // 24), int(y // 24)
        if any((a - x) ** 2 + (b - y) ** 2 < e * e for i in range(ci - 1, ci + 2) for j in range(cj - 1, cj + 2) for a, b, e in g.get((i, j), ())): continue
        g.setdefault((ci, cj), []).append((x, y, max(3.5, r * 1.25))); K.append(l)
        if len(K) >= cap: break
    a = np.array(K); B = np.asarray(Image.fromarray((D * 255).astype('uint8')).filter(ImageFilter.GaussianBlur(9)), float) / 255; yy, xx = np.mgrid[0:H, 0:W]
    spots = []
    for _ in range(30):  # a very bright star is found as many small ones: join them again
        y, x = np.unravel_index(B.argmax(), B.shape)
        if B[y, x] < .22: break
        r = np.hypot(yy - y, xx - x); e = 8
        while e < 140 and D[(r >= e) & (r < e + 4)].mean() > .09: e += 4
        spots.append((x, y)); B[r < e + 12] = 0; k = np.hypot(a[:, 1] - x, a[:, 2] - y) < e
        if k.sum() < 3: continue
        m = d[r < e * .5].mean(0); a = np.vstack([[1e9, x + .5, y + .5, min(.0042 * W, max(e * .09, a[k, 3].max() * 1.1)), 1, *(.45 + .55 * m / m.max())], a[~k]])
    def line(q):  # a diffraction spike is long and thin, a star is round
        x, y = int(q[1]), int(q[2])
        if q[0] >= 1e9 or not any(np.hypot(x - i, y - j) < .075 * W for i, j in spots): return False
        p = D[max(0, y - 7):y + 8, max(0, x - 7):x + 8]; p = np.clip(p - np.percentile(p, 30), 0, None); j, i = np.mgrid[0:p.shape[0], 0:p.shape[1]]; t = p.sum() + 1e-9
        i = i - (p * i).sum() / t; j = j - (p * j).sum() / t; e = np.linalg.eigvalsh([[(p * i * i).sum() / t, (p * i * j).sum() / t], [(p * i * j).sum() / t, (p * j * j).sum() / t]]); return e[1] > 3 * e[0]
    return a[[not line(q) for q in a]]
def level(im): a = np.asarray(im, float) / 255; return np.clip(a - np.percentile(a.reshape(-1, 3)[::50], 50, axis=0), 0, 1)
a = detect(level(sq) * .95, 6000, .10); w, h = sq.size; n = np.zeros((len(a), 5), '<u2')
n[:, 0] = np.clip((a[:, 1] / w + 1) / 3, 0, 1) * 65535; n[:, 1] = np.clip((a[:, 2] / h + 1) / 3, 0, 1) * 65535; n[:, 2] = np.clip(a[:, 3] / w / .02, 0, 1) * 65535
b = (np.clip(a[:, 4:8], 0, 1) * 255).astype('<u2'); n[:, 3] = b[:, 0] | b[:, 1] << 8; n[:, 4] = b[:, 2] | b[:, 3] << 8; n.tofile(R + f'public/hero/{o.id}.bin'); print('homepage stars', len(a))
i = S.crop(o.wide); a = detect(level(i), 600, .15); m = np.sort(a[:, 0])[-2 if len(a) > 1 else -1]
json.dump([int(v) for q in a for v in (round(q[1] / i.width * 1000), round(q[2] / i.height * 1000), np.clip(100 * (q[0] / a[a[:, 0] < 1e9, 0].max()) ** .5, 8, 100), *(q[5:8] * 100))], open(R + f'public/data/{o.map}_p.json', 'w'), separators=(',', ':')); print('flight stars', len(a))

# 4. Gaia: where the picture points and how far each star is
sq.save(T + 's.png'); sys.argv = ['gaia_match', T + 's.png', '--ra', str(o.ra), '--dec', str(o.dec), '--scale', str(o.scale), '--mag', str(o.mag), '--out', T + 'g'] + (['--catalog', o.catalog] if o.catalog else [])
try: g = runpy.run_path(R + 'public/downloads/scripts/gaia_match.py')
except SystemExit as e: sys.exit(f'{e}\nNo 3D view for this one: leave `volume` out of the target file.')
k, q = g['inside'], g['info']; X = np.c_[g['G'].real / 60, g['G'].imag / 60, np.ones(len(g['G']))][k]; M = np.linalg.lstsq(X, np.c_[g['u'], g['v']][k], rcond=None)[0]; rows = g['rows']
# Gaia cannot measure the very brightest stars. They come from Hipparcos, through sky.json
def uv(ra, de):
    r0, d0, ra, de = map(np.radians, (o.ra, o.dec, ra, de)); c = np.sin(d0) * np.sin(de) + np.cos(d0) * np.cos(de) * np.cos(ra - r0)
    return np.array([np.degrees(np.cos(de) * np.sin(ra - r0) / c) * 60, np.degrees((np.cos(d0) * np.sin(de) - np.sin(d0) * np.cos(de) * np.cos(ra - r0)) / c) * 60, 1]) @ M
extra = [[round(float(u[0]), 4), round(float(u[1]), 4), r[2], r[3], r[4]] for r in json.load(open(R + 'public/data/sky.json')) if r[3] < 6.5 and abs(r[1] - o.dec) < 3 for u in [uv(r[0], r[1])] if 0 < u[0] < 1 and 0 < u[1] < 1 and not any(abs(s[0] - u[0]) + abs(s[1] - u[1]) < .012 and s[3] < 7.5 for s in rows)]
for t in o.extra:
    r = [float(v) for v in t.split(',')]; u = uv(r[0], r[1]); extra.append([round(float(u[0]), 4), round(float(u[1]), 4), int(r[2]), r[3], r[4]])
print('added by hand or from Hipparcos', extra); json.dump(extra + rows, open(R + f'public/data/{o.map}.json', 'w'), separators=(',', ':'))
s = q['arcsec_per_pixel']; W = json.load(open(R + 'src/data/wcs.json')); W[o.map] = dict(ra=o.ra, dec=o.dec, w=round(w * s / 60, 2), h=round(h * s / 60, 2), m=[round(float(v), 7) for v in M.ravel()], hit=q['matched'], tried=q['tried'], err=q['error_arcsec'], inframe=q['in_frame'], kept=q['kept'], near=q['nearest_ly'], far=q['farthest_ly'])
json.dump(W, open(R + 'src/data/wcs.json', 'w'), indent=1); up = (np.degrees(np.arctan2(-M[0, 1], -M[1, 1]))) % 360
print(f'top of the picture points {up:.0f} degrees from north towards east' + ('' if min(up, 360 - up) < 20 else f'. Add  turn: {up:.0f}  to the target file.'))

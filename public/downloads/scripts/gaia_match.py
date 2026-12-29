#!/usr/bin/env python3
"""Match a star layer to Gaia DR3 and give every star a distance.

  python3 gaia_match.py STARS.png --ra 97.95 --dec 4.95 --scale 3.9 --mag 12.6 --out rosette

STARS.png  the stars-only layer, from StarNet2. Never crop or turn it apart from the starless layer.
--ra --dec roughly where the picture points, in degrees
--scale    roughly how much sky one pixel covers, in arcseconds (right to within 15 percent)
--mag      faintest Gaia star to ask for
--catalog  a Gaia CSV you already have, to skip the download

Writes OUT_stars.json: [x, y, distance in light years, magnitude, colour], x and y from 0 to 1.
Writes OUT_solve.json: how the picture sits on the sky, and how good the match is.
Needs numpy and Pillow. North may point any way, and mirrored pictures are fine.
"""
import argparse, csv, io, json, math, urllib.parse, urllib.request
import numpy as np
from PIL import Image

p = argparse.ArgumentParser()
p.add_argument('image'); p.add_argument('--ra', type=float, required=True); p.add_argument('--dec', type=float, required=True)
p.add_argument('--scale', type=float, required=True); p.add_argument('--mag', type=float, default=12.5)
p.add_argument('--radius', type=float, default=1.9); p.add_argument('--catalog'); p.add_argument('--out', default='field')
o = p.parse_args()

# 1. Ask the Gaia archive for every star in this part of the sky
if o.catalog:
    text = open(o.catalog).read()
else:
    q = (f"SELECT source_id,ra,dec,parallax,parallax_error,phot_g_mean_mag,bp_rp FROM gaiadr3.gaia_source "
         f"WHERE 1=CONTAINS(POINT(ra,dec),CIRCLE({o.ra},{o.dec},{o.radius})) AND phot_g_mean_mag<{o.mag}")
    body = urllib.parse.urlencode(dict(REQUEST='doQuery', LANG='ADQL', FORMAT='csv', QUERY=q)).encode()
    text = urllib.request.urlopen('https://gea.esac.esa.int/tap-server/tap/sync', body, timeout=120).read().decode()
num = lambda r, k: float(r[k]) if r[k] not in ('', 'null') else np.nan
A = np.array([[num(r, k) for k in ('ra', 'dec', 'parallax', 'parallax_error', 'phot_g_mean_mag', 'bp_rp')] for r in csv.DictReader(io.StringIO(text))])
A = A[A[:, 4].argsort()]

# 2. Flatten that patch of sky onto a plane, in arcseconds
ra, de, r0, d0 = np.radians(A[:, 0]), np.radians(A[:, 1]), math.radians(o.ra), math.radians(o.dec)
k = np.sin(d0) * np.sin(de) + np.cos(d0) * np.cos(de) * np.cos(ra - r0)
G = np.degrees(np.cos(de) * np.sin(ra - r0) / k) * 3600 + 1j * np.degrees((np.cos(d0) * np.sin(de) - np.sin(d0) * np.cos(de) * np.cos(ra - r0)) / k) * 3600

# 3. Find the 140 brightest stars in the picture
a = np.asarray(Image.open(o.image).convert('RGB'), float).max(2); H, W = a.shape
s = np.pad(a, 4); b = sum(np.roll(np.roll(s, i, 0), j, 1) for i in range(-2, 3) for j in range(-2, 3))[4:-4, 4:-4]
n = np.pad(b, 6); m = np.ones_like(b, bool)
for i in range(-6, 7, 2):
    for j in range(-6, 7, 2):
        if i or j: m &= b >= n[6 + i:6 + i + H, 6 + j:6 + j + W]
m &= b > np.percentile(b, 99.5); m[:12] = m[-12:] = 0; m[:, :12] = m[:, -12:] = 0
ys, xs = np.nonzero(m); t = (-b[ys, xs]).argsort()
def centre(x, y):
    w = a[y - 3:y + 4, x - 3:x + 4]; gy, gx = np.mgrid[-3:4, -3:4]; q = w.sum() + 1e-6
    return complex(x + (w * gx).sum() / q, y + (w * gy).sum() / q)
D = []
for x, y in zip(xs[t], ys[t]):  # a bright star can give several peaks, so keep one per star
    q = centre(x, y)
    if all(abs(q - e) > 8 for e in D): D.append(q)
    if len(D) == 140: break
D = np.array(D)

# 4. Try pairs of stars until the whole pattern falls into place
g = G[:110]; gi, gj = np.nonzero(~np.eye(len(g), dtype=bool)); gd = g[gj] - g[gi]; best = (0,)
for flip in (0, 1):
    d = np.conj(D) if flip else D
    for i in range(min(44, len(d))):
        for j in range(i + 1, min(44, len(d))):
            v = d[j] - d[i]
            if abs(v) < W * .15 or best[0] > 90: continue
            z_all = gd / v; size = abs(z_all)
            for q in np.nonzero((size > o.scale * .85) & (size < o.scale * 1.15))[0]:
                z = z_all[q]; c = g[gi[q]] - z * d[i]
                if (np.abs((z * d[:24] + c)[:, None] - g[None]).min(1) < 18).sum() < 7: continue
                hit = int((np.abs((z * d + c)[:, None] - G[None, :500]).min(1) < 14).sum())
                if hit > best[0]: best = (hit, flip, z, c)
if best[0] < 30: raise SystemExit(f'No safe match: only {best[0]} of {len(D)} stars fit. Check --ra, --dec and --scale.')
_, flip, z, c = best; d = np.conj(D) if flip else D
for tol in (14, 8, 6):
    e = np.abs((z * d + c)[:, None] - G[None]); near = e.argmin(1); ok = e.min(1) < tol
    z, c = np.linalg.lstsq(np.c_[d[ok], np.ones(ok.sum())], G[near[ok]], rcond=None)[0]
rms = float(np.sqrt((np.abs(z * d[ok] + c - G[near[ok]]) ** 2).mean()))

# 5. Distance = 1000 / parallax, in parsecs. Drop any star whose parallax is not at least 5 times its error
P = (G - c) / z; P = np.conj(P) if flip else P
u, v = P.real / W, P.imag / H; inside = (u > 0) & (u < 1) & (v > 0) & (v < 1); good = inside & (A[:, 2] / A[:, 3] > 5)
rows = [[round(float(x), 4), round(float(y), 4), round(3261.56 / r[2]), round(float(r[4]), 1), round(float(np.nan_to_num(r[5])), 1)] for x, y, r in zip(u[good], v[good], A[good])]
json.dump(rows, open(o.out + '_stars.json', 'w'), separators=(',', ':'))
info = dict(matched=int(ok.sum()), tried=len(D), error_arcsec=round(rms, 2), arcsec_per_pixel=round(float(abs(z)), 3), turned_degrees=round(math.degrees(np.angle(z)), 1), mirrored=bool(flip),
            in_frame=int(inside.sum()), kept=len(rows), nearest_ly=min(r[2] for r in rows), farthest_ly=max(r[2] for r in rows), used=[[round(float(q.real) / W, 4), round(float(q.imag) / H, 4)] for q in D[ok]])
json.dump(info, open(o.out + '_solve.json', 'w')); print({k: v for k, v in info.items() if k != 'used'})

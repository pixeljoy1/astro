#!/usr/bin/env python3
"""SIRIL_GALAXY_PROCESS step 2: sky model + subtract (the Nick Carver 'Dust & Scratches + Apply Image Subtract' idea, done on LINEAR data).
Builds a smooth per-channel model of the sky glow (light pollution, colour cast, banding) from star-free block medians, with the galaxy and
any bright outliers excluded, then subtracts it and adds one common small pedestal so the sky ends up neutral and dark but never clipped.
usage: bg_model.py in.fit out.fit [--model model.fit] [--cx X --cy Y --rx RX --ry RY --angle DEG]  galaxy ellipse in TOP-DOWN pixel coords (as in preview jpgs)
       [--ped 0.002] [--sigma 6] [--block 8] [--clip 3] [--uclip 3] [--cols 0]
   --uclip  reject blocks more than this many sigma ABOVE the model (galaxy halo, star clusters); stricter than the lower clip so faint glow never leaks into the sky model
   --sigma  smoothing of the model in blocks (6 blocks = 48 px keeps wide bands, removes nothing finer than that); larger = smoother model
   --ped    pedestal added back to all channels (linear units); this is the 'Offset 30' of the Photoshop recipe
Only numpy is used. The input is never modified."""
import sys, numpy as np
src, dst = sys.argv[1], sys.argv[2]
o = dict(zip(sys.argv[3::2], sys.argv[4::2]))
BL = int(o.get('--block', 8)); SG = float(o.get('--sigma', 6)); PED = float(o.get('--ped', .002)); CLIP = float(o.get('--clip', 3)); UCLIP = float(o.get('--uclip', 3))
d = open(src, 'rb').read(); cards = []; i = 0
while True:
    s = d[i:i+80]; i += 80; cards.append(s)
    if s[:3] == b'END': break
hdr = {c[:8].decode('latin1').strip(): c[10:].decode('latin1').split('/')[0].strip() for c in cards if b'=' in c[:10]}
hl = ((i + 2879) // 2880) * 2880; W, H, C = int(hdr['NAXIS1']), int(hdr['NAXIS2']), int(hdr['NAXIS3']); assert C == 3
if int(hdr['BITPIX']) == 16:     # unsigned 16-bit (BZERO 32768) -> 0..1 float; output is written as 32-bit float
    a = (np.frombuffer(d[hl:hl+W*H*C*2], dtype='>i2').reshape(C, H, W).astype(np.float64) + 32768) / 65535
    cards = [c for c in cards if c[:6] not in (b'BZERO ', b'BSCALE')]
    cards = [(b'BITPIX  =                  -32 / number of bits per data pixel'.ljust(80)) if c[:6] == b'BITPIX' else c for c in cards]
    i = 80 * len(cards)
else:
    assert int(hdr['BITPIX']) == -32
    a = np.frombuffer(d[hl:hl+W*H*C*4], dtype='>f4').reshape(C, H, W).astype(np.float64)   # row 0 = BOTTOM (FITS)
h, w = H // BL, W // BL
small = np.median(a[:, :h*BL, :w*BL].reshape(C, h, BL, w, BL).transpose(0, 1, 3, 2, 4).reshape(C, h, w, BL*BL), axis=3)
# galaxy ellipse (user coords are top-down)
valid = np.ones((h, w), bool)
if '--cx' in o:
    cx, cy, rx, ry = (float(o[k]) for k in ('--cx', '--cy', '--rx', '--ry')); an = np.radians(float(o.get('--angle', 0)))
    yy, xx = np.mgrid[0:h, 0:w]; X = (xx + .5) * BL; Y = H - (yy + .5) * BL        # block centre in top-down coords
    u = (X - cx) * np.cos(an) + (Y - cy) * np.sin(an); v = -(X - cx) * np.sin(an) + (Y - cy) * np.cos(an)
    valid &= (u / rx) ** 2 + (v / ry) ** 2 > 1
def gblur(img, s):
    fy = np.fft.fftfreq(img.shape[0])[:, None]; fx = np.fft.rfftfreq(img.shape[1])[None, :]
    return np.fft.irfft2(np.fft.rfft2(img) * np.exp(-2 * (np.pi * s) ** 2 * (fx ** 2 + fy ** 2)), s=img.shape)
def nconv(img, wt, s):
    num = gblur(img * wt, s); den = gblur(wt, s); return num / np.maximum(den, 1e-9), den
def fit(img, wt):          # multi-scale normalised convolution: fine where there is data, coarser across holes (galaxy)
    sig = [SG, SG*2, SG*4, SG*8]; levels = [nconv(img, wt, s) for s in sig]
    m = levels[-1][0]
    for k in (2, 1, 0):
        al = np.clip(levels[k][1] / .3, 0, 1); m = al * levels[k][0] + (1 - al) * m
    return m
COLS = o.get('--cols', '0') == '1'   # vertical banding: model = smooth 2D gradient + per-column (and per-row) offsets, which survive across the galaxy hole
def smooth1(v, s):
    k = np.arange(-int(4*s)-1, int(4*s)+2); g = np.exp(-k**2 / (2*s*s)); g /= g.sum(); p = np.pad(v, (len(k)//2,)*2, mode='edge'); return np.convolve(p, g, mode='valid')
POLY = int(o.get('--poly', 0))   # >0: smooth 2D polynomial of this degree instead of the local fill: extrapolates calmly through a huge galaxy hole (M31)
def fit2(img, wt):
    if POLY:
        yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]]; X = xx / img.shape[1] * 2 - 1; Y = yy / img.shape[0] * 2 - 1
        T = np.stack([(X ** i * Y ** j).ravel() for i in range(POLY + 1) for j in range(POLY + 1 - i)], 1); k = wt.ravel() > 0
        co = np.linalg.lstsq(T[k], img.ravel()[k], rcond=None)[0]; return (T @ co).reshape(img.shape)
    if not COLS: return fit(img, wt)
    sig = [SG*4, SG*8]; lv = [nconv(img, wt, s) for s in sig]
    m = lv[1][0]; al = np.clip(lv[0][1] / .3, 0, 1); m = al * lv[0][0] + (1 - al) * m     # large-scale gradient only
    for _ in range(2):
        r = img - m
        col = np.array([np.median(r[:, x][wt[:, x] > 0]) if (wt[:, x] > 0).sum() > 5 else 0 for x in range(img.shape[1])]); col = smooth1(col, 1.0); m = m + col[None, :]
        r = img - m
        row = np.array([np.median(r[y][wt[y] > 0]) if (wt[y] > 0).sum() > 5 else 0 for y in range(img.shape[0])]); row = smooth1(row, 3.0); m = m + row[:, None]
    return m
models = []; kept = []
for c in range(C):
    wt = valid.astype(np.float64)
    for it in range(5):                       # reject blocks above the model (nebulosity, star clusters) and refit
        m = fit2(small[c], wt)
        r = small[c] - m; sg = 1.4826 * np.median(np.abs(r[wt > 0])); wt = (valid & (r < UCLIP * sg) & (r > -CLIP * sg)).astype(np.float64)
    models.append(m); kept.append(wt.mean()); wt_keep = wt > 0
models = np.array(models)
# bilinear upsample from block centres to full resolution (separable, edge-clamped)
def up(m):
    ys = (np.arange(H) - (BL - 1) / 2) / BL; xs = (np.arange(W) - (BL - 1) / 2) / BL
    y0 = np.clip(np.floor(ys).astype(int), 0, h - 2); fy = np.clip(ys - y0, 0, 1); x0 = np.clip(np.floor(xs).astype(int), 0, w - 2); fx = np.clip(xs - x0, 0, 1)
    t = m[y0, :] * (1 - fy)[:, None] + m[y0 + 1, :] * fy[:, None]
    return t[:, x0] * (1 - fx)[None, :] + t[:, x0 + 1] * fx[None, :]
full = np.array([up(m) for m in models])
out = np.clip(a - full + PED, 0, None)
if o.get('--anchor', '0') == '1':    # strict --uclip biases the model low: shift each channel so the sky (blocks kept by the fit) sits exactly at PED
    kk = np.kron(wt_keep, np.ones((BL, BL), bool)); kk = np.pad(kk, ((0, H - kk.shape[0]), (0, W - kk.shape[1])), constant_values=False)
    for c in range(3): out[c] = np.clip(out[c] - (np.median(out[c][kk][::20]) - PED), 0, None)
def write(path, arr):
    open(path, 'wb').write(b''.join(cards) + b' ' * (hl - i) + arr.astype('>f4').tobytes() + b'\0' * ((-arr.size * 4) % 2880))
write(dst, out)
if '--model' in o: write(o['--model'], full + 0)
# report
sky = np.kron(valid, np.ones((BL, BL), bool)); sky = np.pad(sky, ((0, H - sky.shape[0]), (0, W - sky.shape[1])), constant_values=True)
print('block samples kept per channel (R,G,B): %.0f%% %.0f%% %.0f%%' % tuple(100 * k for k in kept))
for nm, arr in (('before', a), ('after ', out)):
    med = [np.median(arr[c][sky][::50]) for c in range(3)]
    g = np.array([[np.median(arr.mean(0)[r*H//3:(r+1)*H//3, q*W//3:(q+1)*W//3][sky[r*H//3:(r+1)*H//3, q*W//3:(q+1)*W//3]]) for q in range(3)] for r in range(3)])
    print('%s sky median R,G,B = %.5f %.5f %.5f | 3x3 tile medians min..max = %.5f..%.5f  (spread %.5f)' % ((nm,) + tuple(med) + (g.min(), g.max(), g.max() - g.min())))
print('pixels clipped at 0 after subtract: %.3f%%' % (100 * (out <= 0).mean()))

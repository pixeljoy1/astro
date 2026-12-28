#!/usr/bin/env python3
"""Colour-noise reduction on LINEAR data: keeps luminance bit-for-bit, smooths only the colour (c - L) with a gaussian, and leaves star pixels alone
so coloured stars keep their colour and no halos appear. usage: nr_chroma.py in.fit out.fit [--sigma 4] [--star 0.02] [--grow 3]
   --star  luminance above (local median + this) counts as a star/bright core and keeps its own colour    --grow  dilation of that mask in pixels"""
import sys, numpy as np
src, dst = sys.argv[1], sys.argv[2]; o = dict(zip(sys.argv[3::2], sys.argv[4::2])); SG = float(o.get('--sigma', 4)); ST = float(o.get('--star', .02)); GR = int(o.get('--grow', 3))
d = open(src, 'rb').read(); i = 0
while d[i:i+3] != b'END' or True:
    if d[i:i+3] == b'END': break
    i += 80
hl = ((i + 80 + 2879) // 2880) * 2880; hdr = d[:hl]
g = lambda k: int(hdr[hdr.find(k.encode().ljust(8)) + 10: hdr.find(k.encode().ljust(8)) + 30])
W, H, C, BP = g('NAXIS1'), g('NAXIS2'), g('NAXIS3'), g('BITPIX'); assert C == 3 and BP == -32
a = np.frombuffer(d[hl:hl+W*H*C*4], dtype='>f4').reshape(C, H, W).astype(np.float64)
L = .299*a[0] + .587*a[1] + .114*a[2]
def gb(img, s):
    fy = np.fft.fftfreq(img.shape[0])[:, None]; fx = np.fft.rfftfreq(img.shape[1])[None, :]
    return np.fft.irfft2(np.fft.rfft2(img) * np.exp(-2 * (np.pi * s) ** 2 * (fx ** 2 + fy ** 2)), s=img.shape)
star = L > (gb(L, 40) + ST)                       # bright cores / stars (local excess over a wide blur)
if GR > 0: star = gb(star.astype(float), GR) > 0.02
w = (~star).astype(float); den = np.maximum(gb(w, SG), 1e-6)
out = np.empty_like(a)
for c in range(3):
    ch = a[c] - L; sm = gb(ch * w, SG) / den
    out[c] = L + np.where(star, ch, sm)
out = np.clip(out, 0, None)
open(dst, 'wb').write(hdr + out.astype('>f4').tobytes() + b'\0' * ((-out.size * 4) % 2880))
print('star pixels kept as-is: %.2f%%' % (100 * star.mean()))

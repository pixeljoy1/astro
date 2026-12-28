#!/usr/bin/env python3
"""
make_sho.py : DWARF 3 Duo-Band stacked-16 FITS -> synthetic SHO ("Hubble") look.
Orange-red shell, blue core, teal in between, black sky, small natural-colour stars.

Why it exists: the gold/blue recipe (make_palette.sh) cannot give this look because the
Duo-Band OIII proxy (green+blue) is full of leaked Ha and star halos. Here the leak is
unmixed first, stars are removed first, and the colours are built from ratios.

Needs: numpy, PIL, Siril 1.4.5 (denoise + RL), StarNet2 CLI.
Usage:
  make_sho.py <stacked-16.fits> <out dir> [--name N] [--k 0.25] [--ha-a 6] [--o-a 6]
              [--red-kill 0.75] [--g-ha 0.40] [--g-oiii 0.50] [--o-sigma 12] [--oiii-gate 0.10]
              [--ped-r 0.1142 --ped-o 0.1140] [--stars 0.9] [--rl 15] [--sharpen 0.5] [--keep]
Steps (each saved in <out>/steps when --keep):
  1 split Ha=R, OIII=(G+B)/2, pedestal removed, Siril NL-Bayes denoise
  2 StarNet2 on each channel (temporary arcsinh stretch, inverted afterwards = linear starless)
  3 unmix OIII - k*Ha, blur OIII, gate OIII by Ha presence (no OIII in empty sky)
  4 stretch, SHO ratio colour mixing
  5 stars from the original RGB: StarNet2, RL sharpen (clipped 0..1), screen blend
  6 write 32-bit 3-channel FITS (0..1, stretched, stars in) + preview
"""
import numpy as np, sys, os, re, subprocess, argparse, shutil, json
from PIL import Image

SIRIL = '/Applications/Siril.app/Contents/MacOS/siril-cli'
STARNET = os.environ.get('STARNET', 'starnet2')   # path to the StarNet2 command line tool

# ---------------- FITS io (Siril style: bottom-up rows) ----------------
def read_fits(path):
    raw = open(path, 'rb').read(); n = 0
    while not raw[n*80:(n+1)*80].startswith(b'END '): n += 1
    off = ((n+1)*80 + 2879)//2880*2880
    h = raw[:off].decode('latin1')
    g = lambda k, d=None: (int(re.search(r'(?:^|\s)'+k+r'\s*=\s*(-?\d+)', h).group(1)) if re.search(r'(?:^|\s)'+k+r'\s*=\s*(-?\d+)', h) else d)
    bp, W, H, C = g('BITPIX'), g('NAXIS1'), g('NAXIS2'), g('NAXIS3', 1)
    cnt = W*H*C
    if bp == 16:
        a = np.frombuffer(raw[off:off+cnt*2], dtype='>i2').astype(np.float32) + 32768; a /= 65535
    else:
        a = np.frombuffer(raw[off:off+cnt*4], dtype='>f4').astype(np.float32)
    a = a.reshape(C, H, W) if C > 1 else a.reshape(1, H, W)
    return a[:, ::-1]          # top-down

def write_fits(path, a):       # a: (C,H,W) top-down float 0..1
    C, H, W = a.shape
    cards = ['SIMPLE  =                    T', 'BITPIX  =                  -32', 'NAXIS   =                    %d' % (3 if C > 1 else 2),
             'NAXIS1  = %20d' % W, 'NAXIS2  = %20d' % H]
    if C > 1: cards.append('NAXIS3  = %20d' % C)
    cards += ['EXTEND  =                    T', 'BZERO   =                    0', 'BSCALE  =                    1', 'END']
    hdr = ''.join(c.ljust(80) for c in cards); hdr += ' '*((2880 - len(hdr) % 2880) % 2880)
    data = a[:, ::-1].astype('>f4').tobytes(); data += b'\0'*((2880 - len(data) % 2880) % 2880)
    open(path, 'wb').write(hdr.encode('latin1') + data)

def run_siril(wd, script):
    open(os.path.join(wd, 's.ssf'), 'w').write(script)
    r = subprocess.run([SIRIL, '-d', wd, '-s', 's.ssf'], capture_output=True, text=True)
    if 'Script execution finished successfully' not in r.stdout:
        print(r.stdout[-1500:]); sys.exit('Siril failed in ' + wd)

# ---------------- helpers ----------------
def fwd(x, s): return np.arcsinh(x/s)/np.arcsinh(1/s)
def inv(y, s): return np.sinh(y*np.arcsinh(1/s))*s

def starnet(img, name, wd):
    """img (H,W) or (3,H,W), 0..1 display-domain. returns starless same shape."""
    if img.ndim == 2:
        Image.fromarray((np.clip(img, 0, 1)*65535).astype(np.uint16)).save(f'{wd}/{name}_pre.tif')
    else:      # PIL cannot write 16-bit RGB: let Siril do the TIFF conversion
        write_fits(f'{wd}/{name}_pre.fit', np.clip(img, 0, 1).astype(np.float32))
        run_siril(wd, f'requires 1.2.0\nload {name}_pre\nsavetif {name}_pre\n')
    r = subprocess.run([STARNET, '--input', f'{wd}/{name}_pre.tif', '--output', f'{wd}/{name}_sl.tif', '-q'], capture_output=True, text=True)
    if r.returncode: sys.exit('StarNet2 failed: ' + r.stderr[-300:])
    if img.ndim == 2:
        return np.array(Image.open(f'{wd}/{name}_sl.tif')).astype(np.float32)/65535
    run_siril(wd, f'requires 1.2.0\nload {name}_sl\nsave {name}_sl_f\n')
    return np.clip(read_fits(f'{wd}/{name}_sl_f.fit'), 0, 1)

def _maxfilt(a, k):
    p = np.pad(a, k, mode='edge'); out = a.copy()
    for dy in range(-k, k+1, 3):
        for dx in range(-k, k+1, 3):
            out = np.maximum(out, p[k+dy:k+dy+a.shape[0], k+dx:k+dx+a.shape[1]])
    return out

def _fit(a, H, W):
    a = a[:H, :W]; return np.pad(a, ((0, H-a.shape[0]), (0, W-a.shape[1])), mode='edge')

def blur(a, s):
    n = int(4*s) | 1; x = np.arange(n) - n//2; k = np.exp(-x**2/(2*s*s)); k /= k.sum()
    p = np.pad(a, ((0, 0), (n//2, n//2)), mode='reflect'); a = sum(k[i]*p[:, i:i+a.shape[1]] for i in range(n))
    p = np.pad(a, ((n//2, n//2), (0, 0)), mode='reflect'); return sum(k[i]*p[i:i+a.shape[0]] for i in range(n))

def norm(x, a, hi=99.7, sky_pct=25, floor_sd=0.5):
    sky = np.percentile(x, sky_pct); sd = np.std(x[x < np.percentile(x, 50)])
    x = np.clip(x - sky - floor_sd*sd, 0, None); x = np.clip(x/np.percentile(x, hi), 0, 1)
    return np.arcsinh(a*x)/np.arcsinh(a)

# ---------------- main ----------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src', help='DWARF 3-channel stacked-16 FITS, or the word MASTERS when --ha/--oiii are given'); ap.add_argument('out'); ap.add_argument('--name', default='SHO')
    ap.add_argument('--k', type=float, default=0.25, help='Ha leak into OIII proxy (measured 0.26 on Rosette)')
    ap.add_argument('--ha-a', type=float, default=6); ap.add_argument('--o-a', type=float, default=3)
    ap.add_argument('--red-kill', type=float, default=0.9, help='how much OIII removes red (SII-like) in the core')
    ap.add_argument('--g-ha', type=float, default=0.30); ap.add_argument('--g-oiii', type=float, default=0.42)
    ap.add_argument('--o-sigma', type=float, default=12, help='OIII blur in px (it is very noisy)')
    ap.add_argument('--oiii-gate', type=float, default=0.10, help='OIII faded to 0 where stretched Ha is below this')
    ap.add_argument('--ped-r', type=float, default=None); ap.add_argument('--ped-o', type=float, default=None)
    ap.add_argument('--stars', type=float, default=0.9); ap.add_argument('--rl', type=int, default=15)
    ap.add_argument('--sharpen', type=float, default=0.5, help='gentle luminance unsharp on the nebula, 0 = off')
    ap.add_argument('--ha-hi', type=float, default=99.9); ap.add_argument('--o-hi', type=float, default=99.95)
    ap.add_argument('--halo', type=float, default=1.0, help='strength of bright-star halo suppression in Ha/OIII (0 = off)')
    ap.add_argument('--star-floor', type=float, default=0.12, help='cut the faint wings of the star layer (bloated halos on bright stars)')
    ap.add_argument('--star-gamma', type=float, default=1.3)
    ap.add_argument('--halo-sat', type=float, default=0.85); ap.add_argument('--halo-r', type=float, default=22); ap.add_argument('--halo-thr', type=float, default=0.004)
    ap.add_argument('--b-ha', type=float, default=0.12, help='blue added in Ha-only areas (muted brick red instead of pure orange)')
    ap.add_argument('--teal', type=float, default=1.0, help='green added where Ha and OIII overlap (teal/green transition)')
    ap.add_argument('--blob-r', type=float, default=42, help='bright-star halo blobs: cap radius px (0 = off)')
    ap.add_argument('--blob-n', type=int, default=400, help='how many of the brightest stars are checked for a halo blob')
    ap.add_argument('--palette', default='sho', choices=['sho', 'hubble', 'hubble_blue', 'hubble_ramp'], help="sho = brick-red/blue/teal; hubble = controlled gold/blue (SIRIL_HUBBLE_PROCESS)")
    ap.add_argument('--gold', type=float, default=0.75, help='hubble: gold (Ha) strength 0..1, lower keeps the blue visible')
    ap.add_argument('--g-gold', type=float, default=0.55, help='hubble: green share of the gold (0.5 orange gold, 0.8 yellow)')
    ap.add_argument('--blue', type=float, default=1.0, help='hubble: blue (OIII) strength')
    ap.add_argument('--desat', type=float, default=0.10, help='hubble: pull colour toward grey 0..1')
    ap.add_argument('--lift', type=float, default=1.15, help='hubble: overall brightness gain')
    ap.add_argument('--core-blue', type=float, default=1.2, help='hubble_blue: OIII boost so the core is electric blue')
    ap.add_argument('--core-g', type=float, default=0.30, help='hubble_blue: green in the blue core (lower = deeper electric blue, higher = cyan)')
    ap.add_argument('--ramp-ha', type=float, default=1.0, help='hubble_ramp: weight of Ha when judging the Ha/OIII balance (higher = more gold)')
    ap.add_argument('--ramp-gamma', type=float, default=1.0, help='hubble_ramp: brightness curve (lower = brighter midtones)')
    ap.add_argument('--chroma-floor', type=float, default=0.06, help='hubble_ramp: below this brightness colour fades to neutral grey (neutral dark sky)')
    ap.add_argument('--ha', default=None, help='mono Ha master (e.g. *_Ha_clean.fit) instead of a DWARF RGB stack'); ap.add_argument('--oiii', default=None, help='mono OIII master')
    ap.add_argument('--ha-sigma', type=float, default=0.0, help='extra blur (px) on the Ha signal, for faint noisy targets')
    ap.add_argument('--floor-sd', type=float, default=0.5, help='black point = sky + this many sigma (raise for noisy skies)')
    ap.add_argument('--dn', default='denoise', help='Siril denoise command for the linear Ha/OIII, e.g. "denoise -sos=5 -rho=0.2" for faint noisy targets')
    ap.add_argument('--grain', type=float, default=0.0004, help='gaussian sky grain added to the stretch-ready starless (0 = add no noise at all)')
    ap.add_argument('--keep', action='store_true')
    o = ap.parse_args()
    os.makedirs(o.out, exist_ok=True); wd = os.path.join(o.out, '_work'); os.makedirs(wd, exist_ok=True)
    steps = os.path.join(o.out, 'steps');
    if o.keep: os.makedirs(steps, exist_ok=True)

    if o.ha and o.oiii:       # proper Ha/OIII masters (seqextract_HaOIII stacks): pseudo-RGB R=Ha, G=B=OIII drives the same star/starless pipeline
        h_ = read_fits(o.ha)[0]; o_ = read_fits(o.oiii)[0]; rgb = np.stack([h_, o_, o_])
    else:
        rgb = read_fits(o.src)
    assert rgb.shape[0] == 3, 'need the 3-channel DWARF stacked-16 FITS (or --ha and --oiii masters)'
    med = [float(np.median(c)) for c in rgb]
    print('[1] separate stars (one StarNet2 pass on the RGB stack, nothing else done to them)  sky medians', np.round(med, 4))
    base = np.clip(rgb - np.array(med)[:, None, None] + 0.005, 0, None)
    top = np.percentile(base, 99.99); s0 = 0.01
    y = fwd(np.clip(base/top, 0, 1), s0)
    yl = starnet(y, 'rgb', wd)
    stars = np.clip(y - yl, 0, 1)
    write_fits(f'{o.out}/{o.name}_STARS.fit', stars.astype(np.float32))
    lin = inv(np.clip(yl, 0, 1), s0)*top            # linear starless RGB
    if o.keep: write_fits(f'{steps}/Step1_starless_rgb_linear.fit', lin.astype(np.float32))

    print('[2] Ha = R, OIII = (G+B)/2 from the starless stack, denoise')
    Ha0 = np.clip(lin[0] - 0.005, 0, None); O0 = np.clip((lin[1] + lin[2])/2 - 0.005, 0, None)
    write_fits(f'{wd}/Ha_raw.fit', Ha0[None]); write_fits(f'{wd}/OIII_raw.fit', O0[None])
    run_siril(wd, f'requires 1.2.0\nload Ha_raw\n{o.dn}\nsave Ha_dn\nload OIII_raw\n{o.dn}\nsave OIII_dn\n')
    Hsl = read_fits(f'{wd}/Ha_dn.fit')[0]; Osl = read_fits(f'{wd}/OIII_dn.fit')[0]
    if o.keep: write_fits(f'{steps}/Step2_Ha_starless_linear.fit', Hsl[None]); write_fits(f'{steps}/Step2_OIII_starless_linear.fit', Osl[None])

    print('[3] unmix OIII (k=%.2f), blur, gate' % o.k)
    Ou = blur(np.clip(Osl - o.k*Hsl, 0, None), o.o_sigma)
    print('[4] stretch + SHO colour mixing')
    Hsm = blur(Hsl, o.ha_sigma) if o.ha_sigma > 0 else Hsl
    Hs = norm(Hsm, o.ha_a, o.ha_hi, floor_sd=o.floor_sd); Os = norm(Ou, o.o_a, o.o_hi, floor_sd=o.floor_sd)
    gate = np.clip(blur(Hs, 8)/o.oiii_gate, 0, 1); Os = Os*gate
    if o.palette == 'hubble_ramp':
        # Colour ramp driven by the Ha/OIII balance t (0 = pure Ha, 1 = pure OIII): gold -> green-teal -> electric cyan -> electric blue -> blue.
        # Brightness comes from the combined signal, so structure survives and the sky stays neutral.
        t = blur(Os/(Os + o.ramp_ha*Hs + 1e-3), 2.0)
        I = np.clip(0.8*Hs + 1.0*Os, 0, 1)**o.ramp_gamma
        m = I > 0.15; lo, hi = np.percentile(t[m], [3, 97]); t = np.clip((t - lo)/(hi - lo), 0, 1)       # use the nebula's own Ha/OIII range
        print('    ramp t range', round(float(lo), 3), round(float(hi), 3))
        stops_t = np.array([0.00, 0.30, 0.52, 0.76, 1.00])
        stops_c = np.array([[1.00, 0.62, 0.18],      # gold
                            [0.55, 0.80, 0.50],      # green-teal rim
                            [0.15, 0.88, 0.92],      # electric cyan
                            [0.15, 0.55, 1.00],      # electric blue
                            [0.10, 0.28, 0.90]])     # deep blue
        col = np.stack([np.interp(t, stops_t, stops_c[:, k]) for k in range(3)])
        neb = col*I[None]
        L = (0.3*neb[0] + 0.55*neb[1] + 0.15*neb[2]); k = np.clip((I - o.chroma_floor/2)/o.chroma_floor, 0, 1)   # neutral sky
        neb = np.clip(L[None] + k[None]*(neb - L[None]), 0, 1)
        R, G, B = neb
    elif o.palette == 'hubble_blue':
        Hg = o.gold*Hs; Ob = np.clip((o.core_blue*Os)**0.85, 0, 1)
        R = np.clip(Hg*(1 - 0.95*Ob), 0, 1)
        G = np.clip(o.g_gold*Hg*(1 - 0.8*Ob) + o.core_g*Ob, 0, 1)
        B = np.clip(Ob + 0.03*Hg*(1 - Ob), 0, 1)
        R, G, B = [np.clip(c*o.lift, 0, 1) for c in (R, G, B)]
    elif o.palette == 'hubble':
        Hg = o.gold*Hs; Ob = np.clip(o.blue*Os, 0, 1)
        R = np.clip(Hg*(1 - 0.6*Ob), 0, 1)
        G = np.clip(o.g_gold*Hg*(1 - 0.5*Ob) + 0.55*Ob, 0, 1)
        B = np.clip(Ob + 0.04*Hg*(1 - Ob), 0, 1)
        if o.desat > 0:
            Lg = 0.3*R + 0.55*G + 0.15*B; R, G, B = [Lg + (1 - o.desat)*(c - Lg) for c in (R, G, B)]
            R, G, B = [np.clip(c*o.lift, 0, 1) for c in (R, G, B)]
    else:
        R = np.clip(Hs*(1 - o.red_kill*Os), 0, 1)
        G = np.clip(o.g_ha*Hs*(1 - 0.35*Os) + o.g_oiii*Os + o.teal*Hs*Os*(1 - Os), 0, 1)
        B = np.clip(Os*1.05 + o.b_ha*Hs*(1 - Os), 0, 1)
    neb = np.stack([R, G, B])
    if o.blob_r > 0:       # StarNet leaves a soft halo disc at the brightest stars: cap it to the ring around it
        Ls = stars.max(0); yy, xx = np.mgrid[0:Ls.shape[0], 0:Ls.shape[1]]
        flux = blur(Ls, 6); cand = np.argwhere((Ls > 0.3) & (Ls == _maxfilt(Ls, 15)))
        pk = cand[np.argsort(-flux[cand[:, 0], cand[:, 1]])][:o.blob_n]          # candidates, brightest first
        taken = []; nb = 0
        for (py, pw) in pk:
            if any((py-a)**2 + (pw-b)**2 < (0.6*o.blob_r)**2 for a, b in taken): continue
            if py < 70 or pw < 70 or py > Ls.shape[0]-70 or pw > Ls.shape[1]-70: continue
            r = o.blob_r; y0, y1, x0, x1 = max(py-int(1.6*r), 0), py+int(1.6*r)+1, max(pw-int(1.6*r), 0), pw+int(1.6*r)+1
            d = np.hypot(yy[y0:y1, x0:x1]-py, xx[y0:y1, x0:x1]-pw); ring = (d > 1.1*r) & (d < 1.5*r)
            if ring.sum() < 50: continue
            inner = d < 0.7*r
            if max(neb[c, y0:y1, x0:x1][ring].mean() for c in range(3)) > 0.12: continue          # only blobs sitting in dark sky
            if max(neb[c, y0:y1, x0:x1][inner].mean() - neb[c, y0:y1, x0:x1][ring].mean() for c in range(3)) < 0.10: continue
            w = np.clip((1.1*r - d)/(0.35*r), 0, 1)               # 1 inside, feathered to 0 at 1.1 r
            for c in range(3):
                cap = np.median(neb[c, y0:y1, x0:x1][ring]); sub = neb[c, y0:y1, x0:x1]
                neb[c, y0:y1, x0:x1] = np.where(sub > cap, sub*(1 - w) + cap*w, sub)
            taken.append((py, pw)); nb += 1
        print('    halo blobs capped at %d bright stars' % nb)
    if o.blob_r > 0:       # second pass: any compact bright blob (< ~80 px) left in dark sky, e.g. StarNet leftovers at the frame edge
        sm = neb.max(0)[::4, ::4]; er = -_maxfilt(-sm, 10); op = _maxfilt(er, 10)
        bm = ((sm - op) > 0.12) & (blur(sm, 20) < 0.06)
        if bm.any():
            bm = _maxfilt(bm.astype(np.float32), 4) > 0; w4 = np.kron(bm.astype(np.float32), np.ones((4, 4), np.float32))
            w4 = _fit(w4, neb.shape[1], neb.shape[2]); w4 = np.clip(blur(w4, 3)*1.5, 0, 1)
            for c in range(3):
                oc = np.kron(_maxfilt(-_maxfilt(-neb[c][::4, ::4], 10), 10), np.ones((4, 4), np.float32))
                oc = _fit(oc, neb.shape[1], neb.shape[2])
                neb[c] = neb[c]*(1-w4) + np.minimum(neb[c], oc)*w4
            print('    sky blobs removed: %d px (quarter-res)' % int(bm.sum()))
    if o.sharpen > 0:      # gentle unsharp on luminance, gated so it never lifts noise in the sky
        L = (0.3*R + 0.55*G + 0.15*B); Lsh = L + o.sharpen*(L - blur(L, 2.0))*np.clip(L/0.15, 0, 1)
        ratio = np.where(L > 1e-4, np.clip(Lsh, 0, 1)/np.maximum(L, 1e-4), 1.0); neb = np.clip(neb*ratio[None], 0, 1)
    # Main handoff = STRETCH-READY (linear-style) file. A file that is already stretched with a black, noiseless sky gets
    # stretched a second time by any auto-stretch viewer / Astro Wizard and burns out. Inverse of a common arcsinh
    # stretch (same for R,G,B so colour ratios survive a linked stretch), scaled to DWARF-like levels, sky 0.005, light dither.
    A = 30.0; rng = np.random.default_rng(1)
    lin = np.clip(0.005 + 0.12*np.sinh(neb*np.arcsinh(A))/A + rng.normal(0, o.grain, neb.shape), 0, 1).astype(np.float32)
    write_fits(f'{o.out}/{o.name}_{o.palette.upper()}_starless.fit', lin)
    Image.fromarray((neb.transpose(1, 2, 0)*255).astype(np.uint8)).save(f'{o.out}/{o.name}_{o.palette.upper()}_starless_preview.jpg', quality=92)
    prev = np.clip(1 - (1 - neb)*(1 - stars), 0, 1)       # preview only, not a deliverable
    Image.fromarray((prev.transpose(1, 2, 0)*255).astype(np.uint8)).save(f'{o.out}/{o.name}_preview_with_stars.jpg', quality=90)
    print('[5] done: nebula min %.3f max %.3f nan %d' % (neb.min(), neb.max(), int(np.isnan(neb).sum())))
    if not o.keep: shutil.rmtree(wd, ignore_errors=True)

if __name__ == '__main__':
    main()

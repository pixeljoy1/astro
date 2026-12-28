#!/usr/bin/env python3
"""Invert the m45_stretch.py luminance asinh stretch (colour ratios kept) so Astro Wizard gets a stretch-ready linear-style FITS that carries the finished look.
Usage: m45_unstretch.py in.fit out.fit [--a 7 --sky 0.035 --ped 0.003]"""
import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import numpy as np
from make_sho import read_fits, write_fits
a_=read_fits(sys.argv[1]); o=dict(zip(sys.argv[3::2],sys.argv[4::2])); g=lambda k,d: float(o.get(k,d))
A,sky,ped=g('--a',7),g('--sky',0.035),g('--ped',0.003)
L=np.maximum(a_.mean(0),1e-6); y=np.clip((L-sky)/(1-sky),0,1); Ll=np.sinh(y*np.arcsinh(A))/A
out=np.clip(a_*(Ll/L)[None],0,1)*g('--scale',0.12)+ped
rng=np.random.default_rng(7); out=np.clip(out+rng.normal(0,g('--noise',0.0004),out.shape[1:])[None]*np.clip(1-3*(out.mean(0)-ped),0,1)[None],0,1)   # tiny sky grain so autostretch has a non-zero noise estimate (flat 0.003 floor made it blow out)
write_fits(sys.argv[2],out.astype('float32'))
print('sky',[round(float(np.median(out[c][100:500,100:700])),4) for c in range(3)],'max',round(float(out.max()),3))

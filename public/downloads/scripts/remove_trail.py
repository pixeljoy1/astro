#!/usr/bin/env python3
"""Remove a straight satellite/plane trail from a LINEAR FITS (per channel): sky on each side of the trail is interpolated across it, only the trail's own excess is removed (capped per segment so stars sitting on the trail keep their cores).
Usage: remove_trail.py in.fit out.fit --m SLOPE --c INTERCEPT [--y0 100 --y1 1110] [--hw 5] [--cap 1.4]   line: x = m*y + c (top-down pixel coords)"""
import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import numpy as np
from make_sho import read_fits, write_fits, _maxfilt
a=read_fits(sys.argv[1]); o=dict(zip(sys.argv[3::2],sys.argv[4::2])); g=lambda k,d: float(o.get(k,d))
m,c,y0,y1,hw,capk=g('--m',0),g('--c',0),g('--y0',0),g('--y1',1e9),g('--hw',5),g('--cap',1.4)
C,H,W=a.shape; yy,xx=np.mgrid[0:H,0:W]; nrm=np.hypot(1,m)
d=(xx-(m*yy+c))/nrm; s=(yy+m*xx*0)  # along-line coordinate ~ y (line is steep)
seg=30; centers=np.arange(max(int(y0),0)+seg//2,min(int(y1),H),seg)
# follow the trail's own centre line: per segment, offset (px) of the brightest perpendicular bin of the high-passed luminance
Lm_=a.mean(0); from_blur=None
offs=[]
for cy in centers:
    sel=(yy>=cy-seg//2)&(yy<cy+seg//2)&(abs(d)<12); pr=[]
    for oo in np.arange(-8,8.5,0.5):
        b=sel&(abs(d-oo)<0.75); pr.append(np.median(Lm_[b]) if b.sum()>8 else np.nan)
    pr=np.array(pr); base=np.nanmedian(np.r_[pr[:4],pr[-4:]]); k=np.nanargmax(pr-base); offs.append(np.arange(-8,8.5,0.5)[k])
offs=np.array(offs); offs=np.interp(np.arange(len(offs)),np.arange(len(offs))[abs(offs-np.median(offs))<5],offs[abs(offs-np.median(offs))<5])
offs=np.convolve(np.pad(offs,2,mode='edge'),np.ones(5)/5,mode='valid')
d=d-np.interp(yy,centers,offs)
ref=hw+5; band=(abs(d)<hw+1)&(yy>=y0)&(yy<=y1); out=a.copy()
for ch in range(C):
    im=a[ch]; Lm,Rm,Am=[],[],[]
    for cy in centers:
        sel=(yy>=cy-seg//2)&(yy<cy+seg//2)
        left=sel&(d>-ref-3)&(d<-ref+3); right=sel&(d>ref-3)&(d<ref+3); mid=sel&(abs(d)<2.5)
        l=np.median(im[left]) if left.sum()>10 else np.nan; r=np.median(im[right]) if right.sum()>10 else np.nan
        Lm.append(l); Rm.append(r); Am.append(np.median(im[mid])-0.5*(l+r) if mid.sum()>5 else np.nan)
    Lm,Rm,Am=[np.array(v) for v in (Lm,Rm,Am)]; ok=~(np.isnan(Lm)|np.isnan(Rm)|np.isnan(Am))
    Li=np.interp(yy[band],centers[ok],Lm[ok]); Ri=np.interp(yy[band],centers[ok],Rm[ok]); Am_ok=np.maximum(Am[ok],0); Am_ok=np.minimum(Am_ok,1.5*np.median(Am_ok))   # a star on the trail must not inflate the trail amplitude
    Ai=np.interp(yy[band],centers[ok],Am_ok)
    t=np.clip((d[band]+ref)/(2*ref),0,1); bgv=Li*(1-t)+Ri*t
    exc=np.clip(im[band]-bgv,0,None); corr=np.minimum(exc,capk*Ai*np.exp(-0.5*(d[band]/ (hw*0.6))**2)+0.0)   # trail-shaped cap, stars on the trail keep what exceeds it
    prot=(_maxfilt((a.max(0)>g('--protect',0.6)).astype(np.float32),7)>0)[band]   # bright / saturated stars on the trail are left exactly as they are
    out[ch][band]=im[band]-np.where(prot,0,corr)
write_fits(sys.argv[2],out.astype('float32')); print('trail removed: band px',int(band.sum()),'max correction',float((a-out).max()))

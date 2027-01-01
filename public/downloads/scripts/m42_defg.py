#!/usr/bin/env python3
"""M42: remove the building/haze intruding along the bottom edge. Only a feathered bottom zone changes; everything above stays bit-identical.
Sky colour = smooth fit to clean sky; grain = borrowed from a clean sky patch; glows of the two bright stars rebuilt from their own upper halves.
Usage: m42_defg.py outdir [--src stack.fits]   (--src takes the stars off with StarNet2 and saves a.npy and sl.npy in the current folder)"""
import sys,os
import numpy as np; from PIL import Image, ImageDraw, ImageFilter
def gaussian_filter(x,sig):                      # separable, reflect edges (no scipy here)
    x=np.asarray(x,np.float32); sig=(sig,)*x.ndim if np.isscalar(sig) else sig
    for ax,sg in enumerate(sig):
        if not sg: continue
        r=int(4*sg)+1; k=np.exp(-0.5*(np.arange(-r,r+1)/sg)**2); k/=k.sum()
        v=np.moveaxis(x,ax,-1); n=v.shape[-1]
        p=np.pad(v,[(0,0)]*(v.ndim-1)+[(r,r)],mode='reflect'); L=n+4*r+1
        out=np.empty(v.shape,np.float32)
        for i in range(0,p.reshape(-1,n+2*r).shape[0],256):
            chunk=p.reshape(-1,n+2*r)[i:i+256]
            out.reshape(-1,n)[i:i+256]=np.fft.irfft(np.fft.rfft(chunk,L)*np.fft.rfft(k,L),L)[:,2*r:2*r+n]
        x=np.moveaxis(out,-1,ax)
    return np.ascontiguousarray(x)
from make_sho import read_fits, write_fits, starnet
OUT=sys.argv[1]; os.makedirs(OUT,exist_ok=True)
if '--src' in sys.argv and not os.path.exists('sl.npy'):
    r_=np.clip(read_fits(sys.argv[sys.argv.index('--src')+1])[:, ::-1],0,1).astype('float32')
    s_=np.minimum(np.clip(starnet(r_[:, ::-1],'m',os.getcwd()),0,1)[:, ::-1],r_).astype('float32'); np.save('a.npy',r_); np.save('sl.npy',s_)
a=np.load('a.npy'); sl=np.load('sl.npy'); C,H,W=a.shape
yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
# ---- zone to replace (top edge of the intrusion, file/Astro Wizard orientation)
edge=[(0,2085),(500,2045),(760,1880),(930,1740),(1040,1630),(1270,1630),(1400,1780),(1520,1930),(1800,1950),(2100,1900),(2350,1860),(2700,1820),(3815,1800)]
m=Image.new('L',(W,H),0); ImageDraw.Draw(m).polygon(edge+[(W,H),(0,H)],fill=255)
M=np.clip(gaussian_filter(np.asarray(m,np.float32)/255,55)*1.12,0,1)
# ---- clean sky fit
s=8; X=(xx[::s,::s]/W-0.5); Y=(yy[::s,::s]/H-0.5)
A=np.stack([np.ones_like(X),X,Y,X*X,X*Y,Y*Y],-1)
base=((np.hypot((xx-2050)/850,(yy-1150)/900)>1)&(np.hypot((xx-2000)/520,(yy-380)/520)>1)&(xx>150)&(yy<1750))[::s,::s]
sky=np.empty_like(sl)
Af=[np.ones_like(xx),xx/W-0.5,yy/H-0.5]; 
for c in range(C):
    v=sl[c,::s,::s]; k=base.copy()
    for _ in range(6):
        co=np.linalg.lstsq(A[k],v[k],rcond=None)[0]; r=v-A@co; sd=1.4826*np.median(np.abs(r[k]-np.median(r[k])))
        k=base&(r<1.5*sd)&(r>-3*sd)
    x_,y_=Af[1],np.minimum(Af[2],0.33)             # do not extrapolate the curve into the corners
    sky[c]=co[0]+co[1]*x_+co[2]*y_+co[3]*x_*x_+co[4]*x_*y_+co[5]*y_*y_
    print('sky',c,round(float(np.median(sky[c][M>0.5])),4))
# ---- real glows: radial profile measured on the clean upper half of each bright star
def glow(cx,cy,R):
    r=np.hypot(xx-cx,yy-cy); up=(yy<cy)&(r<R)
    out=np.zeros_like(sl); bins=(r[up]/4).astype(int); n=int(R/4)+1
    for c in range(C):
        d=sl[c][up]-sky[c][up]
        prof=np.array([np.percentile(d[bins==i],35) if (bins==i).any() else 0 for i in range(n)])
        prof=np.minimum.accumulate(np.clip(gaussian_filter(prof,1.5)-0,0,1))
        prof=np.clip(prof-prof[-1],0,1)
        out[c]=np.interp(r,np.arange(n)*4+2,prof,right=0)
    return out
g=np.maximum(glow(1848,1803,230),glow(1975,1935,130))
# ---- grain from clean sky, mirrored tiles
patch=sl[:,850:1300,150:850]; grain=patch-gaussian_filter(patch,(0,6,6))
tile=np.concatenate([grain,grain[:,::-1]],1); tile=np.concatenate([tile,tile[:,:,::-1]],2)
ny,nx=H//tile.shape[1]+1,W//tile.shape[2]+1
tile=np.tile(tile,(1,ny,nx))[:,:H,:W]
fill=np.clip(sky+g+tile,0,1)
# ---- stars: in the zone keep only real stars, not the speckle on the building
stars=np.clip(1-(1-a)/np.clip(1-sl,1e-3,1),0,1)
raw_stars=stars
faint=np.clip((stars-0.025)/0.075,0,1)
stars=np.where(M>0.02,stars*(1-M*(1-faint*faint*(3-2*faint))),stars)   # drop the haze pedestal around stars in the zone
pk=gaussian_filter(stars.max(0),1.2)
keep=gaussian_filter((pk>0.09).astype(np.float32),2.5); keep=np.clip(keep*4,0,1)
floor=np.where(yy>H-14,0,1)                               # the last rows are building all the way
stars2=stars*(1-M*(1-keep*floor))
new_sl=sl*(1-M)+fill*M
rebuilt=1-(1-fill)*(1-stars*keep*floor)
final=a*(1-M)+rebuilt*M
new_st=np.clip(1-(1-final)/np.clip(1-new_sl,1e-3,1),0,1)
print('outside zone unchanged:',float(np.abs(final-a)[:,M==0].max()),'zone share',round(float((M>0.5).mean()),3))
for n,x in (('FINAL',final),('STARLESS',new_sl),('STARS',new_st)):
    write_fits(OUT+'/M42_%s.fit'%n,np.ascontiguousarray(x[:, ::-1].astype('float32')))
j=Image.fromarray((np.clip(final,0,1).transpose(1,2,0)*255+0.5).astype('uint8'))
j.save(OUT+'/M42_FINAL.jpg',quality=97,subsampling=0)
j.resize((1908,1070),Image.LANCZOS).save('clean_view.jpg',quality=93)
b=Image.fromarray((np.clip((final-0.05)*3.2,0,1).transpose(1,2,0)*255).astype('uint8'))
b.crop((0,1400,3816,2140)).resize((1908,370)).save('clean_bot.jpg',quality=92)
open(OUT+'/README.txt','w').write('M42, DWARF direct stack 2040 s, Astro filter. Building haze removed from the bottom edge (no crop, 3816x2140).\nOnly a feathered bottom zone is rebuilt: fitted sky colour, grain borrowed from clean sky, star glows mirrored from their upper halves.\nThe sky inside that zone is reconstructed, not recorded. FINAL = Screen(STARLESS, STARS). Script: m42_defg.py\n')

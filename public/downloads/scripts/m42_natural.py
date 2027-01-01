#!/usr/bin/env python3
"""M42, restrained edit of the de-building handoff: neutral sky, mild black point, faint wisps eased, the stack's own colour.
No local contrast, no sharpening, nothing painted. Turned 180 deg.  Usage: m42_natural.py cleandir outdir viewdir"""
import sys,os
import numpy as np; from PIL import Image
from make_sho import read_fits, write_fits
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
IN,OUT,V=sys.argv[1:4]; os.makedirs(OUT,exist_ok=True)
sl=np.array(read_fits(IN+'/M42_STARLESS.fit'),np.float32)[:, ::-1]
st=np.array(read_fits(IN+'/M42_STARS.fit'),np.float32)[:, ::-1]
C,H,W=sl.shape; yy,xx=np.mgrid[0:H,0:W].astype(np.float32); clip=lambda x:np.clip(x,0,1)
def smooth(e0,e1,x): t=clip((x-e0)/(e1-e0)); return t*t*(3-2*t)
# ---- halo discs round the two spike stars in the rebuilt zone (spikes are thin, so they survive)
for cx,cy in ((1195,1800),(1465,1985)):
    y0,y1,x0,x1=cy-110,min(cy+110,H),cx-110,cx+110
    w=st[:,y0:y1,x0:x1]; Y0=w.mean(0); iy,ix=np.unravel_index(np.argmax(gaussian_filter(Y0[70:150,70:150],2)),(80,80)); sx,sy=x0+70+ix,y0+70+iy
    r=np.hypot(xx[y0:y1,x0:x1]-sx,yy[y0:y1,x0:x1]-sy); b=(r/3).astype(int)
    for c in range(3):
        prof=np.array([np.percentile(w[c][b==i],40) if (b==i).any() else 0 for i in range(40)])
        prof=gaussian_filter(prof,1.0)
        w[c]=clip(w[c]-np.interp(r,np.arange(40)*3+1.5,prof,right=0)*smooth(8,20,r))
# stacking edges (left columns, top rows)
sl[:,:56]+=(sl[:,56:112][:,::-1]-sl[:,:56])*smooth(0,24,56-yy[:56])[None]
for c in range(3):
    col=gaussian_filter(np.median(sl[c,::4,:420],axis=0),4)
    sl[c,:,:420]+=((np.median(col[300:420])-col)*smooth(0,1,(330-np.arange(420))/120))[None,:]
st*=(smooth(70,140,xx)*smooth(22,60,yy))[None]
sky0=np.array([np.median(sl[c,100:1700,300:700]) for c in range(3)],np.float32)
sig=sl-sky0[:,None,None]; Ys=sig.mean(0); chroma=sig-Ys[None]
wide=gaussian_filter(Ys,10); neb=smooth(0.012,0.08,wide)          # 0 = sky, 1 = nebula
# colour: the stack\'s own, a little richer in the nebula; smoothed to nothing in the sky
cs=np.stack([gaussian_filter(chroma[c],6)*(1-neb)+chroma[c]*neb for c in range(3)])
cs*=(1.12*smooth(0.008,0.06,wide))[None]
# brightness: untouched in the nebula, thin outer wisps eased, grain in the sky softened
Y=gaussian_filter(Ys,1.6)*(1-neb)+Ys*neb
Y=Y*(0.6+0.4*smooth(0.01,0.11,wide))
base=float(sky0.mean())
neu=clip((base+Y[None]+cs-0.04)/0.96)                              # mild black point, same for all channels
s=clip(st)
fin=1-(1-neu)*(1-s)
rot=lambda x: np.ascontiguousarray(x[:, ::-1, ::-1].astype('float32'))
fin,neu,s=rot(fin),rot(neu),rot(s)
for n,x in (('FINAL',fin),('STARLESS',neu),('STARS',s)): write_fits(OUT+'/M42_%s.fit'%n,np.ascontiguousarray(x[:, ::-1]))
j=Image.fromarray((fin.transpose(1,2,0)*255+0.5).astype('uint8'))
j.save(OUT+'/M42_FINAL.jpg',quality=98,subsampling=0)
j.resize((1908,1070),Image.LANCZOS).save(V+'/nat.jpg',quality=94)
open(OUT+'/README.txt','w').write('M42 restrained edit, 3816 x 2140, turned 180 deg. Neutral sky, mild black point, thin wisps eased, own colour +12%. FINAL = Screen(STARLESS, STARS).\nThe strip where the building was is reconstructed sky. Script: m42_natural.py\n')
a=np.asarray(j,np.float32)
for x,y in ((500,600),(3300,1500),(3000,300),(900,1800)): print('sky',np.median(a[y-120:y+120,x-120:x+120].reshape(-1,3),0).tolist())

#!/usr/bin/env python3
"""Finish pass on a starless + stars pair: noise-thresholded multi-scale detail (nebula only), darker sky, lifted nebulosity,
Lanczos/bicubic enlargement to 8000 px, 16-bit FITS + JPEG. No denoise, no grain, no AI upscaling.
Usage: horse_finish.py starless.fit stars.fit outdir [--key value]"""
import sys,os
import numpy as np
from PIL import Image
from make_sho import read_fits
slf,stf,O=sys.argv[1:4]; os.makedirs(O,exist_ok=True)
o=dict(zip(sys.argv[4::2],sys.argv[5::2])); g=lambda k,d: float(o.get(k,d))
load=lambda p: np.ascontiguousarray(read_fits(p)[:, ::-1])       # file row order
a=load(slf); s=load(stf); _,H,W=a.shape
a[:, :14]=a[:, 14:28][:, ::-1]      # resampling debris along the top rows of the nebula layer: mirror from just inside
def conv(x,step):     # a-trous B3 spline
    k=(1/16,4/16,6/16,4/16,1/16); p=2*step
    q=np.pad(x,((0,0),(p,p)),mode='reflect'); x=sum(w*q[:,i*step:i*step+W] for i,w in enumerate(k)).astype('float32')
    q=np.pad(x,((p,p),(0,0)),mode='reflect'); return sum(w*q[i*step:i*step+H] for i,w in enumerate(k)).astype('float32')
def resize(x,size,f): return np.asarray(Image.fromarray(x).resize(size,f))
def wide(x,r): return resize(resize(x,(W//r,H//r),Image.BOX),(W,H),Image.BICUBIC)
Y=(0.3*a[0]+0.5*a[1]+0.2*a[2]).astype('float32')
m=np.clip((wide(Y,16)-g('--m0',0.085))/g('--m1',0.14),0,1); m=(m*m*(3-2*m)).astype('float32')      # where there is nebula
starm=np.clip(wide((s.max(0)>0.35).astype('float32'),8)*3,0,1)                                      # keep boost away from stars (no dark rings)
sky=m<0.05
planes=[]; c=Y
for j in range(6):
    n=conv(c,2**j); planes.append(c-n); c=n
gains=[g('--g0',0.0),g('--g1',0.40),g('--g2',1.15),g('--g3',1.0),g('--g4',0.5),g('--g5',0.2)]
boost=np.zeros_like(Y)
for d,k in zip(planes,gains):
    sig=1.4826*np.median(np.abs(d[sky]))
    boost+=k*np.sign(d)*np.maximum(np.abs(d)-g('--th',3.0)*sig,0)          # only what stands above the sky noise gets amplified
mb=np.clip((wide(Y,16)-0.12)/0.22,0,1).astype('float32'); mb=mb*mb*(3-2*mb)                      # full boost only where signal is strong
boost=np.clip(boost,-0.09,0.09)*(0.15+0.85*mb)*m*(1-0.85*starm)
Y2=np.clip(Y+boost,0.001,1)
# lift the mid-tone nebulosity; shoulder keeps highlights from clipping
lift=g('--lift',0.15)*m*Y2*np.clip(1-Y2/0.66,0,1)
Y3=np.clip(Y2+lift,0.001,1)
out=a*(Y3/np.maximum(Y,0.004))[None]
lum=(0.3*out[0]+0.5*out[1]+0.2*out[2])[None]
out=lum+(out-lum)*(1+g('--sat',0.02)*m)[None]
# darker sky: subtract a pedestal where there is no nebula, easing out into it; never reaches zero
ped=np.array([g('--pr',0.048),g('--pg',0.036),g('--pb',0.044)],'float32')[:,None,None]*((1-m)**1.5)[None]
out=np.clip((out-ped)/(1-ped),0.012,0.985).astype('float32')
TW=int(g('--width',8000)); TH=int(round(H*TW/W))
big=np.stack([np.clip(resize(out[i],(TW,TH),Image.LANCZOS),0,1) for i in range(3)]).astype('float32')
st=np.clip(s,0,1)**g('--sg',1.10)                                                                   # slightly tighter star skirts
sbig=np.stack([np.clip(resize(st[i].astype('float32'),(TW,TH),Image.BICUBIC),0,1) for i in range(3)]).astype('float32')
fin=1-(1-big)*(1-sbig)
def save16(p,x):
    cards=['SIMPLE  =                    T','BITPIX  =                   16','NAXIS   =                    3',
           'NAXIS1  = %20d'%x.shape[2],'NAXIS2  = %20d'%x.shape[1],'NAXIS3  =                    3','BZERO   =                32768','BSCALE  =                    1','END']
    h=''.join(c.ljust(80) for c in cards); h+=' '*((2880-len(h)%2880)%2880)
    d=(np.clip(x,0,1)*65535+0.5).astype(np.int32)-32768; d=d.astype('>i2').tobytes(); d+=b'\0'*((2880-len(d)%2880)%2880)
    open(p,'wb').write(h.encode()+d)
save16(O+'/IC434_STARLESS_8000.fit',big); save16(O+'/IC434_STARS_8000.fit',sbig); save16(O+'/IC434_FINAL_8000.fit',fin)
im=Image.fromarray((fin.transpose(1,2,0)*255+0.5).astype('uint8'))
im.save(O+'/IC434_FINAL_8000.jpg',quality=95,subsampling=0)
im.transpose(Image.ROTATE_90).save(O+'/IC434_FINAL_8000_rotated.jpg',quality=95,subsampling=0)
print('size',TW,TH,'sky median',np.round([np.median(out[i][sky]) for i in range(3)],4),'min',round(float(out.min()),4))

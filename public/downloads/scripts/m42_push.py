#!/usr/bin/env python3
"""M42: push the INNER detail and colour toward the reference. Detail comes only from the stack's own pixels;
nothing is painted inside, stars and dust amount unchanged. --push is cumulative percent (10, 15, 20 ...).
Usage: m42_push.py basedir outdir viewdir --push 10"""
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
IN,OUT,V=sys.argv[1:4]; P=float(sys.argv[sys.argv.index('--push')+1])/100; os.makedirs(OUT,exist_ok=True)
sl=np.array(read_fits(IN+'/M42_STARLESS.fit'),np.float32)[:, ::-1]
st=np.array(read_fits(IN+'/M42_STARS.fit'),np.float32)[:, ::-1]
C,H,W=sl.shape; clip=lambda x:np.clip(x,0,1)
def smooth(e0,e1,x): t=clip((x-e0)/(e1-e0)); return t*t*(3-2*t)
Y=sl.mean(0); gate=smooth(0.11,0.24,gaussian_filter(Y,8))           # the nebula only; sky and dust are left alone
g1=gaussian_filter(Y,1.4); g2=gaussian_filter(Y,5); g3=gaussian_filter(Y,18); g4=gaussian_filter(Y,48)
core=lambda d,t: np.sign(d)*np.maximum(np.abs(d)-t,0)             # ignore anything as small as the grain
d=(core(Y-g1,0.004)*(P*9)+core(g1-g2,0.003)*(P*11)+(g2-g3)*(P*7)+(g3-g4)*(P*2.5))
d=np.clip(d,-0.09,0.09)*gate
hi=smooth(0.72,0.95,Y)
Yn=Y+d*(1-0.7*hi*(d>0))
Yn=Yn+P*0.55*gate*(Yn-0.12).clip(0)*(1-Yn).clip(0)                    # a little more light inside
Yn=Yn-P*0.45*hi*(Y-0.72).clip(0)                                      # hold the white core
chroma=sl-Y[None]
rat=chroma/(Y[None]+0.02)
red=gaussian_filter(rat[0]-rat[2],3)
rose=clip(red*3)*gate; azure=clip(-red*3)*gate
push=(rose[None]*np.array([0.55,-0.35,-0.05],np.float32)[:,None,None]+azure[None]*np.array([-0.35,0.0,0.55],np.float32)[:,None,None])
ratn=rat*(1+P*3.2*gate)[None]+push*P
ratn-=(ratn.mean(0)-rat.mean(0))[None]
new=clip(Yn[None]+ratn*(Yn[None]+0.02))
new=np.where(gate[None]>0,new,sl).astype('float32')
s=clip(st); fin=1-(1-new)*(1-s)
for n,x in (('FINAL',fin),('STARLESS',new),('STARS',s)): write_fits(OUT+'/M42_%s.fit'%n,np.ascontiguousarray(x[:, ::-1].astype('float32')))
j=Image.fromarray((fin.transpose(1,2,0)*255+0.5).astype('uint8'))
j.save(OUT+'/M42_FINAL.jpg',quality=98,subsampling=0)
j.resize((1908,1070),Image.LANCZOS).save(V+'/push.jpg',quality=94)
b=Image.open(IN+'/M42_FINAL.jpg').crop((1250,450,2450,1450)); a=j.crop((1250,450,2450,1450))
c=Image.new('RGB',(2412,1000),(255,255,255)); c.paste(b,(0,0)); c.paste(a,(1212,0)); c.save(V+'/cmp.jpg',quality=95)
open(OUT+'/README.txt','w').write('M42 with inner detail and colour pushed %d percent. Detail is from the stack pixels only. FINAL = Screen(STARLESS, STARS). Script: m42_push.py --push N\n'%round(P*100))
print('fits-jpg',round(float(np.abs(np.asarray(j,np.float32).transpose(2,0,1)/255-fin).mean()),4))

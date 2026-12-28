#!/usr/bin/env python3
"""Stretch the (already display-stretched) cleaned DWARF M45 to bring out the reflection-nebula swirls without injecting noise.
StarNet2 separates stars first; starless gets strong denoise THEN the stretch; stars are added back unchanged (Screen).
Usage: m45_stretch.py cleaned.fit workdir [--a 12 --sky 0.05 --dn 1.0 --smooth 2.0 --clarity 0.0]"""
import sys,os; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import numpy as np
from PIL import Image
from make_sho import read_fits, write_fits, run_siril, starnet, blur, _maxfilt
src,W=sys.argv[1:3]; o=dict(zip(sys.argv[3::2],sys.argv[4::2])); g=lambda k,d: float(o.get(k,d)); os.makedirs(W,exist_ok=True)
a=np.clip(read_fits(src),0,1); C,H,Wd=a.shape
sl=np.clip(starnet(a,'m45',W),0,1); sl=np.minimum(sl,a).astype('float32'); stars=np.clip(a-sl,0,None)
fr=int(g('--fill',5))
if fr>0:   # grey closing fills the dark pinholes StarNet leaves
    for c in range(3): sl[c]=np.maximum(sl[c],-_maxfilt(-_maxfilt(sl[c],fr),fr))
write_fits(W+'/starless.fit',sl); write_fits(W+'/stars.fit',stars.astype('float32'))
# strong denoise of the nebula only, BEFORE any lift (so the stretch has no noise to amplify)
run_siril(W,f'requires 1.2.0\nload starless\ndenoise -mod={g("--dn",1.0)}\nsave sl_dn\n'); n=np.clip(read_fits(W+'/sl_dn.fit'),0,1)
sm=g('--smooth',2.0)
if sm>0:   # edge-aware: smooth colour hard, luminance lightly, keep the swirl structure
    L=n.mean(0); Ls=blur(L,sm); w=np.exp(-((L-Ls)/0.02)**2); Lo=Ls*w+L*(1-w)
    n=np.stack([Lo+blur(n[c]-L,6.0) for c in range(3)])
p=np.array([float(np.median(n[c,100:500,100:700])) for c in range(3)])[:,None,None]; bp=p+g('--bp',0.0)*np.array([float(1.4826*np.median(abs(n[c,100:500,100:700]-np.median(n[c,100:500,100:700])))) for c in range(3)])[:,None,None]; xk=n-bp; kn=g('--knee',0.0)*np.array([float(1.4826*np.median(abs(n[c,100:500,100:700]-np.median(n[c,100:500,100:700])))) for c in range(3)])[:,None,None]; z=(0.5*(xk+np.sqrt(xk**2+kn**2)) if g('--knee',0.0)>0 else np.clip(xk,0,None))/(1-bp)   # soft knee instead of a hard clip: no patchy cut-off edge   # per-channel sky level + black point (sigma units)
aa=g('--a',12); Lz=np.maximum(z.mean(0),1e-6); Ls=np.arcsinh(aa*Lz)/np.arcsinh(aa)   # luminance stretch, colour ratios kept
z=np.clip(z*(Ls/Lz)[None],0,1); sat=g('--sat',1.0); Lm=z.mean(0); z=np.clip(Lm+(z-Lm)*sat,0,1)
cl=g('--clarity',0.0)
if cl>0: Lz=z.mean(0); z=np.clip(z*(1+cl*(Lz-blur(Lz,12.0))/np.maximum(Lz,0.02))[None],0,1)
z[1]=np.clip(z[1]*g('--cyan',1.0),0,1)   # more green = sky-cyan blue instead of electric blue
sky=g('--sky',0.05); neb=np.clip(z*(1-sky)+sky,0,1)
eb=g('--edge',0.0)
if eb>0:   # outer, faint cloud: extra smoothing that fades out toward the bright core (kills blotchy edges)
    Ln=neb.mean(0); wgt=np.clip(1-(Ln-sky)/g('--edge-th',0.12),0,1)**1.5
    nb=np.stack([blur(neb[c],eb) for c in range(3)]); neb=neb*(1-wgt)[None]+nb*wgt[None]
write_fits(W+'/neb_stretched.fit',neb.astype('float32'))
fin=1-(1-neb)*(1-np.clip(stars,0,1)); write_fits(W+'/final.fit',fin.astype('float32'))
Image.fromarray((np.transpose(np.clip(fin,0,1),(1,2,0))*255+0.5).astype('uint8')).save(W+'/final.jpg',quality=95)
sk=lambda x: [round(float(1.4826*np.median(abs(x[c][100:500,100:700]-np.median(x[c][100:500,100:700]))))*1e5) for c in range(3)]
print('sky noise x1e-5 cleaned',sk(a),'-> stretched final',sk(fin),'| sky med',[round(float(np.median(fin[c][100:500,100:700])),3) for c in range(3)])

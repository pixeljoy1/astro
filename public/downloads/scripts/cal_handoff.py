#!/usr/bin/env python3
"""NGC 1499 look (red rim -> orange -> gold ridge, soft blue on the upper-right side) for an Astro Wizard finish.
Rules: no sharpening, no clarity, no denoise, no added grain, no black-point clipping. Colour is a SMOOTH multiplier on the
Ha luminance, so it cannot create texture. The blue is artistic (this Duo-Band stack has next to no OIII).
Usage: cal_handoff.py stack.fits workdir"""
import sys,os; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import numpy as np
from PIL import Image
from make_sho import read_fits, write_fits, starnet, blur
src,W=sys.argv[1:3]; os.makedirs(W,exist_ok=True)
o=dict(zip(sys.argv[3::2],sys.argv[4::2])); g=lambda k,d: float(o.get(k,d))
a=np.clip(read_fits(src),0,1); _,H,Wd=a.shape
if os.path.exists(W+'/sl.npy'): sl=np.load(W+'/sl.npy')
else:
    sl=np.minimum(np.clip(starnet(a,'cal',W),0,1),a).astype('float32'); np.save(W+'/sl.npy',sl)
stars=np.clip((a-sl)/np.maximum(1-sl,1e-3),0,1)              # Screen inverse, so Screen(starless, stars) == original
SK=(slice(1300,2000),slice(0,900))
sky=np.array([np.median(sl[c][SK]) for c in range(3)])
L=(sl[0]-sky[0])/(1-sky[0])                                  # Ha detail, signed: sky noise kept, nothing clipped
def small(x): return np.asarray(Image.fromarray(x.astype('float32')).resize((Wd//4,H//4),Image.BOX))
def big(x): return np.asarray(Image.fromarray(x.astype('float32')).resize((Wd,H),Image.BICUBIC))
def sblur(x,s): return big(blur(small(x),s/4))                # wide smooth blur
S=np.clip(sblur(L,30),0,None); top=np.percentile(S,99.5); t=np.clip(S/top,0,1)   # smooth intensity drives the hue
# sky cleanup: only where there is no nebula, take out mid/large-scale blotches, gradient and the stacking-edge strip (fine grain stays)
st_=np.clip((t-0.05)/0.22,0,1); ws=(1-st_*st_*(3-2*st_)).astype('float32')
soft=blur(L,2.0); fm=np.clip(1-t/0.45,0,1)                    # faint outer cloud: very light smoothing, fades out before the bright body
L=L*(1-fm)+soft*fm
smooth=sblur(np.clip(L,-0.01,0.03),55)                        # empty sky: replaced by its own very smooth version (no mottle, no grain, not flat)
L=L*(1-ws)+0.6*smooth*ws
# hue ramp: deep red rim -> orange -> gold ridge (colour per unit of luminance)
kt=[0.0,0.18,0.45,0.72,0.90,1.0]
kr=[1.00,1.00,1.00,1.00,1.00,1.00]
kg=[0.20,0.24,0.40,0.52,0.66,0.76]
kb=[0.14,0.09,0.07,0.10,0.20,0.30]
col=np.stack([np.interp(t,kt,k) for k in (kr,kg,kb)])
# nebula axis from the data, then signed distance: positive = upper right
s4=np.clip(small(S)-0.25*top,0,None); yy,xx=np.mgrid[0:H//4,0:Wd//4]; w=s4/s4.sum()
mx,my=(w*xx).sum(),(w*yy).sum(); cov=np.array([[(w*(xx-mx)**2).sum(),(w*(xx-mx)*(yy-my)).sum()],[(w*(xx-mx)*(yy-my)).sum(),(w*(yy-my)**2).sum()]])
ev,vec=np.linalg.eigh(cov); u=vec[:,1]; u=u if u[0]>0 else -u; n=np.array([u[1],-u[0]])     # n points up-right
Y,X=np.mgrid[0:H,0:Wd]; dx,dy=X-mx*4,Y-my*4; d=dx*n[0]+dy*n[1]; al=dx*u[0]+dy*u[1]
side=1/(1+np.exp(-(d-g('--d0',150))/g('--dw',110)))          # soft ramp, no edge
reach=np.exp(-(np.clip(d-g('--d1',330),0,None)/g('--far',460))**2)*np.exp(-((al-g('--a0',0))/g('--al',1150))**2)
cloud=np.clip(sblur(L,70)/top,0,1)                           # real large-scale glow gives the blue some shape
wash=(side*reach*(0.75+1.2*cloud)).astype('float32')
# luminance: gentle gain, highlights roll off softly (never clips)
gain=g('--gain',1.55); Y_=L*gain
Y_=np.where(Y_>0.55,0.55+0.33*np.tanh((Y_-0.55)/0.33),Y_)
col=col*(1-ws[None])+0.55*ws[None]                             # empty sky is neutral grey, not red
neb=col*Y_[None]
fade=1-0.55*side*(1-t)                                       # where the blue lives, faint red gives way to it
neb=neb*np.where(Y_[None]>0,fade[None],1)
blue=np.array([0.004,0.135,0.200])
neb[0]*=1-g('--rk',0.45)*np.clip(wash,0,1)*(1-t)                 # red gives way in the blue region: teal-blue, not violet
neb=neb+blue[:,None,None]*wash[None]*g('--blue',1.0)*(1-0.6*t)[None]
base=np.array([g('--sr',0.055),g('--sg',0.055),g('--sb',0.055)])   # neutral dark sky
neb=np.clip(base[:,None,None]+neb,0,1).astype('float32')
write_fits(W+'/neb.fit',neb); write_fits(W+'/stars.fit',stars.astype('float32'))
fin=1-(1-neb)*(1-stars)
Image.fromarray((np.transpose(fin,(1,2,0))*255+0.5).astype('uint8')).save(W+'/final.jpg',quality=95)
Image.fromarray((np.transpose(neb,(1,2,0))*255+0.5).astype('uint8')).save(W+'/neb.jpg',quality=95)
print('sky',np.round(sky,4),'axis',np.round(u,2),'max',round(float(neb.max()),3),'clipped0 %',round(float((neb<=0).mean())*100,3))

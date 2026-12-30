#!/usr/bin/env python3
"""IC 434 Horsehead + Flame look (crimson-pink ridge, peach Flame, blue reflection nebulae, dusky dark side) for an Astro Wizard finish.
No sharpening, clarity or grain. Colour is a smooth multiplier on the Ha luminance. Works in FILE row order (= Astro Wizard view).
Usage: horse_look.py stack.fits workdir [--gain 3 ...]"""
import sys,os
import numpy as np
from PIL import Image
from make_sho import read_fits, write_fits, starnet, blur
src,W=sys.argv[1:3]; os.makedirs(W,exist_ok=True)
o=dict(zip(sys.argv[3::2],sys.argv[4::2])); g=lambda k,d: float(o.get(k,d))
def save(p,x): write_fits(p,np.ascontiguousarray(x[:, ::-1]))      # keeps file row order
def load(p): return read_fits(p)[:, ::-1]
def jpg(p,x): Image.fromarray((np.clip(x,0,1).transpose(1,2,0)*255+0.5).astype('uint8')).save(p,quality=95)
if os.path.exists(W+'/sl.npy'): a=np.load(W+'/a.npy'); sl=np.load(W+'/sl.npy')
else:
    raw=np.clip(load(src),0,1)
    a=raw.astype('float32')
    sl=np.minimum(np.clip(starnet(a[:, ::-1],'h',W),0,1)[:, ::-1],a).astype('float32')
    np.save(W+'/a.npy',a); np.save(W+'/sl.npy',sl)
_,H,Wd=a.shape
OX,OY=int(g('--ox',0)),int(g('--oy',0))        # where the v2 reference frame sits on this canvas
stars=np.clip((a-sl)/np.maximum(1-sl,1e-3),0,1)
def small(x): return np.asarray(Image.fromarray(x.astype('float32')).resize((Wd//4,H//4),Image.BOX))
def big(x): return np.asarray(Image.fromarray(x.astype('float32')).resize((Wd,H),Image.BICUBIC))
def sblur(x,s): return big(blur(small(x),s/4))
sky=np.array([np.median(sl[c][700+OY:1700+OY,200+OX:900+OX]) for c in range(3)])
R,G,B=[sl[c]-sky[c] for c in range(3)]
S=np.clip(sblur(R,16),0,None); t=np.clip(S/g('--top',0.34),0,1)
soft=blur(R,g('--soft',1.5)); wf=np.clip(1-t/0.35,0,1); L=R*(1-wf)+soft*wf          # faint parts only: light smoothing before the stretch
Lp=np.clip(L,0,None)
Yf=np.mgrid[0:H,0:Wd]
flg=np.exp(-(((Yf[1]-1500-OX)**2+(Yf[0]-290-OY)**2)/420**2)**1.5)          # Flame: gentler gain so its structure survives
Y=g('--gain',3.6)*(1-g('--flg',0.27)*flg)*Lp*(Lp/(Lp+g('--toe',0.006)))                          # toe keeps the empty sky from lifting
Y=np.where(Y>0.42,0.42+0.5*np.tanh((Y-0.42)/0.62),Y)
Y_,X_=np.mgrid[0:H,0:Wd]
def spot(x,y,r): return np.exp(-(((X_-x-OX)**2+(Y_-y-OY)**2)/r**2)**1.5).astype('float32')
kt=[0,0.25,0.6,1.0]
col=np.stack([np.interp(t,kt,k) for k in ([1,1,1,1],[0.30,0.18,0.20,0.36],[0.33,0.23,0.27,0.40])]).astype('float32')
fl=spot(1500,290,g('--flr',400))
peach=np.stack([np.interp(t,kt,k) for k in ([1,1,1,1],[0.40,0.46,0.59,0.73],[0.32,0.33,0.45,0.60])]).astype('float32')
col=col*(1-fl[None])+peach*fl[None]
neb=col*(Y*(1-g('--fld',0.12)*fl*t))[None]
# NGC 2023: grey-blue in the stack itself, so keep it blue-white rather than Ha red
n23=spot(1523,845,g('--nr',175)); lum=neb.max(0)
neb=neb*(1-n23[None])+np.array([0.55,0.72,0.95],'float32')[:,None,None]*(lum*n23)[None]
# dusky haze: the real wide faint glow, amplified and tinted mauve-brown
wide=np.clip(sblur(np.clip(R,-0.01,0.08),110),0,None); hz=np.clip(wide/(wide+0.012),0,1)*g('--haze',0.13)
neb=neb+np.array([1.0,0.66,0.66],'float32')[:,None,None]*(hz*(1-0.7*t))[None]
# reflection nebulae: only where the stack really holds blue above red
ex=np.clip(sblur(B-0.8*R,10),0,None)
near=np.clip(spot(1523,845,240),0,1)
bl=np.clip(ex*g('--bgain',5.0),0,0.6)*near
neb=1-(1-neb)*(1-np.array([0.45,0.70,1.0],'float32')[:,None,None]*bl[None])
# dusky mauve air around the nebula (ARTISTIC: broad and structureless apart from the real wide glow)
air=sblur(np.clip(sblur(np.clip(R,0,0.10),120),0,None),320); air=np.clip(air/np.percentile(air,99),0,1)**0.6
tex=np.clip(sblur(R,28)/0.03,-0.3,1)
neb=neb+np.array([0.125,0.072,0.075],'float32')[:,None,None]*(air*(0.85+0.3*tex)*(1-t)*g('--air',0.85))[None]
base=np.array([g('--sr',0.070),g('--sg',0.060),g('--sb',0.068)],'float32')
neb=np.clip(base[:,None,None]+neb*(1-base[:,None,None]),0,1)
# the two bright stars carry real blue reflected light in the stack: keep it blue instead of mapping it to Ha red
hb=np.clip(sblur(np.clip(B,0,None),6),0,None)
for cx,cy,r in ((1812,429,250),(2457,1288,230)):
    m_=(spot(cx,cy,r)*np.clip(sblur(B-0.75*R,14)/0.03,0,1)).astype('float32')
    m_=(m_*(1-spot(1500,290,285))).astype('float32')                     # keep the glow off the Flame (blue over peach reads olive)
    tone=base[:,None,None]+np.array([0.62,0.78,1.0],'float32')[:,None,None]*np.clip(g('--halo',1.25)*hb,0,0.85)[None]
    neb=neb*(1-m_[None])+np.maximum(tone,neb*np.array([0.75,0.9,1.0],'float32')[:,None,None])*m_[None]
neb=np.clip(neb,0,1).astype('float32')
# bottom stacking edge: tiny single-colour dots are sensor noise, not stars; pull them down (white stars barely change)
we=np.clip((np.arange(H)-(OY+2140-300))/120,0,1)[None,:,None]*(stars.max(0)<0.6)[None]
stars=(stars*(1-we)+stars.min(0)[None]*we).astype('float32')
fin=1-(1-neb)*(1-stars)
save(W+'/neb.fit',neb); save(W+'/stars.fit',stars.astype('float32'))
jpg(W+'/neb.jpg',neb); jpg(W+'/final.jpg',fin)
Image.open(W+'/final.jpg').transpose(Image.ROTATE_90).save(W+'/final_rot.jpg',quality=92)
print('sky',sky.round(4),'ridge p99.5',round(float(np.percentile(S,99.5)),3),'max',round(float(neb.max()),3))

#!/usr/bin/env python3
"""IC 410 Tadpoles, Hubble-like look from a pre-stretched, denoised DWARF Duo-Band stack: gold-rust shell, blue core.
Luminance comes from Ha (red); colour is a smooth map of the OIII/Ha ratio, so no new chroma noise. No sharpening or grain.
Works in FILE row order. Needs workdir/a.npy and sl.npy (original and StarNet2 starless).
Usage: tadpole_look.py workdir [--src stack.fits] [--key value]   (--src makes a.npy and sl.npy with StarNet2 the first time)"""
import sys,os
import numpy as np
from PIL import Image
from make_sho import read_fits, write_fits, starnet, blur
W=sys.argv[1]; o=dict(zip(sys.argv[2::2],sys.argv[3::2])); g=lambda k,d: float(o.get(k,d))
if not os.path.exists(W+'/sl.npy'):
    if '--src' not in o: sys.exit('First run: add --src stack.fits')
    os.makedirs(W,exist_ok=True); r_=np.clip(read_fits(o['--src'])[:, ::-1],0,1).astype('float32')
    s_=np.minimum(np.clip(starnet(r_[:, ::-1],'t',W),0,1)[:, ::-1],r_).astype('float32'); np.save(W+'/a.npy',r_); np.save(W+'/sl.npy',s_)
a=np.load(W+'/a.npy'); sl=np.load(W+'/sl.npy').copy(); _,H,Wd=a.shape
def small(x): return np.asarray(Image.fromarray(x.astype('float32')).resize((Wd//4,H//4),Image.BOX))
def big(x): return np.asarray(Image.fromarray(x.astype('float32')).resize((Wd,H),Image.BICUBIC))
def sblur(x,s): return big(blur(small(x),s/4))
Y_,X_=np.mgrid[0:H,0:Wd]
# star leftovers StarNet kept in the nebula layer: fill from the surrounding ring, the difference goes back to the stars
for x,y,r in ((3478,1184,42),(3180,1130,60),(2680,372,48),(1846,354,34),(592,376,36),(2908,600,30)):
    y0,y1,x0,x1=max(y-2*r,0),min(y+2*r,H),x-2*r,x+2*r
    d=np.hypot(X_[y0:y1,x0:x1]-x,Y_[y0:y1,x0:x1]-y); m=np.clip((1.4*r-d)/(0.5*r),0,1)
    for c in range(3):
        p=sl[c,y0:y1,x0:x1]; fill=np.median(p[(d>1.4*r)&(d<2*r)])
        sl[c,y0:y1,x0:x1]=p-m*np.clip(p-fill,0,None)
stars=np.clip((a-sl)/np.maximum(1-sl,1e-3),0,1).astype('float32')
sky=np.array([np.percentile(sl[c],35) for c in range(3)])
R,Gn,B=[sl[c]-sky[c] for c in range(3)]
O=(Gn+B)/2
Ha=np.clip(sblur(R,22),0,None); Oi=np.clip(sblur(O,22),0,None)
rho=Oi/(Ha+0.012); t=np.clip(Ha/g('--top',0.20),0,1)
# luminance: Ha, lightly smoothed where faint, toe keeps the empty sky down, soft shoulder
wf=np.clip(1-t/0.4,0,1); L=R*(1-wf)+blur(R,g('--soft',1.6))*wf
Lp=np.clip(L,0,None)
Y=g('--gain',2.9)*Lp*(Lp/(Lp+g('--toe',0.012)))
Y=np.where(Y>g('--knee',0.38),g('--knee',0.38)+0.30*np.tanh((Y-g('--knee',0.38))/0.42),Y)
# core tone: ease the brightest part so its structure stays visible, not a flat patch
# broad-scale local contrast (structures of about 8 to 70 px only, so fine grain is not lifted)
lc=g('--lc',0.35)
d=blur(Y,6)-sblur(Y,60)
Y=np.clip(Y+np.maximum(lc*d*np.clip(t/0.3,0,1),-0.28*Y),0,None).astype('float32')
# where the core is: OIII ratio, limited to the bright interior
lo,hi=g('--lo',0.26),g('--hi',0.50)
core=np.clip((rho-lo)/(hi-lo),0,1); core=core*core*(3-2*core)
core=(core*np.clip((sblur(R,40)-0.025)/0.06,0,1)).astype('float32')
core=sblur(core,18)
kt=[0,0.2,0.5,1.0]
warm=np.stack([np.interp(t,kt,k) for k in ([0.92,1.00,1.08,1.16],[0.50,0.55,0.66,0.82],[0.34,0.28,0.30,0.46])]).astype('float32')
cool=np.stack([np.interp(t,kt,k) for k in ([0.40,0.30,0.28,0.44],[0.60,0.64,0.68,0.74],[0.90,1.06,1.14,1.16])]).astype('float32')
if o.get('--look')=='teal':          # second reference: muted teal core, bronze-copper shell
    warm=np.stack([np.interp(t,kt,k) for k in ([0.95,1.02,1.08,1.10],[0.58,0.62,0.70,0.82],[0.46,0.40,0.42,0.52])]).astype('float32')
    cool=np.stack([np.interp(t,kt,k) for k in ([0.44,0.36,0.34,0.44],[0.70,0.76,0.80,0.84],[0.80,0.90,0.92,0.94])]).astype('float32')
if o.get('--look')=='vivid':         # third reference: bright gold-orange rims, azure-teal core
    warm=np.stack([np.interp(t,kt,k) for k in ([1.00,1.12,1.26,1.40],[0.46,0.54,0.72,1.00],[0.24,0.16,0.18,0.42])]).astype('float32')
    cool=np.stack([np.interp(t,kt,k) for k in ([0.36,0.20,0.18,0.40],[0.66,0.68,0.76,0.86],[0.84,0.96,1.08,1.12])]).astype('float32')
col=warm*(1-core[None])+cool*core[None]
neb=col*(Y*(1+g('--lift',0.12)*core))[None]
base=np.array([0.062,0.064,0.074],'float32')[:,None,None]
if o.get('--look')=='foraxx':        # colour blend of rosette_foraxx.py on the already stretched luminance: copper outer gas, pale steel-blue OIII
    Hs=np.clip(Y/g('--hmax',0.80),0,1)
    ratio=np.clip((sblur(rho,14)-g('--k',0.20))*g('--oscale',3.6),0.12,1.2)
    ratio=1*ratio*np.clip((sblur(R,40)-0.01)/0.05,0,1)+0.12*(1-np.clip((sblur(R,40)-0.01)/0.05,0,1))
    Os=np.clip(Hs*ratio,0,1)
    x=Hs*Os; tf=np.power(np.clip(x,1e-6,1),1-x)
    mh=g('--mixhoo',0.15)
    Rf=Hs; Gf=(1-mh)*(tf*Hs+(1-tf)*Os)+mh*(0.35*Hs+0.65*Os); Bf=(1-mh)*(0.90*Os+0.10*Hs)+mh*Os
    Gf=np.clip(Gf*(1+(g('--cg',1.3)-1)*Hs*(1-Os)),0,1)
    Rf=Rf*(1-g('--rcut',0.55)*np.clip((ratio-0.62)/0.45,0,1))        # OIII-rich centre leans steel blue, not white
    Gf=Gf*(1-0.35*g('--rcut',0.55)*np.clip((ratio-0.62)/0.45,0,1))
    neb=np.stack([Rf,Gf,Bf]); Lm=neb.mean(0); neb=np.clip(Lm+(neb-Lm)*g('--sat',0.85),0,1)
    neb[1]=0.2*neb[1]+0.8*np.minimum(neb[1],np.maximum((neb[0]+neb[2])/2,0.62*neb[0]+0.3*neb[2]))
    neb=(neb*g('--amp',0.93)).astype('float32'); base=np.array([0.056,0.056,0.058],'float32')[:,None,None]
# dark globules: warm brown instead of neutral black, only where a dip sits inside bright nebula
br=g('--brown',0.0)
if br>0:
    around=sblur(Y,70); dip=np.clip((around-blur(Y,2))/(around+0.02)-0.18,0,1)*np.clip((around-0.10)/0.15,0,1)
    dip=blur(dip.astype('float32'),2)
    neb=neb*(1-0.5*br*dip[None])+np.array([0.23,0.11,0.035],'float32')[:,None,None]*(br*dip)[None]
neb=np.clip(base+neb*(1-base),0,1).astype('float32')
sd=(stars*(1-g('--sred',0.22)*(1-stars.max(0))[None])).astype('float32')
if o.get('--look')=='foraxx':        # small quiet stars, as in the Rosette render
    p_=np.pad(stars,((0,0),(1,1),(1,1)),mode='edge'); er=stars.copy()
    for dy in (0,1,2):
        for dx in (0,1,2): er=np.minimum(er,p_[:,dy:dy+H,dx:dx+Wd])
    sd=(np.clip((0.45*er+0.55*stars-0.03)/0.97,0,1)*0.85).astype('float32')
fin=1-(1-neb)*(1-sd)
def save(n,x): write_fits(W+'/'+n,np.ascontiguousarray(x[:, ::-1]))
def jpg(n,x): Image.fromarray((np.clip(x,0,1).transpose(1,2,0)*255+0.5).astype('uint8')).save(W+'/'+n,quality=95)
T=o.get('--look','blue')
save(T+'_neb.fit',neb); save(T+'_stars.fit',sd); save(T+'_final.fit',fin.astype('float32'))
jpg(T+'_neb.jpg',neb); jpg(T+'_final.jpg',fin)
print('sky',sky.round(4),'rho pct (bright)',np.percentile(rho[t>0.4],[10,50,90]).round(3),'max',round(float(neb.max()),3))

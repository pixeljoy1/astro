#!/usr/bin/env python3
"""Widest-frame version of the M42 look from m42_cover.py. Same treatment as m42_cover.py over the full stack frame;
the middle is the chosen file itself, scaled, so it does not change. Dust and wisps are synthetic.  Usage: m42_wide.py push10dir coverdir outdir viewdir"""
import sys,os
import numpy as np; from PIL import Image
from make_sho import read_fits, write_fits
Image.MAX_IMAGE_PIXELS=None
IN,CH,OUT,V=sys.argv[1:5]; DUST=float(sys.argv[sys.argv.index('--dust')+1]) if '--dust' in sys.argv else 1.0; os.makedirs(OUT,exist_ok=True)
x0,cw,ch=0,3816,2140; W,H=8000,4488; S=H/ch; q=S/(6000/2140)
def load(n,f):
    a=np.array(read_fits(IN+'/M42_%s.fit'%n),np.float32)[:, ::-1][:, ::-1, ::-1][:, :, x0:x0+cw]
    return np.stack([np.clip(np.asarray(Image.fromarray(np.ascontiguousarray(c),'F').resize((W,H),f),np.float32),0,1) for c in a])
sl=load('STARLESS',Image.LANCZOS); st=load('STARS',Image.BICUBIC)
clip=lambda x:np.clip(x,0,1)
def smooth(e0,e1,x): t=clip((x-e0)/(e1-e0)); return t*t*(3-2*t)
def blur(a,sig):                                          # fast blur through a small copy
    sig=sig*q; f=max(1,int(sig/3)); im=Image.fromarray(a.astype(np.float32),'F').resize((W//f,H//f),Image.BOX)
    b=np.asarray(im,np.float32); s=sig/f; r=int(3*s)+1; k=np.exp(-0.5*(np.arange(-r,r+1)/s)**2).astype(np.float32); k/=k.sum()
    for ax in (0,1):
        p=np.pad(b,[(r,r) if i==ax else (0,0) for i in (0,1)],mode='reflect')
        b=sum(k[i]*(p[i:i+b.shape[0]] if ax==0 else p[:,i:i+b.shape[1]]) for i in range(2*r+1))
    return np.asarray(Image.fromarray(b.astype(np.float32),'F').resize((W,H),Image.BICUBIC),np.float32)
yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
rng=np.random.default_rng(410)
def noise(cell):
    cell=cell*q; gh,gw=int(H/cell)+6,int(W/cell)+6
    a=Image.fromarray(rng.standard_normal((gh,gw)).astype('float32'),'F').resize((int(gw*cell),int(gh*cell)),Image.BICUBIC)
    oy,ox=int(rng.integers(0,int(2*cell))),int(rng.integers(0,int(2*cell)))
    return np.asarray(a,np.float32)[oy:oy+H,ox:ox+W]
def fbm(cells,gain):
    out=np.zeros((H,W),np.float32); amp=1.0; tot=0
    for c in cells: out+=amp*noise(c); tot+=amp*amp; amp*=gain
    return out/np.float32(np.sqrt(tot))
wx=fbm((420,150,60,26),0.7)*45*q; wy=fbm((420,150,60,26),0.7)*45*q
iy=np.clip(yy+wy,0,H-1).astype(np.int32); ix=np.clip(xx+wx,0,W-1).astype(np.int32); del wx,wy
warp=lambda n:n[iy,ix]
cloud=smooth(-1.1,1.9,warp(fbm((1300,650,320,160,80,40,20,10),0.65)))
lanes=smooth(0.0,1.8,warp(fbm((900,420,200,100,50,25),0.66)))
brownness=smooth(-0.8,0.8,fbm((1700,800,350),0.5))
slateness=smooth(0.3,1.6,fbm((1500,700),0.5))
grainy=fbm((60,28,12),0.7)
del iy,ix
HONEST='--honest' in sys.argv            # nebula exactly as in the handoff: no recolour, wisps or extra detail; dust on sky only
if HONEST:
    Y=sl.mean(0); sky=float(np.percentile(Y[::8,::8],20)); new=sl.copy()
    if '--tone' in sys.argv:          # colour only, a fraction of the full cover's rose / steel shift; brightness untouched
        t=float(sys.argv[sys.argv.index('--tone')+1]); wide=blur(Y,34); gate=smooth(0.105,0.23,wide)
        col=sl-Y[None]; red=blur((col[0]-col[2])/(Y+0.02),8)
        rose=clip(red*2.4)*gate; steel=clip(-red*2.4)*smooth(0.09,0.2,wide)
        c2=col*(1+0.18*rose[None])+rose[None]*(Y[None]+0.02)*np.array([0.10,-0.07,-0.03],np.float32)[:,None,None]
        c2=c2*(1-0.28*steel[None])+steel[None]*(Y[None]+0.02)*np.array([-0.07,0.07,0.02],np.float32)[:,None,None]
        c2-=(c2.mean(0)-col.mean(0))[None]
        new=clip(Y[None]+col+t*(c2-col)).astype(np.float32); del col,c2
else:
    # ---- the data
    Y=sl.mean(0); sky=float(np.percentile(Y[::8,::8],20))
    wide=blur(Y,34); gate=smooth(0.105,0.23,wide)
    chroma=sl-Y[None]
    red=blur((chroma[0]-chroma[2])/(Y+0.02),8)
    rose=clip(red*2.4)*gate; steel=clip(-red*2.4)*smooth(0.09,0.2,wide)
    # ---- colour feel: rose bowl, steel-teal shell
    col=chroma.copy()
    col*=1+0.18*rose[None]
    col+=rose[None]*(Y[None]+0.02)*np.array([0.10,-0.07,-0.03],np.float32)[:,None,None]
    col=col*(1-0.28*steel[None])+steel[None]*(Y[None]+0.02)*np.array([-0.07,0.07,0.02],np.float32)[:,None,None]
    # ---- flowing wisps: streaks that circle M42, multiplied into light that is already there
    cx,cy=1965*S+120*q,1230*S
    dx,dy=xx-cx,(yy-cy)*1.08; r=np.hypot(dx,dy)/q; th=np.arctan2(dy,dx)+r/1500+fbm((600,260),0.5)*0.16
    def polar(nt,cr,seed):
        g=np.random.default_rng(seed).standard_normal((int(r.max()/cr)+3,nt)).astype(np.float32)
        u=(th/(2*np.pi)%1)*nt; v=np.maximum(r+fbm((240,110),0.5)*cr*1.3,0)/cr
        i0=u.astype(np.int32)%nt; j0=np.clip(v.astype(np.int32),0,g.shape[0]-2); fu=u-np.floor(u); fv=v-np.floor(v)
        fu=fu*fu*(3-2*fu); fv=fv*fv*(3-2*fv); i1=(i0+1)%nt
        return (g[j0,i0]*(1-fu)+g[j0,i1]*fu)*(1-fv)+(g[j0+1,i0]*(1-fu)+g[j0+1,i1]*fu)*fv
    wisp=(polar(22,95,1)+0.7*polar(40,46,2)+0.45*polar(70,24,3))/1.3
    ring=smooth(330,760,r)*(1-smooth(1500,2400,r))
    wm=ring*smooth(0.095,0.20,wide)
    Yn=Y*(1+np.clip(wisp*0.115,-0.15,0.20)*wm)
    del wisp,r,th,dx,dy
    # fine structure already in the data
    d=Y-blur(Y,7); d=np.sign(d)*np.maximum(np.abs(d)-0.004,0); d2=blur(Y,7)-blur(Y,34)
    Yn=clip(Yn+np.clip(d*0.8+d2*0.35,-0.07,0.07)*gate*(1-smooth(0.75,0.95,Y)))
    Yn=Yn+0.09*smooth(0.09,0.2,wide)*(Yn-0.09).clip(0)*(1-Yn).clip(0)*4
    new=clip(Yn[None]+col*((Yn+0.02)/(Y+0.02))[None]).astype(np.float32)
    del col,chroma,Yn,d,d2
# ---- warm dust across the frame (synthetic), kept off the bright nebula
free=1-smooth(*((0.006,0.04) if HONEST else (0.02,0.16)),blur(Y,18)-sky)
dens=cloud*(1-0.75*lanes)*(1+0.10*grainy)
Xc=xx/q-1222*6000/2140; Yc=yy/q; vr=np.hypot((Xc-4104*0.45)/(4104*0.9),(Yc-6000*0.55)/(6000*0.75))
dens=clip(dens*(1-0.45*smooth(0.45,1.1,vr)))*(1-0.55*smooth(0.3,1.0,(Xc-4104*0.62)/(4104*0.38))*smooth(0.0,1.0,(6000*0.42-Yc)/(6000*0.42)))
c3=lambda *v:np.array(v,np.float32)[:,None,None]
tone=c3(0.25,0.145,0.105)*brownness[None]+c3(0.215,0.075,0.105)*(1-brownness[None])
tone=tone*(1-0.6*slateness[None])+c3(0.105,0.14,0.175)*0.6*slateness[None]
add=(DUST*(dens*free)[None]*tone).astype(np.float32)
del tone,cloud,brownness,slateness,grainy
if HONEST:
    add[add<0.5/255]=0
    toned=new
    new=1-(1-new)*(1-add)
    new=np.where(add.max(0)[None]>0,clip(new+(rng.random((1,H,W),dtype=np.float32)-0.5)/255),toned).astype(np.float32)
    s=clip(st); fin=1-(1-new)*(1-s)
    base=1-(1-sl)*(1-s); neb=blur(Y,18)-sky>0.045
    print('nebula pixels',int(neb.sum()),'max change there',float(np.abs(fin-base)[:,neb].max()),'dust mean/max levels',round(float(add.mean()*255),2),round(float(add.max()*255),1))
else:
    new=1-(1-new)*(1-add)
    dark=(lanes*free*smooth(0.3,0.8,cloud if False else lanes))       # dark dust lanes
    new=new*(1-0.22*dark[None])
    new+=(rng.random((1,H,W),dtype=np.float32)-0.5)/255*1.2
    new=clip(new).astype(np.float32); del dark,lanes
    s=clip(st*0.92); fin=1-(1-new)*(1-s)
# ---- the middle is the chosen file itself
X0=int(round(1222*W/3816)); wc=int(round(1464*W/3816)); F=240
t=np.ones(wc,np.float32); u=np.linspace(0,1,F,dtype=np.float32); u=u*u*(3-2*u); t[:F]=u; t[-F:]=u[::-1]
def chosen(n):
    a=np.array(read_fits(CH+'/M42_%s.fit'%n),np.float32)[:, ::-1]
    return np.stack([np.clip(np.asarray(Image.fromarray(np.ascontiguousarray(c),'F').resize((wc,H),Image.LANCZOS),np.float32),0,1) for c in a])
out={}
for n,x in (('STARLESS',new),('STARS',s),('ADDED_DUST',add)):
    c=chosen(n); x=x.copy(); x[:,:,X0:X0+wc]=x[:,:,X0:X0+wc]*(1-t)+c*t; out[n]=x
fin=1-(1-out['STARLESS'])*(1-out['STARS']); out['FINAL']=fin
for n,x in out.items(): write_fits(OUT+'/M42_WIDE_%s.fit'%n,np.ascontiguousarray(x[:, ::-1].astype('float32')))
j=Image.fromarray((np.clip(fin,0,1).transpose(1,2,0)*255+0.5).astype('uint8'))
import io
for ql in range(99,89,-1):
    b=io.BytesIO(); j.save(b,'JPEG',quality=ql,subsampling=0)
    if b.tell()<9.95e6: break
open(OUT+'/M42_WIDE.jpg','wb').write(b.getvalue())
j.resize((2000,1122),Image.LANCZOS).save(V+'/wide.jpg',quality=93)
j.crop((X0-500,2000,X0+700,3200)).save(V+'/seamL.jpg',quality=93)
j.crop((X0+wc-700,600,X0+wc+500,1800)).save(V+'/seamR.jpg',quality=93)
whole=1-(1-chosen('STARLESS'))*(1-chosen('STARS'))
print('middle max diff from chosen',float(np.abs(fin[:,:,X0+F:X0+wc-F]-whole[:,:,F:wc-F]).max()))
p=np.array(read_fits(CH+'/M42_FINAL.fit'),np.float32)[:, ::-1]
sc=1-(1-np.array(read_fits(CH+'/M42_STARLESS.fit'),np.float32)[:, ::-1])*(1-np.array(read_fits(CH+'/M42_STARS.fit'),np.float32)[:, ::-1])
print('chosen vs its starless+stars',float(np.abs(p-sc).max()),'jpg q',ql,b.tell())
open(OUT+'/README.txt','w').write('M42 widest frame, 8000 x 4488, in the same look as the portrait cover. The middle is that file, scaled down; the sides are the same treatment on the rest of the stack.\nFINAL = Screen(STARLESS, STARS). Warm dust and faint wisps are synthetic (ADDED_DUST shows the dust). Script: m42_wide.py\n')

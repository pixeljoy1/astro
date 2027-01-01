#!/usr/bin/env python3
"""M42 portrait cover from the push-10 handoff (which stays untouched): turned back to DWARF orientation, 2:3-ish crop, 6000 px tall.
Feel of a magazine cover: rose bowl, steel-teal shell, warm brown and maroon dust. The wide dust and faint wisps are SYNTHETIC.
Nebula detail is the stack's own; no stars added.  Usage: m42_cover.py push10dir outdir viewdir [--dust 1.0]"""
import sys,os
import numpy as np; from PIL import Image
from make_sho import read_fits, write_fits
Image.MAX_IMAGE_PIXELS=None
IN,OUT,V=sys.argv[1:4]; DUST=float(sys.argv[sys.argv.index('--dust')+1]) if '--dust' in sys.argv else 1.0; os.makedirs(OUT,exist_ok=True)
x0,cw,ch=1222,1464,2140; W,H=4104,6000; S=H/ch
def load(n,f):
    a=np.array(read_fits(IN+'/M42_%s.fit'%n),np.float32)[:, ::-1][:, ::-1, ::-1][:, :, x0:x0+cw]
    return np.stack([np.clip(np.asarray(Image.fromarray(np.ascontiguousarray(c),'F').resize((W,H),f),np.float32),0,1) for c in a])
sl=load('STARLESS',Image.LANCZOS); st=load('STARS',Image.BICUBIC)
clip=lambda x:np.clip(x,0,1)
def smooth(e0,e1,x): t=clip((x-e0)/(e1-e0)); return t*t*(3-2*t)
def blur(a,sig):                                          # fast blur through a small copy
    f=max(1,int(sig/3)); im=Image.fromarray(a.astype(np.float32),'F').resize((W//f,H//f),Image.BOX)
    b=np.asarray(im,np.float32); s=sig/f; r=int(3*s)+1; k=np.exp(-0.5*(np.arange(-r,r+1)/s)**2).astype(np.float32); k/=k.sum()
    for ax in (0,1):
        p=np.pad(b,[(r,r) if i==ax else (0,0) for i in (0,1)],mode='reflect')
        b=sum(k[i]*(p[i:i+b.shape[0]] if ax==0 else p[:,i:i+b.shape[1]]) for i in range(2*r+1))
    return np.asarray(Image.fromarray(b.astype(np.float32),'F').resize((W,H),Image.BICUBIC),np.float32)
yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
rng=np.random.default_rng(410)
def noise(cell):
    gh,gw=int(H/cell)+6,int(W/cell)+6
    a=Image.fromarray(rng.standard_normal((gh,gw)).astype('float32'),'F').resize((int(gw*cell),int(gh*cell)),Image.BICUBIC)
    oy,ox=int(rng.integers(0,int(2*cell))),int(rng.integers(0,int(2*cell)))
    return np.asarray(a,np.float32)[oy:oy+H,ox:ox+W]
def fbm(cells,gain):
    out=np.zeros((H,W),np.float32); amp=1.0; tot=0
    for c in cells: out+=amp*noise(c); tot+=amp*amp; amp*=gain
    return out/np.float32(np.sqrt(tot))
wx=fbm((420,150,60,26),0.7)*45; wy=fbm((420,150,60,26),0.7)*45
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
    cx,cy=(1965-x0)*S+120,1230*S
    dx,dy=xx-cx,(yy-cy)*1.08; r=np.hypot(dx,dy); th=np.arctan2(dy,dx)+r/1500+fbm((600,260),0.5)*0.16
    def polar(nt,cr,seed):
        g=np.random.default_rng(seed).standard_normal((int(r.max()/cr)+3,nt)).astype(np.float32)
        u=(th/(2*np.pi)%1)*nt; v=np.maximum(r+fbm((240,110),0.5)*cr*1.3,0)/cr
        i0=u.astype(np.int32)%nt; j0=np.clip(v.astype(np.int32),0,g.shape[0]-2); fu=u-np.floor(u); fv=v-np.floor(v)
        fu=fu*fu*(3-2*fu); fv=fv*fv*(3-2*fv); i1=(i0+1)%nt
        return (g[j0,i0]*(1-fu)+g[j0,i1]*fu)*(1-fv)+(g[j0+1,i0]*(1-fu)+g[j0+1,i1]*fu)*fv
    wisp=(polar(22,95,1)+0.7*polar(40,46,2)+0.45*polar(70,24,3))/1.3
    ring=smooth(330*S/2.8,760*S/2.8,r)*(1-smooth(1500,2400,r))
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
vr=np.hypot((xx-W*0.45)/(W*0.9),(yy-H*0.55)/(H*0.75))
dens=clip(dens*(1-0.45*smooth(0.45,1.1,vr)))*(1-0.55*smooth(0.3,1.0,(xx-W*0.62)/(W*0.38))*smooth(0.0,1.0,(H*0.42-yy)/(H*0.42)))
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
for n,x in (('FINAL',fin),('STARLESS',new),('STARS',s),('ADDED_DUST',add)): write_fits(OUT+'/M42_%s.fit'%n,np.ascontiguousarray(x[:, ::-1].astype('float32')))
j=Image.fromarray((fin.transpose(1,2,0)*255+0.5).astype('uint8'))
import io
for q in range(99,89,-1):
    b=io.BytesIO(); j.save(b,'JPEG',quality=q,subsampling=0)
    if b.tell()<9.95e6: break
open(OUT+'/M42_COVER.jpg','wb').write(b.getvalue())
j.resize((1026,1500),Image.LANCZOS).save(V+'/cov.jpg',quality=94)
j.crop((900,2000,2700,3800)).resize((1200,1200),Image.LANCZOS).save(V+'/covz.jpg',quality=94)
open(OUT+'/README.txt','w').write('Honest cover: nebula and stars as in push 10 (stack data), enlarged only. Only the faint outer dust is synthetic.\n' if HONEST else 'M42 portrait cover, 4104 x 6000, from the push-10 handoff, DWARF orientation. The wide dust and faint wisps are synthetic (M42_ADDED_DUST.fit shows the dust).\nNebula detail is from the stack; enlarged about 2.8x. FINAL = Screen(STARLESS, STARS). Script: m42_cover.py\n')
print('quality',q,b.tell(),'fits-jpg',round(float(np.abs(np.asarray(j,np.float32).transpose(2,0,1)/255-fin).mean()),4))

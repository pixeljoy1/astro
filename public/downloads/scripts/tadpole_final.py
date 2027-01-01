#!/usr/bin/env python3
"""IC 410 final: vivid gold and azure, translucent centre, stack detail, PAINTED (synthetic, artistic) filaments,
globule rims and two tadpole pillars, turned 90 deg clockwise, cropped 9:16, 3375 x 6000.
Usage: tadpole_final.py workdir outdir   (workdir: a.npy sl.npy vivid_neb.fit vivid_stars.fit)"""
import sys,os
import numpy as np
from PIL import Image
from make_sho import read_fits, write_fits, blur, _maxfilt
W,OUT=sys.argv[1:3]; NAT='--natural' in sys.argv
os.makedirs(OUT,exist_ok=True); PAINT=float(sys.argv[sys.argv.index('--paint')+1]) if '--paint' in sys.argv else 1.0      # --natural: nothing painted inside, globule edges sharpened
neb=np.array(read_fits(W+'/vivid_neb.fit')[:, ::-1],'float32'); st=np.array(read_fits(W+'/vivid_stars.fit')[:, ::-1],'float32')
sl=np.load(W+'/sl.npy'); a=np.load(W+'/a.npy'); _,H,Wd=neb.shape
def small(x,f): return np.asarray(Image.fromarray(x.astype('float32')).resize((x.shape[1]//f,x.shape[0]//f),Image.BOX))
def big(x): return np.asarray(Image.fromarray(x.astype('float32')).resize((Wd,H),Image.BICUBIC))
def sb(x,s,f=4): return big(blur(small(x,f),s/f))
clip=lambda x: np.clip(x,0,1).astype('float32')
# ---- translucency (as handoff 5)
R=sl[0]; d=sb(R,24)-sb(R,168)
mb=clip(sb(clip((neb[2]-neb[0])/0.30),18))
mt=clip(mb*clip((sb(neb.max(0),10)-0.22)/0.25))
dv=np.tanh(d/(1.4*np.std(d[mt>0.6]))).astype('float32'); dv-=np.median(dv[mt>0.6])
for c,(dn,up) in enumerate(((0.40,0.28),(0.22,0.15),(0.09,0.06))): neb[c]=neb[c]*(1+mt*0.9*np.where(dv<0,dn,up)*dv)
neb=clip(neb)
# ---- real detail from the stack (noise thresholded, as handoff 8)
L=(0.6*sl[0]+0.25*sl[1]+0.15*sl[2]).astype('float32')
def smooth(x,step):
    k=(1/16,4/16,6/16,4/16,1/16)
    for ax in (0,1):
        p=np.pad(x,[(2*step,2*step) if i==ax else (0,0) for i in (0,1)],mode='reflect'); y=0
        for j,c in enumerate(k):
            s_=[slice(None)]*2; s_[ax]=slice(j*step,j*step+x.shape[ax]); y=y+c*p[tuple(s_)]
        x=y
    return x.astype('float32')
sky=L<np.percentile(L,30)
near=blur(clip(_maxfilt((a-sl).max(0).astype('float32'),7)/0.10),2)
c_=L; D=0
for j,gn in enumerate((0.0,0.8,1.2,1.0,0.5)):
    n=smooth(c_,2**j); w=c_-n; c_=n
    thr=(1.6 if j<3 else 1.0)*1.4826*np.median(np.abs(w[sky])); w=np.sign(w)*np.clip(np.abs(w)-thr,0,None)
    if j<3: w=w*(1-0.9*near)
    D=D+gn*w
L16=smooth(L,16); m=clip((L16-np.percentile(L,55))/0.05)
f=np.clip(D/(np.clip(L16-np.percentile(L,20),0,None)+0.06),-0.30,0.30)*m
f=f*clip((np.hypot(*np.ogrid[-1003:H-1003,-1546:Wd-1546])-18)/22)
neb=clip(neb*(1+f*np.where(f>0,clip((0.97-neb.max(0))/0.20),1))[None])
# ---- painted detail (synthetic, smooth procedural noise: filaments, not grain)
rng=np.random.default_rng(410)
def vnoise(u,v,nc,nr):                       # value noise, periodic in u
    g=rng.random((nr,nc)).astype('float32')
    i=np.floor(u).astype(np.int32); j=np.floor(v).astype(np.int32); fu=u-i; fv=v-j
    fu=fu*fu*(3-2*fu); fv=fv*fv*(3-2*fv)
    i0=i%nc; i1=(i+1)%nc; j0=j%nr; j1=(j+1)%nr
    return ((g[j0,i0]*(1-fu)+g[j0,i1]*fu)*(1-fv)+(g[j1,i0]*(1-fu)+g[j1,i1]*fu)*fv).astype('float32')
yy,xx=np.mgrid[0:H,0:Wd].astype('float32')
def fbm(x,y,cell,octs=4,ridge=False,gain=0.55):
    out=0; amp=1; tot=0
    for o in range(octs):
        s=cell/2**o; n=vnoise(x/s+o*7.3,y/s+o*3.1,2048,2048)
        if ridge: n=1-np.abs(2*n-1)
        out=out+amp*n; tot+=amp; amp*=gain
    return (out/tot).astype('float32')
wx=(fbm(xx,yy,220)-0.5)*170+(fbm(xx,yy,60,3)-0.5)*40; wy=(fbm(yy,xx,220)-0.5)*170+(fbm(yy,xx,60,3)-0.5)*40
X=xx+wx; Y=yy+wy
CX,CY=1830,1030
ang=(np.arctan2(Y-CY,X-CX)/(2*np.pi)+0.5).astype('float32'); rad=np.hypot(X-CX,Y-CY).astype('float32')
def arcs(cu,cr,octs=3):                      # ridges stretched along the shell
    out=0; amp=1; tot=0
    for o in range(octs):
        nc=int(round(4400/(cu/2**o))); n=vnoise(ang*nc,rad/(cr/2**o)+o*11.7,nc,2048)
        out=out+amp*(1-np.abs(2*n-1)); tot+=amp; amp*=0.5
    return (out/tot).astype('float32')
lum=sb(neb.max(0),14)
P=clip((lum-0.11)/0.22)
shell=clip(P*(1-mb)*clip((rad-230)/150)*clip((1050-rad)/300))
F=clip((arcs(190,46)-0.62)/0.36)**2.2
F2=clip((arcs(100,26)-0.66)/0.32)**2.5
F=blur(F,1.6); F2=blur(F2,2.4)
patch=clip((fbm(X,Y,170,3)-0.40)/0.25)        # filaments come and go, never a regular comb
neb=clip(neb*(1+PAINT*shell*(0.50*(F*patch-0.10)+0.14*(F2*patch-0.06)))[None])
gold=np.array([1.0,0.76,0.40],'float32')[:,None,None]
neb=clip(1-(1-neb)*(1-PAINT*gold*(shell*patch*(0.28*F+0.08*F2)*clip(lum/0.45))[None]))
if NAT:
    Lm=sb(neb.mean(0),40); Ls=blur(neb.mean(0),3)
    M=clip(((Lm-Ls)/(Lm+0.02)-0.22)*4)*clip((Lm-0.20)/0.12)*clip((620-np.hypot(xx-1900,yy-1070))/200)
    M=blur(M.astype('float32'),1.5); M=(M*clip((blur(M,11)-0.22)*5)).astype('float32')
    zone=clip(sb(M,14)*5)                                   # the globules and a narrow margin
    Lu=neb.mean(0).astype('float32'); U=np.clip(Lu-blur(Lu,2.4),-0.045,0.045)
    gate=clip((np.abs(U)-0.004)/0.008)                      # only real edges, not faint texture
    neb=clip(neb*(1+1.25*U*gate*zone/(Lu+0.05))[None])
else:
    # centre: soft folds and a few thin pale wisps
    fold=fbm(X*1.0,Y*1.5,150,4); core=clip(mb*1.1)*clip((lum-0.20)/0.2)
    neb=clip(neb*(1+core*0.34*(fold-0.5))[None])
    wisp=clip((fbm(X+wy,Y*2.2+wx,120,4,ridge=True)-0.70)/0.22)**2.2*clip((fbm(Y,X,190,3)-0.42)/0.22)
    wisp=blur(wisp.astype('float32'),3.5)
    pale=np.array([0.80,0.95,1.0],'float32')[:,None,None]
    neb=clip(1-(1-neb)*(1-pale*(0.22*wisp*core)[None]))
    # dust threads near the globules
    Lm=sb(neb.mean(0),40); Ls=blur(neb.mean(0),3)
    M=clip(((Lm-Ls)/(Lm+0.02)-0.22)*4)*clip((Lm-0.20)/0.12)*clip((620-np.hypot(xx-1900,yy-1070))/200)
    M=blur(M.astype('float32'),1.5)
    M=(M*clip((blur(M,11)-0.22)*5)).astype('float32')
    nearM=clip(sb(M,45)*5)
    thr_=clip((fbm(X*1.7+wy,Y,70,4,ridge=True)-0.72)/0.2)**1.8*nearM*core
    neb=clip(neb*(1-0.0*thr_[None]*np.array([0.30,0.42,0.52],'float32')[:,None,None]))
    # bright rims on the globules, on the side facing the light (toward upper left, the cluster)
    ux,uy=-0.80,-0.60
    sh=lambda x,k: np.roll(x,(int(round(-uy*k)),int(round(-ux*k))),axis=(0,1))
    rim=clip(M-sh(M,9))+0.6*clip(sh(M,-5)-M)
    rim=blur(clip(rim).astype('float32'),1.6)*(0.55+0.6*fbm(xx,yy,14,2))
    cream=np.array([1.0,0.84,0.55],'float32')[:,None,None]
    neb=clip(1-(1-neb)*(1-cream*(0.48*clip(rim))[None]))
    # two tadpole pillars: bright head toward the cluster, tapering tail away from it
    def tadpole(hx,hy,dx,dy,ln,wd):
        global neb
        n=np.hypot(dx,dy); dx,dy=dx/n,dy/n
        qx=X*0.55+xx*0.45-hx+(fbm(xx,yy,22,3)-0.5)*14; qy=Y*0.55+yy*0.45-hy+(fbm(yy,xx,22,3)-0.5)*14
        t=qx*dx+qy*dy; s=-qx*dy+qy*dx+np.sin(np.clip(t,0,ln)/ln*3.3)*wd*0.55
        tt=clip(t/ln); width=wd*(1-0.82*tt)+2
        body=np.exp(-(s/width)**2)*np.where(t<0,np.exp(-(t/(wd*0.75))**2),clip((ln-t)/(ln*0.45)))
        head=np.exp(-((t+wd*0.15)**2+s**2)/(wd*0.8)**2)
        edge=np.exp(-((np.abs(s)-width*0.75)/3.0)**2)*clip((ln*0.7-t)/(ln*0.5))*clip((t+wd*0.5)/wd)
        tex=0.6+0.7*fbm(X,Y,12,3)
        halo=np.exp(-(qx**2+qy**2)/(wd*3.2)**2)
        neb=clip(neb*(1-0.30*halo[None]))
        glow=clip((0.70*body+0.45*head+0.12*edge)*tex)
        gl=blur(glow,2.0)
        neb=clip(1-(1-neb)*(1-gold*(0.80*gl)[None]))
        knot=np.exp(-((t-wd*0.7)**2+(s*1.4)**2)/(wd*0.55)**2)
        neb=clip(neb*(1-0.0*knot[None]*np.array([0.6,0.85,1.0],'float32')[:,None,None]))
    tadpole(1905,922,-0.55,-0.84,125,15)
    tadpole(1838,1008,-0.88,-0.47,105,13)
# ---- turn clockwise, crop 9:16, calm the sky under the nebula for the signature panel
rot=lambda x: np.rot90(x,-1,axes=(1,2))
neb=rot(neb); st=rot(st)
x0,y0,cw,ch=[int(v) for v in sys.argv[sys.argv.index('--frame')+1].split(',')] if '--frame' in sys.argv else (155,290,1980,3520)
neb=np.array(neb[:,y0:y0+ch,x0:x0+cw]); st=np.array(st[:,y0:y0+ch,x0:x0+cw])
base=np.array([0.062,0.064,0.074],'float32')[:,None,None]
yc,xc=np.mgrid[0:ch,0:cw].astype('float32')
t=np.clip((yc+y0-2540)/520,0,1); fade=1-t*t*(3-2*t)
t=np.clip((np.hypot((xc+x0-1084)/1.0,(yc+y0-1850)/1.25)-940)/330,0,1); fade=fade*(1-0.85*t*t*(3-2*t))
neb=clip(base+(neb-base)*fade[None].astype('float32'))
TW,TH=3375,int(round(ch*3375/cw))
up=lambda x,f: np.stack([clip(np.asarray(Image.fromarray(c.astype('float32')).resize((TW,TH),f))) for c in x])
neb=up(neb,Image.LANCZOS); st=up(st,Image.BICUBIC); fin=clip(1-(1-neb)*(1-st))
for n,x in (('STARLESS',neb),('STARS',st),('FINAL',fin)):
    write_fits(OUT+'/IC410_%s_9x16.fit'%n,np.ascontiguousarray(x[:, ::-1]))
Image.fromarray((fin.transpose(1,2,0)*255+0.5).astype('uint8')).save(OUT+'/IC410_FINAL_9x16_clean.jpg',quality=95,subsampling=0)
Image.fromarray((fin.transpose(1,2,0)*255+0.5).astype('uint8')).resize((1125,2000),1).save(W+'/f916.jpg',quality=93)
Image.fromarray((fin.transpose(1,2,0)*255+0.5).astype('uint8')).crop((900,1100,2500,2700)).save(W+'/f916_100.jpg',quality=93)
open(OUT+'/README.txt','w').write('IC 410 final, natural centre: painted filaments in the outer shell only; globules as stacked with edges sharpened. 9:16, 3375 x 6000. Script: tadpole_final.py --natural\n' if NAT else "IC 410 final, 9:16, 3375 x 6000. Vivid gold and azure, translucent centre, stack detail, plus PAINTED artistic detail\n(shell filaments, centre wisps, globule rims, two tadpole pillars: synthetic, not in the stack). Turned 90 deg clockwise.\nFINAL = Screen(STARLESS, STARS). Script: tadpole_final.py\n")
print('ok')

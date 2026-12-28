#!/usr/bin/env python3
"""Normalize the bloated glows of stars OTHER than the Pleiades principals, then recombine (Screen).
The big glows live in the starless layer (StarNet leaves them), so: for every non-principal star with a wide glow,
the glow is flattened to the local sky and a compact star of the original centre colour is drawn back.
Usage: m45_star_normalize.py workdir [--wth 0.16 --hr 62 --hf 40 --ssig 3.2 --bgmax 0.10 --prot 70]
workdir = m45_stretch.py output (stars.fit, neb_stretched.fit, final.fit)"""
import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import numpy as np
from PIL import Image
from make_sho import read_fits, write_fits, blur, _maxfilt
W=sys.argv[1]; o=dict(zip(sys.argv[2::2],sys.argv[3::2])); g=lambda k,d: float(o.get(k,d))
st=np.clip(read_fits(W+'/stars.fit'),0,1); neb=read_fits(W+'/neb_stretched.fit').copy(); fin0=read_fits(W+'/final.fit'); H,Wd=st.shape[1:]; s=2.544
P=[(834,325),(697,407),(1003,410),(1013,498),(893,540),(966,589),(885,632),(503,383),(503,425)]   # principals (preview px, 1500 wide), left alone
yy,xx=np.mgrid[0:H,0:Wd]; prot=np.zeros((H,Wd),bool)
for px,py in P: prot|=((xx-px*s)**2+(yy-py*s)**2)<(g('--prot',70)*s)**2/6.5   # about 70 px radius at full res
Lf=blur(fin0.mean(0),3.0); Wf=blur(fin0.mean(0),10.0)
pk=(Lf==_maxfilt(Lf,41))&(Lf>0.5)&(Wf>g('--wth',0.16))&~prot
cand=sorted(map(tuple,np.argwhere(pk)),key=lambda t:-Lf[t]); R0=g('--hr',62); R1=g('--hf',40); Ra=int(R0+R1+8); kept=[]
for t in cand:                                   # one peak per star (saturated cores give a plateau)
    if all((t[0]-k[0])**2+(t[1]-k[1])**2>(Ra*0.5)**2 for k in kept): kept.append(t)
def cen(y,x):
    y0,x0=max(y-30,0),max(x-30,0); w=Lf[y0:y+31,x0:x+31]; w=np.where(w>0.8*Lf[y,x],w,0); a,b=np.mgrid[y0:y0+w.shape[0],x0:x0+w.shape[1]]
    return int(round((w*a).sum()/w.sum())),int(round((w*b).sum()/w.sum()))
n_h=0; redraw=np.zeros_like(st)   # compact stars are collected in their own layer (never put back into the starless)
for y,x in [cen(*t) for t in kept]:
    y0,y1,x0,x1=max(y-Ra-14,0),min(y+Ra+15,H),max(x-Ra-14,0),min(x+Ra+15,Wd)
    d=np.hypot(yy[y0:y1,x0:x1]-y,xx[y0:y1,x0:x1]-x); ann=(d>Ra)&(d<Ra+14)
    if float(np.median(neb[:,y0:y1,x0:x1][:,ann]))>g('--bgmax',0.10): continue   # inside the nebula: leave alone
    col=np.array([float(fin0[c,max(y-3,0):y+4,max(x-3,0):x+4].max()) for c in range(3)]); col=np.clip(col/max(col.max(),1e-3)*g('--pk',0.98),0,1); sg=g('--ssig',3.2)
    prof=np.exp(-d**2/(2*sg**2))+0.10*np.exp(-d**2/(2*(2.6*sg)**2)); m=np.clip((R0+R1-d)/R1,0,1)
    for c in range(3):
        w=neb[c,y0:y1,x0:x1]; bg=float(np.median(w[ann])); w=w-m*np.clip(w-bg,0,None)
        neb[c,y0:y1,x0:x1]=w; redraw[c,y0:y1,x0:x1]=1-(1-redraw[c,y0:y1,x0:x1])*(1-np.clip(col[c]*prof,0,1))
    n_h+=1
print('candidates',len(kept),'| normalized stars',n_h,'| principals kept',len(P))
write_fits(W+'/neb_halo_flat.fit',neb.astype('float32'))
dm=np.clip(blur((~prot).astype(np.float32),6.0)*1.0,0,1)*(~(_maxfilt(prot.astype(np.float32),9)>0))
st=st*(1-(1-g('--dim',1.0))*dm[None])   # dim the field stars (not the principals)
st=1-(1-st)*(1-redraw); write_fits(W+'/starless_final.fit',neb.astype('float32')); write_fits(W+'/stars_final.fit',st.astype('float32'))
fin=1-(1-neb)*(1-st); write_fits(W+'/final_gr.fit',fin.astype('float32'))
Image.fromarray((np.transpose(np.clip(fin,0,1),(1,2,0))*255+0.5).astype('uint8')).save(W+'/final_gr.jpg',quality=95)

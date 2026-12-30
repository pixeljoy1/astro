#!/usr/bin/env python3
"""Combine two finished DWARF Horsehead stacks: Siril star alignment (max framing), tone-match the short one to the long one,
exposure-weighted mean with feathered edges. Usage: horse_combine.py long.fits short_trailfree.npy workdir out.fits"""
import sys,os
import numpy as np
from PIL import Image
from make_sho import read_fits, write_fits, run_siril, blur
longf,shortf,W,out=sys.argv[1:5]; os.makedirs(W,exist_ok=True)
def save(p,x): write_fits(p,np.ascontiguousarray(x[:, ::-1]))
def load(p): return read_fits(p)[:, ::-1]
P=320
save(W+'/c_00001.fit',np.pad(load(longf),((0,0),(P,P),(P,P)))); save(W+'/c_00002.fit',np.pad(np.load(shortf),((0,0),(P,P),(P,P))))
run_siril(W,'requires 1.2.0\nset32bits\nsetext fit\nsetref c_ 1\nregister c_ -interp=lanczos4\n')
L=np.clip(load(W+'/r_c_00001.fit'),0,1).copy(); S=np.clip(load(W+'/r_c_00002.fit'),0,1).copy()
_,H,Wd=L.shape; mL=L.max(0)>0.005; mS=S.max(0)>0.005
def erode(m,r):   # pull the mask in by r px (drops interpolated border pixels)
    o=m.copy()
    for k in range(1,r+1): o&=np.roll(m,k,0)&np.roll(m,-k,0)&np.roll(m,k,1)&np.roll(m,-k,1)
    return o
mL,mS=erode(mL,6),erode(mS,6)
ys_,xs_=np.where(mL|mS); y0,y1,x0,x1=ys_.min(),ys_.max()+1,xs_.min(),xs_.max()+1      # trim canvas to the combined area
L,S,mL,mS=L[:,y0:y1,x0:x1],S[:,y0:y1,x0:x1],mL[y0:y1,x0:x1],mS[y0:y1,x0:x1]; _,H,Wd=L.shape
both=erode(mL&mS,20)
q=np.r_[0.1,1,np.arange(5,100,5),99,99.5,99.9]
for c in range(3):          # monotone tone curve short -> long, measured where they overlap
    xs=np.percentile(S[c][both],q); ys=np.percentile(L[c][both],q)
    S[c]=np.interp(S[c],np.r_[0,xs,1],np.r_[0,ys,1])
def ramp(m,s=45):
    sm=np.asarray(Image.fromarray(m.astype('float32')).resize((Wd//4,H//4),Image.BOX)).copy()
    p=np.pad(sm,int(s),mode='edge'); b=blur(p,s/3)[int(s):-int(s),int(s):-int(s)]
    b=np.asarray(Image.fromarray(b.astype('float32')).resize((Wd,H),Image.BICUBIC))
    return np.clip((b-0.5)*2,0.002,1)*m
# frame edges on the canvas edge need no feathering: pad in ramp() with edge values handles that
wL=5550*ramp(mL); wS=720*ramp(mS); tot=wL+wS
C=(L*wL+S*wS)/np.maximum(tot,1e-9)
empty=tot<=0
fill=np.array([np.percentile(C[c][~empty],30) for c in range(3)],'float32')
C=np.where(empty[None],fill[:,None,None],C).astype('float32')
save(out,C)
ys_,xs_=np.where(mL); ys2,xs2=np.where(mS)
Image.fromarray((np.clip(C,0,1).transpose(1,2,0)*255).astype('uint8')).save(W+'/combined_view.jpg',quality=92)
print('canvas',Wd,H,'long at x',xs_.min()-6,'y',ys_.min()-6,'| short at x',xs2.min()-6,'y',ys2.min()-6,'| overlap',round(float(both.mean()),3),'empty %',round(float(empty.mean())*100,2))

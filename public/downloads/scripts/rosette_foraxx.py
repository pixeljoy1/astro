#!/usr/bin/env python3
"""Dynamic Foraxx copper-bronze / icy steel-blue render of a DWARF Duo-Band stack, stars heavily suppressed (follows a manual Siril recipe).
Usage: rosette_foraxx.py <stack.fits> <workdir> [--x0 143 --y0 60 --w 3375 --h 2250] [--ha-a 8 --o-a 10 --hg 1.2 --og 1.6] [--sky 0.055] [--mixhoo 0.2] ..."""
import sys,os; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import numpy as np
from PIL import Image
from make_sho import read_fits, write_fits, run_siril, starnet, fwd, inv, blur, norm, _maxfilt, _fit
src,W=sys.argv[1:3]; o=dict(zip(sys.argv[3::2],sys.argv[4::2])); g=lambda k,d: float(o.get(k,d)); os.makedirs(W,exist_ok=True)
x0,y0,w,h=int(g('--x0',143)),int(g('--y0',60)),int(g('--w',3375)),int(g('--h',2250))
a=read_fits(src); C,H,Wd=a.shape; yy,xx=np.mgrid[0:H,0:Wd]
# 1-2. trim edges, background: plane fit on the outer sky columns (stack is flat), identical offset in R,G,B = neutral
bg=[]
if o.get('--bg','cols')=='low':
    # lowest-envelope sky model: block medians (stars ignored), keep the darkest blocks, quadratic fit per channel
    B=64; gh,gw=H//B,Wd//B
    for c in range(3):
        bm=np.median(a[c][:gh*B,:gw*B].reshape(gh,B,gw,B).transpose(0,2,1,3).reshape(gh,gw,-1),axis=2)
        gy,gx=np.mgrid[0:gh,0:gw]; u=(gx*B+B/2)/Wd; v=(gy*B+B/2)/H
        keep=np.ones(bm.shape,bool)
        for it in range(6):
            M=np.stack([np.ones(keep.sum()),u[keep],v[keep],u[keep]**2,u[keep]*v[keep],v[keep]**2],1); co,*_=np.linalg.lstsq(M,bm[keep],rcond=None)
            pred=np.stack([np.ones(bm.size),u.ravel(),v.ravel(),u.ravel()**2,(u*v).ravel(),(v**2).ravel()],1)@co; r=(bm.ravel()-pred).reshape(bm.shape)
            sd=1.4826*np.median(abs(r[keep])); keep=r<g('--bg-up',0.5)*sd+0.0
        U=xx/Wd; V=yy/H; model=co[0]+co[1]*U+co[2]*V+co[3]*U**2+co[4]*U*V+co[5]*V**2
        bg.append((a[c]-model+0.002)[y0:y0+h,x0:x0+w])
else:
    msk=((xx<700)|(xx>2950))
    for c in range(3):
        ch=a[c]; v=ch[msk]; med=np.median(v); sd=1.4826*np.median(abs(v-med)); ok=msk&(abs(ch-med)<3*sd)
        A=np.stack([np.ones(ok.sum()),xx[ok]/Wd,yy[ok]/H],1); co,*_=np.linalg.lstsq(A,ch[ok],rcond=None)
        bg.append((ch-(co[0]+co[1]*xx/Wd+co[2]*yy/H)+0.002)[y0:y0+h,x0:x0+w])
bg=np.stack(bg).astype('float32')
# 3. star removal before stretching
Nn=float(np.percentile(bg,99.99)); s=0.01
sl=inv(np.clip(starnet(np.clip(fwd(np.clip(bg,0,None)/Nn,s),0,1),'fx',W),0,1),s)*Nn; sl=np.minimum(sl,bg).astype('float32'); stars=np.clip(bg-sl,0,None)
# 4. Ha = R, O3 = 0.65 G + 0.35 B
Ha=sl[0]; O3=np.clip(0.65*sl[1]+0.35*sl[2]-g('--k',0.0)*(sl[0]-np.percentile(sl[0],20)),0,None)   # --k removes the Ha leak that G/B pick up
# 5. independent stretches, floors pinned at zero (the equal sky pedestal is added at the end)
hi=g('--hi',99.9); Hs=norm(blur(Ha,g('--h-blur',1.0)),g('--ha-a',8),hi=hi,floor_sd=0.8)**g('--hg',1.2); Os=norm(blur(O3,g('--o-blur',2.0)),g('--o-a',10),hi=hi,floor_sd=0.8)**g('--og',1.6)
# 6. Foraxx HOO
if g('--gate',0)>0: Os=Os*np.clip(blur(Hs,g('--gate-blur',8))/g('--gate',0.1),0,1)   # OIII only where hydrogen exists (it is noise elsewhere)
x=Hs*Os; t=np.power(np.clip(x,1e-6,1),1-x)
R=Hs; G=t*Hs+(1-t)*Os; B=0.90*Os+0.10*Hs
mh=g('--mixhoo',0.2)      # blend of standard HOO to mute the copper
R=(1-mh)*R+mh*Hs; G=(1-mh)*G+mh*(0.35*Hs+0.65*Os); B=(1-mh)*B+mh*Os
neb=np.clip(np.stack([R,G,B]),0,1)
# copper grade: scale the Ha-driven part of G and B so petals sit at burnt copper (R > G > B) instead of red/magenta
cg=g('--cg',1.0)
if cg!=1.0: neb[1]=np.clip(neb[1]*(1+(cg-1)*Hs*(1-Os)),0,1)
sat=g('--sat',1.0)
if sat!=1.0:
    Lm=neb.mean(0); neb=np.clip(Lm+(neb-Lm)*sat,0,1)
# 7. scnr average neutral 0.8, local contrast, Siril denoise 0.60
amt=0.8; neb[1]=neb[1]*(1-amt)+amt*np.minimum(neb[1],(neb[0]+neb[2])/2) if g('--scnr',1)>0 else neb[1]
L=neb.mean(0); cl=g('--clarity',1.0); Lc=L+cl*(0.55*(L-blur(L,3.0))+0.35*(L-blur(L,10.0))); ratio=np.where(L>0.02,np.clip(Lc,0,1)/np.maximum(L,1e-4),1.0); neb=np.clip(neb*ratio[None],0,1)
fr=int(g('--fill',0))
if fr>0:   # grey closing: fills the dark pinholes StarNet leaves where stars were
    for c in range(3): neb[c]=np.maximum(neb[c],-_maxfilt(-_maxfilt(neb[c],fr),fr))
write_fits(W+'/t.fit',neb.astype('float32')); run_siril(W,'requires 1.2.0\nload t\ndenoise -mod='+str(g('--dn',0.60))+'\nsave t_dn\n'); neb=np.clip(read_fits(W+'/t_dn.fit'),0,1)
# remove StarNet haze blobs left in dark sky, then fade colour to neutral in the faintest sky
sm=neb.max(0)[::4,::4]; BR=int(g('--blob-rad',10)); er_=-_maxfilt(-sm,BR); op=_maxfilt(er_,BR); bm=((sm-op)>g('--blob-t',0.08))&(blur(sm,20)<0.08)
if bm.any():
    w4=_fit(np.kron((_maxfilt(bm.astype(np.float32),4)>0).astype(np.float32),np.ones((4,4),np.float32)),h,w); w4=np.clip(blur(w4,3)*1.5,0,1)
    for c in range(3):
        oc=_fit(np.kron(_maxfilt(-_maxfilt(-neb[c][::4,::4],BR),BR),np.ones((4,4),np.float32)),h,w); neb[c]=neb[c]*(1-w4)+np.minimum(neb[c],oc)*w4
    print('sky blobs removed (quarter-res px):',int(bm.sum()))
# cap the haze disc StarNet leaves at the brightest stars (down to the ring of sky around each one)
Ls_=stars.max(0); fl_=blur(Ls_,6); cand=np.argwhere(Ls_==_maxfilt(Ls_,15)); cand=cand[np.argsort(-fl_[cand[:,0],cand[:,1]])][:int(g('--hs-n',14))]; Rr=g('--halo-r',130); yy2,xx2=np.mgrid[0:h,0:w]; ncap=0
for (py,pw) in cand:
    r=int(Rr*1.6); ya,yb,xa,xb=max(py-r,0),min(py+r+1,h),max(pw-r,0),min(pw+r+1,w)
    d=np.hypot(yy2[ya:yb,xa:xb]-py,xx2[ya:yb,xa:xb]-pw); ring=(d>1.25*Rr)&(d<1.7*Rr)
    if ring.sum()<80: continue
    if max(neb[c,ya:yb,xa:xb][ring].mean() for c in range(3))>g('--ring-max',0.10): continue    # only haze sitting in dark sky
    inner=d<0.6*Rr
    if max(neb[c,ya:yb,xa:xb][inner].mean()-neb[c,ya:yb,xa:xb][ring].mean() for c in range(3))<0.08: continue   # and only if there really is a blob
    wgt=np.clip((1.1*Rr-d)/(0.4*Rr),0,1)
    for c in range(3):
        cap=np.median(neb[c,ya:yb,xa:xb][ring]); sub=neb[c,ya:yb,xa:xb]; neb[c,ya:yb,xa:xb]=np.where(sub>cap,sub*(1-wgt)+cap*wgt,sub)
    ncap+=1
print('star haze discs capped:',ncap)
Ln=neb.mean(0); fl=g('--floor',0.06); kf=np.clip((blur(Ln,6)-fl*0.4)/fl,0,1); neb=np.clip(Ln+(neb-Ln)*kf,0,1)
sky=g('--sky',0.055)
if g('--nsm',0)>0:   # extra chroma smoothing after denoise (colour noise only, luminance kept)
    Ld=neb.mean(0); neb=np.clip(np.stack([Ld+blur(neb[c]-Ld,g('--nsm',0)) for c in range(3)]),0,1)
neb=(neb*(1-sky)+sky).astype('float32')
# 8. stars: gentle stretch, drop faint clutter, erode to pinpoints, x0.72, scnr, screen
St=np.clip(stars/np.percentile(stars,g('--star-hi',99.95)),0,1); a_s=g('--star-a',25); St=np.arcsinh(a_s*St)/np.arcsinh(a_s)
St=np.stack([np.clip(St[c]-g('--halo',1.0)*blur(St[c],g('--halo-s',9)),0,1) for c in range(3)])   # strip the broad glow, keep the cores
St=np.clip((St-g('--star-floor',0.08))/(1-g('--star-floor',0.08)),0,1)
p=np.pad(St,((0,0),(1,1),(1,1)),mode='edge'); er=St.copy()
for dy in (0,1,2):
    for dx in (0,1,2): er=np.minimum(er,p[:,dy:dy+h,dx:dx+w])
if g('--erode',1)<1: er=g('--erode',1)*er+(1-g('--erode',1))*St   # partial erosion for dense fields
St=er*g('--star-mult',0.72)
St[1]=St[1]*0.2+0.8*np.minimum(St[1],(St[0]+St[2])/2)
St=np.clip(St,0,1).astype('float32'); fin=1-(1-neb)*(1-St)
write_fits(W+'/neb.fit',neb); write_fits(W+'/stars.fit',St); write_fits(W+'/final.fit',fin.astype('float32'))
run_siril(W,'requires 1.2.0\nload final\nsavetif final\n')
Image.fromarray((np.transpose(np.clip(fin,0,1),(1,2,0))*255+0.5).astype('uint8')).save(W+'/preview.jpg',quality=95)
Lb=blur(fin.mean(0),8); m=Lb<=np.percentile(Lb,8)
print('sky (darkest 8%) median 0-255:',[round(float(np.median(fin[c][m]))*255,1) for c in range(3)])

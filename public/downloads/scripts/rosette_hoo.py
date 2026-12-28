#!/usr/bin/env python3
"""Natural HOO crimson-magenta / violet-blue render of a DWARF Duo-Band stack (cropped, bg-cleaned) following a manual Siril recipe.
Usage: rosette_hoo.py <workdir with 01_cropped.fit + 02_bg_clean.fit> [--ha-a 25] [--o-a 35] [--sky 0.065] [--dn 0.55] [--star-a 60]"""
import sys,os; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import numpy as np
from PIL import Image
from make_sho import read_fits, write_fits, run_siril, starnet, fwd, inv, blur, norm
W=sys.argv[1]; o=dict(zip(sys.argv[2::2],sys.argv[3::2])); g=lambda k,d: float(o.get(k,d))
TAG=o.get('--tag','Rosette_NGC2237_HOO')
ha_a,o_a,sky_t,dn,star_a=g('--ha-a',25),g('--o-a',35),g('--sky',0.065),g('--dn',0.55),g('--star-a',60)
crop=read_fits(W+'/01_cropped.fit'); bg=read_fits(W+'/02_bg_clean.fit')
# 3. star removal before stretching (StarNet2 on an arcsinh temp stretch, converted back to linear)
Nn=float(np.percentile(bg,99.99)); s=0.01
sl=inv(np.clip(starnet(np.clip(fwd(np.clip(bg,0,None)/Nn,s),0,1),'rs',W),0,1),s)*Nn
sl=np.minimum(sl,bg).astype('float32'); stars=np.clip(bg-sl,0,None)
write_fits(W+'/starless_02_bg_clean.fit',sl); write_fits(W+'/starmask_02_bg_clean.fit',stars.astype('float32'))
# 4. Ha = R, O3 = 0.65 G + 0.35 B
Ha=sl[0]; O3=np.clip(0.65*sl[1]+0.35*sl[2]-g('--k',0.0)*(sl[0]-np.percentile(sl[0],20)),0,None)   # --k removes the Ha leak (Ha-dominant targets)
write_fits(W+'/Ha.fit',Ha[None].astype('float32')); write_fits(W+'/O3.fit',O3[None].astype('float32'))
# 5. independent stretches, floors pinned to zero so the sky can be set equally in all channels later
hi=g('--hi',99.9); Hs=norm(blur(Ha,g('--h-blur',1.0)),ha_a,hi=hi,floor_sd=0.8)**g('--hg',1.25); Os=norm(blur(O3,g('--o-blur',2.0)),o_a,hi=hi,floor_sd=0.8)**g('--og',1.4)
write_fits(W+'/Ha_stretched.fit',Hs[None].astype('float32')); write_fits(W+'/O3_stretched.fit',Os[None].astype('float32'))
if g('--gate',0)>0: Os=Os*np.clip(blur(Hs,g('--gate-blur',8))/g('--gate',0.1),0,1)   # no OIII where there is no hydrogen (noise, not nebula)
# 6. HOO crimson-magenta + violet-blue
R=Hs; G=g('--gh',0.15)*Hs+g('--go',0.35)*Os; B=(1-g('--bh',0.25))*Os+g('--bh',0.25)*Hs
neb=np.clip(np.stack([R,G,B]),0,1); write_fits(W+'/03_hoo_starless.fit',neb.astype('float32'))
# 7. scnr average neutral 0.7, wavelet-style local contrast, denoise
amt=0.7; neb[1]=neb[1]*(1-amt)+amt*np.minimum(neb[1],(neb[0]+neb[2])/2)
L=neb.mean(0); sh=g('--sharp',1.0); Lc=L+sh*(0.55*(L-blur(L,3.0))+0.35*(L-blur(L,10.0))); ratio=np.clip(Lc,0,1)/np.maximum(L,1e-4); ratio=np.where(L>0.02,ratio,1.0)
neb=np.clip(neb*ratio[None],0,1); write_fits(W+'/04_tmp.fit',neb.astype('float32'))
run_siril(W,f'requires 1.2.0\nload 04_tmp\ndenoise -mod={dn}\nsave 04_dn\n'); neb=np.clip(read_fits(W+'/04_dn.fit'),0,1)
if g('--cfloor',0)>0:
    Ln=neb.mean(0); kf=np.clip((blur(Ln,6)-0.4*g('--cfloor',0))/g('--cfloor',0),0,1); neb=np.clip(Ln+(neb-Ln)*kf,0,1)
neb=neb*(1-sky_t)+sky_t          # neutral sky pedestal, identical in R, G and B
write_fits(W+'/04_hoo_starless_clean.fit',neb.astype('float32'))
# 8. stars: stretch, scnr on the star layer, screen blend
St=np.clip(stars/np.percentile(stars,g('--star-hi',99.8)),0,1); St=np.arcsinh(star_a*St)/np.arcsinh(star_a)
St[1]=St[1]*(1-amt)+amt*np.minimum(St[1],(St[0]+St[2])/2)*1.0
St=np.clip(St,0,1); write_fits(W+'/starmask_stretched.fit',St.astype('float32'))
fin=1-(1-neb)*(1-St)
write_fits(W+'/'+TAG+'_Final.fit',fin.astype('float32'))
run_siril(W,'requires 1.2.0\nload '+TAG+'_Final\nsavetif '+TAG+'_Final\n')
img=(np.transpose(np.clip(fin,0,1),(1,2,0))*255+0.5).astype('uint8'); Image.fromarray(img).save(W+'/'+TAG+'_Preview.jpg',quality=95)
# report: sky medians = darkest 8% of the blurred luminance (and the four corner patches), 8-bit and 0-1
Lb=blur(fin.mean(0),8); m=Lb<np.percentile(Lb,8)
print('sky (darkest 8%) median RGB 0-1:',[round(float(np.median(fin[c][m])),4) for c in range(3)],'=> 8-bit',[round(float(np.median(fin[c][m]))*255,1) for c in range(3)])

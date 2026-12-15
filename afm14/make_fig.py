import sys, os, numpy as np, torch
sys.argv=['x']
from rank_candidates import *
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
env=oclu.OCLEnvironment(i_platform=0); FFcl.init(env); oclr.init(env)
af=AFMulator(pixPerAngstrome=20,lvec=np.array([[0,0,0],[24,0,0],[0,24,0],[0,0,6.]]),scan_dim=(SIZE,SIZE,20),scan_window=((2,2,6),(26,26,8)),amplitude=1.0,df_steps=10,initFF=True); af.npbc=(0,0,0)
stack=load_folder('PTCDA'); real=real_feats(stack,0.125,8)
sim=highpass(smooth(simulate(af,'library/refs/TRUE_PTCDA.xyz',5.0),1.5))
sim=sim.flip(-1); rot=rotations(sim,np.array([258.0]))[0]       # best pose found by the search (mirror, 258 deg)
Fr=torch.fft.rfft2(real); Fs=torch.fft.rfft2(rot)
cc=torch.fft.irfft2(Fr[:,None]*Fs[None].conj(),s=(SIZE,SIZE)).abs()  # (8,10,H,W)
k,j=np.unravel_index(int(cc.flatten(2).amax(-1).argmax()),cc.shape[:2]); flat=int(cc[k,j].argmax()); dy,dx=divmod(flat,SIZE)
shifted=torch.roll(rot[j],shifts=(dy,dx),dims=(0,1))   # circular shift that maximises correlation
ncc=float(cc[k,j].max())/(SIZE*SIZE); print('pair',k,j,'shift',dy,dx,'ncc',round(ncc,3))
r=real[k].cpu().numpy(); s=shifted.cpu().numpy()
# sign for display: the match is |NCC|, so flip sim if anti-correlated
sign=np.sign((r*s).sum()); s=s*sign
norm=lambda a:(a-a.mean())/a.std()
r,s=norm(r),norm(s)
fig,ax=plt.subplots(1,3,figsize=(11,4))
ax[0].imshow(r,cmap='gray',vmin=-2.5,vmax=2.5); ax[0].set_title('real image (one slice, high-passed)')
ax[1].imshow(s,cmap='gray',vmin=-2.5,vmax=2.5); ax[1].set_title('simulated PTCDA, best pose')
rgb=np.zeros(r.shape+(3,)); rgb[...,0]=np.clip(r/4+.5,0,1); rgb[...,1]=np.clip(s/4+.5,0,1); rgb[...,2]=np.clip(s/8+r/8+.25,0,1)
ax[2].imshow(rgb); ax[2].set_title('overlay (red = real, green = simulated)')
for a in ax: a.axis('off')
fig.tight_layout(); fig.savefig('../repo/docs/img/match_ptcda.png',dpi=90)

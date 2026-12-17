import sys,os,numpy as np
sys.path[:0]=['../Graph-AFM/ProbeParticleModel','../Graph-AFM/src']
from pyProbeParticle import oclUtils as oclu, fieldOCL as FFcl, RelaxOpenCL as oclr
from pyProbeParticle.AFMulatorOCL_Simple import AFMulator
from pyProbeParticle.GeneratorOCL_Simple2 import InverseAFMtrainer
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
env=oclu.OCLEnvironment(i_platform=0); FFcl.init(env); oclr.init(env)
af=AFMulator(pixPerAngstrome=20,lvec=np.array([[0,0,0],[24,0,0],[0,24,0],[0,0,6.]]),scan_dim=(192,192,20),scan_window=((2,2,6),(26,26,8)),amplitude=1.0,df_steps=10,initFF=True); af.npbc=(0,0,0)
rows=[]
for dist in (4.9,5.3,5.7):
    t=InverseAFMtrainer(af,[],['../Graph-AFM/data/ptcda.xyz'],batch_size=1,distAbove=dist,iZPPs=[8],Qs=[[-10,20,-10,0]],QZs=[[0.1,0,-0.1,0]])
    X,Y,m=next(iter(t)); rows.append(X[0][0])
fig,ax=plt.subplots(3,5,figsize=(15,9))
for i,X in enumerate(rows):
    for j,k in enumerate([0,2,4,6,9]):
        ax[i,j].imshow(X[...,k].T,origin='lower',cmap='gray'); ax[i,j].axis('off'); ax[i,j].set_title(f'dist {(4.9,5.3,5.7)[i]} slice {k}')
fig.savefig('/tmp/sim_ptcda.png',dpi=55)

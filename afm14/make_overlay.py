"""Overlay figure for one ranking result: real slice | best simulated pose | overlay | candidate structure.
usage: python make_overlay.py <folder> <rank_json> <out.png> [rank_index]"""
import sys, os, json, numpy as np, torch
folder, rj, out = sys.argv[1:4]; ri = int(sys.argv[4]) if len(sys.argv) > 4 else 0
sys.argv = ['x']
from rank_candidates import *
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
final = json.load(open(rj))['final']
name, score, d, px, ang, mir, z = final[ri][:7]
path = [p for p in glob.glob('library/*/*.xyz') if os.path.basename(p) == name][0]
env = oclu.OCLEnvironment(i_platform=0); FFcl.init(env); oclr.init(env)
af = AFMulator(pixPerAngstrome=20, lvec=np.array([[0,0,0],[24,0,0],[0,24,0],[0,0,6.]]), scan_dim=(SIZE,SIZE,20), scan_window=((2,2,6),(26,26,8)), amplitude=1.0, df_steps=10, initFF=True); af.npbc = (0,0,0)
stack = load_folder(folder); real = real_feats(stack, px, 8)
sim = highpass(smooth(simulate(af, path, d), 1.5))
if mir: sim = sim.flip(-1)
rot = rotations(sim, np.array([float(ang)]))[0]
Fr = torch.fft.rfft2(real); Fs = torch.fft.rfft2(rot)
cc = torch.fft.irfft2(Fr[:, None] * Fs[None].conj(), s=(SIZE, SIZE))
ccabs = cc.abs(); k, j = np.unravel_index(int(ccabs.flatten(2).amax(-1).argmax()), ccabs.shape[:2])
dy, dx = divmod(int(ccabs[k, j].argmax()), SIZE); sh = torch.roll(rot[j], shifts=(dy, dx), dims=(0, 1))
r = real[k].cpu().numpy(); s = sh.cpu().numpy(); s = s * np.sign((r * s).sum())
nz = lambda a: (a - a.mean()) / a.std(); r, s = nz(r), nz(s)
fig, ax = plt.subplots(1, 4, figsize=(15, 4))
ax[0].imshow(r, cmap='gray', vmin=-2.5, vmax=2.5); ax[0].set_title(f'{folder}: real slice {k}')
ax[1].imshow(s, cmap='gray', vmin=-2.5, vmax=2.5); ax[1].set_title(f'{name[:-4]}  score {score:.3f}, px {px}, d {d}')
rgb = np.zeros(r.shape + (3,)); rgb[..., 0] = np.clip(r/4+.5, 0, 1); rgb[..., 1] = np.clip(s/4+.5, 0, 1); rgb[..., 2] = np.clip((s+r)/8+.25, 0, 1)
ax[2].imshow(rgb); ax[2].set_title('overlay (red real, green sim)')
xyz = np.array([[float(v) for v in l.split()[1:3]] for l in open(path).read().splitlines()[2:] if len(l.split()) >= 4])
sy = [l.split()[0] for l in open(path).read().splitlines()[2:] if len(l.split()) >= 4]
c = np.array([[1,1,1] if t == 'H' else [.3,.3,.3] for t in sy]); ax[3].scatter(xyz[:,0], xyz[:,1], s=[25 if t=='H' else 80 for t in sy], c=c, edgecolors='k'); ax[3].set_aspect('equal'); ax[3].set_title(f'candidate structure (z-score {z:.1f})')
for a in ax[:3]: a.axis('off')
fig.tight_layout(); fig.savefig(out, dpi=80)

"""Real slices next to the simulated slices of one candidate, each real slice paired with its best simulated height and shift.
usage: python sidebyside.py <folder> <rank_json> <candidate.xyz> <out.png> [--size WxH] [--title TEXT] [--slices 6] [--crop 140]"""
import sys, os, json, glob, argparse
import numpy as np, torch
import torch.nn.functional as F
ap = argparse.ArgumentParser()
ap.add_argument('folder'); ap.add_argument('rank_json'); ap.add_argument('candidate'); ap.add_argument('out')
ap.add_argument('--size', default=None); ap.add_argument('--title', default=None); ap.add_argument('--slices', type=int, default=6)
ap.add_argument('--crop', type=int, default=140, help='central crop of the 192 px grid; use 192 for large molecules')
a = ap.parse_args()
sys.argv = ['x']
import rank_candidates as rc
from rank_candidates import *
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
rc.CFG.update(rc.CFGS['old']); rc.CFG.update(mask_labels=True, linear=True)
if a.size: rc.CFG['frame_size'] = tuple(int(v) for v in a.size.split('x'))

js = json.load(open(a.rank_json)); name = a.candidate
rows = {r[0]: r for r in js['final']}
if name in rows:
    _, score, d, px, ang, mir = rows[name][:6]
elif name in js['stage1']:
    score, d, px, ang, mir = js['stage1'][name][:5]
else:
    sys.exit('candidate not in ' + a.rank_json)
hits = [p for p in glob.glob('library/*/*.xyz') + glob.glob('library/*/*/*.xyz') if os.path.basename(p) == name]
if not hits:
    sys.exit('candidate file not found')
path = hits[0]

env = oclu.OCLEnvironment(i_platform=0); FFcl.init(env); oclr.init(env)
af = AFMulator(pixPerAngstrome=20, lvec=np.array([[0, 0, 0], [24, 0, 0], [0, 24, 0], [0, 0, 6.]]), scan_dim=(SIZE, SIZE, 20), scan_window=((2, 2, 6), (26, 26, 8)), amplitude=1.0, df_steps=10, initFF=True); af.npbc = (0, 0, 0)
stack = load_folder(a.folder)
m = min(a.slices, stack.shape[-1])
real = real_feats(stack, px, m)
sim = highpass(smooth(simulate(af, path, d), rc.TIP['blur']))
if mir: sim = sim.flip(-1)
rot = rotations(sim, np.array([float(ang)]))[0]
p = (NP - SIZE) // 2
pad = lambda t: F.pad(t, (p, NP - SIZE - p, p, NP - SIZE - p))
cc = torch.fft.irfft2(torch.fft.rfft2(pad(real))[:, None] * torch.fft.rfft2(pad(rot))[None].conj(), s=(NP, NP)).abs()   # (m,10,NP,NP)
nz = lambda x: (x - x.mean()) / (x.std() + 1e-6)
C = a.crop; o = (SIZE - C) // 2
crop = lambda x: x[o:o + C, o:o + C]
R_, S_ = [], []
for k in range(real.shape[0]):
    j = int(cc[k].flatten(1).amax(-1).argmax())
    dy, dx = divmod(int(cc[k, j].argmax()), NP)
    sh = torch.roll(pad(rot[j:j + 1])[0], shifts=(dy, dx), dims=(0, 1))[p:p + SIZE, p:p + SIZE]
    r = real[k].cpu().numpy(); s = sh.cpu().numpy()
    s = s * (np.sign((r * s).sum()) or 1.0)
    R_.append(nz(r)); S_.append(nz(s))
n = len(R_)
INK = '#1f2328'
title = a.title or f'{name.removesuffix(".xyz")} score {score:.3f}  px {px} Å  d {d} Å'
if n < 3:   # CPT stacks often have only 1-2 images: one row per real slice, [real | simulated | overlay], landscape
    fig, ax = plt.subplots(n, 3, figsize=(13.5, 4.5 * n + 0.9), squeeze=False)
    for k in range(n):
        r, s = crop(R_[k]), crop(S_[k])
        rgb = np.zeros(r.shape + (3,)); rgb[..., 0] = np.clip(r / 4 + .5, 0, 1); rgb[..., 1] = np.clip(s / 4 + .5, 0, 1); rgb[..., 2] = np.clip((s + r) / 8 + .25, 0, 1)
        for col, (img, t) in enumerate(((r, 'real' if n == 1 else f'real, height {k + 1}'), (s, 'simulated'), (rgb, 'overlay: red real, green simulated'))):
            ax[k, col].imshow(img, cmap='gray', vmin=-2.5, vmax=2.5); ax[k, col].axis('off'); ax[k, col].set_title(t, color=INK, fontsize=16, pad=8)
else:
    fig, ax = plt.subplots(2, n, figsize=(2.6 * n, 6))
    ax = np.asarray(ax).reshape(2, n)
    for k in range(n):
        for row, img, t in ((0, R_[k], f'real, height {k + 1}'), (1, S_[k], 'simulated')):
            ax[row, k].imshow(crop(img), cmap='gray', vmin=-2.5, vmax=2.5); ax[row, k].axis('off'); ax[row, k].set_title(t, color=INK, fontsize=11)
fig.patch.set_facecolor('white')
fig.suptitle(title, color=INK, fontsize=20 if n < 3 else 14, fontweight='bold')
fig.tight_layout(); fig.savefig(a.out, dpi=110, facecolor=fig.get_facecolor()); print('saved', a.out)

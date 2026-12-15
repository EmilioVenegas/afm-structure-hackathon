"""Rank candidate molecules for a real NC-AFM image stack by simulate-and-correlate.

Stage 1 scores every candidate over tip distances, pixel scales, 10-degree rotations and mirror.
Stage 2 refines the top candidates on a finer grid. Output: ranked JSON with scores, best
settings and z-scores against the whole library.

usage: python rank_candidates.py <folder> <library glob(s) comma-separated> <out.json> [--truth NAME]
"""
import argparse, glob, json, os, sys, time
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from scipy.ndimage import zoom

HERE = os.path.dirname(os.path.abspath(__file__))
GA = os.path.join(HERE, '..', 'Graph-AFM')
sys.path[:0] = [os.path.join(GA, 'ProbeParticleModel'), os.path.join(GA, 'src'), HERE]
from pyProbeParticle import oclUtils as oclu, fieldOCL as FFcl, RelaxOpenCL as oclr  # noqa: E402
from pyProbeParticle.AFMulatorOCL_Simple import AFMulator  # noqa: E402
from pyProbeParticle.GeneratorOCL_Simple2 import InverseAFMtrainer  # noqa: E402
import realdata as rd  # noqa: E402
from abs_test import highpass, smooth  # noqa: E402

DEV = 'cuda'
SIZE = 192
PX0 = 0.125


def load_folder(folder):
    ims = [np.array(Image.open(f).convert('L'), dtype=np.float32) for f in rd.natural_files(os.path.join(rd.DATA, folder))]
    Hm, Wm = max(i.shape[0] for i in ims), max(i.shape[1] for i in ims)
    out = []
    for im in ims:
        P = np.full((Hm, Wm), np.median(im), np.float32)
        r, c = (Hm - im.shape[0]) // 2, (Wm - im.shape[1]) // 2
        P[r:r + im.shape[0], c:c + im.shape[1]] = im
        out.append(P)
    return np.stack(out, -1)


def real_feats(stack, px, m):
    """High-passed real slices rescaled to the model grid for assumed pixel size px. (m, SIZE, SIZE)"""
    idx = np.linspace(0, stack.shape[-1] - 1, min(m, stack.shape[-1])).round().astype(int)
    s = stack[..., idx]
    if abs(px - PX0) > 1e-6:
        s = zoom(s, (px / PX0, px / PX0, 1), order=1)
    H, W, n = s.shape
    if H < SIZE or W < SIZE:
        P = np.empty((max(H, SIZE), max(W, SIZE), n), np.float32)
        for i in range(n):
            P[..., i] = np.median(s[..., i])
            r, c = (P.shape[0] - H) // 2, (P.shape[1] - W) // 2
            P[r:r + H, c:c + W, i] = s[..., i]
        s, (H, W) = P, P.shape[:2]
    r0, c0 = (H - SIZE) // 2, (W - SIZE) // 2
    x = torch.from_numpy(np.ascontiguousarray(s[r0:r0 + SIZE, c0:c0 + SIZE])).permute(2, 0, 1).to(DEV)
    return highpass(smooth(x))


def rotations(x, angles_deg):
    a = torch.deg2rad(torch.tensor(angles_deg, dtype=torch.float32, device=x.device))
    c, s = torch.cos(a), torch.sin(a)
    theta = torch.stack([torch.stack([c, -s, torch.zeros_like(c)], -1), torch.stack([s, c, torch.zeros_like(c)], -1)], 1)
    A, n = len(a), x.shape[0]
    grid = F.affine_grid(theta[:, None].expand(-1, n, -1, -1).reshape(A * n, 2, 3), (A * n, 1, SIZE, SIZE), align_corners=False)
    xr = x[None].expand(A, -1, -1, -1).reshape(A * n, 1, SIZE, SIZE)
    return F.grid_sample(xr, grid, align_corners=False, padding_mode='border').reshape(A, n, SIZE, SIZE)


@torch.no_grad()
def correlate(sim_f, real_fft, angles, mirror_flags):
    out = []
    CH = 24  # angle chunk: keeps the (A, m, 10, H, W) correlation volume within GPU memory
    for mir in mirror_flags:
        s = sim_f.flip(-1) if mir else sim_f
        parts = []
        for i0 in range(0, len(angles), CH):
            Fs = torch.fft.rfft2(rotations(s, angles[i0:i0 + CH]))
            cc = torch.fft.irfft2(real_fft[None, :, None] * Fs[:, None].conj(), s=(SIZE, SIZE))
            parts.append((cc.abs().flatten(3).amax(-1) / (SIZE * SIZE)).amax(2).mean(1))
        out.append(torch.cat(parts))
    return torch.stack(out)

def simulate(af, path, d):
    gen = InverseAFMtrainer(af, [], [path], batch_size=1, distAbove=d, iZPPs=[8], Qs=[[-10, 20, -10, 0]], QZs=[[0.1, 0, -0.1, 0]])
    X, _, _ = next(iter(gen))
    return torch.from_numpy(np.ascontiguousarray(X[0][0].transpose(2, 1, 0))).float().to(DEV)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('folder'); ap.add_argument('libs'); ap.add_argument('out')
    ap.add_argument('--truth', default=None)
    ap.add_argument('--scales', default='0.095,0.11,0.125,0.14,0.155')
    ap.add_argument('--refine', type=int, default=40)
    ap.add_argument('--limit', type=int, default=0)
    a = ap.parse_args()
    env = oclu.OCLEnvironment(i_platform=0); FFcl.init(env); oclr.init(env)
    af = AFMulator(pixPerAngstrome=20, lvec=np.array([[0, 0, 0], [24, 0, 0], [0, 24, 0], [0, 0, 6.]]),
                   scan_dim=(SIZE, SIZE, 20), scan_window=((2, 2, 6), (26, 26, 8)), amplitude=1.0, df_steps=10, initFF=True)
    af.npbc = (0, 0, 0)
    stack = load_folder(a.folder)
    paths = []
    for pat in a.libs.split(','):
        paths += sorted(glob.glob(pat))
    if a.limit:
        paths = paths[:a.limit]
    scales = [float(s) for s in a.scales.split(',')]
    print(f'{len(paths)} candidates, scales {scales}', flush=True)

    def run_stage(paths_, dists, scales_, angles, mirrors, m):
        feats = {px: torch.fft.rfft2(real_feats(stack, px, m)) for px in scales_}
        res = {}
        t0 = time.time()
        for k, p in enumerate(paths_):
            best = (-1,)
            for d in dists:
                sim_f = highpass(smooth(simulate(af, p, d), 1.5))
                for px, rf in feats.items():
                    sc = correlate(sim_f, rf, angles, mirrors)
                    v, i = sc.flatten().max(0)
                    if float(v) > best[0]:
                        mi, ai = divmod(int(i), len(angles))
                        best = (float(v), d, px, float(angles[ai]), bool(mirrors[mi]))
            res[p] = best
            if (k + 1) % 100 == 0:
                print(f'  {k + 1}/{len(paths_)}  {time.time() - t0:.0f}s', flush=True)
        return res

    s1 = run_stage(paths, (5.0, 5.4), scales, np.arange(0, 360, 10.0), [False, True], 5)
    scores = np.array([v[0] for v in s1.values()])
    mu, sd = scores.mean(), scores.std()
    order = sorted(s1, key=lambda p: -s1[p][0])
    top = order[:a.refine]
    # keep the truth in the refinement set so its refined rank is always reported
    if a.truth:
        t = [p for p in paths if os.path.basename(p).startswith(a.truth)]
        top = list(dict.fromkeys(top + t))
    s2 = run_stage(top, (4.8, 5.0, 5.2, 5.4, 5.6), scales, np.arange(0, 360, 3.0), [False, True], 8)
    final = sorted(((os.path.basename(p), *s2[p], (s2[p][0] - mu) / sd, os.path.basename(p) in [os.path.basename(q) for q in order[:a.refine]]) for p in top),
                   key=lambda r: -r[1])
    print('\nTOP 10 (name, score, dist, px, angle, mirror, z-vs-library)')
    for r in final[:10]:
        print(f'  {r[0]:22s} {r[1]:.4f} d={r[2]} px={r[3]} ang={r[4]:.0f} mir={r[5]} z={r[6]:.1f}')
    json.dump(dict(final=final, stage1={os.path.basename(p): v for p, v in s1.items()}, mu=mu, sd=sd), open(a.out, 'w'))
    if a.truth:
        names = [r[0] for r in final]
        t = [n for n in names if n.startswith(a.truth)]
        print('TRUTH', a.truth, 'stage2 rank', names.index(t[0]) + 1 if t else None, 'of', len(names))


if __name__ == '__main__':
    main()

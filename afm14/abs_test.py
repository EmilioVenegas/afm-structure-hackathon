"""Feasibility test for analysis-by-synthesis: does simulating each candidate molecule with PPAFM and
correlating against the real PTCDA stack rank the TRUE molecule above decoys?

Score(candidate) = max over (tip distance, in-plane rotation, translation) of
    mean over real slices k of  max over sim slices j of |NCC(real_k, sim_j)|
(high-passed, globally normalised images; circular cross-correlation via FFT, GPU).
"""
import glob, json, math, os, random, sys, time
import numpy as np
import torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
GA = os.path.join(HERE, '..', 'Graph-AFM')
sys.path[:0] = [os.path.join(GA, 'ProbeParticleModel'), os.path.join(GA, 'src'), HERE]
from pyProbeParticle import oclUtils as oclu, fieldOCL as FFcl, RelaxOpenCL as oclr  # noqa: E402
from pyProbeParticle.AFMulatorOCL_Simple import AFMulator  # noqa: E402
from pyProbeParticle.GeneratorOCL_Simple2 import InverseAFMtrainer  # noqa: E402
import realdata as rd  # noqa: E402

DEV = 'cuda'
SIZE = 192
DISTS = (4.9, 5.2, 5.5)
ANGLES = np.arange(0, 360, 6)


def highpass(x, sigma=10):
    """x: (n, H, W) tensor. Subtract a Gaussian-blurred copy and normalise (global std per slice)."""
    k = int(sigma * 3) * 2 + 1
    ax = torch.arange(k, device=x.device) - k // 2
    g = torch.exp(-ax.float() ** 2 / (2 * sigma ** 2)); g /= g.sum()
    xb = F.conv2d(F.pad(x[:, None], (k // 2,) * 4, mode='reflect'), g[None, None, None, :])
    xb = F.conv2d(xb, g[None, None, :, None])[:, 0]
    y = x - xb
    return (y - y.mean((1, 2), keepdim=True)) / (y.std((1, 2), keepdim=True) + 1e-6)


def smooth(x, s=1.5):
    k = int(s * 3) * 2 + 1
    ax = torch.arange(k, device=x.device) - k // 2
    g = torch.exp(-ax.float() ** 2 / (2 * s ** 2)); g /= g.sum()
    y = F.conv2d(F.pad(x[:, None], (k // 2,) * 4, mode='reflect'), g[None, None, None, :])
    return F.conv2d(y, g[None, None, :, None])[:, 0]


def real_features(stack, step=2):
    """(n, SIZE, SIZE) high-passed real slices (centre crop)."""
    stack = stack[..., ::step]
    H, W, n = stack.shape
    if H < SIZE or W < SIZE:  # pad with each slice's median so the border adds no edges
        P = np.empty((max(H, SIZE), max(W, SIZE), n), np.float32)
        for i in range(n):
            P[..., i] = np.median(stack[..., i])
            r, c = (P.shape[0] - H) // 2, (P.shape[1] - W) // 2
            P[r:r + H, c:c + W, i] = stack[..., i]
        stack = P
        H, W, n = stack.shape
    r0, c0 = (H - SIZE) // 2, (W - SIZE) // 2
    x = torch.from_numpy(np.ascontiguousarray(stack[r0:r0 + SIZE, c0:c0 + SIZE, :])).permute(2, 0, 1).to(DEV)
    return highpass(smooth(x))


def rotate(x, angles_deg):
    """x: (n, H, W) -> (A, n, H, W) rotated copies about the centre."""
    a = torch.deg2rad(torch.tensor(angles_deg, dtype=torch.float32, device=x.device))
    c, s = torch.cos(a), torch.sin(a)
    theta = torch.stack([torch.stack([c, -s, torch.zeros_like(c)], -1), torch.stack([s, c, torch.zeros_like(c)], -1)], 1)
    n = x.shape[0]
    out = []
    for i in range(len(a)):
        grid = F.affine_grid(theta[i:i + 1].expand(n, -1, -1), (n, 1, SIZE, SIZE), align_corners=False)
        out.append(F.grid_sample(x[:, None], grid, align_corners=False, padding_mode='border')[:, 0])
    return torch.stack(out)


@torch.no_grad()
def score_stack(sim, real_f):
    """sim: (10, H, W) simulated slices; real_f: (m, H, W) real features. Returns (score, best_angle_idx)."""
    sim_f = highpass(smooth(sim))
    rot = rotate(sim_f, ANGLES)                                   # (A, 10, H, W)
    Fr = torch.fft.rfft2(real_f)                                   # (m, H, W/2+1)
    Fs = torch.fft.rfft2(rot)                                      # (A, 10, ...)
    best = torch.zeros(len(ANGLES), device=DEV)
    norm = SIZE * SIZE
    for a in range(len(ANGLES)):
        cc = torch.fft.irfft2(Fr[:, None] * Fs[a][None].conj(), s=(SIZE, SIZE)) / norm  # (m, 10, H, W) circular
        peak = cc.abs().flatten(2).amax(-1)                        # (m, 10)
        best[a] = peak.amax(1).mean()
    v, i = best.max(0)
    return float(v), int(i)


def main():
    random.seed(0); np.random.seed(0)
    env = oclu.OCLEnvironment(i_platform=0); FFcl.init(env); oclr.init(env)
    af = AFMulator(pixPerAngstrome=20, lvec=np.array([[0, 0, 0], [24, 0, 0], [0, 24, 0], [0, 0, 6.]]),
                   scan_dim=(SIZE, SIZE, 20), scan_window=((2, 2, 6), (26, 26, 8)), amplitude=1.0, df_steps=10, initFF=True)
    af.npbc = (0, 0, 0)
    folder = sys.argv[2] if len(sys.argv) > 2 else 'PTCDA'
    truth = sys.argv[3] if len(sys.argv) > 3 else 'TRUE_PTCDA'
    from PIL import Image
    ims = [np.array(Image.open(f).convert('L'), dtype=np.float32) for f in rd.natural_files(os.path.join(rd.DATA, folder))]
    Hm, Wm = max(i.shape[0] for i in ims), max(i.shape[1] for i in ims)
    padded = []
    for im in ims:  # frames differ in size (scan windows): centre-pad with the median
        P = np.full((Hm, Wm), np.median(im), np.float32)
        r, c = (Hm - im.shape[0]) // 2, (Wm - im.shape[1]) // 2
        P[r:r + im.shape[0], c:c + im.shape[1]] = im
        padded.append(P)
    stack = np.stack(padded, -1)
    px = float(os.environ.get('ABS_PX', '0.125'))
    if abs(px - 0.125) > 1e-6:
        from scipy.ndimage import zoom
        stack = zoom(stack, (px / 0.125, px / 0.125, 1), order=1)
    real_f = real_features(stack, step=max(1, stack.shape[-1] // 8))

    zext = json.load(open(os.path.join(HERE, 'runs', 'planar_cache.json')))
    pool = []
    for p, z in zext.items():
        if z >= 0.6:
            continue
        n = sum(1 for l in open(p).read().splitlines()[2:] if len(l.split()) >= 4)
        if 24 <= n <= 42:
            pool.append(p)
    decoys = random.sample(pool, int(sys.argv[1]) if len(sys.argv) > 1 else 60)
    cands = {'TRUE_PTCDA': os.path.join(GA, 'data', 'ptcda.xyz'), 'TRUE_H2Pc': os.path.join(HERE, 'refs', 'h2pc.xyz')}
    cands.update({os.path.basename(p): p for p in decoys})

    results = []
    t0 = time.time()
    for name, path in cands.items():
        best = (-1, None, None)
        for d in DISTS:
            gen = InverseAFMtrainer(af, [], [path], batch_size=1, distAbove=d, iZPPs=[8], Qs=[[-10, 20, -10, 0]], QZs=[[0.1, 0, -0.1, 0]])
            X, _, _ = next(iter(gen))
            sim = torch.from_numpy(np.ascontiguousarray(X[0][0].transpose(2, 1, 0))).float().to(DEV)  # (10, y, x)
            sc, ia = score_stack(sim, real_f)
            if sc > best[0]:
                best = (sc, d, int(ANGLES[ia]))
        results.append((name, *best))
        print(f'{name:28s} score {best[0]:.4f} dist {best[1]} angle {best[2]}  ({time.time() - t0:.0f}s)', flush=True)
    results.sort(key=lambda r: -r[1])
    print('\nRANKING')
    for i, r in enumerate(results[:12]):
        print(i + 1, r[0], f'{r[1]:.4f}')
    rank = [r[0] for r in results].index(truth) + 1
    print(f'{truth} rank {rank} of {len(results)}  (margin to best other: {results[0][1] - results[1][1] if rank == 1 else results[0][1] - dict((r[0], r[1]) for r in results)[truth]:.4f})')
    json.dump(results, open(os.path.join(HERE, 'runs', f'abs_test_{folder}_{os.environ.get("ABS_PX", "0.125")}.json'), 'w'))


if __name__ == '__main__':
    main()

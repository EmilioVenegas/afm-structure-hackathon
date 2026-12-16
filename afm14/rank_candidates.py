"""Rank candidate molecules for a real NC-AFM image stack by simulate-and-correlate.

Stage 1 scores every candidate over tip distances, pixel scales, 10-degree rotations and mirror.
Stage 2 refines the top candidates on a finer grid. Output: ranked JSON with scores and best settings.

Scorer options (CFG; `--cfg old` reproduces the first version):
  mask_labels  fill burned-in labels (non-gray pixels of the RGB export) with the slice median
  linear       zero-padded linear cross-correlation, shifts limited to +-MAXSHIFT px (no wrap-around);
               rotation pads with zeros (the images are high-passed, so zero = background)
  lock_xy      one (x, y) shift shared by all slices: score(shift) = mean_k max_j cc, then max over shift
  sign         'abs' (|NCC| per slice pair, old) or 'global' (one contrast sign for the whole stack)
Stage-2 z-scores are NOT reported (stage 2 uses a different slice count); z is stage-1 only.

usage: python rank_candidates.py <folder> <library glob(s) comma-separated> <out.json> [--truth NAME] [--cfg old|v2]
"""
import argparse, glob, json, os, sys, time
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from scipy.ndimage import zoom, binary_dilation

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
NP = 320            # FFT size for linear correlation (>= SIZE + 2*MAXSHIFT)
MAXSHIFT = 64       # px (8 A)
CFGS = {
    'old': dict(mask_labels=False, linear=False, lock_xy=False, sign='abs'),
    'v2': dict(mask_labels=True, linear=True, lock_xy=True, sign='global'),
}
CFG = dict(CFGS['old'])


def load_folder(folder):
    ims = []
    for f in rd.natural_files(os.path.join(rd.DATA, folder)):
        if CFG.get('frame_size') and Image.open(f).size != CFG['frame_size']:
            continue                                                                  # keep one scan window (one pixel size) only
        rgb = np.array(Image.open(f).convert('RGB')).astype(np.float32)
        g = rgb.mean(-1)
        if CFG['mask_labels']:
            lab = (rgb[..., 0] != rgb[..., 1]) | (rgb[..., 1] != rgb[..., 2])      # coloured text over a gray image
            if lab.any():
                g[binary_dilation(lab, iterations=3)] = np.median(g[~lab])
        else:
            g = np.array(Image.open(f).convert('L'), dtype=np.float32)
        ims.append(g)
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


def real_fft(feats):
    """FFT of the real features, zero-padded to NP x NP when linear correlation is on."""
    if CFG['linear']:
        p = (NP - SIZE) // 2
        feats = F.pad(feats, (p, NP - SIZE - p, p, NP - SIZE - p))
    return torch.fft.rfft2(feats)


def rotations(x, angles_deg):
    a = torch.deg2rad(torch.tensor(angles_deg, dtype=torch.float32, device=x.device))
    c, s = torch.cos(a), torch.sin(a)
    theta = torch.stack([torch.stack([c, -s, torch.zeros_like(c)], -1), torch.stack([s, c, torch.zeros_like(c)], -1)], 1)
    A, n = len(a), x.shape[0]
    grid = F.affine_grid(theta[:, None].expand(-1, n, -1, -1).reshape(A * n, 2, 3), (A * n, 1, SIZE, SIZE), align_corners=False)
    xr = x[None].expand(A, -1, -1, -1).reshape(A * n, 1, SIZE, SIZE)
    pad = 'zeros' if CFG['linear'] else 'border'
    return F.grid_sample(xr, grid, align_corners=False, padding_mode=pad).reshape(A, n, SIZE, SIZE)


def _shift_window(cc):
    """Keep only shifts within +-MAXSHIFT (circular indices) of a (..., NP, NP) correlation volume."""
    idx = torch.cat([torch.arange(0, MAXSHIFT + 1), torch.arange(NP - MAXSHIFT, NP)]).to(cc.device)
    return cc[..., idx, :][..., idx]

def monotone(S):
    """Mean over real slices of S[k, j_k] maximised over sim-slice paths j_0 <= j_1 <= ... (or >=, either direction).
    S: (A, m, n). Real slices are in file order; repeats are allowed (real steps may be finer than sim steps)."""
    def best(T):
        acc = T[:, 0]
        for k in range(1, T.shape[1]):
            acc = T[:, k] + torch.cummax(acc, dim=-1).values
        return acc.amax(-1)
    return torch.maximum(best(S), best(S.flip(-1))) / S.shape[1]



@torch.no_grad()
def correlate(sim_f, rfft, angles, mirror_flags):
    """Score per (mirror, angle). sim_f: (10,H,W); rfft: from real_fft()."""
    out = []
    CH = 12 if CFG['linear'] else 24
    for mir in mirror_flags:
        s = sim_f.flip(-1) if mir else sim_f
        parts = []
        for i0 in range(0, len(angles), CH):
            R = rotations(s, angles[i0:i0 + CH])                                         # (A,10,H,W)
            if CFG['linear']:
                p = (NP - SIZE) // 2
                R = F.pad(R, (p, NP - SIZE - p, p, NP - SIZE - p))
            Fs = torch.fft.rfft2(R)
            cc = torch.fft.irfft2(rfft[None, :, None] * Fs[:, None].conj(), s=(NP if CFG['linear'] else SIZE,) * 2) / (SIZE * SIZE)
            if CFG['linear']:
                cc = _shift_window(cc)                                                    # (A,m,10,2M+1,2M+1)
            if CFG['sign'] == 'abs':
                a_ = cc.abs()
                if CFG['lock_xy']:
                    v = a_.amax(2).mean(1).flatten(1).amax(-1)                             # best sim slice per real slice at each shared shift
                else:
                    S = a_.flatten(3).amax(-1)                                              # (A,m,10): best shift per (real, sim) slice pair
                    v = monotone(S) if CFG.get('order') == 'mono' else S.amax(2).mean(1)   # mono: heights must follow the stack order
            else:
                pos, neg = cc.amax(2), (-cc).amax(2)                                       # (A,m,y,x): best sim slice per real slice and shift
                if CFG['lock_xy']:
                    v = torch.maximum(pos.mean(1), neg.mean(1)).flatten(1).amax(-1)         # one sign, one shift for the whole stack
                else:
                    v = torch.maximum(pos.flatten(2).amax(-1).mean(1), neg.flatten(2).amax(-1).mean(1))
            parts.append(v)
        out.append(torch.cat(parts))
    return torch.stack(out)


TIP = dict(klat=0.25, qscale=1.0, amp=1.0, blur=1.5)   # lateral CO stiffness [N/m], tip quadrupole scale, oscillation amplitude [A], sim blur [px]


def simulate(af, path, d):
    q = TIP['qscale']
    gen = InverseAFMtrainer(af, [], [path], batch_size=1, distAbove=d, iZPPs=[8], Qs=[[-10 * q, 20 * q, -10 * q, 0]], QZs=[[0.1, 0, -0.1, 0]])
    X, _, _ = next(iter(gen))
    return torch.from_numpy(np.ascontiguousarray(X[0][0].transpose(2, 1, 0))).float().to(DEV)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('folder'); ap.add_argument('libs'); ap.add_argument('out')
    ap.add_argument('--truth', default=None)
    ap.add_argument('--scales', default='0.095,0.11,0.125,0.14,0.155')
    ap.add_argument('--refine', type=int, default=40)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--cfg', default='old', choices=list(CFGS))
    ap.add_argument('--sign', default=None, choices=['abs', 'global'])
    ap.add_argument('--lock', default=None, choices=['0', '1'])
    ap.add_argument('--linear', default=None, choices=['0', '1'])
    ap.add_argument('--mask', default=None, choices=['0', '1'])
    ap.add_argument('--list', default=None, help='text file with candidate basenames to use (subset)')
    ap.add_argument('--size', default=None, help="keep only frames of this size, e.g. 270x270 (one scan window = one pixel size)")
    ap.add_argument('--order', default=None, choices=['free', 'mono'], help='mono: matched simulated heights must follow the real stack order')
    ap.add_argument('--klat', type=float, default=TIP['klat'], help='lateral CO-tip stiffness, N/m')
    ap.add_argument('--qscale', type=float, default=TIP['qscale'], help='scale of the tip quadrupole charge')
    ap.add_argument('--amp', type=float, default=TIP['amp'], help='oscillation amplitude, A')
    ap.add_argument('--blur', type=float, default=TIP['blur'], help='Gaussian blur of simulated slices, px')
    a = ap.parse_args()
    CFG.update(CFGS[a.cfg])
    if a.size: CFG['frame_size'] = tuple(int(v) for v in a.size.split('x'))
    if a.sign: CFG['sign'] = a.sign
    if a.lock: CFG['lock_xy'] = a.lock == '1'
    if a.linear: CFG['linear'] = a.linear == '1'
    if a.mask: CFG['mask_labels'] = a.mask == '1'
    if a.order == 'mono':
        if CFG['lock_xy'] or CFG['sign'] != 'abs':
            raise SystemExit('--order mono is implemented for the per-slice-shift |NCC| scorer (config C) only')
        CFG['order'] = 'mono'
    TIP.update(klat=a.klat, qscale=a.qscale, amp=a.amp, blur=a.blur)
    print('config', CFG, 'tip', TIP, flush=True)
    env = oclu.OCLEnvironment(i_platform=0); FFcl.init(env); oclr.init(env)
    af = AFMulator(pixPerAngstrome=20, lvec=np.array([[0, 0, 0], [24, 0, 0], [0, 24, 0], [0, 0, 6.]]),
                   scan_dim=(SIZE, SIZE, 20), scan_window=((2, 2, 6), (26, 26, 8)), amplitude=TIP['amp'], df_steps=10, initFF=True)
    af.npbc = (0, 0, 0)
    af.scanner.stiffness = np.array([TIP['klat'], TIP['klat'], 0.0, 30.0], dtype=np.float32) / -16.0217662
    stack = load_folder(a.folder)
    paths = []
    for pat in a.libs.split(','):
        paths += sorted(glob.glob(pat))
    if a.list:
        keep = set(open(a.list).read().split())
        paths = [p for p in paths if os.path.basename(p) in keep]
    if a.limit:
        paths = paths[:a.limit]
    scales = [float(s) for s in a.scales.split(',')]
    print(f'{len(paths)} candidates, scales {scales}', flush=True)

    def run_stage(paths_, dists, scales_, angles, mirrors, m):
        feats = {px: real_fft(real_feats(stack, px, m)) for px in scales_}
        res = {}
        t0 = time.time()
        for k, p in enumerate(paths_):
            best = (-1,)
            for d in dists:
                sim_f = highpass(smooth(simulate(af, p, d), TIP['blur']))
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
    if a.truth:
        t = [p for p in paths if os.path.basename(p).startswith(a.truth)]
        top = list(dict.fromkeys(top + t))
    s2 = run_stage(top, (4.8, 5.0, 5.2, 5.4, 5.6), scales, np.arange(0, 360, 3.0), [False, True], 8)
    in_top = {os.path.basename(q) for q in order[:a.refine]}
    # row: name, score(stage 2), dist, px, angle, mirror, z (STAGE 1 score of this candidate vs stage-1 library), in natural top-N
    final = sorted(((os.path.basename(p), *s2[p], (s1[p][0] - mu) / sd, os.path.basename(p) in in_top) for p in top), key=lambda r: -r[1])
    print('\nTOP 10 (name, stage-2 score, dist, px, angle, mirror, stage-1 z)')
    for r in final[:10]:
        print(f'  {r[0]:22s} {r[1]:.4f} d={r[2]} px={r[3]} ang={r[4]:.0f} mir={r[5]} z1={r[6]:.1f}')
    json.dump(dict(final=final, stage1={os.path.basename(p): v for p, v in s1.items()}, mu=mu, sd=sd, cfg=CFG, tip=TIP), open(a.out, 'w'))
    if a.truth:
        names = [r[0] for r in final]
        t = [n for n in names if n.startswith(a.truth)]
        s1o = [os.path.basename(p) for p in order]
        print('TRUTH', a.truth, 'stage-1 rank', (s1o.index(t[0]) + 1) if t else None, 'of', len(s1o), '| stage-2 rank', names.index(t[0]) + 1 if t else None, 'of', len(names))


if __name__ == '__main__':
    main()

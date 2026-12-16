"""Independent pixel-size estimate from ring-centre spacing (CPU only).

Take the sharpest slice (largest Laplacian energy after label masking), find ring centres as Laplacian-of-Gaussian blobs of
either polarity, and use the median nearest-neighbour distance d_px between centres. In fused hexagon systems adjacent ring
centres are 2.46 A apart (sqrt(3) * 1.42); CO-tip bending can stretch apparent spacing by roughly 0-10 %, so
    px = 2.46 * s / d_px,   s in [1.00, 1.10]
is reported as an interval.  usage: python ringspacing.py <folder> [WxH]
"""
import sys, os, numpy as np
from scipy.ndimage import gaussian_laplace, gaussian_filter
from scipy.spatial import cKDTree
from skimage.feature import blob_log
sys.argv_ = sys.argv; sys.argv = ['x']
import rank_candidates as rc
sys.argv = sys.argv_


def centres(img, polarity):
    z = (img - img.mean()) / (img.std() + 1e-6)
    z = gaussian_filter(z, 1.0)
    z = -z if polarity < 0 else z
    z = (z - z.min()) / (z.max() - z.min() + 1e-6)
    b = blob_log(z, min_sigma=3, max_sigma=16, num_sigma=14, threshold=0.06, overlap=0.5)
    return b


def estimate(folder, size=None):
    rc.CFG.update(rc.CFGS['old']); rc.CFG.update(mask_labels=True)
    if size: rc.CFG['frame_size'] = tuple(int(v) for v in size.split('x'))
    stack = rc.load_folder(folder)
    # sharpest slice: largest Laplacian energy inside the central region
    h, w, n = stack.shape
    en = []
    for k in range(n):
        s = stack[h // 8:-h // 8, w // 8:-w // 8, k]
        en.append(np.var(gaussian_laplace((s - s.mean()) / (s.std() + 1e-6), 2.0)))
    k = int(np.argmax(en)); img = stack[..., k]
    best = None
    for pol in (+1, -1):
        b = centres(img, pol)
        # keep blobs in the central 80 % of the frame and of similar size to the median
        if len(b) < 3: continue
        s_med = np.median(b[:, 2]); b = b[(b[:, 2] > 0.6 * s_med) & (b[:, 2] < 1.6 * s_med)]
        if len(b) < 3: continue
        d, _ = cKDTree(b[:, :2]).query(b[:, :2], k=2); nn = d[:, 1]
        # drop blobs whose nearest neighbour is far from the typical ring spacing (isolated false detections)
        m = np.median(nn); keep = nn < 1.5 * m; nn = nn[keep]
        cand = (len(nn), np.median(nn), pol, len(b))
        if best is None or cand[0] > best[0]: best = cand
    if best is None: return None
    n_nn, dpx, pol, nb = best
    return dict(folder=folder, slice=k, n_blobs=nb, n_pairs=n_nn, d_nn_px=float(dpx), polarity=pol,
                px_lo=2.46 / dpx, px_hi=2.46 * 1.10 / dpx)


if __name__ == '__main__':
    r = estimate(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    print(r if r is None else f"{r['folder']:12s} slice {r['slice']:2d} blobs {r['n_blobs']:2d} d_nn {r['d_nn_px']:.1f} px  ->  px = {r['px_lo']:.3f} to {r['px_hi']:.3f} A/px")

"""Compare a predicted atom set (xy + class) to a known planar reference structure.

Rigid alignment (rotation, optional mirror, translation) is found by Hough voting over
translations for each rotation, then refined by ICP. Reported numbers are for the best
alignment, ranked by number of matched heavy atoms.
"""
import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial import cKDTree

SYM2CLASS = {'H': 0, 'C': 1, 'Si': 1, 'N': 2, 'P': 2, 'O': 3, 'S': 3, 'F': 4, 'Cl': 4, 'Br': 4}
CLASS_NAMES = ['H', 'C', 'N', 'O', 'X']


def read_xyz(path):
    """Read a PPAFM-style xyz (optional blank/comment line, then `El x y z [q]`)."""
    xs, cls = [], []
    for line in open(path):
        p = line.split()
        if len(p) >= 4 and p[0] in SYM2CLASS:
            xs.append([float(v) for v in p[1:4]])
            cls.append(SYM2CLASS[p[0]])
    return np.array(xs), np.array(cls)


def _rot(t):
    c, s = np.cos(t), np.sin(t)
    return np.array([[c, -s], [s, c]])


def _vote(P, R, bin_=0.3, span=40.0):
    """Best translation by Hough voting for the transformed points P against reference R."""
    d = (R[None, :, :] - P[:, None, :]).reshape(-1, 2)
    h, xe, ye = np.histogram2d(d[:, 0], d[:, 1], bins=int(2 * span / bin_), range=[[-span, span]] * 2)
    # smooth over neighbours so that votes at a bin edge are not lost
    from scipy.ndimage import uniform_filter
    h = uniform_filter(h, size=3, mode='constant')
    i, j = np.unravel_index(h.argmax(), h.shape)
    return np.array([(xe[i] + xe[i + 1]) / 2, (ye[j] + ye[j + 1]) / 2]), h.max()


def _match(P, R, tol):
    """Optimal one-to-one assignment within `tol`. Returns (pred_idx, ref_idx, dists)."""
    D = np.linalg.norm(P[:, None, :] - R[None, :, :], axis=-1)
    big = np.where(D <= tol, D, 1e3)
    r, c = linear_sum_assignment(big)
    keep = big[r, c] < 1e3
    return r[keep], c[keep], D[r[keep], c[keep]]


def align(pred_xy, ref_xy, tol=0.6, rot_step_deg=2.0, mirror=True):
    """Return (R, t, mirrored) such that  pred @ M.T @ R.T + t  best overlays ref."""
    best = None
    for m in ([1, -1] if mirror else [1]):
        Pm = pred_xy * np.array([m, 1])
        for th in np.deg2rad(np.arange(0, 360, rot_step_deg)):
            R = _rot(th)
            P = Pm @ R.T
            t, votes = _vote(P, ref_xy)
            if best is None or votes > best[0]:
                best = (votes, m, th, t)
    _, m, th, t = best
    Pm = pred_xy * np.array([m, 1])
    R = _rot(th)
    for _ in range(30):  # ICP refinement
        P = Pm @ R.T + t
        pi, ri, _ = _match(P, ref_xy, 1.0)
        if len(pi) < 3:
            break
        A, B = Pm[pi], ref_xy[ri]
        ca, cb = A.mean(0), B.mean(0)
        U, _, Vt = np.linalg.svd((A - ca).T @ (B - cb))
        Rn = Vt.T @ U.T
        if np.linalg.det(Rn) < 0:
            Vt[-1] *= -1
            Rn = Vt.T @ U.T
        R = Rn
        t = cb - ca @ R.T
    return R, t, m


def evaluate(pred_xy, pred_cls, ref_xyz, ref_cls, tol=0.6):
    """Metrics for one prediction. Heavy = every class except H."""
    ref_xy = ref_xyz[:, :2] - ref_xyz[:, :2].mean(0)
    pred_xy = np.asarray(pred_xy, float)
    pred_cls = np.asarray(pred_cls)
    out = {'n_pred': len(pred_xy), 'n_ref': len(ref_xy)}
    if len(pred_xy) < 3:
        out.update(recall=0.0, precision=0.0, recall_heavy=0.0, class_acc=0.0, rmsd=np.nan)
        return out
    # align on heavy atoms only: hydrogens are the least reliable
    ph = pred_cls != 0
    rh = ref_cls != 0
    if ph.sum() < 3:
        ph = np.ones_like(ph)
    R, t, m = align(pred_xy[ph], ref_xy[rh], tol)
    P = (pred_xy * np.array([m, 1])) @ R.T + t
    pi, ri, d = _match(P, ref_xy, tol)
    cls_ok = pred_cls[pi] == ref_cls[ri]
    hv_ref = np.where(ref_cls != 0)[0]
    hit_hv = np.isin(ri[cls_ok], hv_ref).sum()
    out.update(
        recall=len(pi) / len(ref_xy),
        precision=len(pi) / len(pred_xy),
        recall_heavy=float(hit_hv / len(hv_ref)),
        class_acc=float(cls_ok.mean()) if len(pi) else 0.0,
        n_match=int(len(pi)),
        rmsd=float(np.sqrt((d ** 2).mean())) if len(d) else np.nan,
        mirrored=m == -1,
        aligned_xy=P,
    )
    return out


def fmt(r):
    return (f"pred={r['n_pred']:3d} match={r.get('n_match', 0):3d}/{r['n_ref']} "
            f"recall={r['recall']:.2f} prec={r['precision']:.2f} "
            f"heavy-recall(class ok)={r['recall_heavy']:.2f} rmsd={r['rmsd']:.2f}")

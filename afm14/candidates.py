"""Enumerate planar benzenoid (polyhex) PAH candidates as xyz files for PPAFM.

Free polyhexes (up to rotation/reflection/translation) with n hexagonal rings are grown on the
honeycomb lattice. Ideal geometry: C-C 1.42 A, C-H 1.09 A. Peripheral carbons carry one H.
Counts of free polyhexes for n = 1..8: 1, 1, 3, 7, 22, 82, 333, 1448.
"""
import json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
A_CC, A_CH = 1.42, 1.09
D = math.sqrt(3) * A_CC                       # ring centre spacing
NEIGH = [(1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1)]  # axial neighbours, in angular order


def _rot60(c):  # axial rotation by 60 deg
    q, r = c
    return (-r, q + r)


def _reflect(c):
    q, r = c
    return (r, q)


def canonical(cells):
    best = None
    cur = list(cells)
    for refl in (False, True):
        pts = [_reflect(c) for c in cells] if refl else list(cells)
        for _ in range(6):
            pts = [_rot60(c) for c in pts]
            mq = min(c[0] for c in pts); mr = min(c[1] for c in pts)
            key = tuple(sorted((c[0] - mq, c[1] - mr) for c in pts))
            if best is None or key < best:
                best = key
    return best


def enumerate_polyhexes(nmax):
    levels = {1: {((0, 0),)}}
    for n in range(2, nmax + 1):
        nxt = set()
        for shape in levels[n - 1]:
            occ = set(shape)
            for (q, r) in shape:
                for dq, dr in NEIGH:
                    c = (q + dq, r + dr)
                    if c not in occ:
                        nxt.add(canonical(list(shape) + [c]))
        levels[n] = nxt
    return levels


def build_molecule(cells):
    """Atoms (symbol, xyz) of the polyhex with hydrogens on peripheral carbons."""
    verts = {}
    for q, r in cells:
        cx, cy = D * (q + r / 2), D * math.sqrt(3) / 2 * r
        for k in range(6):
            th = math.radians(30 + 60 * k)
            p = (round(cx + A_CC * math.cos(th), 3), round(cy + A_CC * math.sin(th), 3))
            verts.setdefault(p, [])
    pts = np.array(list(verts))
    # bonds: distance == A_CC
    bonds = [[] for _ in pts]
    for i in range(len(pts)):
        d = np.linalg.norm(pts - pts[i], axis=1)
        bonds[i] = [j for j in np.where((d > 0.1) & (d < A_CC + 0.05))[0]]
    atoms = [('C', (x, y, 0.0)) for x, y in pts]
    ctr = pts.mean(0)
    for i, nb in enumerate(bonds):
        if len(nb) == 2:
            v = 2 * pts[i] - pts[nb[0]] - pts[nb[1]]
            v /= np.linalg.norm(v)
            h = pts[i] + A_CH * v
            atoms.append(('H', (h[0], h[1], 0.0)))
    return atoms


def formula(atoms):
    nc = sum(1 for s, _ in atoms if s == 'C'); nh = sum(1 for s, _ in atoms if s == 'H')
    return f'C{nc}H{nh}'


def write_xyz(path, atoms):
    c = np.mean([p for _, p in atoms], axis=0)
    with open(path, 'w') as f:
        f.write(f'{len(atoms)}\n\n')
        for s, p in atoms:
            f.write(f'{s} {p[0] - c[0]:.4f} {p[1] - c[1]:.4f} 0.0000\n')


def main(nmax=8, nmin=3):
    out = os.path.join(HERE, 'library', 'polyhex')
    os.makedirs(out, exist_ok=True)
    levels = enumerate_polyhexes(nmax)
    meta = {}
    for n in range(nmin, nmax + 1):
        for i, shape in enumerate(sorted(levels[n])):
            atoms = build_molecule(shape)
            name = f'poly{n}_{i:04d}'
            write_xyz(os.path.join(out, name + '.xyz'), atoms)
            meta[name] = dict(rings=n, formula=formula(atoms), cells=[list(c) for c in shape])
        print(n, len(levels[n]), flush=True)
    json.dump(meta, open(os.path.join(HERE, 'library', 'polyhex_meta.json'), 'w'))


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 8)

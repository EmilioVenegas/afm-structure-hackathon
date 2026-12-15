"""Beam search over molecules that are NOT on the fixed polyhex list.

State = set of honeycomb cells (rings) + per-vertex modifications of peripheral carbons:
    ring heteroatom: N, O ;  exocyclic group: =O, OH, CH3, COOH .
Mutations add/remove a ring, place/clear a heteroatom or an exocyclic group. Each candidate is scored by the
same simulate-and-correlate score as rank_candidates.py, at one assumed pixel size, over all poses.

PTCDA hold-out test: start from the best polyhex hits (truth excluded) and see whether the search reaches
a score near the true molecule's. Rings with five or seven members are not representable here.

usage: python mutate_search.py <folder> <start_rank.json> <out.json> --px 0.125 [--exclude TRUE_] [--iters 1500]
"""
import argparse, glob, json, math, os, random, sys, time
import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from rank_candidates import (oclu, FFcl, oclr, AFMulator, SIZE, load_folder, real_feats, highpass, smooth,  # noqa: E402
                             simulate, correlate)
from candidates import NEIGH, D, A_CC, A_CH  # noqa: E402

MODS = ['N', 'O', '=O', 'OH', 'CH3', 'COOH']
RING_HET = ('N', 'O')


def cell_xy(c):
    q, r = c
    return D * (q + r / 2), D * math.sqrt(3) / 2 * r


def vertices(cells):
    verts = {}
    for c in cells:
        cx, cy = cell_xy(c)
        for k in range(6):
            th = math.radians(30 + 60 * k)
            verts.setdefault((round(cx + A_CC * math.cos(th), 3), round(cy + A_CC * math.sin(th), 3)), None)
    pts = list(verts)
    P = np.array(pts)
    nb = {}
    for i, p in enumerate(pts):
        d = np.linalg.norm(P - P[i], axis=1)
        nb[p] = [pts[j] for j in np.where((d > 0.1) & (d < A_CC + 0.05))[0]]
    return pts, nb


def peripheral(cells):
    pts, nb = vertices(cells)
    return [p for p in pts if len(nb[p]) == 2], pts, nb


def build_atoms(cells, mods):
    """mods: {vertex: modification}. Returns list of (symbol, (x, y, z)) or None if invalid."""
    pts, nb = vertices(cells)
    atoms = []
    for p in pts:
        m = mods.get(p)
        sym = m if m in RING_HET else 'C'
        atoms.append((sym, (p[0], p[1], 0.0)))
    for p in pts:
        if len(nb[p]) != 2:
            continue
        m = mods.get(p)
        a, b = nb[p]
        out = np.array([2 * p[0] - a[0] - b[0], 2 * p[1] - a[1] - b[1]]); out /= np.linalg.norm(out)
        perp = np.array([-out[1], out[0]])
        P = np.array(p)

        def at(sym, v, z=0.0):
            atoms.append((sym, (v[0], v[1], z)))
        if m is None:
            at('H', P + A_CH * out)
        elif m == '=O':
            at('O', P + 1.23 * out)
        elif m == 'OH':
            o = P + 1.36 * out; at('O', o); at('H', o + 0.96 * (0.5 * out + 0.866 * perp))
        elif m == 'CH3':
            c = P + 1.51 * out; at('C', c)
            at('H', c + 1.09 * out); at('H', c + 1.09 * 0.33 * out, 1.09 * 0.94); at('H', c + 1.09 * 0.33 * out, -1.09 * 0.94)
        elif m == 'COOH':
            c = P + 1.50 * out; at('C', c)
            o1 = c + 1.21 * (0.5 * out + 0.866 * perp); o2 = c + 1.35 * (0.5 * out - 0.866 * perp)
            at('O', o1); at('O', o2); at('H', o2 + 0.97 * (0.5 * out - 0.866 * perp))
        # ring heteroatoms (N, O) carry no hydrogen and no exocyclic group
    return atoms


def valid(cells, mods):
    if not (3 <= len(cells) <= 10):
        return False
    per, pts, nb = peripheral(cells)
    pset = set(per)
    # connectivity of cells
    seen, stack = set(), [next(iter(cells))]
    while stack:
        c = stack.pop()
        if c in seen: continue
        seen.add(c)
        stack += [(c[0] + dq, c[1] + dr) for dq, dr in NEIGH if (c[0] + dq, c[1] + dr) in cells]
    if seen != set(cells):
        return False
    return all(v in pset for v in mods) and len(mods) <= 8


def mutate(cells, mods):
    cells, mods = set(cells), dict(mods)
    for _ in range(20):
        c2, m2 = set(cells), dict(mods)
        r = random.random()
        per, _, _ = peripheral(c2)
        if r < 0.22:
            q, rr = random.choice(sorted(c2)); dq, dr = random.choice(NEIGH); c2.add((q + dq, rr + dr))
        elif r < 0.34 and len(c2) > 3:
            c2.discard(random.choice(sorted(c2)))
        elif r < 0.54 and per:
            m2[random.choice(per)] = random.choice(RING_HET)
        elif r < 0.84 and per:
            m2[random.choice(per)] = random.choice(['=O', 'OH', 'CH3', 'COOH'])
        elif m2:
            m2.pop(random.choice(sorted(m2)))
        per2, _, _ = peripheral(c2)
        m2 = {v: m for v, m in m2.items() if v in set(per2)}
        if valid(c2, m2) and (c2, m2) != (cells, mods):
            return c2, m2
    return cells, mods


def key(cells, mods):
    return (tuple(sorted(cells)), tuple(sorted(mods.items())))


def write_xyz(path, atoms):
    c = np.mean([p for _, p in atoms], axis=0)
    with open(path, 'w') as f:
        f.write(f'{len(atoms)}\n\n')
        for s, p in atoms:
            f.write(f'{s} {p[0] - c[0]:.4f} {p[1] - c[1]:.4f} {p[2] - c[2]:.4f}\n')


def formula(atoms):
    from collections import Counter
    c = Counter(s for s, _ in atoms)
    return ''.join(f'{e}{c[e]}' for e in ('C', 'H', 'N', 'O') if c[e])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('folder'); ap.add_argument('start'); ap.add_argument('out')
    ap.add_argument('--px', type=float, required=True)
    ap.add_argument('--exclude', default='')
    ap.add_argument('--iters', type=int, default=1500)
    ap.add_argument('--beam', type=int, default=12)
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--nstart', type=int, default=8)
    a = ap.parse_args()
    random.seed(a.seed); np.random.seed(a.seed)
    env = oclu.OCLEnvironment(i_platform=0); FFcl.init(env); oclr.init(env)
    af = AFMulator(pixPerAngstrome=20, lvec=np.array([[0, 0, 0], [24, 0, 0], [0, 24, 0], [0, 0, 6.]]),
                   scan_dim=(SIZE, SIZE, 20), scan_window=((2, 2, 6), (26, 26, 8)), amplitude=1.0, df_steps=10, initFF=True)
    af.npbc = (0, 0, 0)
    stack = load_folder(a.folder)
    rf = torch.fft.rfft2(real_feats(stack, a.px, 8))
    meta = json.load(open(os.path.join(HERE, 'library', 'polyhex_meta.json')))
    canon = json.load(open(os.path.join(HERE, 'library', 'dedup.json')))['canon']
    tmp = f'/dev/shm/mut_{os.getpid()}.xyz'
    angles = np.arange(0, 360, 10.0)

    def score(cells, mods):
        atoms = build_atoms(cells, mods)
        write_xyz(tmp, atoms)
        best = -1
        for d in (5.0, 5.4):
            sim_f = highpass(smooth(simulate(af, tmp, d), 1.5))
            v = float(correlate(sim_f, rf, angles, [False, True]).max())
            best = max(best, v)
        return best, atoms

    # initial beam: best distinct polyhex hits from the library ranking
    J = json.load(open(a.start))
    s1 = {k: v for k, v in J['stage1'].items() if canon.get(k, k) == k and not (a.exclude and k.startswith(a.exclude))}
    names = sorted(s1, key=lambda k: -s1[k][0])[:a.nstart]
    beam, seen = [], set()
    for n in names:
        if n[:-4] not in meta:
            continue
        cells = {tuple(c) for c in meta[n[:-4]]['cells']}
        sc, atoms = score(cells, {})
        beam.append((sc, cells, {}, atoms)); seen.add(key(cells, {}))
        print(f'start {n:16s} score {sc:.4f}', flush=True)
    t0 = time.time()
    hist = []
    for it in range(1, a.iters + 1):
        beam.sort(key=lambda b: -b[0])
        beam = beam[:a.beam]
        parent = random.choice(beam[:max(3, len(beam))])
        cells, mods = mutate(parent[1], parent[2])
        k = key(cells, mods)
        if k in seen:
            continue
        seen.add(k)
        sc, atoms = score(cells, mods)
        if len(beam) < a.beam or sc > beam[-1][0]:
            beam.append((sc, cells, mods, atoms))
        if it % 100 == 0:
            beam.sort(key=lambda b: -b[0]); hist.append((it, beam[0][0]))
            print(f'it {it:5d}  best {beam[0][0]:.4f}  {formula(beam[0][3])}  mods={sorted(beam[0][2].values())}  ({time.time() - t0:.0f}s)', flush=True)
    beam.sort(key=lambda b: -b[0])
    out = [dict(score=b[0], formula=formula(b[3]), rings=len(b[1]), mods=sorted(b[2].values()), cells=sorted(b[1]),
                atoms=[[s, list(map(float, p))] for s, p in b[3]]) for b in beam]
    json.dump(dict(beam=out, history=hist, px=a.px, evaluated=len(seen)), open(a.out, 'w'))
    print('\nFINAL BEAM')
    for b in out[:5]:
        print(f"  {b['score']:.4f}  {b['formula']}  rings={b['rings']}  mods={b['mods']}")


if __name__ == '__main__':
    main()

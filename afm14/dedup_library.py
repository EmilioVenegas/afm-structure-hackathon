"""Identify duplicate molecules in the polyhex library (same atom set up to rotation/reflection).
Hole-filling hexagons add a ring cell without adding atoms, so a 7-cell and an 8-cell entry can be the same molecule."""
import glob, json, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))

def key(path):
    P = np.array([[float(v) for v in l.split()[1:3]] for l in open(path).read().splitlines()[2:] if len(l.split()) >= 4])
    sym = [l.split()[0] for l in open(path).read().splitlines()[2:] if len(l.split()) >= 4]
    P = P - P.mean(0); best = None
    for refl in (1, -1):
        for k in range(6):
            a = np.deg2rad(60 * k); R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
            Q = (P * [refl, 1]) @ R.T
            t = tuple(sorted((s, round(x, 1) + 0.0, round(y, 1) + 0.0) for s, (x, y) in zip(sym, Q)))
            best = t if best is None or t < best else best
    return hash(best)

if __name__ == '__main__':
    files = sorted(glob.glob(os.path.join(HERE, 'library', '*', '*.xyz')))
    groups = {}
    for f in files:
        groups.setdefault(key(f), []).append(os.path.basename(f))
    canon = {n: min(g, key=lambda s: (int(s.split('_')[0][4:]) if s.startswith('poly') else 0, s)) for g in groups.values() for n in g}
    dup = [g for g in groups.values() if len(g) > 1]
    print(f'{len(files)} files, {len(groups)} unique molecules, {len(dup)} duplicate groups ({sum(len(g) - 1 for g in dup)} redundant files)')
    json.dump(dict(canon=canon, groups=[g for g in groups.values()]), open(os.path.join(HERE, 'library', 'dedup.json'), 'w'))
    for g in dup[:6]: print(' ', g)

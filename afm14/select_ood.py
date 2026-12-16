"""Pick out-of-library truths from the Graph-AFM flat molecule database (run with the RDKit env).
Keep: flat (z-extent < 0.6 A, from planar_cache.json), 14-36 heavy atoms, >=3 rings, extent <= 20 A, and NOT a pure-carbon
all-six-membered-ring skeleton (so the molecule cannot be a polyhex library entry)."""
import json, random, os
import numpy as np
from rdkit import Chem
HERE = os.path.dirname(os.path.abspath(__file__))
RAD = {1: .31, 6: .76, 7: .71, 8: .66, 9: .57, 14: 1.11, 15: 1.07, 16: 1.05, 17: 1.02, 35: 1.2}
zext = json.load(open(os.path.join(HERE, 'runs', 'planar_cache.json')))
cands = [p for p, z in zext.items() if z < 0.6]
random.seed(11); random.shuffle(cands)
out = []
for p in cands:
    L = [l.split() for l in open(p).read().splitlines()[2:] if len(l.split()) >= 5]
    Z = [int(float(l[0])) for l in L]
    if any(z not in RAD for z in Z): continue
    P = np.array([[float(x) for x in l[1:4]] for l in L])
    heavy = [i for i, z in enumerate(Z) if z != 1]
    if not (14 <= len(heavy) <= 36): continue
    if np.ptp(P[:, :2], axis=0).max() > 20: continue
    m = Chem.RWMol()
    for z in Z: m.AddAtom(Chem.Atom(z))
    for i in range(len(Z)):
        for j in range(i + 1, len(Z)):
            if np.linalg.norm(P[i] - P[j]) < 1.2 * (RAD[Z[i]] + RAD[Z[j]]): m.AddBond(i, j, Chem.BondType.SINGLE)
    mol = m.GetMol(); mol.UpdatePropertyCache(strict=False); Chem.FastFindRings(mol)
    ri = mol.GetRingInfo(); sizes = [len(r) for r in ri.AtomRings()]
    if len(sizes) < 3: continue
    pure_c_hex = all(Z[i] == 6 for i in heavy) and all(s == 6 for s in sizes)
    if pure_c_hex: continue
    out.append(os.path.relpath(p, HERE))
    if len(out) >= 60: break
open(os.path.join(HERE, 'library', 'ood_truths.txt'), 'w').write('\n'.join(out) + '\n')
print(len(out), 'out-of-library candidates written')

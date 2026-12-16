"""Formula-constrained candidates: aromatic ring chains + one O group + methyls, all with exactly the
target formula (default C37H26O, the meteorite1 / molecule-13 formula supported by the [M-H]- list).

Building blocks are the ring units of build_biaryl.py plus three partly saturated units (CH2-CH2 bridges,
which stick slightly out of plane). The authors' molecule-13 proposal contains a unit that is not in this
list, so it cannot be generated; it is only used afterwards as an answer key (similarity of the top hits).

Each molecule gets one MMFF conformer, then a best-fit plane in xy and the heavy-atom corrugation scaled
down to <= 0.8 A (same flattening heuristic as library/biaryl_ads; not a surface relaxation).

usage: ~/.conda/envs/omtra/bin/python formula_iso.py <out_dir> [C37H26O] [max_per_chain=6] [seed=3]
"""
import itertools, json, os, random, re, sys
import numpy as np
from rdkit import Chem, RDLogger
from rdkit.Chem import AllChem, rdMolDescriptors

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_biaryl import TERMINALS, MIDDLES, _unit_mol, build_chain  # noqa: E402

RDLogger.DisableLog('rdApp.*')
TERM = dict(TERMINALS, **{
    '9,10-dihydrophenanthren-2-yl': '[*:1]c1ccc2c(c1)CCc1ccccc12',
    'acenaphthen-5-yl': '[*:1]c1ccc2CCc3cccc1c23',
})
MID = dict(MIDDLES, **{'9,10-dihydrophenanthrene-2,7-diyl': '[*:1]c1ccc2c(c1)CCc1cc([*:2])ccc12'})
OGROUP = {'CHO': ('C=O', 1, 1, 0), 'OH': ('O', 0, 1, 0), 'OCH3': ('OC', 1, 1, 2)}   # smiles, +C, +O, +H


def parse(f):
    d = {k: int(v or 1) for k, v in re.findall(r'([A-Z][a-z]?)(\d*)', f)}
    return d.get('C', 0), d.get('H', 0), d.get('O', 0)


def chains():
    units = {k: _unit_mol(v) for k, v in {**TERM, **MID}.items()}
    seen = {}
    for nm in (0, 1, 2):
        for t1 in TERM:
            for mids in itertools.product(MID, repeat=nm):
                for t2 in TERM:
                    names = (t1, *mids, t2)
                    if names > names[::-1]:
                        continue
                    m = build_chain(names, units)
                    seen.setdefault(Chem.MolToSmiles(m), (m, names))
    return list(seen.values())


def substitute(core, subs):
    rw = Chem.RWMol(core)
    for site, smi in subs:
        frag = Chem.MolFromSmiles(smi); off = rw.GetNumAtoms()
        for a in frag.GetAtoms():
            rw.AddAtom(Chem.Atom(a.GetAtomicNum()))
        for b in frag.GetBonds():
            rw.AddBond(off + b.GetBeginAtomIdx(), off + b.GetEndAtomIdx(), b.GetBondType())
        rw.AddBond(site, off, Chem.BondType.SINGLE)
    m = rw.GetMol()
    for a in m.GetAtoms():
        a.SetNumExplicitHs(0); a.SetNoImplicit(False)
    Chem.SanitizeMol(m)
    return m


def flat_geometry(m, seed):
    mh = Chem.AddHs(m)
    if AllChem.EmbedMolecule(mh, randomSeed=seed) < 0 and AllChem.EmbedMolecule(mh, randomSeed=seed, useRandomCoords=True) < 0:
        return None
    AllChem.MMFFOptimizeMolecule(mh, maxIters=2000)
    X = mh.GetConformer().GetPositions(); X = X - X.mean(0)
    _, _, vt = np.linalg.svd(X, full_matrices=False)
    if np.linalg.det(vt) < 0:
        vt[2] = -vt[2]
    X = X @ vt.T
    heavy = np.array([a.GetAtomicNum() > 1 for a in mh.GetAtoms()])
    rng = np.ptp(X[heavy, 2])
    f = min(1.0, 0.8 / rng) if rng > 0 else 1.0
    X[:, 2] = (X[:, 2] - X[heavy, 2].min()) * f            # lowest heavy atom at z = 0, corrugation <= 0.8 A
    return [a.GetSymbol() for a in mh.GetAtoms()], X, f


def main():
    out = sys.argv[1]
    C, H, O = parse(sys.argv[2] if len(sys.argv) > 2 else 'C37H26O')
    per = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    random.seed(int(sys.argv[4]) if len(sys.argv) > 4 else 3)
    os.makedirs(out, exist_ok=True)
    meta, n = {}, 0
    for core, names in chains():
        x = sum(a.GetSymbol() == 'C' for a in core.GetAtoms())
        y = sum(a.GetTotalNumHs() for a in core.GetAtoms())
        ranks = list(Chem.CanonicalRankAtoms(core, breakTies=False))
        ch = [a.GetIdx() for a in core.GetAtoms() if a.GetIsAromatic() and a.GetSymbol() == 'C' and a.GetTotalNumHs() == 1]
        for g, (smi, dc, do, dh) in OGROUP.items():
            if do != O:
                continue
            m_me = C - x - dc                                       # methyls needed for carbon
            if m_me < 0 or m_me > 3 or y + dh + 2 * m_me != H:
                continue
            options = set()
            for og in {ranks[i]: i for i in ch}.values():          # O group on symmetry-unique sites
                for me in itertools.combinations([i for i in ch if i != og], m_me):
                    options.add((og, me))
            options = sorted(options)
            random.shuffle(options)
            done = set()
            for og, me in options:
                if len(done) >= per:
                    break
                try:
                    mol = substitute(core, [(og, smi)] + [(i, 'C') for i in me])
                except Exception:
                    continue
                can = Chem.MolToSmiles(mol)
                if can in done or rdMolDescriptors.CalcMolFormula(mol) != f'C{C}H{H}O' + (str(O) if O > 1 else ''):
                    continue
                geo = flat_geometry(mol, 7)
                if geo is None:
                    continue
                done.add(can)
                name = f'iso_{n:04d}'
                sym, X, f = geo
                with open(os.path.join(out, name + '.xyz'), 'w') as fh:
                    fh.write(f'{len(sym)}\n{name} {can} (z compressed x{f:.3f})\n')
                    for s, (a, b, c) in zip(sym, X):
                        fh.write(f'{s} {a:.4f} {b:.4f} {c:.4f}\n')
                meta[name] = dict(smiles=can, units=list(names), ogroup=g, methyls=m_me)
                n += 1
    json.dump(meta, open(os.path.join(out, 'meta.json'), 'w'), indent=1)
    print(f'wrote {n} molecules with formula C{C}H{H}O{O if O > 1 else ""} to {out}')


if __name__ == '__main__':
    main()

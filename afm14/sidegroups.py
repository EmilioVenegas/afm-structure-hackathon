"""Side-group variants of flat aromatic cores, with real 3D geometry for the groups.

For every symmetry-unique aromatic C-H of each core, write one variant per group:
  CH3, C2H5, OH, OCH3, CHO, NH2, Cl, Br   (H replaced by the group)
  aza                                       (C-H replaced by pyridinic N)
Core heavy atoms keep their input coordinates (plane z = 0) through embedding and an MMFF relaxation
with the core frozen. Groups that stick out of the plane are put on the +z side (towards the tip; the
surface is below). C2H5 and OCH3 get two conformers with the ring-C-X-C torsion held at 90 deg ('up',
second heavy atom out of plane) and 0 deg ('flat'); the scorer's conformer-aware analysis merges them.
No surface relaxation is done: this is a gas-phase geometry with a frozen planar core.

usage: ~/.conda/envs/omtra/bin/python sidegroups.py <out_dir> <core.xyz> [<core.xyz> ...] [--pairs] [--groups CH3,OH,...]
  --pairs: also write di-methyl variants (all symmetry-distinct pairs of C-H sites)
Output names: <core>__<group>@<site>[_up|_flat].xyz ; the unmodified core is written as <core>__H.xyz.
"""
import itertools, os, sys
import numpy as np
from rdkit import Chem, RDLogger
from rdkit.Chem import AllChem, rdDetermineBonds, rdMolAlign
from rdkit.Chem import rdMolTransforms as T

RDLogger.DisableLog('rdApp.*')
GROUPS = {'CH3': 'C', 'C2H5': 'CC', 'OH': 'O', 'OCH3': 'OC', 'CHO': 'C=O', 'NH2': 'N', 'Cl': 'Cl', 'Br': 'Br', 'aza': 'aza'}
FLEX = {'C2H5', 'OCH3'}


def load_core(path):
    m = Chem.MolFromXYZFile(path)
    rdDetermineBonds.DetermineBonds(m, charge=0)
    return Chem.RemoveHs(m)                      # heavy atoms keep their conformer coordinates


def ch_sites(core):
    """Symmetry-unique aromatic carbons carrying one H, plus all such carbons and the symmetry ranks."""
    ranks = list(Chem.CanonicalRankAtoms(core, breakTies=False))
    allch = [a.GetIdx() for a in core.GetAtoms() if a.GetSymbol() == 'C' and a.GetIsAromatic() and a.GetTotalNumHs() == 1]
    seen, uniq = set(), []
    for i in allch:
        if ranks[i] not in seen:
            seen.add(ranks[i]); uniq.append(i)
    return uniq, allch, ranks


def attach(core, subs):
    """subs: list of (site_idx, smiles or 'aza'). Returns sanitized heavy-atom mol (core atoms keep indices)."""
    rw = Chem.RWMol(core)
    for site, smi in subs:
        if smi == 'aza':
            rw.GetAtomWithIdx(site).SetAtomicNum(7)
            continue
        frag = Chem.MolFromSmiles(smi)
        off = rw.GetNumAtoms()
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


def _relax(mh, cid, ncore, core, extra=None):
    props = AllChem.MMFFGetMoleculeProperties(mh)
    ff = AllChem.MMFFGetMoleculeForceField(mh, props, confId=cid) if props else AllChem.UFFGetMoleculeForceField(mh, confId=cid)
    for i in range(ncore):
        ff.AddFixedPoint(i)
    if extra:
        extra(ff)
    ff.Minimize(maxIts=500)
    rdMolAlign.AlignMol(mh, core, prbCid=cid, atomMap=[(i, i) for i in range(ncore)])


def embed(m, core, n_conf):
    """3D conformers with core heavy atoms fixed at their input coordinates. Returns (mol with Hs, conf ids)."""
    ncore = core.GetNumAtoms()
    cpos = core.GetConformer().GetPositions()
    mh = Chem.AddHs(m)
    cmap = {i: Chem.rdGeometry.Point3D(*cpos[i]) for i in range(ncore)}
    ids = list(AllChem.EmbedMultipleConfs(mh, numConfs=n_conf, coordMap=cmap, randomSeed=7, useRandomCoords=True))
    for cid in ids:
        _relax(mh, cid, ncore, core)
    return mh, ids


def torsion(mh, cid, core, site, ang):
    """New conformer from cid with torsion (core neighbour)-site-X1-X2 held at ang deg. Returns conf id."""
    ncore = core.GetNumAtoms()
    nb = next(a.GetIdx() for a in mh.GetAtomWithIdx(site).GetNeighbors() if a.GetIdx() < ncore)
    x1 = next(a.GetIdx() for a in mh.GetAtomWithIdx(site).GetNeighbors() if a.GetIdx() >= ncore and a.GetAtomicNum() > 1)
    x2 = next(a.GetIdx() for a in mh.GetAtomWithIdx(x1).GetNeighbors() if a.GetIdx() != site and a.GetAtomicNum() > 1)
    new = mh.AddConformer(Chem.Conformer(mh.GetConformer(cid)), assignId=True)
    T.SetDihedralDeg(mh.GetConformer(new), nb, site, x1, x2, ang)
    _relax(mh, new, ncore, core, lambda ff: ff.MMFFAddTorsionConstraint(nb, site, x1, x2, False, ang - 1, ang + 1, 1e4))
    return new


def place(mh, cid, ncore):
    """Coordinates of one conformer with the group on the +z side; returns (symbols, xyz, top, extent)."""
    X = mh.GetConformer(cid).GetPositions().copy()
    sub = [a.GetIdx() for a in mh.GetAtoms() if a.GetIdx() >= ncore and a.GetAtomicNum() > 1]
    if sub and X[sub, 2].mean() < 0:
        X[:, 2] *= -1
    rest = list(range(ncore, len(X)))
    return [a.GetSymbol() for a in mh.GetAtoms()], X, X[rest, 2].max(), np.abs(X[rest, 2]).max()


def write_xyz(path, sym, X, comment=''):
    with open(path, 'w') as f:
        f.write(f'{len(sym)}\n{comment}\n')
        for s, (x, y, z) in zip(sym, X):
            f.write(f'{s} {x:.4f} {y:.4f} {z:.4f}\n')


def variants(core_path, out, groups, pairs=False):
    base = os.path.splitext(os.path.basename(core_path))[0]
    core = load_core(core_path)
    ncore = core.GetNumAtoms()
    uniq, allch, ranks = ch_sites(core)
    jobs = [([(s, GROUPS[g])], f'{g}@{s}', g) for s in uniq for g in groups]
    if pairs:
        P = core.GetConformer().GetPositions()
        seen = set()
        for i, j in itertools.combinations(allch, 2):
            key = tuple(sorted((ranks[i], ranks[j]))) + (round(float(np.linalg.norm(P[i] - P[j])), 1),)
            if key not in seen:
                seen.add(key); jobs.append(([(i, 'C'), (j, 'C')], f'CH3x2@{i}-{j}', 'CH3x2'))
    mh, ids = embed(core, core, 1)
    sym, X, _, _ = place(mh, ids[0], ncore)
    write_xyz(os.path.join(out, f'{base}__H.xyz'), sym, X, f'{Chem.MolToSmiles(core)} core')
    n = 1
    for subs, tag, g in jobs:
        try:
            m = attach(core, subs)
        except Exception as e:                    # valence problems
            print('skip', base, tag, type(e).__name__); continue
        mh, ids = embed(m, core, 2)
        if not ids:
            print('embed failed', base, tag); continue
        if g in FLEX:
            pick = {k: place(mh, torsion(mh, ids[0], core, subs[0][0], ang), ncore) for k, ang in (('up', 90.), ('flat', 0.))}
        else:
            pick = {'': min((place(mh, c, ncore) for c in ids), key=lambda p: p[3])}
        for k, (sym, X, top, ext) in pick.items():
            write_xyz(os.path.join(out, f'{base}__{tag}' + (f'_{k}' if k else '') + '.xyz'), sym, X, f'{Chem.MolToSmiles(m)} top={top:.2f}')
            n += 1
    return n


if __name__ == '__main__':
    argv = sys.argv[1:]
    groups = list(GROUPS)
    if '--groups' in argv:
        k = argv.index('--groups'); groups = argv[k + 1].split(','); del argv[k:k + 2]
    pairs = '--pairs' in argv
    args = [a for a in argv if not a.startswith('--')]
    out, cores = args[0], args[1:]
    os.makedirs(out, exist_ok=True)
    tot = sum(variants(c, out, groups, pairs) for c in cores)
    print(f'wrote {tot} structures for {len(cores)} cores to {out}')

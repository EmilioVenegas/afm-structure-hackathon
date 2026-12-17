"""Shared helpers for proposals.py and afm_solve.py: calibrated confidence models, candidate lookup, SMILES, drawing.
Runs under the RDKit interpreter (~/.conda/envs/omtra/bin/python)."""
import glob, json, os, re
import numpy as np
from rdkit import Chem, RDLogger
from rdkit.Chem import Draw, rdDetermineBonds, rdMolDescriptors

RDLogger.DisableLog('rdApp.*')
HERE = os.path.dirname(os.path.abspath(__file__))
R = lambda p: os.path.join(HERE, p)


def _first(*cands):
    for c in cands:
        if os.path.exists(R(c)):
            return R(c)
    raise FileNotFoundError(' or '.join(cands))


CANON = json.load(open(R('library/dedup.json')))['canon']

# top-1 correctness vs margin, fitted on the 64 calibration trials
W = json.load(open(_first('runs/confidence_model.json', '../results/confidence_model.json')))['w']
p_top = lambda m: float(1 / (1 + np.exp(-(W[0] + W[1] * 10 * m))))

# side-group presence model from the hard-mode calibration
G = json.load(open(_first('runs/colab/runs/sg_group_hard_summary.json', '../results/sg_group_hard_summary.json')))
N = json.load(open(_first('runs/colab/runs/sg_null_hard_summary.json', '../results/sg_null_hard_summary.json')))
gx = np.array([r['gain'] for r in G] + [r['gain'] for r in N]); gy = np.array([1] * len(G) + [0] * len(N))
ws = np.zeros(2); A = np.c_[np.ones_like(gx), gx * 10]
for _ in range(20000):
    pp = 1 / (1 + np.exp(-A @ ws)); ws -= 0.05 * A.T @ (pp - gy) / len(gy)
p_group = lambda g: float(1 / (1 + np.exp(-(ws[0] + ws[1] * 10 * g))))

SIDEGROUP_GAIN = 0.09          # largest wrong-group gain in the hard-mode null trials was 0.089
ACCEPT_MARGIN, ACCEPT_Z = 0.07, 4.0

META = {}
for m in ('library/iso_C37H26O/meta.json', 'library/biaryl/meta.json'):
    if os.path.exists(R(m)):
        META.update(json.load(open(R(m))))


def find(name, dirs):
    for d in dirs:
        p = R(os.path.join(d, name)) if not os.path.isabs(d) else os.path.join(d, name)
        if os.path.exists(p):
            return p
    raise FileNotFoundError(name)


def mol_of(name, dirs):
    base = re.sub(r'_(up|flat)$', '', name.removesuffix('.xyz'))
    if base in META:
        return Chem.MolFromSmiles(META[base]['smiles'])
    path = find(name, dirs)
    c = open(path).read().split('\n')[1].split()
    if c and Chem.MolFromSmiles(c[0]) is not None:
        return Chem.MolFromSmiles(c[0])                    # sidegroups.py writes the SMILES into the comment line
    m = Chem.MolFromXYZFile(path)
    try:
        rdDetermineBonds.DetermineBonds(m, charge=0)
    except Exception:
        rdDetermineBonds.DetermineConnectivity(m)
    m = Chem.RemoveHs(m, sanitize=False)
    try:
        Chem.SanitizeMol(m)
    except Exception:
        pass
    return m


def key(name):
    n = name.removesuffix('.xyz')
    n = re.sub(r'_(up|flat|ads)$', '', n)
    return CANON.get(n + '.xyz', n)


def distinct(*stage1_dicts):
    """(name, score, px) sorted by score, one entry per distinct molecule."""
    best = {}
    for s1 in stage1_dicts:
        for k, v in s1.items():
            c = key(k)
            if c not in best or v[0] > best[c][1]:
                best[c] = (k, v[0], v[2])
    return sorted(best.values(), key=lambda t: -t[1])


def summary(D):
    sc = np.array([t[1] for t in D])
    margin = float(D[0][1] - D[1][1])
    z = float((D[0][1] - sc.mean()) / (sc.std() + 1e-9))
    return dict(margin=margin, z=z, p_correct=p_top(margin), accept=bool(margin >= ACCEPT_MARGIN and z >= ACCEPT_Z))


def draw(mols, legends, path):
    keep = [(m, l) for m, l in zip(mols, legends) if m is not None]
    Draw.MolsToGridImage([m for m, _ in keep], molsPerRow=4, subImgSize=(320, 260), legends=[l for _, l in keep]).save(path)

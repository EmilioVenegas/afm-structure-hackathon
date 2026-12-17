"""Proposed structures for every sample, with a calibrated confidence, even when the acceptance rule abstains.

For each sample: the three best distinct candidates (conformers and duplicate entries merged), their SMILES and
formula, score, and gap to the next; for the top candidate an estimated probability that it is the right molecule,
from a logistic fit of top-1 correctness against margin over the 64 calibration trials (runs/confidence_model.json,
half of them with the truth absent, so it assumes even odds that the true molecule is in the candidate set).
Side groups (CPT stacks): probability that a group is present, from a logistic fit of the score gain over the
hard-mode side-group trials (16 with a group, 16 without).

usage: ~/.conda/envs/omtra/bin/python proposals.py   -> results/proposals.json, docs/img/proposals_*.png, prints a table
"""
import glob, json, os, re
import numpy as np
from rdkit import Chem, RDLogger
from rdkit.Chem import Draw, rdDetermineBonds, rdMolDescriptors

RDLogger.DisableLog('rdApp.*')
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, '..', 'repo')
R = lambda p: os.path.join(HERE, p)
canon = json.load(open(R('library/dedup.json')))['canon']
W = json.load(open(R('runs/confidence_model.json')))['w']
p_top = lambda m: float(1 / (1 + np.exp(-(W[0] + W[1] * 10 * m))))

# side-group presence model from the hard-mode calibration
G = json.load(open(R('runs/colab/runs/sg_group_hard_summary.json'))); N = json.load(open(R('runs/colab/runs/sg_null_hard_summary.json')))
gx = np.array([r['gain'] for r in G] + [r['gain'] for r in N]); gy = np.array([1] * len(G) + [0] * len(N))
ws = np.zeros(2); A = np.c_[np.ones_like(gx), gx * 10]
for _ in range(20000):
    pp = 1 / (1 + np.exp(-A @ ws)); ws -= 0.05 * A.T @ (pp - gy) / len(gy)
p_group = lambda g: float(1 / (1 + np.exp(-(ws[0] + ws[1] * 10 * g))))

LIBDIRS = ['library/polyhex', 'library/biaryl', 'library/biaryl_ads', 'library/expert_ads/m13', 'library/expert_ads/m6',
           'library/iso_C37H26O', 'library/toat/toat_q0', 'library/toat/toatx_q0'] + sorted(glob.glob(R('library/sg_cpt_*')))
META = {}
for m in ('library/iso_C37H26O/meta.json', 'library/biaryl/meta.json'):
    if os.path.exists(R(m)):
        META.update(json.load(open(R(m))))


def find(name):
    for d in LIBDIRS:
        p = R(os.path.join(d, name)) if not os.path.isabs(d) else os.path.join(d, name)
        if os.path.exists(p):
            return p
    raise FileNotFoundError(name)


def mol_of(name):
    base = re.sub(r'_(up|flat)$', '', name.removesuffix('.xyz'))
    if base in META:
        return Chem.MolFromSmiles(META[base]['smiles'])
    path = find(name)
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
    return canon.get(n + '.xyz', n)


def distinct(*runs):
    best = {}
    for f in runs:
        for k, v in json.load(open(R(f)))['stage1'].items():
            c = key(k)
            if c not in best or v[0] > best[c][1]:
                best[c] = (k, v[0], v[2])
    return sorted(best.values(), key=lambda t: -t[1])


SAMPLES = [
    ('TOAT_exp', ['runs/final_TOAT_exp.json'], 'framework library (1,044 polyhexes)'),
    ('TOAT_exp chemistry', ['runs/toat_toat_q0.json'], '11 chemistry variants on the TOAT framework'),
    ('TOAT-Cl-2Br', ['runs/toatx_q0.json'], 'halogen variants on the TOAT framework'),
    ('meteorite0', ['runs/c2_raw_meteorite0.json'], 'raw stack, true px; polyhex + ring chains'),
    ('meteorite1', ['runs/c2_raw_meteorite1.json', 'runs/h1_iso_meteorite1.json'], 'raw stack, true px; polyhex + chains + proposals + 2,610 C37H26O'),
    ('meteorite2', ['runs/c2_raw_meteorite2.json'], 'raw stack, true px; polyhex + chains + proposals'),
] + [(f'CPT {t}', [f'runs/pitch_core_cpt_CPT_{t}.json'], 'framework library + side groups') for t in ('TS270', 'TS267', 'TS280', 'TS518', 'TS306', 'TS332')]

out, rows = {}, []
os.makedirs(os.path.join(REPO, 'docs', 'img'), exist_ok=True)
for name, runs, lib in SAMPLES:
    if not all(os.path.exists(R(f)) for f in runs):
        print('missing', name); continue
    D = distinct(*runs)
    top3 = D[:3]
    margin = D[0][1] - D[1][1]
    entry = dict(sample=name, library=lib, margin=margin, p_correct=p_top(margin), accept=bool(margin >= 0.07), candidates=[])
    mols, legends = [], []
    for i, (k, sc, px) in enumerate(top3):
        m = mol_of(k)
        smi = Chem.MolToSmiles(m) if m is not None else '?'
        try:
            form = rdMolDescriptors.CalcMolFormula(Chem.AddHs(Chem.MolFromSmiles(smi))) if smi != '?' else '?'
        except Exception:
            form = '?'
        entry['candidates'].append(dict(rank=i + 1, name=k.removesuffix('.xyz'), score=sc, px=px, smiles=smi, formula=form,
                                        gap_to_top=D[0][1] - sc))
        mols.append(Chem.MolFromSmiles(smi) if smi != '?' else m)
        legends.append(f'{i + 1}. {k.removesuffix(".xyz")}  {form}  score {sc:.3f}')
    if name.startswith('CPT'):
        t = name.split()[1]
        sg = R(f'runs/pitch_sg_cpt_CPT_{t}.json')
        if os.path.exists(sg):
            S = json.load(open(sg))['stage1']
            core = top3[0][0].removesuffix('.xyz')
            cores = {k.split('__')[0] for k in S}
            c = core if core in cores else max(cores, key=lambda cc: S.get(f'{cc}__H.xyz', [-9])[0])
            bare = S[f'{c}__H.xyz'][0]
            var = max(((k, v[0]) for k, v in S.items() if k.startswith(c + '__') and not k.endswith('__H.xyz')), key=lambda kv: kv[1])
            gain = var[1] - bare
            entry['sidegroup'] = dict(core=c, best_variant=var[0].removesuffix('.xyz'), gain=gain, p_group=p_group(gain), present=bool(gain > 0.09))
            if gain > 0.09:
                vm = mol_of(var[0]); mols.append(vm); legends.append(f'+ group: {var[0].removesuffix(".xyz")}  gain {gain:+.3f}')
    img = Draw.MolsToGridImage([m for m in mols if m is not None], molsPerRow=4, subImgSize=(320, 260),
                               legends=[l for m, l in zip(mols, legends) if m is not None])
    fn = 'proposals_' + re.sub(r'[^A-Za-z0-9]+', '_', name) + '.png'
    img.save(os.path.join(REPO, 'docs', 'img', fn)); entry['image'] = 'img/' + fn
    out[name] = entry
    c0 = entry['candidates'][0]
    sgs = entry.get('sidegroup')
    print(f"{name:20s} top {c0['name']:28s} {c0['formula']:10s} margin {margin:+.3f}  P(correct) {entry['p_correct']:.2f}  {'ACCEPT' if entry['accept'] else 'abstain'}"
          + (f"  | group gain {sgs['gain']:+.3f} P(group) {sgs['p_group']:.2f}" if sgs else ''))
json.dump(dict(confidence_model=dict(w=W, sidegroup_w=list(ws)), samples=out), open(os.path.join(REPO, 'results', 'proposals.json'), 'w'), indent=1)

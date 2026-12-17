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
from rdkit import Chem
from rdkit.Chem import rdMolDescriptors
from report_utils import *

REPO = os.path.join(HERE, '..', 'repo')

LIBDIRS = ['library/polyhex', 'library/biaryl', 'library/biaryl_ads', 'library/expert_ads/m13', 'library/expert_ads/m6',
           'library/iso_C37H26O', 'library/toat/toat_q0', 'library/toat/toatx_q0'] + sorted(glob.glob(R('library/sg_cpt_*')))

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
    D = distinct(*[json.load(open(R(f)))['stage1'] for f in runs])
    top3 = D[:3]
    margin = D[0][1] - D[1][1]
    entry = dict(sample=name, library=lib, margin=margin, p_correct=p_top(margin), accept=bool(margin >= 0.07), candidates=[])
    mols, legends = [], []
    for i, (k, sc, px) in enumerate(top3):
        m = mol_of(k, LIBDIRS)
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
                vm = mol_of(var[0], LIBDIRS); mols.append(vm); legends.append(f'+ group: {var[0].removesuffix(".xyz")}  gain {gain:+.3f}')
    fn = 'proposals_' + re.sub(r'[^A-Za-z0-9]+', '_', name) + '.png'
    draw(mols, legends, os.path.join(REPO, 'docs', 'img', fn)); entry['image'] = 'img/' + fn
    out[name] = entry
    c0 = entry['candidates'][0]
    sgs = entry.get('sidegroup')
    print(f"{name:20s} top {c0['name']:28s} {c0['formula']:10s} margin {margin:+.3f}  P(correct) {entry['p_correct']:.2f}  {'ACCEPT' if entry['accept'] else 'abstain'}"
          + (f"  | group gain {sgs['gain']:+.3f} P(group) {sgs['p_group']:.2f}" if sgs else ''))
json.dump(dict(confidence_model=dict(w=W, sidegroup_w=list(ws)), samples=out), open(os.path.join(REPO, 'results', 'proposals.json'), 'w'), indent=1)

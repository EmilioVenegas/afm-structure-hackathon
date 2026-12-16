"""F2 evaluation: margin of the true molecule (stage 1, distinct molecules) per tip setting, and the
leave-one-molecule-out check: choose the setting on one molecule, report the change on the other two.
usage: python tipfit_eval.py"""
import glob, json, os, re
import numpy as np

canon = json.load(open('library/dedup.json'))['canon']
TRUTH = {'PTCDA': 'TRUE_PTCDA', 'H2Pc': 'TRUE_H2Pc', 'TOAT': 'TOAT_truth'}


def margin(path, truth):
    s = {}
    for k, v in json.load(open(path))['stage1'].items():
        c = canon.get(k, k)
        s[c] = max(s.get(c, -9), v[0])
    tk = next(k for k in s if k.startswith(truth))
    return s[tk] - max(v for k, v in s.items() if k != tk)


M = {}
for f in glob.glob('runs/tip_*_*.json'):
    mol, name = re.match(r'runs/tip_(\w+?)_(\w+)\.json', f).groups()
    M.setdefault(name, {})[mol] = margin(f, TRUTH[mol])
names = sorted(M, key=lambda n: (n != 'base', n))
mols = list(TRUTH)
print('setting  ' + '  '.join(f'{m:>7s}' for m in mols))
for n in names:
    print(f'{n:8s} ' + '  '.join(f'{M[n].get(m, np.nan):+7.3f}' for m in mols))
full = [n for n in names if all(m in M[n] for m in mols)]
print('\nleave-one-molecule-out (choose on one molecule, change vs base on the others):')
for fit in mols:
    best = max(full, key=lambda n: M[n][fit])
    deltas = {m: M[best][m] - M['base'][m] for m in mols if m != fit}
    print(f'  fit on {fit:5s} -> {best:5s}  ' + '  '.join(f'{m} {d:+.3f}' for m, d in deltas.items()))

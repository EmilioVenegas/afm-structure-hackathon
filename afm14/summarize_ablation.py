"""Summarise runs/abl_<mol>_<cfg>.json: stage-1 truth rank, truth score, best wrong distinct score, margin, z of truth.
Margin = truth score minus best wrong molecule (can be negative); scores are stage-1, same slice count within a run."""
import glob, json, os, re
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
canon = json.load(open(os.path.join(HERE, 'library', 'dedup.json')))['canon']
rows = []
for f in sorted(glob.glob(os.path.join(HERE, 'runs', 'abl_*.json'))):
    mol, cfg = re.match(r'abl_([^_]+)_(.+)\.json', os.path.basename(f)).groups()
    d = json.load(open(f)); truth = f'TRUE_{mol}.xyz'
    s1 = {k: v for k, v in d['stage1'].items() if canon.get(k, k) == k or k.startswith('TRUE_')}
    sc = np.array([v[0] for v in s1.values()])
    order = sorted(s1, key=lambda k: -s1[k][0])
    others = [k for k in order if k != truth]
    t = s1[truth][0]
    rows.append((mol, cfg, order.index(truth) + 1, len(order), t, s1[others[0]][0], t - s1[others[0]][0], (t - sc.mean()) / sc.std(), s1[truth][2]))
print(f"{'molecule':8s} {'config':18s} rank/n     truth   best-wrong  margin   z(truth)  px")
for r in rows:
    print(f"{r[0]:8s} {r[1]:18s} {r[2]:3d}/{r[3]:<4d} {r[4]:.4f}  {r[5]:.4f}     {r[6]:+.4f}  {r[7]:5.1f}     {r[8]}")

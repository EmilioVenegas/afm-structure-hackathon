"""Summarise the pitch-mixture runs: framework ranking (margin, z) and side-group evidence per target,
with the side-group thresholds taken from the simulation calibration (runs/sg_null_summary.json,
runs/sg_group_summary.json) when present.
usage: python3 pitch_eval.py   -> prints a table and writes runs/pitch_summary.json"""
import glob, json, os, re
import numpy as np

canon = json.load(open('library/dedup.json'))['canon']


def distinct(stage1):
    s = {}
    for k, v in stage1.items():
        c = canon.get(k, k)
        if c not in s or v[0] > s[c][0]:
            s[c] = v
    return s


def vkey(name):
    core, tag = name.removesuffix('.xyz').split('__', 1)
    tag = re.sub(r'_(up|flat)$', '', tag)
    return core, tag


thr, thr_src = None, None
for src in ('runs/colab/runs/sg_null_hard_summary.json', 'runs/sg_null_hard_summary.json', 'runs/sg_null_summary.json'):
    if os.path.exists(src):
        thr, thr_src = float(np.max([r['gain'] for r in json.load(open(src))])), src   # largest gain a wrong group reached on a bare core
        break
out = {}
for f in sorted(glob.glob('runs/pitch_core_cpt_*.json')):
    t = f[len('runs/pitch_core_'):-5]
    s = distinct(json.load(open(f))['stage1'])
    order = sorted(s, key=lambda k: -s[k][0]); sc = np.array([v[0] for v in s.values()])
    top, sec = order[0], order[1]
    r = dict(target=t, core=top, core_score=s[top][0], margin=s[top][0] - s[sec][0], z=(s[top][0] - sc.mean()) / sc.std(),
             px=s[top][2], runner_up=sec)
    g = f'runs/pitch_sg_{t}.json'
    if os.path.exists(g):
        best = {}
        for k, v in json.load(open(g))['stage1'].items():
            ck = vkey(k)
            best[ck] = max(best.get(ck, -9), v[0])
        cores = sorted({c for c, _ in best}, key=lambda c: -best[(c, 'H')])
        gains = []
        for c in cores:
            grp = sorted(((v, tag) for (cc, tag), v in best.items() if cc == c and tag != 'H'), reverse=True)
            gains.append(dict(core=c, bare=best[(c, 'H')], best_group=grp[0][1], best_group_score=grp[0][0],
                              gain=grp[0][0] - best[(c, 'H')], next_group=grp[1][1], group_margin=grp[0][0] - grp[1][0]))
        r['sidegroups'] = gains
    out[t] = r
json.dump(out, open('runs/pitch_summary.json', 'w'), indent=1)
print(f'side-group threshold = largest gain of a wrong group on a bare core in simulation: {thr} ({thr_src})')
for t, r in out.items():
    line = f"{t:16s} core {r['core']:16s} {r['core_score']:.3f}  margin {r['margin']:+.3f}  z {r['z']:.1f}  px {r['px']}"
    print(line)
    for g in r.get('sidegroups', []):
        flag = '' if thr is None else ('  SUPPORTED' if g['gain'] > thr else '  not supported')
        print(f"    {g['core']:16s} bare {g['bare']:.3f}  best +{g['best_group']:14s} {g['best_group_score']:.3f}  gain {g['gain']:+.3f}  vs next {g['next_group']} {g['group_margin']:+.3f}{flag}")

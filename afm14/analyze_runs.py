"""Summarise a rank_candidates JSON with one entry per distinct molecule.

Distinct molecule key: polyhex entries via library/dedup.json; any other name with its conformer suffix
(_up, _down, _flat, _ads) stripped. Each molecule keeps its best-scoring conformer. Margin and z are computed over
distinct molecules, from stage-1 (all candidates) and stage-2 (refined set) separately. Formula matches from
library/formula_match.json are attached (negative-ESI list; meaningful only for O/N-containing candidates).
usage: python analyze_runs.py runs/x.json [top_n]
"""
import json, os, re, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
canon = json.load(open(os.path.join(HERE, 'library', 'dedup.json')))['canon']
fm_path = os.path.join(HERE, 'library', 'formula_match.json')
fm = json.load(open(fm_path)) if os.path.exists(fm_path) else {}


def key(name):
    if name in canon:
        return canon[name][:-4]
    return re.sub(r'_(up|down|flat|ads)$', '', name[:-4] if name.endswith('.xyz') else name)


def family(name):
    return 'polyhex' if name.startswith('poly') else 'biaryl' if name.startswith('bi_') else 'expert' if name.startswith('M') else 'other'


def distinct(rows):
    best = {}
    for name, score, *rest in rows:
        k = key(name)
        if k not in best or score > best[k][1]:
            best[k] = (name, score, *rest)
    return sorted(best.values(), key=lambda r: -r[1])


def main():
    d = json.load(open(sys.argv[1])); n = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    s1 = distinct([(k, *v) for k, v in d['stage1'].items()])
    sc = np.array([r[1] for r in s1])
    s2 = distinct([tuple(r[:6]) for r in d['final']])
    print(f'{os.path.basename(sys.argv[1])}: {len(s1)} distinct molecules')
    print(f'  stage-1: top {s1[0][0]} {s1[0][1]:.4f}, next distinct {s1[1][0]} {s1[1][1]:.4f}, margin {s1[0][1]-s1[1][1]:+.4f}, z {(s1[0][1]-sc.mean())/sc.std():.1f}')
    print(f'  stage-2: top {s2[0][0]} {s2[0][1]:.4f}, next distinct {s2[1][0]} {s2[1][1]:.4f}, margin {s2[0][1]-s2[1][1]:+.4f}')
    print('  best per family (stage-2 if refined, else stage-1):')
    seen = {}
    for r in s2 + s1:
        f = family(r[0])
        if f not in seen:
            seen[f] = r
    for f, r in seen.items():
        ms = fm.get(os.path.basename(r[0]), {})
        print(f'    {f:8s} {r[0]:34s} {r[1]:.4f}  formula {ms.get("formula_str", "?")}  ms_any={ms.get("in_ms_any")}')
    print('  top distinct (stage-2):')
    for r in s2[:n]:
        print(f'    {r[0]:34s} {r[1]:.4f} d={r[2]} px={r[3]} ang={r[4]:.0f}')


if __name__ == '__main__':
    main()

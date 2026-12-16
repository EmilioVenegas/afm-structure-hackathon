"""Compare true-molecule stage-1 margin between runs. usage: python cmp_runs.py TRUTH a.json b.json ..."""
import json, sys, numpy as np
canon = json.load(open('library/dedup.json'))['canon']
truth = sys.argv[1]
for f in sys.argv[2:]:
    J = json.load(open(f)); s = {}
    for k, v in J['stage1'].items():
        c = canon.get(k, k)
        s[c] = max(s.get(c, -9), v[0])
    order = sorted(s, key=lambda k: -s[k]); sc = np.array(list(s.values()))
    tk = next(k for k in order if truth in k)
    other = max(v for k, v in s.items() if k != tk)
    print(f'{f:40s} truth {s[tk]:.3f} rank {order.index(tk)+1}/{len(order)}  margin_vs_best_other {s[tk]-other:+.3f}  z {(s[tk]-sc.mean())/sc.std():.1f}  top={order[0]}')

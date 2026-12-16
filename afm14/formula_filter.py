#!/usr/bin/env python
"""Match candidate xyz libraries against measured formulas (C,H,N,O,DBE)."""
import glob
import json
import os
from collections import Counter

BASE = "/home/emilio/Documents/hackaton/afm14"
FORMULAS = "/tmp/formulas_acetone.txt"
PATTERNS = [
    "library/polyhex/*.xyz",
    "library/expert/m6/*.xyz",
    "library/expert/m13/*.xyz",
    "library/toat/toat/*.xyz",
    "library/biaryl/*.xyz",
]
OUT = os.path.join(BASE, "library", "formula_match.json")
HALOGENS = {"F", "Cl", "Br", "I"}


def fstr(c, h, n, o):
    return f"C{c}H{h}N{n}O{o}"


def load_measured():
    rows = []
    with open(FORMULAS) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            t = line.split()
            rows.append(tuple(int(float(x)) for x in t[:5]))
    return rows


def count_xyz(path):
    cnt = Counter()
    with open(path) as f:
        lines = f.read().splitlines()[2:]
    for line in lines:
        t = line.split()
        if t:
            cnt[t[0].capitalize()] += 1
    return cnt


def main():
    measured = load_measured()
    mset = {m[:4] for m in measured}
    result, folder_of = {}, {}
    for pat in PATTERNS:
        for p in sorted(glob.glob(os.path.join(BASE, pat))):
            cnt = count_xyz(p)
            c, h, n, o = cnt["C"], cnt["H"], cnt["N"], cnt["O"]
            hal = sum(cnt[x] for x in HALOGENS)
            other = {e: k for e, k in cnt.items()
                     if e not in ("C", "H", "N", "O") and e not in HALOGENS}
            dbe = c - (h + hal) / 2 + n / 2 + 1
            near = sorted(
                {m[:4] for m in measured if m[2] == n and m[3] == o},
                key=lambda m: abs(m[0] - c) + abs(m[1] - h),
            )[:3]
            name = os.path.basename(p)
            exact = not other and (c, h, n, o) in mset
            minus_h = not other and (c, h - 1, n, o) in mset
            result[name] = {
                "C": c, "H": h, "N": n, "O": o, "DBE": dbe,
                "formula_str": fstr(c, h, n, o),
                "other": other,
                "in_ms_list": exact,
                "in_ms_list_minusH": minus_h,
                "in_ms_any": exact or minus_h,
                "nearest": [fstr(*m) for m in near],
            }
            folder_of[name] = os.path.relpath(os.path.dirname(p), BASE)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(result, f, indent=1)

    print(f"measured formulas: {len(measured)}")
    print(f"total candidates: {len(result)}")
    keys = ("in_ms_list", "in_ms_list_minusH", "in_ms_any")
    per = {k: Counter() for k in keys}
    tot = Counter()
    for k, v in result.items():
        tot[folder_of[k]] += 1
        for fk in keys:
            per[fk][folder_of[k]] += v[fk]
    for d in sorted(tot):
        print(f"  {d}: n={tot[d]}  " + "  ".join(f"{fk}={per[fk][d]}" for fk in keys))
    print("\nexpert/toat rows:")
    for k, v in result.items():
        d = folder_of[k]
        if d.startswith("library/expert") or d.startswith("library/toat"):
            print(f"{d}/{k}\t{v['formula_str']}\tDBE={v['DBE']}\t"
                  f"in_ms={v['in_ms_list']}\tminusH={v['in_ms_list_minusH']}\t"
                  f"any={v['in_ms_any']}\tother={v['other']}\t"
                  f"nearest={','.join(v['nearest'])}")


if __name__ == "__main__":
    main()

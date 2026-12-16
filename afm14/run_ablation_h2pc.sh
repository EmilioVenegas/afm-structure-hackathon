#!/bin/bash
# H2Pc scorer ablation on ONE scan size only (the folder mixes scan windows, orientations and an extra adsorbate)
cd "$(dirname "$0")"; . ../Graph-AFM/.venv/bin/activate
SIZE=${1:-136x139}
LIBS="library/polyhex/*.xyz,library/refs_fair/*.xyz"
declare -A CF=( [A_old]="--cfg old" [B_mask]="--cfg old --mask 1" [C_mask_lin]="--cfg old --mask 1 --linear 1" \
                [D_mask_lin_lock]="--cfg old --mask 1 --linear 1 --lock 1" [E_v2]="--cfg v2" )
for k in A_old B_mask C_mask_lin D_mask_lin_lock E_v2; do
  out=runs/abl_H2Pc_${k}.json
  python rank_candidates.py H2Pc "$LIBS" $out --list library/ablation_list.txt --truth TRUE_H2Pc --size $SIZE ${CF[$k]} > runs/abl_H2Pc_${k}.log 2>&1
  echo "done H2Pc($SIZE) $k: $(grep TRUTH runs/abl_H2Pc_${k}.log)"
done

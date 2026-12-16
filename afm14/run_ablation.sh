#!/bin/bash
# Scorer ablation on a fixed 250-candidate polyhex subset + both references (uncharged PTCDA, RDKit planar H2Pc)
cd "$(dirname "$0")"; . ../Graph-AFM/.venv/bin/activate
LIBS="library/polyhex/*.xyz,library/refs_fair/*.xyz"
declare -A CF=( [A_old]="--cfg old" [B_mask]="--cfg old --mask 1" [C_mask_lin]="--cfg old --mask 1 --linear 1" \
                [D_mask_lin_lock]="--cfg old --mask 1 --linear 1 --lock 1" [E_v2]="--cfg v2" )
for mol in PTCDA H2Pc; do
  for k in A_old B_mask C_mask_lin D_mask_lin_lock E_v2; do
    out=runs/abl_${mol}_${k}.json
    python rank_candidates.py $mol "$LIBS" $out --list library/ablation_list.txt --truth TRUE_$mol ${CF[$k]} > runs/abl_${mol}_${k}.log 2>&1
    echo "done $mol $k: $(grep TRUTH runs/abl_${mol}_${k}.log)"
  done
done

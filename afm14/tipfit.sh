#!/bin/bash
# F2: one-at-a-time tip-setting scan on the three known molecules (truth + its 30 closest distinct competitors;
# TOAT: the 11-candidate heteroatom set). Results: runs/tip_<mol>_<setting>.json; analyse with tipfit_eval.py.
# Waits for the pitch queue (GPU) to finish first.
set -u
cd "$(dirname "$0")"
. ../Graph-AFM/.venv/bin/activate
while pgrep -f run_pitch.sh > /dev/null; do sleep 60; done
P=$(pgrep -f hard_recovery.py; pgrep -f "rank_candidates.py _sim_hard")
[ -n "$P" ] && kill -STOP $P
F="--cfg old --mask 1 --linear 1 --refine 10"
L="library/polyhex/*.xyz,library/refs_fair/*.xyz"
SETTINGS=("base:" "k015:--klat 0.15" "k040:--klat 0.40" "q0:--qscale 0" "q2:--qscale 2" "a05:--amp 0.5" "a20:--amp 2.0" "b10:--blur 1.0" "b25:--blur 2.5")
for s in "${SETTINGS[@]}"; do
  name=${s%%:*}; opt=${s#*:}
  [ -f runs/tip_PTCDA_$name.json ] || python rank_candidates.py PTCDA "$L" runs/tip_PTCDA_$name.json --list library/tipfit_PTCDA.txt --truth TRUE_PTCDA $F $opt > /dev/null 2>&1
  [ -f runs/tip_H2Pc_$name.json ] || python rank_candidates.py H2Pc "$L" runs/tip_H2Pc_$name.json --list library/tipfit_H2Pc.txt --truth TRUE_H2Pc --size 136x139 $F $opt > /dev/null 2>&1
  [ -f runs/tip_TOAT_$name.json ] || python rank_candidates.py TOAT_exp "library/toat/toat_q0/*.xyz" runs/tip_TOAT_$name.json --truth TOAT_truth --scales 0.09,0.10,0.11,0.12,0.13 $F $opt > /dev/null 2>&1
  echo "tip $name done"
done
[ -n "$P" ] && kill -CONT $P
echo "tipfit finished"

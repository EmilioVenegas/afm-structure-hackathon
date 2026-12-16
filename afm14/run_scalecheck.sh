#!/bin/bash
# TS270/TS267 best pixel size hit the top of the searched range (0.14): rerun the framework ranking with 0.13-0.16.
cd "$(dirname "$0")"; . ../Graph-AFM/.venv/bin/activate
while pgrep -f "run_pitch.sh|tipfit.sh|run_h1.sh" > /dev/null; do sleep 60; done
for t in cpt_CPT_TS270 cpt_CPT_TS267; do
  python rank_candidates.py $t "library/polyhex/*.xyz" runs/pitch_wide_$t.json --scales 0.13,0.14,0.15,0.16 --cfg old --mask 1 --linear 1 > runs/pitch_wide_$t.log 2>&1
done
echo scalecheck done

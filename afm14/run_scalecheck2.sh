#!/bin/bash
# TS332 side-group variants fit best at 0.11 A/px (bottom of the grid): rerun with 0.09-0.12, and the bare cores too.
cd "$(dirname "$0")"; . ../Graph-AFM/.venv/bin/activate
while pgrep -f "run_pitch.sh|tipfit.sh|run_h1.sh|run_scalecheck.sh" > /dev/null; do sleep 60; done
python rank_candidates.py cpt_CPT_TS332 "library/sg_cpt_CPT_TS332/*.xyz" runs/pitch_sgwide_cpt_CPT_TS332.json --scales 0.09,0.10,0.11,0.12,0.13,0.14 --cfg old --mask 1 --linear 1 > runs/pitch_sgwide_TS332.log 2>&1
echo scalecheck2 done

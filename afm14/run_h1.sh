#!/bin/bash
# H1: formula-constrained C37H26O candidates against the raw meteorite1 stack (same frames, pixel size and
# scorer as the C2 run in runs/c2_raw_meteorite1.json, so scores are comparable). Waits for tipfit.sh.
set -u
cd "$(dirname "$0")"
. ../Graph-AFM/.venv/bin/activate
while pgrep -f "run_pitch.sh|tipfit.sh" > /dev/null; do sleep 60; done
P=$(pgrep -f hard_recovery.py; pgrep -f "rank_candidates.py _sim_hard")
[ -n "$P" ] && kill -STOP $P
python rank_candidates.py raw_meteorite1 "library/iso_C37H26O/*.xyz,library/expert_ads/m13/*.xyz" runs/h1_iso_meteorite1.json \
  --size 203x205 --scales 0.1364 --cfg old --mask 1 --linear 1 > runs/h1_iso_meteorite1.log 2>&1
[ -n "$P" ] && kill -CONT $P
echo "h1 finished"

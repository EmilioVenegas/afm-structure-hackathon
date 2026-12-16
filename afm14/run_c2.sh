#!/bin/bash
# C2: raw (label-free) stacks at the true pixel size, polyhex + biaryl (flat, adsorbed) + expert (flat, adsorbed). No _up/_down gas-phase conformers.
cd "$(dirname "$0")"; . ../Graph-AFM/.venv/bin/activate
LIBS="library/polyhex/*.xyz,library/biaryl/*_flat.xyz,library/biaryl_ads/*.xyz,library/expert/m6/*_flat.xyz,library/expert/m13/*_flat.xyz,library/expert_ads/m6/*.xyz,library/expert_ads/m13/*.xyz"
while pgrep -f "rank_candidates.py meteorite2 library/polyhex" > /dev/null; do sleep 20; done      # wait for C1
P=$(pgrep -f "hard_recovery.py"; pgrep -f "rank_candidates.py _sim_hard"); [ -n "$P" ] && kill -STOP $P
python rank_candidates.py raw_meteorite1 "$LIBS" runs/c2_raw_meteorite1.json --cfg old --mask 1 --linear 1 --scales 0.1364 --size 203x205 > runs/c2_raw_meteorite1.log 2>&1
python rank_candidates.py raw_meteorite2 "$LIBS" runs/c2_raw_meteorite2.json --cfg old --mask 1 --linear 1 --scales 0.1364 > runs/c2_raw_meteorite2.log 2>&1
[ -n "$P" ] && kill -CONT $P
echo c2-done

#!/bin/bash
# Pitch-mixture (CPTsample) queue: core identification, then side groups on the best cores, then side-group calibration.
# Pauses the hard-mode calibration for the duration and resumes it at the end.
set -u
cd "$(dirname "$0")"
. ../Graph-AFM/.venv/bin/activate
P=$(pgrep -f hard_recovery.py; pgrep -f "rank_candidates.py _sim_hard")
[ -n "$P" ] && kill -STOP $P
F="--cfg old --mask 1 --linear 1"
S="--scales 0.11,0.12,0.13,0.14"          # ring spacing in the annotations: 19.4 px median -> ~0.127 A/px
TARGETS=${TARGETS:-"cpt_CPT_TS270 cpt_CPT_TS306 cpt_CPT_TS518 cpt_CPT_TS267 cpt_CPT_TS280 cpt_CPT_TS332"}
for t in $TARGETS; do
  [ -f runs/pitch_core_$t.json ] || python rank_candidates.py $t "library/polyhex/*.xyz" runs/pitch_core_$t.json $S $F > runs/pitch_core_$t.log 2>&1
  # side groups on the 3 best distinct cores
  cores=$(python3 - "$t" <<'EOF'
import json, sys
canon = json.load(open('library/dedup.json'))['canon']
J = json.load(open(f'runs/pitch_core_{sys.argv[1]}.json')); seen, out = set(), []
for k, v in sorted(J['stage1'].items(), key=lambda kv: -kv[1][0]):
    c = canon.get(k, k)
    if c not in seen:
        seen.add(c); out.append('library/polyhex/' + k)
    if len(out) == 3: break
print(' '.join(out))
EOF
)
  rm -rf library/sg_$t && ~/.conda/envs/omtra/bin/python sidegroups.py library/sg_$t $cores > runs/pitch_sg_$t.gen.log 2>&1
  python rank_candidates.py $t "library/sg_$t/*.xyz" runs/pitch_sg_$t.json $S $F > runs/pitch_sg_$t.log 2>&1
  echo "done $t: $cores"
done
python sg_recovery.py ${NSG:-16} group > runs/sg_group.log 2>&1
python sg_recovery.py ${NSG:-16} null > runs/sg_null.log 2>&1
[ -n "$P" ] && kill -CONT $P
echo "pitch queue finished"

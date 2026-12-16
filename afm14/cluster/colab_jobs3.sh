#!/bin/bash
# Colab job 3: pitch-mixture queue (moved from the laptop). Same steps as afm14/run_pitch.sh.
cd /content/hackaton && tar xzf /content/afm_bundle3.tgz && cd afm14
export RDKIT_PY=python
F="--cfg old --mask 1 --linear 1"; S="--scales 0.11,0.12,0.13,0.14"
for t in cpt_CPT_TS270 cpt_CPT_TS306 cpt_CPT_TS518 cpt_CPT_TS267 cpt_CPT_TS280 cpt_CPT_TS332; do
  [ -f runs/pitch_core_$t.json ] || python rank_candidates.py $t "library/polyhex/*.xyz" runs/pitch_core_$t.json $S $F > runs/pitch_core_$t.log 2>&1
  cores=$(python - "$t" <<'PY'
import json, sys
canon = json.load(open('library/dedup.json'))['canon']
J = json.load(open(f'runs/pitch_core_{sys.argv[1]}.json')); seen, out = set(), []
for k, v in sorted(J['stage1'].items(), key=lambda kv: -kv[1][0]):
    c = canon.get(k, k)
    if c not in seen:
        seen.add(c); out.append('library/polyhex/' + k)
    if len(out) == 3: break
print(' '.join(out))
PY
)
  rm -rf library/sg_$t && python sidegroups.py library/sg_$t $cores > runs/pitch_sg_$t.gen.log 2>&1
  python rank_candidates.py $t "library/sg_$t/*.xyz" runs/pitch_sg_$t.json $S $F > runs/pitch_sg_$t.log 2>&1
  echo "done $t: $cores" >> runs/jobs3.log
done
python sg_recovery.py 16 group > runs/sg_group.log 2>&1
python sg_recovery.py 16 null > runs/sg_null.log 2>&1
echo ALLDONE >> runs/jobs3.log

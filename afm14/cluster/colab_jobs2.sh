#!/bin/bash
# Colab job 2: tip-setting scan (F2) then formula-constrained meteorite1 run (H1).
cd /content/hackaton && tar xzf /content/afm_bundle2.tgz && cd afm14
F="--cfg old --mask 1 --linear 1 --refine 10"
L="library/polyhex/*.xyz,library/refs_fair/*.xyz"
for s in "base:" "k015:--klat 0.15" "k040:--klat 0.40" "q0:--qscale 0" "q2:--qscale 2" "a05:--amp 0.5" "a20:--amp 2.0" "b10:--blur 1.0" "b25:--blur 2.5"; do
  name=${s%%:*}; opt=${s#*:}
  python rank_candidates.py PTCDA "$L" runs/tip_PTCDA_$name.json --list library/tipfit_PTCDA.txt --truth TRUE_PTCDA $F $opt > /dev/null 2>&1
  python rank_candidates.py H2Pc "$L" runs/tip_H2Pc_$name.json --list library/tipfit_H2Pc.txt --truth TRUE_H2Pc --size 136x139 $F $opt > /dev/null 2>&1
  python rank_candidates.py TOAT_exp "library/toat/toat_q0/*.xyz" runs/tip_TOAT_$name.json --truth TOAT_truth --scales 0.09,0.10,0.11,0.12,0.13 $F $opt > /dev/null 2>&1
  echo "tip $name done" >> runs/jobs2.log
done
python rank_candidates.py raw_meteorite1 "library/iso_C37H26O/*.xyz,library/expert_ads/m13/*.xyz" runs/h1_iso_meteorite1.json \
  --size 203x205 --scales 0.1364 --cfg old --mask 1 --linear 1 > runs/h1_iso_meteorite1.log 2>&1
echo ALLDONE >> runs/jobs2.log

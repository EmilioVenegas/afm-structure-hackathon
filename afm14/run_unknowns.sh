#!/bin/bash
# Final-scorer runs on the unknown samples: config C (label masking + zero-padded linear correlation), one scan size per run
cd "$(dirname "$0")"; . ../Graph-AFM/.venv/bin/activate
LIBS="library/polyhex/*.xyz"; SC="0.07,0.09,0.11,0.13,0.16,0.20"
run() { name=$1; folder=$2; size=$3
  python rank_candidates.py $folder "$LIBS" runs/final_${name}.json --cfg old --mask 1 --linear 1 --scales $SC ${size:+--size $size} > runs/final_${name}.log 2>&1
  echo "== $name"; grep -A4 "TOP 10" runs/final_${name}.log; }
run TOAT_exp TOAT_exp ""
run meteorite1 meteorite1 203x205
run meteorite2 meteorite2 ""

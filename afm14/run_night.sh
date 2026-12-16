#!/bin/bash
# Chained overnight queue: waits for the unknown-sample runs, then calibration with the same scorer (config C)
cd "$(dirname "$0")"; . ../Graph-AFM/.venv/bin/activate
while pgrep -f run_unknowns.sh > /dev/null; do sleep 30; done
export RANK_FLAGS="--cfg old --mask 1 --linear 1"
python sim_recovery.py 12 250 leave_out > runs/loo_C.log 2>&1
python sim_recovery.py 12 250 > runs/rec_C.log 2>&1
echo night-queue-done

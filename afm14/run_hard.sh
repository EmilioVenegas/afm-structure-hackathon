#!/bin/bash
cd "$(dirname "$0")"; . ../Graph-AFM/.venv/bin/activate
python hard_recovery.py 20 20 250 > runs/hard.log 2>&1
echo hard-done

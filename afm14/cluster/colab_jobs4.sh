#!/bin/bash
# Colab job 4: side-group calibration with perturbed physics (realistic null threshold for real data).
cd /content/hackaton && tar xzf /content/afm_bundle4.tgz && cd afm14
pip install -q rdkit
export RDKIT_PY=python
python sg_recovery.py 16 null 23 hard > runs/sg_null_hard.log 2>&1
python sg_recovery.py 16 group 29 hard > runs/sg_group_hard.log 2>&1
echo ALLDONE >> runs/jobs4.log

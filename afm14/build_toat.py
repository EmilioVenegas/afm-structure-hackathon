"""Known-answer substituent test set for TOAT (1,5,9-trioxo-13-azatriangulene, Kurki et al. ACS Nano 2024).
Template: three benzene rings around a central atom Z, bridged pairwise by X. Every candidate gets Gasteiger charges
(5th xyz column) so the comparison is fair; geometry from RDKit ETKDG + MMFF, rotated so the molecular plane is xy."""
import os, sys, numpy as np
from rdkit import Chem
from rdkit.Chem import AllChem, rdMolDescriptors
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'library', 'toat')
# Z = central atom, X1..X3 = bridges; halogens H1..H3 at the ring positions para to Z (triangle corners)
T = '{X1}1c2cc({H1})cc3c2{Z}2c4c1cc({H2})cc4{X2}c1cc({H3})cc({X3}3)c12'
def smi(Z='N', X=('C(=O)',) * 3, H=('[H]',) * 3):
    s = T.format(Z=Z, X1=X[0], X2=X[1], X3=X[2], H1=H[0], H2=H[1], H3=H[2])
    return s.replace('([H])', '')
CO, CH2, O, NH = 'C(=O)', 'C', 'O', '[NH]'
SETS = {
 'toat': {  # TOAT_exp: bridges and centre
   'TOAT_truth_N_3CO':  smi('N', (CO, CO, CO)),
   'N_3O':              smi('N', (O, O, O)),
   'N_3CH2':            smi('N', (CH2, CH2, CH2)),
   'N_3NH':             smi('N', (NH, NH, NH)),
   'N_2CO_1CH2':        smi('N', (CO, CO, CH2)),
   'N_1CO_2CH2':        smi('N', (CO, CH2, CH2)),
   'CH_3CO':            smi('[CH]', (CO, CO, CO)),
   'B_3CO':             smi('B', (CO, CO, CO)),
 },
 'toatx': {  # TOAT-Cl-2Br: halogens at the three corners
   'TOATX_truth_Cl_2Br': smi('N', (CO,) * 3, ('Cl', 'Br', 'Br')),
   'TOATX_3Br':          smi('N', (CO,) * 3, ('Br', 'Br', 'Br')),
   'TOATX_3Cl':          smi('N', (CO,) * 3, ('Cl', 'Cl', 'Cl')),
   'TOATX_2Cl_Br':       smi('N', (CO,) * 3, ('Cl', 'Cl', 'Br')),
   'TOATX_none':         smi('N', (CO,) * 3),
   'TOATX_Br_only1':     smi('N', (CO,) * 3, ('Br', '[H]', '[H]')),
 },
}
EL = {1: 'H', 5: 'B', 6: 'C', 7: 'N', 8: 'O', 17: 'Cl', 35: 'Br'}
for group, d in SETS.items():
    os.makedirs(os.path.join(OUT, group), exist_ok=True)
    for name, s in d.items():
        m = Chem.MolFromSmiles(s)
        if m is None: print('BAD', name, s); continue
        mh = Chem.AddHs(m)
        AllChem.ComputeGasteigerCharges(mh)
        AllChem.EmbedMolecule(mh, randomSeed=1); AllChem.MMFFOptimizeMolecule(mh, maxIters=5000)
        P = mh.GetConformer().GetPositions(); P -= P.mean(0)
        _, _, vt = np.linalg.svd(P, full_matrices=False); P = P @ vt.T          # plane -> xy
        q = [float(a.GetProp('_GasteigerCharge')) for a in mh.GetAtoms()]
        with open(os.path.join(OUT, group, name + '.xyz'), 'w') as f:
            f.write(f'{mh.GetNumAtoms()}\n{name} {s}\n')
            for a, p, c in zip(mh.GetAtoms(), P, q):
                f.write(f'{EL[a.GetAtomicNum()]} {p[0]:.4f} {p[1]:.4f} {p[2]:.4f} {c:.4f}\n')
        print(f'{group:5s} {name:20s} {rdMolDescriptors.CalcMolFormula(m):12s} rings={m.GetRingInfo().NumRings()} z-extent={np.ptp(P[:,2]):.2f}')

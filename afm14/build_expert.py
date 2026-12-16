"""Candidates from the expert-proposed structures (Frye-Jones et al., Planet. Sci. J. 2026, Fig. 10) for the meteorite stacks:
molecule 6 = meteorite2, molecule 13 = meteorite1 (same slices as their Fig. C4). R groups set to H. Transcribed by hand from the
drawings; see build_expert_check.png for a re-rendering. Each molecule: MMFF geometry (lowest of 10 conformers) in two
orientations (either face up) plus a flattened copy. Gasteiger charges are NOT written (scores are compared with the uncharged
polyhex runs)."""
import os, numpy as np
from rdkit import Chem
from rdkit.Chem import AllChem, Draw, rdMolDescriptors
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'library', 'expert')
FL = 'c6ccc7-c8ccccc8Cc7c6'                                          # 9H-fluoren-2-yl (attach at C2)
M6_CORE = 'C1C=CC2=C({PH})C3=CC({FL})=CC=C3C4=CC=CC1=C24'            # benzo-fused 1H-phenalene, phenyl + fluorenyl
BOT = '[*:1]c1c2cccc3C=CC4C({X})Cc(c4c23)c1'                         # dihydro-cyclopenta-phenalene with X on the 5-ring
MPH = '[*:1]c1cccc([*:2])c1'
PHEN = '{ME}c1cc2ccc([*:2])cc2c2ccccc12'                              # phenanthren-6-yl, 10-substituent
def zip_(*frags):
    m = Chem.MolFromSmiles('.'.join(frags))
    return Chem.molzip(m)
MOLS = {
 'm6': {
   'M6_expert':          M6_CORE.format(PH='c5ccccc5', FL=FL),
   'M6_no_phenyl':       M6_CORE.format(PH='[H]', FL=FL).replace('([H])', ''),
   'M6_no_fluorenyl':    M6_CORE.format(PH='c5ccccc5', FL='[H]').replace('([H])', ''),
   'M6_core_only':       M6_CORE.format(PH='[H]', FL='[H]').replace('([H])', ''),
   'M6_fluorenyl_to_biphenyl': M6_CORE.format(PH='c5ccccc5', FL='c6ccc(-c8ccccc8)cc6'),
 },
 'm13': {
   'M13_expert_CHO_CH3': (BOT.format(X='C=O'), MPH, PHEN.format(ME='C')),
   'M13_no_CHO':         (BOT.format(X='[H]').replace('([H])', ''), MPH, PHEN.format(ME='C')),
   'M13_COOH':           (BOT.format(X='C(=O)O'), MPH, PHEN.format(ME='C')),
   'M13_no_CH3':         (BOT.format(X='C=O'), MPH, PHEN.format(ME='')),
   'M13_bottom_half':    (BOT.format(X='C=O').replace('[*:1]', '[H]'),),
   'M13_top_half':       ('[H]c1cccc([*:2])c1', PHEN.format(ME='C')),
 },
}
EL = {1: 'H', 6: 'C', 7: 'N', 8: 'O'}
draw = []
for grp, d in MOLS.items():
    os.makedirs(os.path.join(OUT, grp), exist_ok=True)
    for name, s in d.items():
        m = zip_(*s) if isinstance(s, tuple) else Chem.MolFromSmiles(s)
        m = Chem.RemoveHs(m); Chem.SanitizeMol(m)
        smi = Chem.MolToSmiles(m); draw.append((m, f'{name} {rdMolDescriptors.CalcMolFormula(m)}'))
        mh = Chem.AddHs(m)
        cids = AllChem.EmbedMultipleConfs(mh, numConfs=10, randomSeed=7)
        res = AllChem.MMFFOptimizeMoleculeConfs(mh, maxIters=4000)
        best = int(np.argmin([e for (c, e) in res]))
        P = mh.GetConformer(cids[best]).GetPositions(); P -= P.mean(0)
        _, _, vt = np.linalg.svd(P, full_matrices=False); P = P @ vt.T
        sym = [EL[a.GetAtomicNum()] for a in mh.GetAtoms()]
        variants = {'up': P, 'down': P * np.array([1, -1, -1]), 'flat': P * np.array([1, 1, 0])}
        for v, Q in variants.items():
            with open(os.path.join(OUT, grp, f'{name}_{v}.xyz'), 'w') as f:
                f.write(f'{len(sym)}\n{name}_{v} {smi}\n' + '\n'.join(f'{e} {p[0]:.4f} {p[1]:.4f} {p[2]:.4f}' for e, p in zip(sym, Q)) + '\n')
        print(f'{grp:4s} {name:26s} {rdMolDescriptors.CalcMolFormula(m):12s} heavy z-extent {np.ptp(P[[i for i,e in enumerate(sym) if e!="H"],2]):.2f}  {smi}')
img = Draw.MolsToGridImage([m for m, _ in draw], molsPerRow=4, subImgSize=(420, 360), legends=[l for _, l in draw])
img.save(os.path.join(OUT, 'build_expert_check.png'))

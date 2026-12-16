#!/usr/bin/env python
"""Build a library of biaryl chains (aromatic units joined by single C-C bonds).

Run with /home/emilio/.conda/envs/omtra/bin/python.
Writes to /home/emilio/Documents/hackaton/afm14/library/biaryl/:
  bi_NNNN_up.xyz, bi_NNNN_flat.xyz, meta.json, check.png
"""
import itertools
import json
from pathlib import Path

import numpy as np
from rdkit import Chem, RDLogger
from rdkit.Chem import AllChem, Draw, rdMolDescriptors

RDLogger.DisableLog("rdApp.*")

OUT = Path("/home/emilio/Documents/hackaton/afm14/library/biaryl")
MIN_HEAVY, MAX_HEAVY = 24, 48
MAX_MOLS = 600
EMBED_SEED = 7

# Terminal units: one attachment point [*:1].
TERMINALS = {
    "phenyl": "[*:1]c1ccccc1",
    "1-naphthyl": "[*:1]c1cccc2ccccc12",
    "2-naphthyl": "[*:1]c1ccc2ccccc2c1",
    "3-phenanthryl": "[*:1]c1ccc2ccc3ccccc3c2c1",
    "2-phenanthryl": "[*:1]c1ccc2c(c1)ccc1ccccc12",
    "1-pyrenyl": "[*:1]c1ccc2ccc3cccc4ccc1c2c34",
    "2-fluorenyl": "[*:1]c1ccc2c(c1)Cc1ccccc12",
    "2-anthracenyl": "[*:1]c1ccc2cc3ccccc3cc2c1",
}

# Middle units: two attachment points [*:1] and [*:2] (all are symmetric, so
# the orientation in the chain does not matter).
MIDDLES = {
    "1,4-phenylene": "[*:1]c1ccc([*:2])cc1",
    "1,3-phenylene": "[*:1]c1cccc([*:2])c1",
    "2,6-naphthylene": "[*:1]c1ccc2cc([*:2])ccc2c1",
    "1,4-naphthylene": "[*:1]c1ccc([*:2])c2ccccc12",
    "2,7-naphthylene": "[*:1]c1ccc2ccc([*:2])cc2c1",
    "3,6-phenanthrylene": "[*:1]c1ccc2ccc3ccc([*:2])cc3c2c1",
    "2,7-phenanthrylene": "[*:1]c1ccc2c(c1)ccc1cc([*:2])ccc12",
    "2,7-fluorenylene": "[*:1]c1ccc2c(c1)Cc1cc([*:2])ccc12",
}


def _unit_mol(smiles):
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError(f"bad unit SMILES: {smiles}")
    return mol


def _relabel(unit, left_joint, right_joint=None):
    """Copy of unit with its dummy atoms mapped to unique joint numbers."""
    mol = Chem.Mol(unit)
    for atom in mol.GetAtoms():
        if atom.GetAtomicNum() != 0:
            continue
        old = atom.GetAtomMapNum()
        atom.SetAtomMapNum(left_joint if old == 1 else right_joint)
    return mol


def build_chain(names, units):
    """names: tuple of unit names (terminal, middle*, terminal)."""
    n = len(names)
    parts = []
    for i, name in enumerate(names):
        if i == 0:
            parts.append(_relabel(units[name], 1))
        elif i == n - 1:
            parts.append(_relabel(units[name], n - 1))
        else:
            parts.append(_relabel(units[name], i, i + 1))
    combined = parts[0]
    for p in parts[1:]:
        combined = Chem.CombineMols(combined, p)
    mol = Chem.molzip(combined)
    Chem.SanitizeMol(mol)
    return mol


def enumerate_chains():
    units = {}
    for name, smi in {**TERMINALS, **MIDDLES}.items():
        units[name] = _unit_mol(smi)
    term_names = list(TERMINALS)
    mid_names = list(MIDDLES)

    found = {}  # canonical smiles -> (mol, unit names)
    for n_mid in (0, 1, 2):
        for t1 in term_names:
            for mids in itertools.product(mid_names, repeat=n_mid):
                for t2 in term_names:
                    names = (t1, *mids, t2)
                    if names > names[::-1]:  # reversed chain is the same molecule
                        continue
                    mol = build_chain(names, units)
                    nh = mol.GetNumHeavyAtoms()
                    if nh < MIN_HEAVY or nh > MAX_HEAVY:
                        continue
                    smi = Chem.MolToSmiles(mol)
                    if smi not in found:
                        found[smi] = (mol, list(names))
    return found


def embed(mol):
    mh = Chem.AddHs(mol)
    cid = AllChem.EmbedMolecule(mh, randomSeed=EMBED_SEED)
    if cid < 0:
        cid = AllChem.EmbedMolecule(mh, randomSeed=EMBED_SEED, useRandomCoords=True)
    if cid < 0:
        return None
    if AllChem.MMFFHasAllMoleculeParams(mh):
        AllChem.MMFFOptimizeMolecule(mh, maxIters=5000)
    else:
        AllChem.UFFOptimizeMolecule(mh, maxIters=5000)
    return mh


def plane_coords(mh):
    """Coordinates centred, best-fit plane in xy (SVD), right-handed."""
    xyz = mh.GetConformer().GetPositions()
    xyz = xyz - xyz.mean(axis=0)
    _, _, vt = np.linalg.svd(xyz, full_matrices=False)
    if np.linalg.det(vt) < 0:
        vt[2] = -vt[2]
    return xyz @ vt.T


def write_xyz(path, symbols, coords, comment):
    lines = [str(len(symbols)), comment]
    for s, (x, y, z) in zip(symbols, coords):
        lines.append(f"{s} {x:.4f} {y:.4f} {z:.4f}")
    path.write_text("\n".join(lines) + "\n")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    found = enumerate_chains()
    ordered = sorted(found.items(), key=lambda kv: (kv[1][0].GetNumHeavyAtoms(), kv[0]))
    ordered = ordered[:MAX_MOLS]

    meta = {}
    drawn_mols, drawn_names = [], []
    for idx, (smi, (mol, unit_names)) in enumerate(ordered):
        name = f"bi_{idx:04d}"
        mh = embed(mol)
        if mh is None:
            print(f"embedding failed, skipping {name} {smi}")
            continue
        coords = plane_coords(mh)
        symbols = [a.GetSymbol() for a in mh.GetAtoms()]
        comment = f"{name} {smi}"
        write_xyz(OUT / f"{name}_up.xyz", symbols, coords, comment)
        flat = coords.copy()
        flat[:, 2] = 0.0
        write_xyz(OUT / f"{name}_flat.xyz", symbols, flat, comment)
        meta[name] = {
            "smiles": smi,
            "formula": rdMolDescriptors.CalcMolFormula(mol),
            "n_heavy": mol.GetNumHeavyAtoms(),
            "units": unit_names,
        }
        if len(drawn_mols) < 24:
            drawn_mols.append(mol)
            drawn_names.append(name)

    (OUT / "meta.json").write_text(json.dumps(meta, indent=1))
    img = Draw.MolsToGridImage(
        drawn_mols, molsPerRow=6, subImgSize=(300, 300), legends=drawn_names
    )
    img.save(str(OUT / "check.png"))
    print(f"enumerated {len(found)} unique molecules; wrote {len(meta)} to {OUT}")


if __name__ == "__main__":
    main()

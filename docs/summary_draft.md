# Challenge 1.4: Molecular structure from NC-AFM, a calibrated analysis-by-synthesis workflow

Team 6 (Emilio Alonso Venegas Hernandez), INM Saarbrücken site. Code: github.com/EmilioVenegas/afm-structure-hackathon · full walkthrough with figures: docs/approach.html

## Problem
From stacks of non-contact AFM (CO tip) frequency-shift images, determine which atoms are present and how they connect, with particular attention to side groups that stick out of the aromatic plane, and give a statistical confidence. The inputs are PNG/JPEG exports with no pixel size, no slice spacing, burned-in labels and scan streaks.

## What we tried first
A pretrained Graph-AFM network, and our fine-tuned version, matched real PTCDA no better than random atom placements (heavy-atom recall 0.27 to 0.37 against 0.19 to 0.24 for random). We took this as a simulation-to-real gap and dropped the learned route.

## Workflow: simulate every candidate, compare with the real stack
1. **Candidates** are valid molecules built with RDKit: 1,044 distinct fused-hexagon frameworks (3 to 8 rings), 600 chains of aromatic units joined by single bonds, side-group variants of a framework (below), and molecules with an exact measured formula.
2. **Simulate** each candidate with PPAFM (CO tip) at several tip heights.
3. **Compare** with the real slices after the same high-pass filter, with label masking and zero-padded correlation, searching pixel size, rotation, mirror and shift. Score = mean best correlation over the real slices.
4. **Report** the top candidate, its **margin** over the next distinct molecule and a z-score, and **accept only if margin ≥ 0.07 and z ≥ 4**.

## Validation on known molecules
PTCDA and H2Pc each rank first of 252 candidates (margins +0.057 and +0.125), with the right pixel size. TOAT_exp, scored blind, picked the six-ring triangular framework (margin +0.113, z 5.7); we later identified the sample as TOAT (Kurki et al., ACS Nano 2024), whose framework is exactly that triangle. With the framework fixed, the true N/C=O chemistry ranks first among 11 variants but only by +0.02, so heteroatoms are not identified. On TOAT-Cl-2Br the method finds heavy atoms at all three corners but cannot tell Cl from Br.

## Calibration: how often is an accepted answer wrong?
| Test (simulated stacks) | Truth present: accepted | Truth absent: wrongly accepted |
|---|---|---|
| Clean, 12 + 12 trials | 8 / 12 | 0 / 12 |
| Hard mode, 20 + 20 trials | 0 / 20 (truth ranked 1st in 15) | 1 / 20 |

Hard mode uses a perturbed simulator that the library does not share (tip charge and stiffness, 2 to 5° tilt, extra blur, labels), and its truth-absent molecules carry charges and heteroatoms. In total the rule accepted **1 wrong answer in 32** truth-absent trials, and it never accepted a true answer under perturbed physics. It is conservative but not fail-safe. The one wrong accept (a fluorinated aromatic matched to a six-ring framework, margin 0.091) would have been rejected by a 0.10 margin, but that number was chosen after seeing the result.

## Out-of-plane side groups
A generator attaches CH3, C2H5, OH, OCH3, CHO, NH2, Cl, Br, or a ring nitrogen at every distinct edge position of a framework, with force-field geometry and groups on the tip side (ethyl and methoxy both upright and flat). We calibrated it on simulations, 16 trials with a group and 16 without, clean and in hard mode:

| | Right group and site | Wrong groups on a bare framework gain at most |
|---|---|---|
| Clean | 16 / 16 | +0.004 |
| Hard mode | 8 / 16 (site right in 13) | +0.089 |

So we call a side group present only if it raises the score by more than 0.09. In hard mode, 8 of 16 true groups clear that, all at the right site, 5 of 8 with the right type (Cl is called Br). Groups that change the image little (ring N, OH, NH2, single methyl) do not clear it.

## Results on the unknown samples
| Sample | Result | Margin / z | Decision |
|---|---|---|---|
| TOAT_exp | six-ring triangular framework (= TOAT) | +0.113 / 5.7 | accept framework |
| TS270 (CPT mixture) | 7-ring C26H14 framework, no side group | +0.102 / 4.9 | accept |
| TS267 (CPT mixture) | same C26H14 framework | +0.089 / 4.9 | accept (would fail a 0.10 margin) |
| TS332 (CPT mixture) | side group with atoms above the plane (gain +0.32 to +0.36) | framework +0.005 | group present; type, site, framework open |
| TS280, TS306, TS518 | best frameworks | +0.068 / +0.010 / +0.018 | abstain |
| meteorite1, meteorite2 | best of 2,323 candidates at the true pixel size | +0.003 / +0.002 | abstain |
| meteorite1 | best of 2,610 molecules with the measured formula C37H26O | +0.037 / 5.0 | abstain |

The CPT folder is the Auto-HR-AFM dataset (Arias, Zhang, Zahl, Hollen, J. Phys. Chem. A 2023): molecules from petroleum-based mixtures with no known answers; the annotated single rings gave the pixel size (about 0.13 Å/px). TS270 and TS267 are separate molecules that independently give the same framework, and their best pixel size stays inside a widened search range. The meteorite folders are molecules 13 and 6 of Frye-Jones et al. (Planet. Sci. J. 2026); the raw files in their deposit gave the true pixel size, and at that size no candidate family, including flattened versions of the authors' proposals, is singled out.

## What did not help
- Free mutation search: it found an invented molecule scoring above the true PTCDA (0.648 against 0.596), so candidates must come from chemistry rules, not free editing.
- Forcing the matched simulated heights to follow the real stack order: no change on PTCDA, H2Pc or TOAT.
- Fitting tip stiffness, tip charge, amplitude or blur on one known molecule: never improved the other two (changes +0.004 to −0.060).

## Limits and next steps
The library is neutral and flat (chains flattened by a heuristic, no surface relaxation), heteroatoms and halogen type are not resolved, tunnelling-current maps were not used, and the calibration counts are small. The natural next step is a learned proposer (image in, candidate structures out) feeding this same scorer and acceptance rule, so that molecules outside any fixed list can be reached while the confidence statement stays calibrated.

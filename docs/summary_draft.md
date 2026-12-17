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

## Proposed structures, with confidence
Every sample gets a proposal. P(correct) is a logistic fit of "top candidate correct" against margin over all 64 calibration trials (half with the truth absent, so it assumes even odds that the answer is in the candidate list; observed: 6/32 correct below margin 0.02, 8/9 above 0.08).

| Sample | Proposed structure | Margin | P(correct) | Rule |
|---|---|---|---|---|
| TOAT_exp | six-ring triangular framework C22H12 (= TOAT); chemistry N centre + 3 C=O first among 11 variants | +0.113 (chemistry +0.026) | 0.95 (chemistry 0.34, indicative) | accept framework |
| TS270 (CPT mixture) | 7-ring C26H14, no side group (P(group) 0.14) | +0.102 | 0.93 | accept |
| TS267 (CPT mixture) | same C26H14 | +0.089 | 0.88 | accept |
| TS280 (CPT) | 6-ring C24H14 | +0.068 | 0.76 | low confidence |
| TS518, TS306 (CPT) | C22H12, C30H14 frameworks | +0.018, +0.010 | 0.28, 0.21 | low confidence |
| TS332 (CPT) | C34H20 framework **plus a side group with atoms above the ring plane** (gain +0.34, P(group) > 0.99; methoxy or ethyl, site unresolved) | +0.005 | 0.18 (framework) | group present |
| meteorite0 | ring chain C27H18 | +0.017 | 0.27 | low confidence |
| meteorite1 | C37H26O ring chain with CHO and two methyls (matches the measured formula) | +0.037 | 0.46 | low confidence |
| meteorite2 | ring chain C30H20 | +0.002 | 0.16 | low confidence |

For the meteorites the true molecules are probably not in our candidate set, so their real probability is lower than shown. Drawings and the second and third candidates are in docs/approach.html §7.9 and results/proposals.json.

The CPT folder is the Auto-HR-AFM dataset (Arias, Zhang, Zahl, Hollen, J. Phys. Chem. A 2023): molecules from petroleum-based mixtures with no known answers; the annotated single rings gave the pixel size (about 0.13 Å/px). TS270 and TS267 are separate molecules that independently give the same framework, and their best pixel size stays inside a widened search range. The meteorite folders are molecules 13 and 6 of Frye-Jones et al. (Planet. Sci. J. 2026); the raw files in their deposit gave the true pixel size, and at that size no candidate family, including flattened versions of the authors' proposals, is singled out.

## What did not help
- Free mutation search: it found an invented molecule scoring above the true PTCDA (0.648 against 0.596), so candidates must come from chemistry rules, not free editing.
- Forcing the matched simulated heights to follow the real stack order: no change on PTCDA, H2Pc or TOAT.
- Fitting tip stiffness, tip charge, amplitude or blur on one known molecule: never improved the other two (changes +0.004 to −0.060).

## Limits and next steps
The library is neutral and flat (chains flattened by a heuristic, no surface relaxation), heteroatoms and halogen type are not resolved, tunnelling-current maps were not used, and the calibration counts are small. The natural next step is a learned proposer (image in, candidate structures out) feeding this same scorer and acceptance rule, so that molecules outside any fixed list can be reached while the confidence statement stays calibrated.

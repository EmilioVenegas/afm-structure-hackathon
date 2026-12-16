# Challenge 1.4: Molecular structure from NC-AFM, a calibrated analysis-by-synthesis workflow

Team 6 (Emilio Alonso Venegas Hernandez), INM Saarbrücken site. Code: github.com/EmilioVenegas/afm-structure-hackathon. DRAFT: items marked [PENDING] depend on the hard-mode calibration that was still running when this was written.

## Problem
From stacks of non-contact AFM (CO tip, ~5 K) frequency-shift images of single molecules, determine which atoms are present and how they connect, with a statistical confidence. The inputs are PNG/JPEG exports with no pixel size, no slice spacing, burned-in height labels, scan streaks, and folders that mix scan windows. For the meteorite samples there is no ground truth.

## What we tried first, and why it was dropped
We fine-tuned the pretrained Graph-AFM network on freshly simulated PPAFM images with artifact augmentation. On real PTCDA it matched the known structure no better than random atom placements (random: 0.19 to 0.24 mean heavy-atom recall, best of 150 trials 0.40; pretrained 0.37; fine-tuned 0.27 to 0.37). Because dozens of atoms sit 1.4 Å apart, a random guess matches many atoms by luck, so a chance baseline was essential. We concluded the simulated-versus-real contrast gap, not network size, was the problem, and changed approach.

## Approach: simulate every candidate, compare to the real stack
1. **Candidates:** 1,101 closed-shell polyhex PAHs (3 to 8 fused hexagons, ideal geometry), of which 1,044 are distinct molecules (57 entries were duplicates, found when scores tied exactly).
2. **Simulate** each candidate with PPAFM (CO tip), two tip heights in the first pass and five in the refinement.
3. **Compare** with the real slices after high-pass filtering, burned-in label masking, zero-padded linear correlation (no wrap-around), searching pixel size (0.07 to 0.20 Å/px), rotation, mirror and translation. Score = mean best correlation over the real slices.
4. **Rank** all candidates, refine the top 40, and report the **margin** to the next distinct molecule and a z-score.
5. **Abstain** unless margin ≥ 0.07 and z ≥ 4 (rule calibrated below).

## Validation on molecules with known structure
PTCDA (charges removed from the reference to match the uncharged candidates) and H2Pc (restricted to its single-orientation 136×139 frames, because that folder mixes scan windows and orientations) were each ranked first among 252 candidates (250 random distinct polyhexes, mostly 8-ring, plus both references), with margins +0.057 and +0.125. The correct pixel size was found (0.125 and 0.14 Å/px). An ablation of five scorer variants kept the true molecule first in all ten runs; label masking and linear correlation were kept as correctness fixes, and a shared-shift variant helped PTCDA but hurt H2Pc, so it was not adopted. Restricting H2Pc to one scan size raised its margin from +0.069 to +0.125.

## Calibration: what a wrong answer looks like
Simulated stacks with scan artifacts, random pose and a continuous pixel size (12 trials with the truth in the library, 12 with it removed):

| | margin | z |
|---|---|---|
| truth in library | 0.045 to 0.179 | 3.5 to 5.6 |
| truth removed (best wrong hit) | 0.001 to 0.067 | 2.7 to 3.8 |

The truth was ranked first in all 12 trials (pixel size within 0.01 Å/px). The ranges overlap, so the rule accepts 8 of 12 true and 0 of 12 wrong molecules. A harder run with perturbed physics (tip stiffness, tilt, blur, coloured labels) and out-of-library truths with partial charges: [PENDING].

## Results on the unknown samples
| Sample | Top hit | Margin / z | Decision |
|---|---|---|---|
| TOAT_exp | 6-ring triangular cluster (triangulene skeleton) | +0.113 / 5.7 | accept the skeleton |
| meteorite1 | 4-ring PAH | +0.015 / 5.2 | abstain |
| meteorite2 | 3-ring PAH | +0.004 / 3.3 | abstain |
| meteorite0 | no consistent frame size | n/a | no result |

TOAT_exp's skeleton agrees with the picture (outline and six ring centres). We do **not** claim which ring atoms are carbon, nitrogen or oxygen, and we did not run `TOAT-Cl-2Br`.

## What did not work (and is reported anyway)
- End-to-end network: at chance level (above).
- Free mutation search (adding rings, N/O and COOH/OH groups): after 300 steps it reached a higher score (0.648) than the true PTCDA (0.596) with an invented 5-ring molecule, so a freely searchable space overfits the picture.
- An independent pixel-size estimate from ring-centre spacing: it returned 0.076 to 0.083 Å/px for PTCDA (true 0.125), so it is not usable as a cross-check.
- H2Pc reference geometry: three attempts (RDKit, xTB twice, PubChem) did not give a planar structure free of strained bonds; H2Pc is a weaker check than PTCDA.

## Limitations
The list lacks side groups, heteroatoms in rings, and 5- or 7-membered rings, and the meteorite molecules look like long ladders outside it, so abstaining is the right answer there, not a result. Calibration rests on 12 trials per group (zero false accepts means a rate below roughly 20 to 25 percent), on a simulator that is also used by the candidates, and on two real known molecules. Scores are comparable within a sample, not across samples.

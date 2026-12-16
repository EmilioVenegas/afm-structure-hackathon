# Challenge 1.4: Molecular structure from NC-AFM, a calibrated analysis-by-synthesis workflow

Team 6 (Emilio Alonso Venegas Hernandez), INM Saarbrücken site. Code: github.com/EmilioVenegas/afm-structure-hackathon · full walkthrough with figures: docs/approach.html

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

The truth was ranked first in all 12 trials (pixel size within 0.01 Å/px). The ranges overlap, so the rule accepts 8 of 12 true and 0 of 12 wrong molecules. A harder run with perturbed physics (tip stiffness, 2-5 degree molecular tilt, extra blur, coloured labels) and out-of-library truths carrying partial charges was still running at the time of writing; its first 3 in-library trials recovered the true molecule at rank 1 every time, but with margins of 0.026 to 0.046, below the acceptance threshold. Under realistic perturbation the rule is therefore likely to be conservative: it should keep rejecting wrong answers but will accept fewer correct ones.

## Results on the unknown samples
| Sample | Top hit | Margin / z | Decision |
|---|---|---|---|
| TOAT_exp | 6-ring triangular cluster (triangulene skeleton) | +0.113 / 5.7 | accept the skeleton |
| meteorite1 | none at the true pixel size | +0.003 / 2.6 | abstain |
| meteorite2 | none at the true pixel size | +0.002 / 2.9 | abstain |
| meteorite0 | no consistent frame size | n/a | no result |

### The samples turned out to be identifiable afterwards
**TOAT_exp is a known molecule**: TOAT, 1,5,9-trioxo-13-azatriangulene (Kurki et al., ACS Nano 2024). Its framework is exactly the 6-ring triangle the pipeline picked blind out of 1,044 candidates, so the skeleton call was correct and TOAT_exp becomes a third validation molecule.

Given the known answer, we built 11 candidates on that framework varying only the chemistry. The true molecule (N centre, three C=O bridges) ranked first both with and without partial charges (0.805 / 0.855), ahead of an NH variant (0.783 / 0.829) and plain triangulene (0.766 / 0.787). The margin, +0.02, is below our acceptance threshold and within the range wrong answers reached in calibration, so this is a consistency check rather than a heteroatom identification. On `TOAT-Cl-2Br` the method clearly detects heavy substituents at all three corners (0.75 to 0.82, against 0.45 to 0.51 with none) but cannot tell chlorine from bromine (the truth is second by 0.004).

**The meteorite folders are figures from the paper the organisers link** (Frye-Jones et al., Planet. Sci. J. 7, 213, 2026): meteorite0, 2 and 1 are their molecules 5, 6 and 13. The structures they propose are ring systems joined by single bonds with five-membered rings and R groups, which no fused-hexagon library can contain, so our abstention was the correct output. We transcribed their proposals for molecules 6 and 13 and scored them: the result is inconclusive (every winner chose the smallest searched pixel size, at which the molecule is far smaller than the proposal, and truncated variants outscored the full structures), so we do not claim support for them.

### Raw data: the true scale, and why the meteorite abstention holds
The paper's Zenodo deposit includes the raw microscope files. They give the true pixel size of the meteorite scans, about 0.136 Å/px, roughly twice what our search had picked for meteorite1 (0.09) and meteorite2 (0.07). At the true scale both meteorite matches collapse: first-pass margins of +0.000 to +0.001 and z around 3, squarely in the wrong-answer regime, with lower scores than at the wrong scale. We then rebuilt label-free stacks from the raw Δf arrays and scored them against 2,323 candidates, adding 600 chains of aromatic units joined by single bonds (the structure type the authors propose) in surface-flattened geometries. The top molecules were still separated by only 0.001 to 0.006, fused rings and ring chains scored alike, and the authors' proposals scored below both. The data do not single out a structure for these molecules from any family we tried, so abstaining is the supported answer. The deposit's negative-ion formula list contains C37H25O, consistent with the proposed molecule 13 (C37H26O) as [M−H]−; hydrocarbons cannot be checked this way because they barely ionise in that mode.

## What did not work (and is reported anyway)
- End-to-end network: at chance level (above).
- Free mutation search (adding rings, N/O and COOH/OH groups): after 300 steps it reached a higher score (0.648) than the true PTCDA (0.596) with an invented 5-ring molecule, so a freely searchable space overfits the picture.
- An independent pixel-size estimate from ring-centre spacing: it returned 0.076 to 0.083 Å/px for PTCDA (true 0.125), so it is not usable as a cross-check.
- Scoring the published proposed structures for two meteorite molecules: inconclusive (above).
- H2Pc reference geometry: three attempts (RDKit, xTB twice, PubChem) did not give a planar structure free of strained bonds; H2Pc is a weaker check than PTCDA.

## Limitations
The list lacks side groups, heteroatoms in rings, and 5- or 7-membered rings, and the meteorite molecules look like long ladders outside it, so abstaining is the right answer there, not a result. Calibration rests on 12 trials per group (zero false accepts means a rate below roughly 20 to 25 percent), on a simulator that is also used by the candidates, and on two real known molecules. Scores are comparable within a sample, not across samples.

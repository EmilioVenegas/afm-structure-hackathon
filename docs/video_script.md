# 2-minute video script, challenge 1.4

Timings are for a spoken read at a normal pace (about 150 words/min, roughly 300 words total). Show the matching part of `docs/approach.html` while speaking.

---

**0:00–0:15: The problem** *(section 1 images, then the CPT montage or `real_samples.png`)*

"An atomic force microscope with a CO molecule on its tip images one molecule at a time, at several heights. The task: work out the atoms and how they connect, including side groups that stick out of the plane, and say how sure we are."

**0:15–0:30: What failed** *(section 6, chance-baseline table)*

"A neural network trained on simulated images did no better on real PTCDA than random atom placements. So we changed approach."

**0:30–0:50: The method** *(section 3 pipeline diagram, then the PTCDA match)*

"Going from a molecule to its image is physics we can compute. So we simulate every candidate molecule with PPAFM and rank them by how well they match the real stack, over scale, rotation, mirror and shift. Candidates come from chemistry rules: ring frameworks, ring chains, and side-group variants."

**0:50–1:15: Confidence** *(section 7.2 tables)*

"PTCDA and phthalocyanine come back first. Then we calibrated on simulated stacks, with the true molecule present and with it removed, including a hard mode with perturbed tip physics. The rule accepts an answer only with a margin of at least 0.07. Over 32 trials without the truth it accepted one wrong answer, so it is conservative but not perfect, and we say so."

**1:15–1:40: Side groups** *(section 7.7 tables)*

"For side groups, we attach methyl, ethyl, hydroxyl, methoxy, aldehyde, amine, chlorine, bromine or ring nitrogen at every edge position. In simulation the scorer finds the right group and site; under perturbed physics we only call a group present if it raises the score by more than 0.09. On a real mixture molecule, TS332, a raised side group lifts the score by over 0.3: the group is clearly there, its exact type is not resolved."

**1:40–2:00: The unknowns** *(section 7.4 TOAT figure, then the meteorite table)*

"Blind, it picked a six-ring triangle for TOAT_exp, which turned out to be the published molecule TOAT. Two mixture molecules get the same seven-ring framework. The meteorite molecules are not singled out by any candidate, even with their measured formula, so the supported answer there is to abstain."

---

## Recording notes
- Screen-record `docs/approach.html` and scroll to the sections named above.
- Required on screen at some point: Team 6, Emilio Alonso Venegas Hernandez, challenge 1.4, and the repo URL.
- To cut time, drop the second sentence of the 1:40 block.

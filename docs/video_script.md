# 2-minute video script, challenge 1.4

Timings are for a spoken read at a normal pace (about 150 words/min, roughly 290 words total). Visuals are files already in `docs/img/`.

---

**0:00–0:15 — The problem** *(show `real_ptcda_slices.png`, then `real_samples.png`)*

"An atomic force microscope with a single CO molecule on its tip photographs one molecule at a time, at several tip heights. The challenge: from those pictures, work out the molecule. Our inputs are PNG exports with no pixel size, burned-in labels and scan streaks, and for the meteorite samples nobody knows the answer."

**0:15–0:35 — What failed, and why we measured it** *(show the chance-baseline table)*

"We started with the obvious approach, a neural network that reads the image and outputs atoms. We fine-tuned Graph-AFM on simulated images. Then we scored random atom placements the same way, and the network didn't clearly beat them. That chance baseline is why we changed approach instead of reporting a number that looked plausible."

**0:35–1:00 — The method** *(show the pipeline diagram, then `match_ptcda.png`)*

"Going from a molecule to its picture is physics we can compute. So we turned the problem around: simulate every candidate with PPAFM, and see which simulation matches the real stack, searching over pixel size, rotation, mirror and shift. We rank 1,044 candidate molecules and report the margin to the runner-up."

**1:00–1:25 — Does it work** *(show the ablation and calibration tables, then the 2D calibration plot)*

"PTCDA and phthalocyanine both come back first, with the correct pixel size found unaided. But a ranking always returns something, so we calibrated: simulated stacks with the true molecule present, and with it removed. That gives the margin a wrong answer reaches, and an acceptance rule. We abstain below it."

**1:25–1:50 — The unknowns** *(show `toat_top1.png`, then `met2_top1.png`)*

"On the unknown samples it accepted one and abstained on three. The accepted one was a six-ring triangle, and we later found the sample is TOAT, a published molecule with exactly that framework. The skeleton call was right, blind. With the answer known we could test the chemistry too: the true heteroatom pattern ranks first, but by a margin too small to claim it."

**1:50–2:00 — The abstentions** *(show the Figure 10 crop of the proposed structures)*

"The meteorite samples are from the paper the organisers linked, whose raw files give the true pixel size. At that scale every candidate, including the authors' own proposals and 600 ring chains we added, scores in the wrong-answer range. Abstaining is the supported answer. Honest limits, calibrated."

---

## Recording notes
- Screen-record the page `docs/approach.html` and scroll between the figures; everything needed is there.
- Required on screen at some point: team name and member (Team 6, Emilio Alonso Venegas Hernandez), the challenge number (1.4), and the repo URL.
- If you prefer to cut 20 seconds, drop the halogen detail at 1:25–1:50 and keep the TOAT skeleton point.

# CLI demo video script, challenge 1.4

78 seconds, silent video `video/demo_silent.mp4` (timestamps and shots in `video/timeline.md`). About 190 words at a normal pace. Record narration to these timestamps.

---

**0:00–0:04: Intro** *(title card)*

"Challenge 1.4: finding a molecule's structure from its AFM image. One command does it."

**0:04–0:24: The command** *(terminal: identify.py run)*

"We point the program at a folder of AFM images. It simulates all 1,101 candidate molecules with PPAFM and compares every simulation with the real image, over scale, rotation, mirror and shift. This is the real run, sped up: about eighteen minutes on a laptop GPU."

**0:24–0:34: The match** *(real, simulated, overlay)*

"Real image on the left, the simulation of the winning molecule in the middle, and the overlay on the right. The ring pattern lines up."

**0:34–0:46: The result** *(structure, probability, ACCEPT)*

"The answer is a seven-ring molecule, C26H14, with a calibrated 93 percent chance of being right. The program accepts an answer only when its lead over the runner-up is at least 0.07. Here it is 0.10."

**0:46–1:02: Side groups** *(TS332, bare vs with group)*

"A second sample, TS332, has a bright spot that the bare ring framework cannot explain. Add a side group raised above the plane and the match jumps from 0.42 to 0.76."

**1:02–1:12: The verdict on the group** *(bar chart)*

"That gain is far above the 0.09 needed to call a side group present, so the program reports one. It cannot yet say which group it is."

**1:12–1:18: Outro** *(end card)*

"Team 6, challenge 1.4. Everything is in the repository, behind one command."

---

## Recording notes
- Required on screen at some point: Team 6, Emilio Alonso Venegas Hernandez, challenge 1.4, and the repo URL (end card).
- The 0.42 and 0.76 scores and the 93 percent come from the real runs of `identify.py` on TS332 and TS270.

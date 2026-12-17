# Challenge 1.4: molecular structure from NC-AFM images

A calibrated analysis-by-synthesis workflow: simulate every candidate molecule with PPAFM, compare with the real slice stack,
rank, and abstain unless the margin and z-score pass a rule calibrated on simulated stacks. Full walkthrough with figures:
[`docs/approach.html`](docs/approach.html). One-page summary draft: [`docs/summary_draft.md`](docs/summary_draft.md).

## Results in one table
| Sample | Top hit | Margin / z | Decision |
|---|---|---|---|
| PTCDA (known; uncharged reference) | PTCDA, rank 1 of 252 | +0.057 / 6.0 | recovered; scale 0.125 Å/px found |
| H2Pc (known; 136×139 frames) | H2Pc, rank 1 of 252 | +0.125 / 6.9 | recovered; scale 0.14 Å/px found |
| TOAT_exp (later identified as TOAT) | 6-ring triangle = TOAT's framework | +0.113 / 5.7 | skeleton correct; heteroatoms first but by +0.02 |
| meteorite1, meteorite2 (paper molecules 13, 6) | none at the true pixel size (raw files) | +0.003, +0.002 | abstain |
| meteorite0 | no consistent frame size | n/a | no result |
| meteorite1 with its measured formula C37H26O | best of 2,610 generated molecules | +0.037 / 5.0 | abstain |
| TS270, TS267 (CPT pitch mixture) | same 7-ring C26H14 framework | +0.102, +0.089 / 4.9 | accept |
| TS332 (CPT pitch mixture) | side group above the ring plane, score gain +0.32 to +0.36 | framework +0.005 | group present; type, site, framework open |
| TS280, TS306, TS518 (CPT) | best frameworks | +0.068, +0.010, +0.018 | abstain |

Calibration: the rule accepted 8/12 true and 0/12 wrong answers on clean simulations, and 0/20 true and 1/20 wrong answers
with a perturbed simulator (1 wrong accept in 32 truth-absent trials overall). Side groups: 16/16 right group and site on clean
simulations; with perturbed physics a wrong group gains up to +0.089, so a group is called present only above +0.09.
Summaries are in `results/`. Every sample also gets a proposed structure with an estimated probability of being right
(logistic fit of top-1 correctness against margin over the 64 calibration trials): `results/proposals.json`, written by
`afm14/proposals.py`, and section 7.9 of the page.

The earlier end-to-end network (Graph-AFM, fine-tuned) scored at chance on real PTCDA and was dropped. Free mutation search
overfit (reached a higher score than the true PTCDA with an invented molecule). See the page for these and the other limits.

## Layout
- `afm14/candidates.py` builds the polyhex candidate list; `afm14/dedup_library.py` finds duplicate molecules.
- `afm14/rank_candidates.py` is the scorer and two-pass ranking (config C = label masking + zero-padded linear correlation).
- `afm14/sim_recovery.py` and `afm14/hard_recovery.py` run the calibration trials (`select_ood.py` picks out-of-library truths).
- `afm14/run_ablation*.sh`, `summarize_ablation.py`, `run_unknowns.sh` reproduce the tables; `make_overlay.py` makes the figures.
- `afm14/rawdata.py` builds label-free stacks from the paper's raw NetCDF scans; `formula_filter.py`, `footprint.py`, `build_biaryl.py`, `build_toat.py`, `build_expert.py`, `analyze_runs.py` are the later candidate tools and summary.
- `afm14/cpt_prep.py`, `run_pitch.sh`, `pitch_eval.py`: pitch-mixture stacks, framework and side-group ranking, summary.
- `afm14/sidegroups.py` (side-group variants, RDKit + MMFF) and `sg_recovery.py <n> group|null [seed] [hard]` (side-group calibration).
- `afm14/formula_iso.py`: candidates with an exact formula; `tipfit.sh` + `tipfit_eval.py`: tip-setting scan.
- `afm14/cluster/`: Colab scripts (`colab_prep.sh`, runners, check) used for the hard-mode calibrations; the HTCondor scripts were unused (SSH blocked).
- `afm14/evalgraph.py`, `finetune.py`, `realdata.py`, `mutate_search.py`, `abs_test.py`, `ringspacing.py`: the failed or superseded attempts, kept for the record.
- `patches/` fixes to Graph-AFM (CPU peak finding); `colab_setup.sh` sets up Colab.
- `afm14/identify.py` (one-command CLI: folder of slices to ranked structure, calibrated confidence, side-group check, `report.html`), `report_utils.py` (shared confidence models and RDKit helpers, also used by `proposals.py`), `sidebyside.py` (real slices next to the simulated slices of a candidate); `video/` holds the silent CLI demo video (`demo_silent.mp4`, built by `make_video.py` + `make_figures.py`, shots in `timeline.md`, real run log in `events_TS270.jsonl`).

## Reproduce (Linux, NVIDIA GPU with OpenCL, about 8 GB)
```bash
# layout expected by the scripts: <root>/{afm14, Graph-AFM, hrafm}
git clone https://github.com/SINGROUP/Graph-AFM && cd Graph-AFM && git clone https://github.com/ProkopHapala/ProbeParticleModel
cd ProbeParticleModel && git checkout 99c152328808989f7a1f6206159b0d28cb03c17a && cd ..
git apply ../afm-structure-hackathon/patches/graph_afm_cpu_peaks.patch && bash build.sh
# Python 3.11 venv with numpy 1.23.5, torch, scipy, scikit-image, pyopencl, matplotlib; unzip the organisers' HRAFM data to <root>/hrafm
cd ../afm14 && python candidates.py 8 && python dedup_library.py
python rank_candidates.py TOAT_exp "library/polyhex/*.xyz" runs/final_TOAT_exp.json --cfg old --mask 1 --linear 1 --scales 0.07,0.09,0.11,0.13,0.16,0.20
python sim_recovery.py 12 250            # truth present;  add `leave_out` for the wrong-answer distribution
# hard mode needs runs/planar_cache.json (written by the first `python finetune.py` run, or recompute z-extents of Molecules/train/*.xyz)
python select_ood.py && python hard_recovery.py gen 20 20 250   # select_ood.py needs RDKit
for t in $(seq 0 39); do python hard_recovery.py score $t; done && python hard_recovery.py collect
python cpt_prep.py && ./run_pitch.sh && python3 pitch_eval.py   # pitch mixture + side groups (RDKit python in sg_recovery: RDKIT_PY)
~/.conda/envs/omtra/bin/python identify.py cpt_CPT_TS270 --sidegroups   # one command: proposal + confidence + side-group check -> runs/identify/cpt_CPT_TS270/report.html (RDKit python; calls the scorer venv, override with SCORER_PY)
~/.conda/envs/omtra/bin/python identify.py raw_meteorite2 --library all --scales 0.1364   # meteorite stack: honest low-confidence answer -> results/report_meteorite2.html
~/.conda/envs/omtra/bin/python identify.py TOAT_exp   # accepted answer (margin +0.113, P(correct) 0.95) -> results/report_TOAT_exp.html
```
The organisers' image data and the Graph-AFM molecule database (133 MB, downloaded by `colab_setup.sh`) are not in this repo.
The Colab recipe for the abandoned fine-tune is in `colab_setup.sh`.

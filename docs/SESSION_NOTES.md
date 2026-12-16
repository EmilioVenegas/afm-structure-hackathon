# Session notes (handoff), 16 Dec 2026

## Deadline and deliverables
- Submission: Fri 18 Dec 05:59 CET (= Thu 23:59 EST). Video (~2 min), 1–2 page summary (Google Doc), code link, team names. Miro team card.
- Drafts: `docs/summary_draft.md`, `docs/video_script.md`, `docs/approach.html` (main walkthrough). Repo: github.com/EmilioVenegas/afm-structure-hackathon.
- User-only: paste summary into Google Doc, record video, Miro card.

## Layout (local)
- `~/Documents/hackaton/afm14` = working code (copy into `repo/afm14` before committing). `Graph-AFM/` (patched, venv at `Graph-AFM/.venv`, Python 3.11, numpy 1.23.5, netCDF4 installed via `uv pip`). `hrafm/` = data. RDKit env: `~/.conda/envs/omtra/bin/python`. xTB: `~/.conda/envs/xtb/bin/xtb`.
- Scorer: `afm14/rank_candidates.py`. Production config C = `--cfg old --mask 1 --linear 1`. Options: `--size WxH` (one scan window), `--scales`, `--list`, `--truth`, `--order mono` (new, untested at time of writing).
- `analyze_runs.py runs/x.json` summarises with conformer/duplicate merging.

## Key results (all in approach.html)
- Graph-AFM (pretrained + fine-tuned) at chance on real PTCDA.
- Ablation (252 candidates): PTCDA rank 1, margin +0.057 (config C); H2Pc (136x139 frames only) rank 1, +0.125.
- Calibration (12+12 sims): truth rank 1 in 12/12; wrong-answer margins up to 0.067; rule margin ≥ 0.07 and z ≥ 4 accepted 8/12 true, 0/12 wrong.
- Hard-mode (perturbed physics, 40 trials, `hard_recovery.py`, running on laptop): first in-library trials rank 1 but margins 0.026–0.046.
- TOAT_exp = TOAT (1,5,9-trioxo-13-azatriangulene, Kurki et al. ACS Nano 2024); blind skeleton pick poly6_0017 matches. Heteroatom test: truth first, margin +0.021/+0.026 (charged/uncharged). TOAT-Cl-2Br: halogens at 3 corners detected, Cl vs Br not resolved.
- Meteorites = Frye-Jones et al. Planet. Sci. J. 7, 213 (2026), molecules 5/6/13 → meteorite0/2/1 (from Fig. C4 height labels). Zenodo 10.5281/zenodo.18891055 has raw NetCDF (true px 0.1354–0.1368 Å) and formula lists.
- At true px and on raw stacks with polyhex + 600 biaryl chains + transcribed proposals (flattened geometries): margins 0.001–0.006, abstain. Proposal 13 formula C37H26O matches measured [M−H]− C37H25O.
- Footprint script underestimates PTCDA by ~30%: diagnostic only. Mutation search overfits (0.648 vs true PTCDA 0.596).

## Running / pending
- Hard-mode calibration (`hard_recovery.py 20 20 250`, old in-memory version) on laptop GPU, ~7/40 at 16:00; finishes overnight. Results in `afm14/runs/hard.log`. Then: add to page §7.2/§8 and summary.
- Monotone height-order test (`--order mono`) on PTCDA, H2Pc(136x139), TOAT toat_q0: outputs `runs/mono_*.json`; compare against `runs/abl_PTCDA_C_mask_lin.json`, `runs/abl_H2Pc_C_mask_lin.json`, `runs/toat_toat_q0.json`. Adopt only if true margins widen; then check leave-out trials.
- Option discussed: CycleGAN/CUT sim→real style translation trained on 342 raw Zenodo Δf scans + our frames (unlabelled), validated only on PTCDA/H2Pc/TOAT + leave-out margins. Not started.

## Cluster
- Saarland HTCondor (`conduit`/`conduit2`): SSH key rejected since this session; password login hangs; port 22 now rejects our IP (likely ban). User must open ticket at ticket.cs.uni-saarland.de (account nnti_2026_team202, IP 10.212.33.46). Password was shared in chat: change it afterwards. Job scripts ready in `afm14/cluster/` (stage.sh, setup.sh, run.sh, *.sub.in); `hard_recovery.py` now has gen/score/collect subcommands for parallel jobs.

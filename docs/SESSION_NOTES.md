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

## Brief (challenge 1.4, Altman/Zahl) and plan from 16 Dec evening
- Brief asks: workflow; candidate structures with atom identities and connectivity; **particular focus on slightly out-of-plane side groups** beyond the aromatic core; statistical confidence. Inputs: Δf images, tunnelling-current maps, background info; PPAFM for validation.
- `hrafm/CPTsample` was never analysed: 50 `Cu111-CPT-*` frames (TI/TS series, 330x330 jpeg) + 10 `Cu111-PP-*`, `annotations.json` = COCO regions labelled Close/Far/Good (no structures). CPT is presumably camptothecin (out-of-plane ethyl + OH on sp3 C20): known-answer side-group test. PP unknown.
- No current maps in our folders; Zenodo raw archive has 300 for the meteorites (low priority).
- GAN dropped: brief asks for atoms+connectivity with confidence, not free generation.
- Plan: F1 height-order test → G1 CPT stacks → G2 side-group generator (3D conformers, xTB) → F2 tip fit (leave-one-molecule-out) → G3 CPT/TOAT-Cl-2Br known-answer → G4 per-group confidence → H1 meteorite1 C37H26O isomers → D write-up.

## Update 16 Dec, late afternoon
- CORRECTION: CPTsample is NOT camptothecin. It is the Auto-HR-AFM dataset (Arias, Zhang, Zahl, Hollen, J. Phys. Chem. A 127, 6116 (2023), doi 10.1021/acs.jpca.3c01685): petroleum-based mixture molecules on Cu(111); COCO labels Close/Far/Good mark regions imaged too close / too far / well resolved (Good = single rings). CPT = probably coal-tar pitch, PP = petroleum pitch [inference from names]. No known answers.
- Scale from annotations: median nearest-neighbour distance of Good ring centroids = 19.4 px -> ~0.127 A/px (2.46 A ring spacing).
- `cpt_prep.py` -> hrafm/cpt_<mol>_T<series><first>/ (30 groups, crops around annotations).
- F1 result: `--order mono` gives no gain (PTCDA +0.057 -> +0.056; H2Pc and TOAT identical): the free per-slice match is already height-ordered on real stacks. Not adopted.
- New: `sidegroups.py` (RDKit, frozen planar core, MMFF; CH3, C2H5 up/flat, OH, OCH3 up/flat, CHO, NH2, Cl, Br, aza; --pairs di-methyl), `sg_recovery.py <n> group|null` (side-group calibration on sims), `cmp_runs.py`, rank_candidates flags `--klat --qscale --amp --blur` (tip settings, recorded in output json 'tip').
- Running (laptop GPU, hard-mode calibration paused meanwhile): `run_pitch.sh` (polyhex on 6 pitch targets, then side-group variants of top-3 cores, then sg_recovery 16 group + 16 null; log runs/pitch_queue.log) then `tipfit.sh` (9 tip settings x PTCDA/H2Pc/TOAT; evaluate with `python3 tipfit_eval.py`).
- Colab: official `google-colab-cli` 0.8.1 exists (PyPI, github.com/googlecolab/google-colab-cli). AI Pro includes 200 CU/month per Google help page (free student trials may not). Needs one-time OAuth by the user. Report: docs/colab_terminal_report.md.

## Update 16 Dec 14:45: Colab in use
- User logged in to `colab` CLI (oauth2); balance 596.89 CU. L4 gave 503; T4 session `afm` is running. Only ONE GPU session allowed at a time, and only ONE `colab ssh` connection at a time (use `colab exec -s afm -f script.py` for checks: `afm14/cluster/colab_check.py`).
- VM setup: `afm14/cluster/colab_prep.sh` (bundle /tmp/afm_bundle.tgz = Graph-AFM/{ProbeParticleModel,src} + afm14 code + polyhex + ood molecules; ICD registration; numpy-2 seds). OpenCL works (NVIDIA CUDA platform, Tesla T4).
- Hard-mode calibration moved to Colab: `hard_recovery.py gen 20 20 250` regenerated the same trials (truths of trials 0-6 identical to the local run). Scoring trials 0 and 7-39 detached on Colab -> /content/hackaton/afm14/runs/hard_row_*.json, log hard_colab.log. Local rows 0-6 saved as afm14/runs/hard_row_00..06.json (trial 0 re-scored on Colab as a consistency check). Local old process killed.
- Also on Colab (same VM, concurrently): `colab_jobs2.sh` = tip-setting scan (runs/tip_*.json) then H1 (runs/h1_iso_meteorite1.json). Local tipfit.sh/run_h1.sh were cancelled.
- H1 library: `formula_iso.py` -> library/iso_C37H26O (2610 molecules, exact C37H26O: ring chains + one CHO/OH/OCH3 + 0-3 methyls). Max Morgan Tanimoto to the authors' molecule-13 proposal is 0.44 (the proposal's partly saturated CHO unit is not generable).
- Laptop GPU: run_pitch.sh (pitch cores + side groups, then sg_recovery group/null). Summarise with `python3 pitch_eval.py`.
- When done: fetch with `colab download -s afm <remote> <local>`, then `colab stop -s afm`.

## Update 16 Dec 17:10
- The first Colab VM was reclaimed while the laptop was off (~2 h, no client connected): all Colab results lost. Detached nohup/setsid processes do NOT keep the VM alive on this plan.
- Relaunched: new T4 session `afm`; jobs run inside ONE blocking `colab exec -f afm14/cluster/colab_runner.py --timeout 0` (log afm14/runs/colab_runner.log). It writes /content/res.tgz every 10 min; a local loop downloads it every 20 min into afm14/runs/colab/. Keep the laptop on and online while it runs.
- Laptop GPU: run_pitch.sh restarted (pitch cores + side groups, then sg_recovery group/null).
- 17:50: `colab exec` connection drops after ~8 min ("Connection was lost") but the cell keeps running on the kernel (status shows the runner still executing; new `exec` calls queue behind it, so check with `colab ssh -s afm -- '...'` instead).
- A100, L4 and G4 all return 503 (maybe the Colab ToS must be accepted once in a browser); only T4 allocates.
- New split: Colab T4 = hard-mode trials 7-39 then 0 (colab_runner.py, hard only); results downloaded every 20 min to afm14/runs/colab/runs/ (log runs/colab/dl.log). Laptop RTX 4060 = run_pitch.sh -> tipfit.sh -> run_h1.sh (each waits for the previous).

## Update 17 Dec ~00:00
- Pitch queue done (6 targets). Framework: TS270 & TS267 -> same C26H14 7-ring (poly7_0266 = poly6_0068 dedup), margin +0.102/+0.089, z 4.8/5.3 (pass; px 0.14 at grid edge -> run_scalecheck.sh queued with 0.13-0.16). TS280 poly6_0080 +0.068 z 5.7 (just below). TS518/TS306/TS332 abstain on framework.
- TS332 (bright blob at one end): bare cores ~0.42 -> +C2H5(up)/OCH3(up) 0.76, gain +0.32..0.36; group identity/site unresolved (margins <=0.002).
- Side-group calibration, clean sims: group 16/16 exact (group+site); null (16) max wrong-group gain +0.004. Real data shows unrelated gains up to ~0.02-0.05 on wrong cores, so the clean-sim threshold is too permissive -> perturbed-physics side-group calibration (`sg_recovery.py 16 null 23 hard`, `16 group 29 hard`) queued on Colab after the hard-mode run (bg chain; results to runs/colab/runs/sg_*_hard*). pitch_eval.py prefers the hard null threshold when present.
- Hard-mode so far: in 20/20 done, 0 accepted, 15 top-1, margins 0.001-0.089; ood 15/20, 0 accepted, margins <=0.045 (z up to 5.4).
- Laptop queue after pitch: sg_null (clean) -> tipfit.sh -> run_h1.sh -> run_scalecheck.sh.
- 00:20 Hard-mode DONE (40/40; trial 0 re-scored on Colab gives identical top/margin/z to the laptop): in 20: 0 accepted, 15 top-1, margins 0.001-0.089, z 2.6-4.3. ood 20: 1 ACCEPTED (trial 37: truth CID 100250 = C20H11F fluoro-PAH, top poly6_0016 C22H12, margin 0.091, z 5.5, px at grid edge 0.155). Totals for the 0.07/4 rule: wrong accepts 1/32 (0/12 clean + 1/20 hard), true accepts 8/12 clean, 0/20 hard. A 0.10 margin would have excluded it (clean true 6/12) but is chosen after seeing the data: report as such. TS270 (+0.102) passes either; TS267 (+0.089) only the 0.07 rule. Summary file afm14/runs/hard_summary.json.

## 17 Dec ~06:30: ALL EXPERIMENTS DONE, write-up final (commit 528976b)
- Colab session stopped (balance 579.94 CU).
- Side-group hard-mode calibration: group 8/16 exact (group 9, site 13); null max gain +0.089 -> rule "gain > 0.09". TS332 gain +0.32..0.36 passes.
- Tip-setting scan: no setting helps held-out molecules (best +0.004, worst -0.060); qscale/amp no effect (neutral library). Defaults kept.
- Scale checks: TS270/TS267 best px stays 0.14 with 0.13-0.16 (margins unchanged, z 4.9). TS332 variants best 0.11 inside 0.09-0.14; bare cores prefer 0.14.
- H1: best of 2,610 C37H26O molecules 0.557 (above earlier 0.507), margin +0.037, z 5.0 -> abstain; authors' proposal variants rank 25/2616 (0.493).
- approach.html (5-line TL;DR, brief mapping, 7.2 hard mode, 7.7 mixtures+side groups, 7.8 negative results, 8 limits, code map), summary_draft.md (~1,050 words), video_script.md, README, results/*.json all updated.
- Remaining: user items only (Google Doc, video, Miro). Deadline Fri 18 Dec 05:59 CET.

# Demo video timeline (silent, 120 s)

`demo_silent.mp4`: 1920×1080, 30 fps, H.264, no audio. Narration text: `docs/video_script.md`; its six paragraphs line up with the shots below.

Record narration to these timestamps; mux with
`ffmpeg -i demo_silent.mp4 -i narration.wav -c:v copy -c:a aac -shortest demo.mp4`

| Start–end (s) | Shot | Caption | Script paragraph spoken over it |
|---|---|---|---|
| 0–4 | card: `Challenge 1.4: molecular structure from NC-AFM` | – | 0:00–0:15 The problem |
| 4–9.5 | still: `docs/img/real_samples.png` | Input: stacks of Δf images at several tip heights, no pixel size, burned-in labels | 0:00–0:15 The problem |
| 9.5–15 | still: `../afm14/cpt_all.png` | Mixture molecules (Auto-HR-AFM data): flat cores and side groups | 0:00–0:15 The problem |
| 15–30 | still: `video/stills/s6_baseline.png` | A trained network did no better than random atom placements on real PTCDA | 0:15–0:30 What failed |
| 30–44 | terminal: `../afm14/runs/identify/cpt_CPT_TS270/events.jsonl` | One command: simulate 1,101 candidate molecules with PPAFM and rank them (real run 18 min on an RTX 4060, shown 93× faster) | 0:30–0:50 The method |
| 44–50 | still: `../afm14/runs/identify/cpt_CPT_TS270/sbs_top1.png` | Real slices (top) vs simulated slices of the best candidate (bottom) | 0:30–0:50 The method |
| 50–63 | still: `video/stills/s72_hard.png` | Calibration: true molecule present vs absent, including perturbed tip physics | 0:50–1:15 Confidence |
| 63–75 | still: `docs/img/calibration_2d.png` | Accept only if margin ≥ 0.07 and z ≥ 4; 1 wrong accept in 32 truth-absent trials | 0:50–1:15 Confidence |
| 75–84 | still: `video/stills/s77_sgcal.png` | Side groups: CH3, C2H5, OH, OCH3, CHO, NH2, Cl, Br, ring N at every edge site | 1:15–1:40 Side groups |
| 84–92 | still: `../afm14/runs/identify/cpt_CPT_TS332/sbs_bare.png` | TS332, bare framework: the bright spot is not explained (score 0.42) | 1:15–1:40 Side groups |
| 92–100 | still: `../afm14/runs/identify/cpt_CPT_TS332/sbs_group.png` | TS332 with a raised side group: score 0.76, group present, type unresolved | 1:15–1:40 Side groups |
| 100–106 | still: `video/stills/rep270_verdict.png` | TS270: 7-ring C26H14, P(correct) 0.93, accepted | 1:40–2:00 The unknowns |
| 106–111 | still: `docs/img/toat_top1.png` | TOAT_exp: blind pick = the published TOAT framework | 1:40–2:00 The unknowns |
| 111–120 | still: `video/stills/s79_table.png` | Every sample gets a proposal and a calibrated confidence | 1:40–2:00 The unknowns |

Segments of the script: 0:00–0:15 problem (shots 1–3), 0:15–0:30 what failed, 0:30–0:50 method (terminal run, then real vs simulated),
0:50–1:15 confidence, 1:15–1:40 side groups, 1:40–2:00 the unknowns. Rebuild with `~/.conda/envs/omtra/bin/python video/make_video.py`.

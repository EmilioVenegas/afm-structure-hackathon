# Demo video timeline (silent, 118 s)

`demo_silent.mp4`: 1920×1080, 30 fps, H.264, light theme, no audio. Narration text: `docs/video_script.md` (one paragraph per block below).

Record narration to these timestamps; mux with
`ffmpeg -i demo_silent.mp4 -i narration.wav -c:v copy -c:a aac -shortest demo.mp4`

| Start–end (s) | Shot | Caption | Script paragraph |
|---|---|---|---|
| 0–4 | card: `Challenge 1.4: molecular structure from NC-AFM` | – | Intro |
| 4–24 | terminal: `video/events_TS270.jsonl` | One command: simulate 1,101 candidate molecules with PPAFM and rank them (real run 18 min on an RTX 4060, shown 61× faster) | The command |
| 24–34 | still: `video/figs/sbs_top1_TS270.png` | Real image, simulated image of the best candidate, and their overlay | The match |
| 34–46 | still: `video/figs/verdict_TS270.png` | Result for TS270: a structure and how sure we are | The result |
| 46–54 | still: `video/figs/sbs_bare_TS332.png` | TS332, bare framework: the bright spot is not explained | Side groups |
| 54–62 | still: `video/figs/sbs_group_TS332.png` | TS332 with a raised side group: the bright spot is explained | Side groups |
| 62–72 | still: `video/figs/sidegroup_TS332.png` | The score gain (+0.34) is far above the 0.09 needed to call a side group present | Side groups |
| 72–82 | still: `video/figs/sbs_top1_raw_meteorite2.png` | Another sample, a meteorite molecule: 6 of its 17 images (top) and the simulated images of the best candidate (bottom) | Meteorite |
| 82–92 | still: `video/figs/verdict_raw_meteorite2.png` | Meteorite sample: the program does not commit to an answer | Meteorite |
| 92–102 | still: `video/figs/sbs_top1_TOAT_exp.png` | Another sample, TOAT_exp: 6 of its 10 images (top) and the simulated images of the best candidate (bottom) | TOAT |
| 102–112 | still: `video/figs/verdict_TOAT_exp.png` | TOAT_exp: the program accepts its answer | TOAT |
| 112–118 | card: `Challenge 1.4: molecular structure from NC-AFM` (new version: `end_card.png`) | – | Outro |

The terminal shot replays the real log of `identify.py cpt_CPT_TS270 --sidegroups` (`events_TS270.jsonl`), time-compressed.
Rebuild with `~/.conda/envs/omtra/bin/python video/make_video.py` (regenerates `figs/` first).

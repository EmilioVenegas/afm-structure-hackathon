"""Render the silent 120 s demo video (1920x1080, 30 fps, H.264) frame by frame and write timeline.md.

usage: ~/.conda/envs/omtra/bin/python make_video.py          (run from anywhere; needs ffmpeg)
Inputs: stills in video/stills/, repo/docs/img/*, afm14/runs/identify/cpt_CPT_TS270|TS332/{events.jsonl,report.json,sbs_*.png}
Output: video/demo_silent.mp4 (no audio), video/timeline.md
"""
import json, os, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from rdkit import Chem
from rdkit.Chem import rdMolDescriptors

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..'))
AFM = os.path.abspath(os.path.join(REPO, '..', 'afm14'))
W, H, FPS, DUR, XF = 1920, 1080, 30, 120, 0.5
BG, BAR = (13, 17, 23), (22, 27, 34)
FD = '/usr/share/fonts/TTF/'
font = lambda f, s: ImageFont.truetype(FD + f, s)
F_REG, F_BOLD, F_MONO = 'DejaVuSans.ttf', 'DejaVuSans-Bold.ttf', 'DejaVuSansMono.ttf'

RUN = lambda t: os.path.join(AFM, 'runs', 'identify', f'cpt_CPT_{t}')
rep270 = json.load(open(os.path.join(RUN('TS270'), 'report.json')))
rep332 = json.load(open(os.path.join(RUN('TS332'), 'report.json')))
c0 = rep270['candidates'][0]
n_rings = rdMolDescriptors.CalcNumRings(Chem.MolFromSmiles(c0['smiles']))
sg = rep332['sidegroup']
CAP = dict(
    bare=f'TS332, bare framework: the bright spot is not explained (score {sg["bare_score"]:.2f})',
    group=f'TS332 with a raised side group: score {sg["best_score"]:.2f}, group {"present" if sg["present"] else "not detected"}, type unresolved',
    verdict=f'TS270: {n_rings}-ring {c0["formula"]}, P(correct) {rep270["p_correct"]:.2f}, {"accepted" if rep270["accept"] else "abstain"}',
)

S = lambda *p: os.path.join(HERE, 'stills', *p)
D_IMG = lambda *p: os.path.join(REPO, 'docs', 'img', *p)
# (start, end, kind, payload, caption, script paragraph)
SHOTS = [
    (0, 4, 'card', ['Challenge 1.4: molecular structure from NC-AFM', 'Team 6 · Emilio Alonso Venegas Hernandez · INM Saarbrücken',
                    'github.com/EmilioVenegas/afm-structure-hackathon'], None, '0:00–0:15 The problem'),
    (4, 9.5, 'still', D_IMG('real_samples.png'), 'Input: stacks of Δf images at several tip heights, no pixel size, burned-in labels', '0:00–0:15 The problem'),
    (9.5, 15, 'still', os.path.join(AFM, 'cpt_all.png'), 'Mixture molecules (Auto-HR-AFM data): flat cores and side groups', '0:00–0:15 The problem'),
    (15, 30, 'still', S('s6_baseline.png'), 'A trained network did no better than random atom placements on real PTCDA', '0:15–0:30 What failed'),
    (30, 44, 'terminal', os.path.join(RUN('TS270'), 'events.jsonl'), 'One command: simulate 1,101 candidate molecules with PPAFM and rank them', '0:30–0:50 The method'),
    (44, 50, 'still', os.path.join(RUN('TS270'), 'sbs_top1.png'), 'Real slices (top) vs simulated slices of the best candidate (bottom)', '0:30–0:50 The method'),
    (50, 63, 'still', S('s72_hard.png'), 'Calibration: true molecule present vs absent, including perturbed tip physics', '0:50–1:15 Confidence'),
    (63, 75, 'still', D_IMG('calibration_2d.png'), 'Accept only if margin ≥ 0.07 and z ≥ 4; 1 wrong accept in 32 truth-absent trials', '0:50–1:15 Confidence'),
    (75, 84, 'still', S('s77_sgcal.png'), 'Side groups: CH3, C2H5, OH, OCH3, CHO, NH2, Cl, Br, ring N at every edge site', '1:15–1:40 Side groups'),
    (84, 92, 'still', os.path.join(RUN('TS332'), 'sbs_bare.png'), CAP['bare'], '1:15–1:40 Side groups'),
    (92, 100, 'still', os.path.join(RUN('TS332'), 'sbs_group.png'), CAP['group'], '1:15–1:40 Side groups'),
    (100, 106, 'still', S('rep270_verdict.png'), CAP['verdict'], '1:40–2:00 The unknowns'),
    (106, 111, 'still', D_IMG('toat_top1.png'), 'TOAT_exp: blind pick = the published TOAT framework', '1:40–2:00 The unknowns'),
    (111, 120, 'still', S('s79_table.png'), 'Every sample gets a proposal and a calibrated confidence', '1:40–2:00 The unknowns'),
]


def fit_font(text, name, size, maxw):
    while size > 14:
        f = font(name, size)
        if f.getlength(text) <= maxw:
            return f
        size -= 1
    return f


def caption_bar(text):
    im = Image.new('RGB', (W, H - 1000), BAR)
    ImageDraw.Draw(im).text((40, 40), text, font=fit_font(text, F_REG, 34, W - 80), fill='white', anchor='lm')
    return im


def make_card(lines):
    im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
    sizes = [64] + [38] * (len(lines) - 1)
    gap = 28
    total = sum(sizes) + gap * (len(lines) - 1)
    y = (H - total) // 2
    for i, (t, s) in enumerate(zip(lines, sizes)):
        d.text((W // 2, y + s // 2), t, font=fit_font(t, F_BOLD if i == 0 else F_REG, s, W - 100), fill='white' if i == 0 else (200, 208, 216), anchor='mm')
        y += s + gap
    return im


def make_still_base(path):
    im = Image.open(path)
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA'); bg = Image.new('RGBA', im.size, BG + (255,)); im = Image.alpha_composite(bg, im)
    im = im.convert('RGB')
    s = min(W / im.width, 1000 / im.height)
    im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
    canvas = Image.new('RGB', (W, 1000), BG); canvas.paste(im, ((W - im.width) // 2, (1000 - im.height) // 2))
    return canvas


class Shot:
    def __init__(self, start, end, kind, payload, caption, para):
        self.start, self.end, self.kind, self.payload, self.caption, self.para = start, end, kind, payload, caption, para
        self.dur = end - start
        if kind == 'card':
            self.card = make_card(payload)
        elif kind == 'still':
            self.base, self.bar = make_still_base(payload), caption_bar(caption)
        else:
            self.ev = [json.loads(l) for l in open(payload)]
            self.T = self.ev[-1]['t']
            self.span = self.dur - 2.5
            self.caption = caption + f' (real run {self.T / 60:.0f} min on an RTX 4060, shown {self.T / self.span:.0f}× faster)'
            self.bar = caption_bar(self.caption)
            self.fm = font(F_MONO, 22)
            self.cmd = 'python identify.py cpt_CPT_TS270 --sidegroups'
            self.prompt = 'emilio@laptop:afm14$ '

    def render(self, t):
        t = min(max(t, 0.0), self.dur)
        if self.kind == 'card':
            return self.card
        if self.kind == 'still':
            z = 1.0 + 0.04 * t / self.dur
            w, h = W / z, 1000 / z
            x0, y0 = (W - w) / 2, (1000 - h) / 2
            im = Image.new('RGB', (W, H), BG)
            im.paste(self.base.resize((W, 1000), Image.BILINEAR, box=(x0, y0, x0 + w, y0 + h)), (0, 0))
            im.paste(self.bar, (0, 1000))
            return im
        return self.render_terminal(t)

    def render_terminal(self, t):
        im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
        typed = self.cmd[:int(len(self.cmd) * min(1.0, t / 1.8))]
        lines = [(self.prompt + typed, 'prompt')]
        if t >= 2.0:
            tv = (min(t, 2.0 + self.span) - 2.0) / self.span * self.T
            lines += [(e['line'], 'ev') for e in self.ev if e['t'] <= tv]
        lines = lines[-36:]
        cw = self.fm.getlength('M')
        for i, (txt, kind) in enumerate(lines):
            if len(txt) > 140:
                txt = txt[:139] + '…'
            y = -4 + 28 * i
            if kind == 'prompt':
                d.text((40, y), self.prompt, font=self.fm, fill=(63, 185, 80)); d.text((40 + cw * len(self.prompt), y), txt[len(self.prompt):], font=self.fm, fill=(230, 237, 243))
                continue
            col = (139, 148, 158) if txt.startswith('  │') else (230, 237, 243)
            if 'step ' in txt and '/6:' in txt: col = (88, 166, 255)
            elif 'ACCEPT' in txt or '-> present' in txt or 'report:' in txt: col = (63, 185, 80)
            elif 'low confidence' in txt or '-> none' in txt: col = (210, 153, 34)
            d.text((40, y), txt, font=self.fm, fill=col)
        if int(t * 2) % 2 == 0 and t < 2.0 + self.span + 0.4:
            y = -4 + 28 * (len(lines) - 1)
            d.rectangle((40 + cw * len(lines[-1][0]), y + 3, 40 + cw * len(lines[-1][0]) + cw, y + 27), fill=(230, 237, 243))
        im.paste(self.bar, (0, 1000))
        return im


def timeline_md(shots):
    rows = '\n'.join(f'| {s.start:g}–{s.end:g} | {s.kind}: `{os.path.relpath(s.payload, REPO) if isinstance(s.payload, str) else s.payload[0]}` | {s.caption or "–"} | {s.para} |' for s in shots)
    return f'''# Demo video timeline (silent, 120 s)

`demo_silent.mp4`: 1920×1080, 30 fps, H.264, no audio. Narration text: `docs/video_script.md`; its six paragraphs line up with the shots below.

Record narration to these timestamps; mux with
`ffmpeg -i demo_silent.mp4 -i narration.wav -c:v copy -c:a aac -shortest demo.mp4`

| Start–end (s) | Shot | Caption | Script paragraph spoken over it |
|---|---|---|---|
{rows}

Segments of the script: 0:00–0:15 problem (shots 1–3), 0:15–0:30 what failed, 0:30–0:50 method (terminal run, then real vs simulated),
0:50–1:15 confidence, 1:15–1:40 side groups, 1:40–2:00 the unknowns. Rebuild with `~/.conda/envs/omtra/bin/python video/make_video.py`.
'''


def main():
    shots = [Shot(*s) for s in SHOTS]
    n = FPS * DUR
    cmd = ['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-movflags', '+faststart', os.path.join(HERE, 'demo_silent.mp4')]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(n):
        T = f / FPS
        i = next(k for k, s in enumerate(shots) if T < s.end or k == len(shots) - 1)
        a = 0.0
        if i + 1 < len(shots) and T >= shots[i].end - XF / 2:
            a = (T - (shots[i].end - XF / 2)) / XF
        elif i > 0 and T < shots[i].start + XF / 2:       # second half of the crossfade, seen from the later shot
            i -= 1; a = (T - (shots[i].end - XF / 2)) / XF
        im = shots[i].render(T - shots[i].start)
        if a > 0:
            nxt = shots[i + 1].render(T - shots[i + 1].start)
            im = Image.blend(im, nxt, a)
        ff.stdin.write(im.tobytes())
        if f % 300 == 0:
            print('frame', f, '/', n, flush=True)
    ff.stdin.close()
    if ff.wait():
        raise SystemExit('ffmpeg failed')
    open(os.path.join(HERE, 'timeline.md'), 'w').write(timeline_md(shots))
    print('wrote demo_silent.mp4 and timeline.md')


if __name__ == '__main__':
    main()

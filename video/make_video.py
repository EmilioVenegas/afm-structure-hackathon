"""Render the silent CLI demo video (1920x1080, 30 fps, H.264, light theme) frame by frame and write timeline.md.

usage: ~/.conda/envs/omtra/bin/python make_video.py          (needs ffmpeg)
Inputs: afm14/runs/identify/cpt_CPT_TS270|TS332/{report.json,sbs_*.png}, video/events_TS270.jsonl (log of the real run),
        figures from make_figures.py
Output: video/demo_silent.mp4 (no audio), video/timeline.md
"""
import json, os, subprocess
from PIL import Image, ImageDraw, ImageFont
import make_figures

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..'))
AFM = os.path.abspath(os.path.join(REPO, '..', 'afm14'))
W, H, FPS, XF = 1920, 1080, 30, 0.5
BG, BAR, INK, MUTED = (255, 255, 255), (246, 248, 250), (31, 35, 40), (101, 109, 118)
BLUE, GREEN, AMBER = (9, 105, 218), (26, 127, 55), (154, 103, 0)
FD = '/usr/share/fonts/TTF/'
font = lambda f, s: ImageFont.truetype(FD + f, s)
F_REG, F_BOLD, F_MONO = 'DejaVuSans.ttf', 'DejaVuSans-Bold.ttf', 'DejaVuSansMono.ttf'

RUN = lambda t: os.path.join(AFM, 'runs', 'identify', f'cpt_CPT_{t}')
rep332 = json.load(open(os.path.join(RUN('TS332'), 'report.json')))
sg = rep332['sidegroup']
FIG = lambda n: os.path.join(HERE, 'figs', n)

# (start, end, kind, payload, caption, script paragraph)
SHOTS = [
    (0, 4, 'card', ['Challenge 1.4: molecular structure from NC-AFM', 'One command: from AFM images to a structure and a confidence'], None, 'Intro'),
    (4, 24, 'terminal', os.path.join(HERE, 'events_TS270.jsonl'), 'One command: simulate 1,101 candidate molecules with PPAFM and rank them', 'The command'),
    (24, 34, 'still', FIG('sbs_top1_TS270.png'), 'Real image, simulated image of the best candidate, and their overlay', 'The match'),
    (34, 46, 'still', FIG('verdict_TS270.png'), 'Result for TS270: a structure and how sure we are', 'The result'),
    (46, 54, 'still', FIG('sbs_bare_TS332.png'), 'TS332, bare framework: the bright spot is not explained', 'Side groups'),
    (54, 62, 'still', FIG('sbs_group_TS332.png'), 'TS332 with a raised side group: the bright spot is explained', 'Side groups'),
    (62, 72, 'still', FIG('sidegroup_TS332.png'), f'The score gain (+{sg["gain"]:.2f}) is far above the 0.09 needed to call a side group present', 'Side groups'),
    (72, 82, 'still', FIG('sbs_top1_raw_meteorite2.png'), 'Another sample, a meteorite molecule: 6 of its 17 images (top) and the simulated images of the best candidate (bottom)', 'Meteorite'),
    (82, 92, 'still', FIG('verdict_raw_meteorite2.png'), 'Meteorite sample: the program does not commit to an answer', 'Meteorite'),
    (92, 102, 'still', FIG('sbs_top1_TOAT_exp.png'), 'Another sample, TOAT_exp: 6 of its 10 images (top) and the simulated images of the best candidate (bottom)', 'TOAT'),
    (102, 112, 'still', FIG('verdict_TOAT_exp.png'), 'TOAT_exp: the program accepts its answer', 'TOAT'),
    (112, 118, 'card', ['Challenge 1.4: molecular structure from NC-AFM', 'Team 6 · Emilio Alonso Venegas Hernandez · INM Saarbrücken', 'github.com/EmilioVenegas/afm-structure-hackathon'], None, 'Outro'),
]
DUR = SHOTS[-1][1]


def fit_font(text, name, size, maxw):
    while size > 14:
        f = font(name, size)
        if f.getlength(text) <= maxw:
            return f
        size -= 1
    return f


def caption_bar(text):
    im = Image.new('RGB', (W, H - 1000), BAR); d = ImageDraw.Draw(im)
    d.line((0, 0, W, 0), fill=(208, 215, 222), width=2)
    d.text((40, 40), text, font=fit_font(text, F_REG, 34, W - 80), fill=INK, anchor='lm')
    return im


def make_card(lines):
    im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
    sizes = [64] + [38] * (len(lines) - 1)
    gap = 30
    y = (H - (sum(sizes) + gap * (len(lines) - 1))) // 2
    for i, (t, s) in enumerate(zip(lines, sizes)):
        d.text((W // 2, y + s // 2), t, font=fit_font(t, F_BOLD if i == 0 else F_REG, s, W - 100), fill=INK if i == 0 else MUTED, anchor='mm')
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
        im = Image.new('RGB', (W, H), (246, 248, 250)); d = ImageDraw.Draw(im)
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
                d.text((40, y), self.prompt, font=self.fm, fill=GREEN); d.text((40 + cw * len(self.prompt), y), txt[len(self.prompt):], font=self.fm, fill=INK)
                continue
            col = MUTED if txt.startswith('  │') else INK
            if 'step ' in txt and '/6:' in txt: col = BLUE
            elif 'ACCEPT' in txt or '-> present' in txt or 'report:' in txt: col = GREEN
            elif 'low confidence' in txt or '-> none' in txt: col = AMBER
            d.text((40, y), txt, font=self.fm, fill=col)
        if int(t * 2) % 2 == 0 and t < 2.0 + self.span + 0.4:
            y = -4 + 28 * (len(lines) - 1)
            x = 40 + cw * len(lines[-1][0])
            d.rectangle((x, y + 3, x + cw, y + 27), fill=INK)
        im.paste(self.bar, (0, 1000))
        return im


def timeline_md(shots):
    rows = '\n'.join(f'| {s.start:g}–{s.end:g} | {s.kind}: `{os.path.relpath(s.payload, REPO) if isinstance(s.payload, str) else s.payload[0]}` | {s.caption or "–"} | {s.para} |' for s in shots)
    return f'''# Demo video timeline (silent, {DUR} s)

`demo_silent.mp4`: 1920×1080, 30 fps, H.264, light theme, no audio. Narration text: `docs/video_script.md` (one paragraph per block below).

Record narration to these timestamps; mux with
`ffmpeg -i demo_silent.mp4 -i narration.wav -c:v copy -c:a aac -shortest demo.mp4`

| Start–end (s) | Shot | Caption | Script paragraph |
|---|---|---|---|
{rows}

The terminal shot replays the real log of `identify.py cpt_CPT_TS270 --sidegroups` (`events_TS270.jsonl`), time-compressed.
Rebuild with `~/.conda/envs/omtra/bin/python video/make_video.py` (regenerates `figs/` first).
'''


def main():
    make_figures.main()
    shots = [Shot(*s) for s in SHOTS]
    n = FPS * DUR
    cmd = ['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', '-movflags', '+faststart', os.path.join(HERE, 'demo_silent.mp4')]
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
            im = Image.blend(im, shots[i + 1].render(T - shots[i + 1].start), a)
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

"""Cut the CPTsample jpegs into per-molecule stacks for rank_candidates.py.

Consecutive scan numbers in one series (TI/TS) show the same molecule; each group becomes one folder
hrafm/cpt_<series><first>/ with grayscale PNG crops around the union of that frame's annotated regions
(COCO polygons labelled Close/Far/Good), padded by PAD px. Frames of one group are cropped with one
shared box so the molecule stays registered between heights.
usage: python cpt_prep.py
"""
import collections, json, os, re
import numpy as np
from PIL import Image

SRC = os.path.expanduser('~/Documents/hackaton/hrafm/CPTsample')
DST = os.path.expanduser('~/Documents/hackaton/hrafm')
PAD = 25
GAP = 2          # scan numbers at most this far apart belong to one group

ann = json.load(open(os.path.join(SRC, 'annotations.json')))
name = {i['id']: i['file_name'] for i in ann['images']}
boxes = collections.defaultdict(list)
for a in ann['annotations']:
    x, y, w, h = a['bbox']
    boxes[name[a['image_id']]].append((x, y, x + w, y + h))

series = collections.defaultdict(list)
for f in sorted(name.values()):
    m = re.match(r'Cu111-(\w+)-T([IS])(\d+)', f)
    series[(m[1], m[2])].append((int(m[3]), f))

groups = []
for (mol, s), items in series.items():
    items.sort()
    cur = [items[0]]
    for it in items[1:]:
        if it[0] - cur[-1][0] <= GAP:
            cur.append(it)
        else:
            groups.append((mol, s, cur)); cur = [it]
    groups.append((mol, s, cur))

summary = []
for mol, s, items in groups:
    files = [f for _, f in items]
    sizes = {Image.open(os.path.join(SRC, f)).size for f in files}
    if len(sizes) > 1:                                   # mixed scan windows: split by size
        print('skip mixed sizes', files); continue
    W, H = sizes.pop()
    b = np.array([bb for f in files for bb in boxes[f]])
    x0, y0 = max(0, int(b[:, 0].min()) - PAD), max(0, int(b[:, 1].min()) - PAD)
    x1, y1 = min(W, int(b[:, 2].max()) + PAD), min(H, int(b[:, 3].max()) + PAD)
    out = os.path.join(DST, f'cpt_{mol}_T{s}{items[0][0]}')
    os.makedirs(out, exist_ok=True)
    for k, f in enumerate(files):
        im = Image.open(os.path.join(SRC, f)).convert('L').crop((x0, y0, x1, y1))
        im.save(os.path.join(out, f'{k:02d}_{os.path.splitext(f)[0]}.png'))
    summary.append(dict(folder=os.path.basename(out), n=len(files), frame=(W, H), crop=(x0, y0, x1, y1)))
    print(f'{os.path.basename(out):22s} frames={len(files)}  frame={W}x{H}  crop={x1 - x0}x{y1 - y0}')
json.dump(summary, open(os.path.join(DST, 'cpt_groups.json'), 'w'), indent=1)

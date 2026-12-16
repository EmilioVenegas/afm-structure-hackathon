"""Hard-mode calibration with perturbed physics.

Two groups of simulated 'real' stacks, both made with a perturbed forward model (tip charge scale 0.6-1.5, lateral tip
stiffness 0.15-0.45 N/m, tip tilt, tip height, 2-5 degree molecular tilt, extra PSF blur, scan artifacts, polarity flip,
random rotation/mirror, pixel size 0.10-0.15, a coloured burned-in label):
  in   truth = a polyhex from the library (uncharged), present in the 250-molecule library
  ood  truth = a flat database molecule WITH its partial charges, chemically outside the library (hetero atoms or
       non-hexagonal rings); the library is 250 random polyhexes, so every top hit is wrong by construction.
Scoring uses the production scorer (rank_candidates.py, config C) and an uncharged library.

usage: python hard_recovery.py <n_in> <n_ood> [lib_size=250]
"""
import glob, json, math, os, random, shutil, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import rotate as ndrot, zoom, gaussian_filter

HERE = os.path.dirname(os.path.abspath(__file__))
GA = os.path.join(HERE, '..', 'Graph-AFM')
sys.path[:0] = [os.path.join(GA, 'ProbeParticleModel'), os.path.join(GA, 'src'), HERE]
from pyProbeParticle import oclUtils as oclu, fieldOCL as FFcl, RelaxOpenCL as oclr  # noqa: E402
from pyProbeParticle.AFMulatorOCL_Simple import AFMulator  # noqa: E402
from finetune import augment, Gen, Q0  # noqa: E402


def tilted_copy(src, dst, deg):
    """Rotate atom coordinates by `deg` about a random in-plane axis (molecular tilt). Keeps header lines and other columns."""
    L = open(src).read().splitlines()
    ax = random.uniform(0, 2 * math.pi); u = np.array([math.cos(ax), math.sin(ax), 0.0]); a = math.radians(deg)
    K = np.array([[0, -u[2], u[1]], [u[2], 0, -u[0]], [-u[1], u[0], 0]]); R = np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K
    rows = []
    for l in L[2:]:
        p = l.split()
        if len(p) < 4: continue
        rows.append(p)
    xyz = np.array([[float(v) for v in r[1:4]] for r in rows]); xyz = (xyz - xyz.mean(0)) @ R.T + xyz.mean(0)
    with open(dst, 'w') as f:
        f.write('\n'.join(L[:2]) + '\n')
        for r, v in zip(rows, xyz):
            f.write(' '.join([r[0], f'{v[0]:.6f}', f'{v[1]:.6f}', f'{v[2]:.6f}'] + r[4:]) + '\n')


def generate(n_in, n_ood, lib_size=250):
    """Phase 1 (needs the simulator): write every trial stack and runs/hard_trials.json (candidate lists, no symlinks)."""
    canon = json.load(open(os.path.join(HERE, 'library', 'dedup.json')))['canon']
    random.seed(21); np.random.seed(21)
    env = oclu.OCLEnvironment(i_platform=0); FFcl.init(env); oclr.init(env)
    af = AFMulator(pixPerAngstrome=20, lvec=np.array([[0, 0, 0], [24, 0, 0], [0, 24, 0], [0, 0, 6.]]),
                   scan_dim=(192, 192, 20), scan_window=((2, 2, 6), (26, 26, 8)), amplitude=1.0, df_steps=10, initFF=True)
    af.npbc = (0, 0, 0)
    lib = sorted(glob.glob(os.path.join(HERE, 'library', 'polyhex', 'poly[5-8]_*.xyz')))
    ood = [os.path.join(HERE, p) for p in open(os.path.join(HERE, 'library', 'ood_truths.txt')).read().split()]
    random.shuffle(ood)
    simroot = os.path.join(HERE, '..', 'hrafm', '_sim_hard'); shutil.rmtree(simroot, ignore_errors=True)
    tmp = '/dev/shm/hard_truth.xyz'
    trials = []
    jobs = [('in', i) for i in range(n_in)] + [('ood', i) for i in range(n_ood)]
    for t, (grp, gi) in enumerate(jobs):
        truth = random.choice(lib) if grp == 'in' else ood[gi % len(ood)]
        twins = {n for n, c in canon.items() if c == canon.get(os.path.basename(truth), os.path.basename(truth))}
        pool = [p for p in lib if os.path.basename(p) not in twins]
        others = random.sample(pool, lib_size - (1 if grp == 'in' else 0))
        tilted_copy(truth, tmp, random.uniform(2, 5))
        af.scanner.stiffness = np.array([random.uniform(0.15, 0.45)] * 2 + [0.0, 30.0], dtype=np.float32) / -16.0217662   # lateral tip stiffness
        px = random.uniform(0.10, 0.15); ang = random.uniform(0, 360); mir = random.random() < 0.5
        gen = Gen(af, [], [tmp], batch_size=1, distAbove=5.2, iZPPs=[8], Qs=[list(Q0)], QZs=[[0.1, 0, -0.1, 0]])
        X, _, _ = next(iter(gen)); x = X[0][0].copy()
        if mir: x = x[::-1]
        x = ndrot(x, ang, axes=(0, 1), reshape=False, order=1, mode='nearest')
        x = zoom(x, (0.125 / px, 0.125 / px, 1), order=1)
        s = random.uniform(0.3, 1.0)
        x = np.stack([gaussian_filter(x[..., k], s) for k in range(x.shape[-1])], -1)       # extra PSF blur
        x = augment(np.ascontiguousarray(x[None]))[0]
        d_dir = os.path.join(simroot, f'h{t:02d}'); os.makedirs(d_dir)
        for k in range(8):
            sl = x[..., min(9, int(round(k * 9 / 7)))]
            sl = (sl - sl.min()) / (sl.max() - sl.min() + 1e-6) * 255
            im = Image.fromarray(sl.T.astype(np.uint8)).convert('RGB')
            ImageDraw.Draw(im).text((4, im.size[1] - 14), f'-{30 + k * 0.4:.2f} A', fill=(210, 20, 20))   # coloured burned-in label
            im.save(os.path.join(d_dir, f'{k:02d}.png'))
        members = [os.path.basename(p) for p in ([truth] if grp == 'in' else []) + others]
        trials.append(dict(t=t, grp=grp, truth=os.path.basename(truth), px=px, members=members))
    json.dump(trials, open(os.path.join(HERE, 'runs', 'hard_trials.json'), 'w'))
    print(len(trials), 'trial stacks written to', simroot)


def score(t):
    """Phase 2 for one trial (scorer only; safe to run as an independent cluster job)."""
    canon = json.load(open(os.path.join(HERE, 'library', 'dedup.json')))['canon']
    tr = json.load(open(os.path.join(HERE, 'runs', 'hard_trials.json')))[t]
    lst = os.path.join(HERE, 'runs', f'hard_list_{t:02d}.txt'); open(lst, 'w').write('\n'.join(tr['members']) + '\n')
    out = os.path.join(HERE, 'runs', f'hard_{t:02d}.json')
    flags = os.environ.get('RANK_FLAGS', '--cfg old --mask 1 --linear 1').split()
    cmd = [sys.executable, os.path.join(HERE, 'rank_candidates.py'), f'_sim_hard/h{t:02d}', os.path.join(HERE, 'library', 'polyhex', '*.xyz'), out,
           '--list', lst, '--refine', '20'] + flags
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    J = json.load(open(out))
    s1, seen = {}, set()
    for k, v in J['stage1'].items():
        c = canon.get(k, k)
        if c not in seen: seen.add(c); s1[k] = v
    sc = np.array([v[0] for v in s1.values()]); order = sorted(s1, key=lambda k: -s1[k][0])
    rank1 = order.index(tr['truth']) + 1 if (tr['grp'] == 'in' and tr['truth'] in order) else None
    margin = s1[order[0]][0] - s1[order[1]][0]; z = (s1[order[0]][0] - sc.mean()) / sc.std()
    row = dict(trial=t, grp=tr['grp'], truth=tr['truth'], rank_stage1=rank1, top=order[0], top_score=s1[order[0]][0], margin=margin, z=z,
               true_px=tr['px'], best_px=s1[order[0]][2], accept=bool(margin >= 0.07 and z >= 4))
    json.dump(row, open(os.path.join(HERE, 'runs', f'hard_row_{t:02d}.json'), 'w'))
    print(row, flush=True)


def collect():
    rows = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(HERE, 'runs', 'hard_row_*.json')))]
    json.dump(rows, open(os.path.join(HERE, 'runs', 'hard_summary.json'), 'w'))
    for g in ('in', 'ood'):
        R = [r for r in rows if r['grp'] == g]
        if R:
            print(g, 'n', len(R), 'accepted', sum(r['accept'] for r in R), end=' ')
            print('| top-1 correct', sum(r['rank_stage1'] == 1 for r in R) if g == 'in' else '-', '| margin range', round(min(r['margin'] for r in R), 3), round(max(r['margin'] for r in R), 3))


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'gen':
        generate(int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 250)
    elif cmd == 'score':
        score(int(sys.argv[2]))
    elif cmd == 'collect':
        collect()
    else:
        raise SystemExit('usage: hard_recovery.py gen <n_in> <n_ood> [lib] | score <t> | collect')

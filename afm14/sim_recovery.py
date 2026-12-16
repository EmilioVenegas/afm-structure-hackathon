"""Simulated recovery test: how often does simulate-and-correlate recover a known library molecule
from an artifact-corrupted, rescaled, rotated stack it was never tuned on?

For each trial: pick a polyhex truth, simulate it at a random tip distance, rotate/mirror it, resample to a
random pixel scale, add real-scan artifacts (finetune.augment), write 8 PNG slices to hrafm/_sim/<trial>/,
then run rank_candidates.py against a library of the truth + random other candidates.

usage: python sim_recovery.py <n_trials> <library_size> [leave_out]

With `leave_out`, the truth and its duplicate twins (library/dedup.json) are removed from the library, so the
result is the top-hit score / margin / z of a WRONG answer that merely looks closest. Margin and z are
computed from stage-1 scores over distinct molecules.
"""
import glob, json, os, random, shutil, subprocess, sys
import numpy as np
from PIL import Image
from scipy.ndimage import rotate as ndrot, zoom

HERE = os.path.dirname(os.path.abspath(__file__))
GA = os.path.join(HERE, '..', 'Graph-AFM')
sys.path[:0] = [os.path.join(GA, 'ProbeParticleModel'), os.path.join(GA, 'src'), HERE]
from pyProbeParticle import oclUtils as oclu, fieldOCL as FFcl, RelaxOpenCL as oclr  # noqa: E402
from pyProbeParticle.AFMulatorOCL_Simple import AFMulator  # noqa: E402
from pyProbeParticle.GeneratorOCL_Simple2 import InverseAFMtrainer  # noqa: E402
from finetune import augment  # noqa: E402


def main():
    n_trials, lib_size = int(sys.argv[1]), int(sys.argv[2])
    leave_out = len(sys.argv) > 3 and sys.argv[3] == 'leave_out'
    canon = json.load(open(os.path.join(HERE, 'library', 'dedup.json')))['canon']
    tag = 'loo' if leave_out else 'simrec'
    random.seed(7); np.random.seed(7)
    env = oclu.OCLEnvironment(i_platform=0); FFcl.init(env); oclr.init(env)
    af = AFMulator(pixPerAngstrome=20, lvec=np.array([[0, 0, 0], [24, 0, 0], [0, 24, 0], [0, 0, 6.]]),
                   scan_dim=(192, 192, 20), scan_window=((2, 2, 6), (26, 26, 8)), amplitude=1.0, df_steps=10, initFF=True)
    af.npbc = (0, 0, 0)
    lib = sorted(glob.glob(os.path.join(HERE, 'library', 'polyhex', 'poly[5-8]_*.xyz')))
    simname = '_sim_loo' if leave_out else '_sim'
    simroot = os.path.join(HERE, '..', 'hrafm', simname); shutil.rmtree(simroot, ignore_errors=True)
    # ---- phase 1: generate every trial stack with the simulator, then release the OpenCL context ----
    trials = []
    for t in range(n_trials):
        truth = random.choice(lib)
        twins = {n for n, c in canon.items() if c == canon[os.path.basename(truth)]}
        pool = [p for p in lib if os.path.basename(p) not in twins]
        others = random.sample(pool, lib_size - (0 if leave_out else 1))
        d = random.uniform(4.9, 5.5); px = random.uniform(0.10, 0.15); ang = random.uniform(0, 360); mir = random.random() < 0.5
        gen = InverseAFMtrainer(af, [], [truth], batch_size=1, distAbove=d, iZPPs=[8], Qs=[[-10, 20, -10, 0]], QZs=[[0.1, 0, -0.1, 0]])
        X, _, _ = next(iter(gen)); x = X[0][0].copy()               # (192,192,10)
        if mir:
            x = x[::-1]
        x = ndrot(x, ang, axes=(0, 1), reshape=False, order=1, mode='nearest')
        z = px / 0.125                                              # real pixel = px A -> the image shows MORE area per pixel if px is larger
        x = zoom(x, (1 / z, 1 / z, 1), order=1)
        x = np.ascontiguousarray(x[None])
        x = augment(x)[0]
        d_dir = os.path.join(simroot, f'sim{t:02d}'); os.makedirs(d_dir)
        for k in range(8):
            sl = x[..., min(9, int(round(k * 9 / 7)))]
            sl = (sl - sl.min()) / (sl.max() - sl.min() + 1e-6) * 255
            Image.fromarray(sl.T.astype(np.uint8)).save(os.path.join(d_dir, f'{k:02d}.png'))
        libdir = os.path.join(simroot, f'lib{t:02d}'); os.makedirs(libdir)
        for p in ([] if leave_out else [truth]) + others:
            os.symlink(os.path.abspath(p), os.path.join(libdir, os.path.basename(p)))
        trials.append(dict(t=t, truth=truth, px=px, d=d, libdir=libdir, out=os.path.join(HERE, 'runs', f'{tag}_{t:02d}.json')))
    del gen, af, env
    import gc; gc.collect()                                          # free the simulator's GPU memory before the scorer subprocesses start
    flags = os.environ.get('RANK_FLAGS', '--cfg v2').split()

    # ---- phase 2: score each trial in a subprocess ----
    results = []
    for tr in trials:
        t, truth, px, d, libdir, out = tr['t'], tr['truth'], tr['px'], tr['d'], tr['libdir'], tr['out']
        cmd = [sys.executable, os.path.join(HERE, 'rank_candidates.py'), f'{simname}/sim{t:02d}', os.path.join(libdir, '*.xyz'), out,
               '--truth', os.path.basename(truth)[:-4], '--refine', '20'] + flags
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        J = json.load(open(out)); r = J['final']
        names = [row[0] for row in r]
        rank = names.index(os.path.basename(truth)) + 1 if os.path.basename(truth) in names else None
        top = r[0]
        s1, seen_c = {}, set()   # distinct molecules: first-seen member of each duplicate group present in THIS trial's library
        for k, v in J['stage1'].items():
            c = canon.get(k, k)
            if c not in seen_c:
                seen_c.add(c); s1[k] = v
        sc = np.array([v[0] for v in s1.values()]); order = sorted(s1, key=lambda k: -s1[k][0])
        tn = os.path.basename(truth)
        rank1 = (order.index(tn) + 1) if (not leave_out and tn in order) else None   # headline: stage-1 rank among distinct molecules, truth NOT forced in
        margin1 = s1[order[0]][0] - s1[order[1]][0]; z1 = (s1[order[0]][0] - sc.mean()) / sc.std()
        results.append(dict(trial=t, rank_stage1=rank1, truth=os.path.basename(truth), rank=rank, true_px=px, true_d=d, best_px=top[3], top=top[0],
                            top_score=top[1], second_score=r[1][1], stage1_top=s1[order[0]][0], stage1_margin=margin1, stage1_z=z1, leave_out=leave_out, flags=' '.join(flags)))
        print(results[-1], flush=True)
        json.dump(results, open(os.path.join(HERE, 'runs', f'{tag}_summary.json'), 'w'))
    if leave_out:
        print('leave-out: wrong-answer stage-1 margin', [round(r['stage1_margin'], 3) for r in results], 'z', [round(r['stage1_z'], 1) for r in results])
    else:
        r1 = [r['rank_stage1'] for r in results if r['rank_stage1']]
        print(f'HEADLINE (stage-1 rank, truth not forced): top-1 {sum(r == 1 for r in r1)}/{len(results)}  top-3 {sum(r <= 3 for r in r1)}/{len(results)}')


if __name__ == '__main__':
    main()

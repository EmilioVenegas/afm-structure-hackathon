"""Simulated recovery test: how often does simulate-and-correlate recover a known library molecule
from an artifact-corrupted, rescaled, rotated stack it was never tuned on?

For each trial: pick a polyhex truth, simulate it at a random tip distance, rotate/mirror it, resample to a
random pixel scale, add real-scan artifacts (finetune.augment), write 8 PNG slices to hrafm/_sim/<trial>/,
then run rank_candidates.py against a library of the truth + random other candidates.

usage: python sim_recovery.py <n_trials> <library_size>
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
    random.seed(7); np.random.seed(7)
    env = oclu.OCLEnvironment(i_platform=0); FFcl.init(env); oclr.init(env)
    af = AFMulator(pixPerAngstrome=20, lvec=np.array([[0, 0, 0], [24, 0, 0], [0, 24, 0], [0, 0, 6.]]),
                   scan_dim=(192, 192, 20), scan_window=((2, 2, 6), (26, 26, 8)), amplitude=1.0, df_steps=10, initFF=True)
    af.npbc = (0, 0, 0)
    lib = sorted(glob.glob(os.path.join(HERE, 'library', 'polyhex', 'poly[5-8]_*.xyz')))
    simroot = os.path.join(HERE, '..', 'hrafm', '_sim'); shutil.rmtree(simroot, ignore_errors=True)
    results = []
    for t in range(n_trials):
        truth = random.choice(lib)
        others = random.sample([p for p in lib if p != truth], lib_size - 1)
        d = random.uniform(4.9, 5.5); px = random.choice([0.11, 0.125, 0.14]); ang = random.uniform(0, 360); mir = random.random() < 0.5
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
        for p in [truth] + others:
            os.symlink(os.path.abspath(p), os.path.join(libdir, os.path.basename(p)))
        out = os.path.join(HERE, 'runs', f'simrec_{t:02d}.json')
        cmd = [sys.executable, os.path.join(HERE, 'rank_candidates.py'), f'_sim/sim{t:02d}', os.path.join(libdir, '*.xyz'), out,
               '--truth', os.path.basename(truth)[:-4], '--refine', '20']
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        r = json.load(open(out))['final']
        names = [row[0] for row in r]
        rank = names.index(os.path.basename(truth)) + 1 if os.path.basename(truth) in names else None
        top = r[0]
        results.append(dict(trial=t, truth=os.path.basename(truth), rank=rank, true_px=px, true_d=d, best_px=top[3], top=top[0],
                            top_score=top[1], second_score=r[1][1], z=top[6]))
        print(results[-1], flush=True)
        json.dump(results, open(os.path.join(HERE, 'runs', 'sim_recovery.json'), 'w'))
    ranks = [r['rank'] for r in results if r['rank']]
    print(f'top-1 {sum(r == 1 for r in ranks)}/{len(results)}  top-3 {sum(r <= 3 for r in ranks)}/{len(results)}')


if __name__ == '__main__':
    main()

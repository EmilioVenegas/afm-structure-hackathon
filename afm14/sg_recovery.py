"""Side-group calibration on simulations: can the scorer tell which group sits where, and when to say
"no group"?

Each trial picks a polyhex core (5-6 rings), builds all its side-group variants with sidegroups.py
(library = bare core + every group at every symmetry-unique site), picks a truth, simulates it with the
same nuisances as sim_recovery.py (tip distance, rotation, mirror, pixel size, real-scan artifacts),
and scores the stack against that variant library with rank_candidates.py.

  mode 'group': truth is a random variant carrying one group
  mode 'null' : truth is the bare core (no group); measures how much a wrong group gains by chance

Per trial it records, from stage-1 scores (conformers merged: a group@site counts once, best conformer):
  gain   = best group-variant score - bare-core score   (evidence that SOME group is present)
  margin = best variant - second-best distinct variant  (evidence for WHICH group@site)
  whether the top variant has the right group, the right site, both.

usage: python sg_recovery.py <n_trials> <group|null> [seed]
"""
import glob, json, os, random, re, shutil, subprocess, sys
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

RDKIT_PY = os.environ.get('RDKIT_PY', os.path.expanduser('~/.conda/envs/omtra/bin/python'))


def variant_key(name):
    """'poly6_0012__C2H5@4_up(.xyz)' -> ('C2H5', '4'); bare core -> ('H', None)."""
    tag = name.split('__', 1)[1].removesuffix('.xyz')
    tag = re.sub(r'_(up|flat)$', '', tag)
    if tag == 'H':
        return ('H', None)
    g, s = tag.split('@')
    return (g, s)


def main():
    n_trials, mode = int(sys.argv[1]), sys.argv[2]
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 11
    hard = len(sys.argv) > 4 and sys.argv[4] == 'hard'
    assert mode in ('group', 'null')
    random.seed(seed); np.random.seed(seed)
    tag = f'sg_{mode}' + ('_hard' if hard else '')
    cores = sorted(glob.glob(os.path.join(HERE, 'library', 'polyhex', 'poly[56]_*.xyz')))
    simroot = os.path.join(HERE, '..', 'hrafm', f'_sim_{tag}'); shutil.rmtree(simroot, ignore_errors=True)
    env = oclu.OCLEnvironment(i_platform=0); FFcl.init(env); oclr.init(env)
    af = AFMulator(pixPerAngstrome=20, lvec=np.array([[0, 0, 0], [24, 0, 0], [0, 24, 0], [0, 0, 6.]]),
                   scan_dim=(192, 192, 20), scan_window=((2, 2, 6), (26, 26, 8)), amplitude=1.0, df_steps=10, initFF=True)
    af.npbc = (0, 0, 0)
    trials = []
    for t in range(n_trials):
        core = random.choice(cores)
        libdir = os.path.join(simroot, f'lib{t:02d}')
        subprocess.run([RDKIT_PY, os.path.join(HERE, 'sidegroups.py'), libdir, core], check=True, stdout=subprocess.DEVNULL)
        lib = sorted(glob.glob(os.path.join(libdir, '*.xyz')))
        base = os.path.splitext(os.path.basename(core))[0]
        if mode == 'null':
            truth = os.path.join(libdir, f'{base}__H.xyz')
        else:
            truth = random.choice([p for p in lib if not p.endswith('__H.xyz')])
        d = random.uniform(4.9, 5.5); px = random.uniform(0.10, 0.15); ang = random.uniform(0, 360); mir = random.random() < 0.5
        q = 1.0
        if hard:                                                       # perturbed physics, as in hard_recovery.py
            from hard_recovery import tilted_copy
            tilted_copy(truth, '/dev/shm/sg_truth.xyz', random.uniform(2, 5)); truth_sim = '/dev/shm/sg_truth.xyz'
            af.scanner.stiffness = np.array([random.uniform(0.15, 0.45)] * 2 + [0.0, 30.0], dtype=np.float32) / -16.0217662
            q = random.uniform(0.6, 1.5)
        else:
            truth_sim = truth
        gen = InverseAFMtrainer(af, [], [truth_sim], batch_size=1, distAbove=d, iZPPs=[8], Qs=[[-10 * q, 20 * q, -10 * q, 0]], QZs=[[0.1, 0, -0.1, 0]])
        X, _, _ = next(iter(gen)); x = X[0][0].copy()
        if hard:
            from scipy.ndimage import gaussian_filter
            s = random.uniform(0.3, 1.0)
            x = np.stack([gaussian_filter(x[..., k], s) for k in range(x.shape[-1])], -1)
        if mir:
            x = x[::-1]
        x = ndrot(x, ang, axes=(0, 1), reshape=False, order=1, mode='nearest')
        x = zoom(x, (0.125 / px, 0.125 / px, 1), order=1)
        x = augment(np.ascontiguousarray(x[None]))[0]
        d_dir = os.path.join(simroot, f'sim{t:02d}'); os.makedirs(d_dir)
        for k in range(8):
            sl = x[..., min(9, int(round(k * 9 / 7)))]
            sl = (sl - sl.min()) / (sl.max() - sl.min() + 1e-6) * 255
            Image.fromarray(sl.T.astype(np.uint8)).save(os.path.join(d_dir, f'{k:02d}.png'))
        trials.append(dict(t=t, truth=os.path.basename(truth)[:-4], px=px, d=d, libdir=libdir,
                           out=os.path.join(HERE, 'runs', f'{tag}_{t:02d}.json')))
        print('generated', t, trials[-1]['truth'], len(lib), flush=True)
    del gen, af, env
    import gc; gc.collect()
    flags = os.environ.get('RANK_FLAGS', '--cfg old --mask 1 --linear 1').split()
    results = []
    for tr in trials:
        cmd = [sys.executable, os.path.join(HERE, 'rank_candidates.py'), f'_sim_{tag}/sim{tr["t"]:02d}',
               os.path.join(tr['libdir'], '*.xyz'), tr['out'], '--truth', tr['truth'], '--refine', '20'] + flags
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        J = json.load(open(tr['out']))
        best = {}                                                      # variant key -> best stage-1 score over conformers
        for k, v in J['stage1'].items():
            vk = variant_key(k)
            best[vk] = max(best.get(vk, -9), v[0])
        order = sorted(best, key=lambda k: -best[k])
        tk = variant_key(tr['truth'])
        grp = [k for k in order if k[0] != 'H']
        res = dict(trial=tr['t'], mode=mode, truth=tr['truth'], true_px=tr['px'], true_d=tr['d'],
                   top=f'{order[0][0]}@{order[0][1]}', truth_rank=order.index(tk) + 1,
                   gain=best[grp[0]] - best[('H', None)], margin=best[order[0]] - best[order[1]],
                   top_group_ok=order[0][0] == tk[0], top_site_ok=order[0][1] == tk[1], top_exact=order[0] == tk,
                   n_variants=len(best))
        results.append(res)
        print(res, flush=True)
        json.dump(results, open(os.path.join(HERE, 'runs', f'{tag}_summary.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()

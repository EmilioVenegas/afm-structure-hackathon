"""Fine-tune the pretrained Graph-AFM model on freshly simulated, artifact-augmented AFM images.

Data are generated on the fly with PPAFM (no HDF5 database). Real PTCDA is only used for
periodic validation (never for gradients).
"""
import argparse, collections, copy, glob, json, os, random, sys, time
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.ndimage import gaussian_filter

HERE = os.path.dirname(os.path.abspath(__file__))
GA = os.path.join(HERE, '..', 'Graph-AFM')
sys.path[:0] = [os.path.join(GA, 'ProbeParticleModel'), os.path.join(GA, 'src'), HERE]

from pyProbeParticle import oclUtils as oclu, fieldOCL as FFcl, RelaxOpenCL as oclr  # noqa: E402
from pyProbeParticle.AFMulatorOCL_Simple import AFMulator  # noqa: E402
from pyProbeParticle.GeneratorOCL_Simple2 import InverseAFMtrainer  # noqa: E402

import torch  # noqa: E402
import utils  # noqa: E402
import preprocessing as pp  # noqa: E402
import data_loading as dl  # noqa: E402
from models import GridMultiAtomLoss  # noqa: E402
import realdata as rd  # noqa: E402
import evalgraph as ev  # noqa: E402

CLASSES = [[1], [6, 14], [7, 15], [8, 16], [9, 17, 35]]
BOX = ((2, 2, -1.5), (18, 18, 0.5))
BOX_RES = (0.125, 0.125, 0.1)
ZMIN, PEAK_STD = -0.8, 0.25
LOSS_W = dict(pos_factor=100.0, class_factor=1.0, edge_factor=1.0)
Q0 = np.array([-10, 20, -10, 0.0])


class Gen(InverseAFMtrainer):
    """Randomised tip distance, tilt and charge per sample."""

    def on_sample_start(self):
        s = np.random.uniform(0.6, 1.5)
        self.Qs = [list(Q0 * s)]
        self.QZs = [[0.1, 0, -0.1, 0]]

    def handle_distance(self):
        self.randomize_distance(delta=0.35)
        self.randomize_tip(max_tilt=0.6)
        super().handle_distance()


def planar_score(path):
    """z-extent of heavy+H atoms; flat adsorbates are what the real data contains."""
    xyz = np.array([[float(v) for v in l.split()[1:4]] for l in open(path).read().splitlines()[2:] if len(l.split()) >= 4][:])
    return xyz[:, 2].max() - xyz[:, 2].min()


def augment(X, p_invert=0.5):
    """Imitate artifacts of real scans. X: (B, x, y, z), modified in place, any scale."""
    B, nx, ny, nz = X.shape
    for b in range(B):
        x = X[b]
        x -= x.mean((0, 1), keepdims=True)
        x /= x.std((0, 1), keepdims=True) + 1e-6
        # smooth low-frequency background (tilt / bowl) per slice
        if random.random() < 0.7:
            gx, gy = np.meshgrid(np.linspace(-1, 1, nx), np.linspace(-1, 1, ny), indexing='ij')
            for k in range(nz):
                a = np.random.normal(0, 0.4, 5)
                x[..., k] += a[0] * gx + a[1] * gy + a[2] * gx * gy + a[3] * gx ** 2 + a[4] * gy ** 2
        # scan-line noise along the slow axis (rows differ by an offset)
        if random.random() < 0.6:
            amp = np.random.uniform(0.05, 0.5)
            for k in range(nz):
                x[..., k] += np.random.normal(0, amp, (nx, 1)) if random.random() < 0.5 else np.random.normal(0, amp, (1, ny))
        # isotropic blur / sharpening mismatch
        if random.random() < 0.5:
            s = np.random.uniform(0.3, 1.5)
            for k in range(nz):
                x[..., k] = gaussian_filter(x[..., k], s)
        # per-slice contrast change and offset
        for k in range(nz):
            x[..., k] = x[..., k] * np.random.uniform(0.7, 1.3) + np.random.normal(0, 0.2)
        # polarity (real display convention is not known)
        if random.random() < p_invert:
            x *= -1
        # white noise
        x += np.random.normal(0, np.random.uniform(0.0, 0.5), x.shape)
        X[b] = x
    return X


def preprocess(batch, aug=True):
    X, Y, atoms = batch
    if aug:
        X[0] = augment(X[0])
        pp.rand_shift_xy_trend(X, shift_step_max=0.02, max_shift_total=0.04)
        pp.add_cutout(X, n_holes=5)
    pp.add_norm(X)
    X = X[0]
    atoms = pp.top_atom_to_zero(atoms)
    xyz = atoms.copy()
    bonds = utils.find_bonds(atoms)
    mols = [utils.MoleculeGraph(a, b, classes=CLASSES) for a, b in zip(atoms, bonds)]
    mols = utils.threshold_atoms_bonds(mols, ZMIN)
    ref_graphs = copy.deepcopy(mols)
    mols, removed = utils.remove_atoms(mols, order=None)
    ref_dist = utils.make_position_distribution([m.atoms for m in ref_graphs], BOX, box_res=BOX_RES, std=PEAK_STD)
    ref_atoms = [random.choice(r)[0] if len(r) > 0 else None for r in removed]
    utils.randomize_atom_positions(ref_atoms, std=[0.2, 0.2, 0.05], cutoff=0.5)
    return X, mols, removed, xyz, ref_graphs, ref_dist, ref_atoms, BOX


def to_device(batch, dev):
    X, node_inputs, edges, node_rem, edge_rem, terminate, ref_dist, ref_atoms, Ns, xyz, ref_graphs, box = batch
    return (X.to(dev), node_inputs.to(dev), edges.to(dev), [n.to(dev) for n in node_rem], [e.to(dev) for e in edge_rem],
            terminate.to(dev), ref_dist.to(dev), ref_atoms.to(dev), Ns, xyz, ref_graphs, box)


def prep_collate(raw, aug):
    return dl.collate(preprocess(raw, aug=aug))


def _seed_worker():
    s = (os.getpid() * 2654435761 + int(time.time() * 1e6)) % (2 ** 32)
    random.seed(s); np.random.seed(s)


def real_validation(model, dev):
    """Heavy-atom recall on real PTCDA (held out). Returns dict of best-of-windows."""
    xyz, cls = ev.read_xyz(os.path.join(GA, 'data', 'ptcda.xyz'))
    stack = rd.load_stack(os.path.join(rd.DATA, 'PTCDA'), '*_Z*.png')
    order = np.argsort([int(os.path.basename(f).split('_Z')[1].split('.')[0]) for f in rd.natural_files(os.path.join(rd.DATA, 'PTCDA'))])
    stack = stack[..., order] if False else stack  # natural order already follows Z index
    res = []
    for inv in (True, False):
        for rev in (False, True):
            for start in (0, 2, 4):
                zi = list(range(start, start + 10))[::-1 if rev else 1]
                X, box = rd.prepare(stack, zi, invert=inv)
                P, c, _ = rd.predict(model, X, box, device=dev)
                if len(c) < 3:
                    continue
                r = ev.evaluate(P[:, :2], c, xyz, cls)
                res.append((r['recall_heavy'], r['recall'], r['precision'], inv, rev, start))
    res.sort(reverse=True)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(HERE, 'runs', 'ft1'))
    ap.add_argument('--steps', type=int, default=3000)
    ap.add_argument('--bs', type=int, default=24)
    ap.add_argument('--lr', type=float, default=3e-4)
    ap.add_argument('--eval_every', type=int, default=250)
    ap.add_argument('--no_aug', action='store_true')
    ap.add_argument('--planar_frac', type=float, default=0.7)
    ap.add_argument('--init', default='random')
    ap.add_argument('--workers', type=int, default=min(6, max(1, (os.cpu_count() or 2) - 2)))
    ap.add_argument('--prefetch', type=int, default=4)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    dev = 'cuda'
    random.seed(1); np.random.seed(1); torch.manual_seed(1)

    import pyopencl as cl
    plats = [p.name for p in cl.get_platforms()]
    ip = next((i for i, n in enumerate(plats) if 'NVIDIA' in n), 0)
    print('OpenCL platforms:', plats, '-> using', plats[ip], flush=True)
    env = oclu.OCLEnvironment(i_platform=ip); FFcl.init(env); oclr.init(env)
    af = AFMulator(pixPerAngstrome=20, lvec=np.array([[0, 0, 0], [20, 0, 0], [0, 20, 0], [0, 0, 5.]]),
                   scan_dim=(128, 128, 20), scan_window=((2, 2, 6), (18, 18, 8)), amplitude=1.0, df_steps=10, initFF=True)
    af.npbc = (0, 0, 0)

    paths = sorted(glob.glob(os.path.join(GA, 'scripts', 'Molecules', 'train', '*.xyz')))
    cache = os.path.join(HERE, 'runs', 'planar_cache.json')
    if os.path.exists(cache):
        zext = json.load(open(cache))
    else:
        zext = {p: planar_score(p) for p in paths[:60000]}
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        json.dump(zext, open(cache, 'w'))
    flat = [p for p, z in zext.items() if z < 1.0]
    other = [p for p in zext if zext[p] >= 1.0]
    print(f'molecules: {len(flat)} flat (z-extent < 1 A), {len(other)} other', flush=True)

    model = rd.load_model(a.init, dev)
    model.train()
    crit = GridMultiAtomLoss(**LOSS_W)
    opt = torch.optim.Adam(model.parameters(), lr=a.lr)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=a.steps)

    log = open(os.path.join(a.out, 'log.tsv'), 'a')
    t0 = time.time()
    best = -1
    pool = ProcessPoolExecutor(a.workers, mp_context=mp.get_context('spawn'), initializer=_seed_worker)
    queue = collections.deque()

    def make_raw():
        nflat = int(round(a.bs * a.planar_frac))
        chosen = random.sample(flat, nflat) + random.sample(other, a.bs - nflat)
        gen = Gen(af, [], chosen, batch_size=a.bs, distAbove=5.3, iZPPs=[8], Qs=[list(Q0)], QZs=[[0.1, 0, -0.1, 0]])
        gen.shuffle_molecules()
        return next(iter(gen))

    for step in range(1, a.steps + 1):
        while len(queue) < a.prefetch:
            queue.append(pool.submit(prep_collate, make_raw(), not a.no_aug))
        t1 = time.time()
        batch = to_device(queue.popleft().result(), dev)
        X, node_inputs, edges, node_rem, edge_rem, terminate, ref_dist, ref_atoms, Ns, xyz, ref_graphs, box = batch
        pred = model(X, node_inputs, edges, Ns, ref_atoms, box)
        losses, _ = crit(pred, (node_rem, edge_rem, terminate, ref_dist), separate_loss_factors=True)
        opt.zero_grad(); losses[0].backward(); opt.step(); sched.step()
        row = [step, time.time() - t0] + [float(l) for l in losses]
        log.write('\t'.join(f'{v:.5g}' for v in row) + '\n'); log.flush()
        if step % 10 == 0:
            print(f'step {step} loss {row[2]:.4f} pos {row[3]:.4f} cls {row[4]:.4f} edge {row[5]:.4f} '
                  f'({time.time() - t0:.0f}s, prep {time.time() - t1:.2f}s)', flush=True)
        if step % a.eval_every == 0 or step == a.steps:
            model.eval()
            res = real_validation(model, dev)
            model.train()
            top = res[0] if res else (0, 0, 0, None, None, None)
            print(f'  [real PTCDA] best heavy-recall={top[0]:.2f} recall={top[1]:.2f} prec={top[2]:.2f} cfg(inv={top[3]},rev={top[4]},start={top[5]}); '
                  f'median heavy-recall over {len(res)} cfgs={np.median([r[0] for r in res]) if res else 0:.2f}', flush=True)
            torch.save({'model_params': model.state_dict()}, os.path.join(a.out, f'step{step}.pth'))
            if top[0] > best:
                best = top[0]
                torch.save({'model_params': model.state_dict()}, os.path.join(a.out, 'best_real.pth'))


if __name__ == '__main__':
    main()

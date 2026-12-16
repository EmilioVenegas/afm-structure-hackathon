"""Load real NC-AFM stacks and run a Graph-AFM model on them."""
import glob, os, re, sys
import numpy as np
import torch
from PIL import Image
from scipy.ndimage import zoom

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'Graph-AFM', 'src'))
# Graph-AFM's models are imported lazily in load_model()

DATA = os.path.join(HERE, '..', 'hrafm')
PX_MODEL = 0.125                      # A/px of the training grid
CLASS_COLORS = ['w', 'dimgray', 'b', 'r', 'yellowgreen']


def natural_files(folder, pattern='*.png'):
    fs = glob.glob(os.path.join(folder, pattern))
    return sorted(fs, key=lambda f: [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', os.path.basename(f))])


def load_stack(folder, pattern='*.png'):
    """(H, W, n) float32 grayscale stack in natural file order."""
    return np.stack([np.array(Image.open(f).convert('L'), dtype=np.float32)
                     for f in natural_files(folder, pattern)], -1)


def prepare(stack, z_idx, invert=True, px=PX_MODEL, size=192):
    """Select 10 slices, resample to the model pixel size, centre-crop/pad, normalise per slice.

    Returns X with shape (size, size, len(z_idx)) in model axes (x = column, y = up) and the
    box_borders tuple for the position grid.
    """
    s = stack[..., z_idx]
    if invert:
        s = 255.0 - s
    if abs(px - PX_MODEL) > 1e-6:
        s = zoom(s, (px / PX_MODEL, px / PX_MODEL, 1), order=1)
    H, W, n = s.shape
    out = np.empty((size, size, n), np.float32)
    for i in range(n):  # pad with the slice median so the border does not create edges
        sl = s[..., i]
        canvas = np.full((max(H, size), max(W, size)), np.median(sl), np.float32)
        r0, c0 = (canvas.shape[0] - H) // 2, (canvas.shape[1] - W) // 2
        canvas[r0:r0 + H, c0:c0 + W] = sl
        r1, c1 = (canvas.shape[0] - size) // 2, (canvas.shape[1] - size) // 2
        out[..., i] = canvas[r1:r1 + size, c1:c1 + size]
    X = np.flip(out, 0).transpose(1, 0, 2).copy()
    X = (X - X.mean((0, 1), keepdims=True)) / (X.std((0, 1), keepdims=True) + 1e-6)
    L = size * PX_MODEL
    return X, ((0.0, 0.0, -1.5), (L, L, 0.5))


def load_model(path_or_kind, device='cuda'):
    from models import load_pretrained_model   # lazy: the scorer only needs the data helpers, not Graph-AFM's compiled extensions
    if os.path.exists(str(path_or_kind)):
        m = load_pretrained_model('random', device=device)
        sd = torch.load(path_or_kind, map_location=device)
        m.load_state_dict(sd['model_params'])
        return m.eval()
    return load_pretrained_model(path_or_kind, device=device).eval()


@torch.no_grad()
def predict(model, X, box, seed=0, device='cuda'):
    torch.manual_seed(seed)
    np.random.seed(seed)
    Xt = torch.from_numpy(X[None]).float().unsqueeze(1).to(device)
    graphs, dist, seq, done = model.predict_sequence(Xt, box, order=None)
    g = graphs[0]
    if len(g.atoms) == 0:
        return np.zeros((0, 3)), np.zeros(0, int), g
    P = g.array(xyz=True)
    return P, np.array([a.class_index for a in g.atoms]), g

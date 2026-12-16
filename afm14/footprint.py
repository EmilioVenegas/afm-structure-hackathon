#!/usr/bin/env python
"""Molecule footprint (length/width) from AFM PNG stacks and from candidate xyz files.

Usage: python footprint.py <folder> <px_in_angstrom> [WxH]
"""
import glob
import json
import os
import sys
from collections import Counter

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

HRAFM = "/home/emilio/Documents/hackaton/hrafm"
HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "library")
LIB_DIRS = ["polyhex", "expert/m6", "expert/m13", "biaryl"]
VDW_PAD = 2.4


def otsu_threshold(img, nbins=256):
    hist, edges = np.histogram(img.ravel(), bins=nbins)
    centers = 0.5 * (edges[:-1] + edges[1:])
    hist = hist.astype(np.float64)
    w0 = np.cumsum(hist)
    w1 = w0[-1] - w0
    m0 = np.cumsum(hist * centers)
    mt = m0[-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        mu0 = m0 / w0
        mu1 = (mt - m0) / w1
        between = w0 * w1 * (mu0 - mu1) ** 2
    between = np.nan_to_num(between)
    return centers[int(np.argmax(between))]


def pca_extents(xy):
    """Extents (max-min) along principal axes (descending variance) of Nx2 points."""
    xy = np.asarray(xy, dtype=np.float64)
    if len(xy) < 2:
        return 0.0, 0.0
    c = xy - xy.mean(axis=0)
    cov = np.cov(c.T)
    w, v = np.linalg.eigh(cov)
    v = v[:, np.argsort(w)[::-1]]
    proj = c @ v
    ext = proj.max(axis=0) - proj.min(axis=0)
    return float(ext[0]), float(ext[1])


def measure_real(folder, px, frame_size=None):
    files = sorted(glob.glob(os.path.join(HRAFM, folder, "*.png")))
    if not files:
        raise FileNotFoundError("no png in %s" % os.path.join(HRAFM, folder))
    imgs = []
    for f in files:
        im = Image.open(f).convert("L")
        imgs.append((im.size, np.asarray(im, dtype=np.float64)))
    if frame_size:
        w, h = (int(s) for s in str(frame_size).lower().split("x"))
        keep = [a for s, a in imgs if s == (w, h)]
        if not keep:
            raise ValueError("no images of size %s in %s" % (frame_size, folder))
    else:
        common = Counter(s for s, _ in imgs).most_common(1)[0][0]
        keep = [a for s, a in imgs if s == common]
    med = np.median(np.stack(keep, axis=0), axis=0)
    sig = np.abs(med - ndi.gaussian_filter(med, sigma=25))
    sig = ndi.gaussian_filter(sig, sigma=3)
    mask = sig > otsu_threshold(sig)
    lab, n = ndi.label(mask)
    if n == 0:
        raise RuntimeError("empty mask for %s" % folder)
    sizes = ndi.sum(mask, lab, index=np.arange(1, n + 1))
    comp = lab == (1 + int(np.argmax(sizes)))
    ys, xs = np.nonzero(comp)
    ext = pca_extents(np.stack([xs, ys], axis=1))
    length = (ext[0] + 1) * px
    width = (ext[1] + 1) * px
    area = float(comp.sum()) * px * px
    return {"length": float(length), "width": float(width), "area": area}


def measure_candidate(xyz_path):
    pts = []
    with open(xyz_path) as fh:
        lines = fh.read().splitlines()
    for ln in lines[2:]:
        t = ln.split()
        if len(t) < 4 or t[0].upper() == "H":
            continue
        pts.append((float(t[1]), float(t[2])))
    if not pts:
        raise ValueError("no heavy atoms in %s" % xyz_path)
    l, w = pca_extents(np.array(pts))
    return {"length": l + VDW_PAD, "width": w + VDW_PAD}


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    folder = sys.argv[1]
    px = float(sys.argv[2])
    frame = sys.argv[3] if len(sys.argv) > 3 else None
    real = measure_real(folder, px, frame)
    print("%s: length %.2f A, width %.2f A, area %.1f A^2"
          % (folder, real["length"], real["width"], real["area"]))
    out = {}
    stats = {}
    for d in LIB_DIRS:
        files = sorted(glob.glob(os.path.join(LIB, d, "*.xyz")))
        if not files:
            continue
        nok = 0
        for f in files:
            m = measure_candidate(f)
            d_len = m["length"] - real["length"]
            d_wid = m["width"] - real["width"]
            ok = bool(abs(d_len) <= 0.25 * real["length"]
                      and abs(d_wid) <= 0.35 * real["width"])
            key = os.path.splitext(os.path.basename(f))[0]
            if key in out:
                key = d + "/" + key
            out[key] = {"length": m["length"], "width": m["width"],
                        "d_len": d_len, "d_wid": d_wid, "ok": ok}
            nok += ok
        stats[d] = (nok, len(files))
    path = os.path.join(LIB, "footprint_%s.json" % folder)
    with open(path, "w") as fh:
        json.dump(out, fh, indent=1)
    for d, (nok, n) in stats.items():
        print("%s: %d/%d candidates ok" % (d, nok, n))
    print("wrote %s" % path)


if __name__ == "__main__":
    main()

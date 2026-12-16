#!/usr/bin/env python
"""Convert raw NetCDF Freq scans into label-free 8-bit grayscale image stacks.

Usage: python rawdata.py <png_folder_name> <raw_dir> <out_folder_name>
  e.g. python rawdata.py meteorite1 /tmp/ncall/M1 raw_meteorite1

For each PNG in hrafm/<png_folder_name>/ the scan number ('Ar5x-NNN') selects
<raw_dir>/*Ar5x-NNN-Xp-McBSP-Freq.nc. The PNG is a crop of that scan at the same
pixel size; the crop is located by normalised cross-correlation and the matching
raw crop is written to hrafm/<out_folder_name>/<same filename> as an 'L' PNG
(1st..99th percentile of the crop mapped to 0..255). A meta.json is written next
to the images.
"""
import glob
import json
import os
import re
import sys

import numpy as np
from PIL import Image

HRAFM = "/home/emilio/Documents/hackaton/hrafm"
META_VARS = ("rangez", "dz", "offsetx", "offsety")


def natural_key(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def scalar(ds, name):
    """Return a python float for a scalar NetCDF variable, or None if absent/masked."""
    if name not in ds.variables:
        return None
    v = np.ma.asarray(ds.variables[name][:])
    if v.size != 1 or np.ma.is_masked(v):
        return None
    f = float(v.reshape(-1)[0])
    return f if np.isfinite(f) else None


def ncc_map(raw, tmpl):
    """Normalised cross-correlation of tmpl over raw ('valid' offsets)."""
    try:
        from skimage.feature import match_template
        return match_template(raw, tmpl)
    except ImportError:
        from scipy.signal import fftconvolve
        th, tw = tmpl.shape
        t = tmpl - tmpl.mean()
        tnorm = np.sqrt((t ** 2).sum())
        num = fftconvolve(raw, t[::-1, ::-1], mode="valid")
        ones = np.ones_like(t)
        s1 = fftconvolve(raw, ones, mode="valid")
        s2 = fftconvolve(raw ** 2, ones, mode="valid")
        var = np.maximum(s2 - s1 ** 2 / t.size, 0.0)
        den = np.sqrt(var) * tnorm
        return np.where(den > 1e-12, num / np.maximum(den, 1e-12), 0.0)


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    png_name, raw_dir, out_name = sys.argv[1:4]
    from netCDF4 import Dataset

    src_dir = os.path.join(HRAFM, png_name)
    out_dir = os.path.join(HRAFM, out_name)
    pngs = sorted(glob.glob(os.path.join(src_dir, "*.png")), key=lambda p: natural_key(os.path.basename(p)))
    if not pngs:
        sys.exit(f"no PNGs found in {src_dir}")
    os.makedirs(out_dir, exist_ok=True)

    meta = []
    for png in pngs:
        fname = os.path.basename(png)
        m = re.search(r"Ar5x-(\d+)", fname)
        if not m:
            print(f"WARNING: no scan number in {fname}, skipped")
            continue
        scan = m.group(1)
        hits = sorted(glob.glob(os.path.join(raw_dir, f"*Ar5x-{scan}-Xp-McBSP-Freq.nc")))
        if not hits:
            print(f"WARNING: no raw file for scan {scan} ({fname}), skipped")
            continue
        raw_file = hits[0]

        ds = Dataset(raw_file)
        field = np.ma.filled(np.ma.squeeze(ds.variables["FloatField"][:]).astype(np.float64), np.nan)
        field = np.squeeze(field)
        if field.ndim != 2:
            print(f"WARNING: {raw_file} FloatField is not 2D after squeeze {field.shape}, skipped")
            ds.close()
            continue
        ny, nx = field.shape
        rangex = scalar(ds, "rangex")
        dimx = int(ds.dimensions["dimx"].size) if "dimx" in ds.dimensions else nx
        px = rangex / dimx if rangex is not None else None
        extra = {k: scalar(ds, k) for k in META_VARS}
        ds.close()

        field = np.where(np.isfinite(field), field, np.nanmean(field))
        tmpl = np.asarray(Image.open(png).convert("L"), dtype=np.float64)
        th, tw = tmpl.shape
        if th > ny or tw > nx:
            print(f"WARNING: PNG {fname} ({th}x{tw}) larger than raw scan ({ny}x{nx}), skipped")
            continue

        ncc = ncc_map(field - field.mean(), tmpl - tmpl.mean())
        oy, ox = np.unravel_index(int(np.argmax(ncc)), ncc.shape)
        peak = float(ncc[oy, ox])

        crop = field[oy:oy + th, ox:ox + tw]
        lo, hi = np.percentile(crop, [1, 99])
        if hi <= lo:
            hi = lo + 1e-12
        img = np.clip((crop - lo) / (hi - lo) * 255.0, 0, 255).round().astype(np.uint8)
        Image.fromarray(img, mode="L").save(os.path.join(out_dir, fname))

        meta.append({
            "png": fname,
            "raw_file": raw_file,
            "px_A": px,
            "crop_offset_yx": [int(oy), int(ox)],
            "match_ncc": peak,
            **extra,
        })
        print(f"{fname}\tpx={px if px is None else round(px, 4)}\tncc={peak:.3f}")

    with open(os.path.join(out_dir, "meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print(f"wrote {len(meta)} images + meta.json to {out_dir}")


if __name__ == "__main__":
    main()

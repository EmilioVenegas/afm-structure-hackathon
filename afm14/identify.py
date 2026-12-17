"""One-command structure proposal from a folder of NC-AFM slice images.

Simulates every candidate molecule with PPAFM (via rank_candidates.py), ranks them over scale, rotation, mirror and shift,
turns the margin into a calibrated confidence, optionally checks for side groups, and writes report.html with the real
slices next to the simulated slices of the proposed molecule.

usage: ~/.conda/envs/omtra/bin/python identify.py <folder> [--library polyhex|chains|all] [--scales 0.11,0.12,0.13,0.14]
                                                    [--size WxH] [--sidegroups] [--out DIR] [--reuse]
<folder> is looked up relative to the current directory, then in ../hrafm/. Output: <out>/report.html, report.json,
core.json (scores), events.jsonl (timestamped console log).
"""
import argparse, base64, datetime, glob, io, json, os, shutil, subprocess, sys, time
from collections import Counter
from PIL import Image
from rdkit import Chem
from rdkit.Chem import rdMolDescriptors
from report_utils import *
import sidegroups

SCORER = os.environ.get('SCORER_PY', os.path.expanduser('~/Documents/hackaton/Graph-AFM/.venv/bin/python'))
SKIP = (' PACKAGE_PATH', ' CPP_PATH', 'OCLEnvironment', ' i_platform', 'loadSpecies')
LIBS = {'polyhex': 'library/polyhex/*.xyz', 'chains': 'library/biaryl/*_flat.xyz,library/biaryl_ads/*.xyz'}
LIBS['all'] = LIBS['polyhex'] + ',' + LIBS['chains']
LIBDIRS = ['library/polyhex', 'library/biaryl', 'library/biaryl_ads', 'library/expert_ads/m13', 'library/expert_ads/m6',
           'library/iso_C37H26O', 'library/toat/toat_q0', 'library/toat/toatx_q0'] + sorted(glob.glob(R('library/sg_cpt_*')))

T0 = time.time()
EV = None


def log(text, prefix='[identify] '):
    line = prefix + text
    print(line, file=sys.__stdout__, flush=True)
    EV.write(json.dumps({'t': round(time.time() - T0, 2), 'line': line}) + '\n'); EV.flush()


def run_scorer(cmd, what):
    """Run a SCORER-side script, streaming its output into the log. Returns True on success."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, cwd=HERE)
    tail = []
    for l in p.stdout:
        l = l.rstrip('\n')
        if not l.strip() or l.startswith(SKIP):
            continue
        tail.append(l); log(l, '  │ ')
    if p.wait() != 0:
        log(f'{what} failed (exit {p.returncode}); last lines:')
        for l in tail[-20:]:
            print(l)
        return False
    return True


class Tee:
    """Route print() output of in-process library code (sidegroups) into the log."""
    def __init__(self): self.buf = ''
    def write(self, s):
        self.buf += s
        while '\n' in self.buf:
            l, self.buf = self.buf.split('\n', 1)
            if l.strip(): log(l, '  │ ')
    def flush(self): pass


def step(n, title):
    global ST
    log(f'step {n}/6: {title}'); ST = time.time()


def done():
    log(f'  done in {time.time() - ST:.1f} s')


def b64(path):
    return 'data:image/png;base64,' + base64.b64encode(open(path, 'rb').read()).decode()


def formula_of(m):
    try:
        return rdMolDescriptors.CalcMolFormula(Chem.AddHs(m))
    except Exception:
        return '?'


def main():
    global EV
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('folder')
    ap.add_argument('--library', default='polyhex', choices=list(LIBS))
    ap.add_argument('--scales', default='0.11,0.12,0.13,0.14')
    ap.add_argument('--size', default=None)
    ap.add_argument('--sidegroups', action='store_true')
    ap.add_argument('--out', default=None)
    ap.add_argument('--reuse', action='store_true')
    a = ap.parse_args()

    folder = os.path.abspath(a.folder if os.path.exists(a.folder) else os.path.join(HERE, '..', 'hrafm', a.folder))
    base = os.path.basename(folder.rstrip('/'))
    out = os.path.abspath(a.out or R(f'runs/identify/{base}'))
    os.makedirs(out, exist_ok=True)
    EV = open(os.path.join(out, 'events.jsonl'), 'w')
    imgs = sorted(f for ext in ('png', 'jpg', 'jpeg') for f in glob.glob(os.path.join(folder, '*.' + ext)))
    if len(imgs) < 1:
        log(f'need at least 1 slice image in {folder}'); sys.exit(1)
    os.chdir(HERE)
    size_args = ['--size', a.size] if a.size else []
    libglob = LIBS[a.library]
    CORE, SG = os.path.join(out, 'core.json'), os.path.join(out, 'sg.json')

    step(1, 'load')
    log(f'  folder      {folder}')
    log(f'  slices      {len(imgs)}  frame sizes {dict(Counter("%dx%d" % Image.open(f).size for f in imgs))}')
    ncand = sum(len(glob.glob(p)) for p in libglob.split(','))
    log(f'  library     {libglob}  ({ncand} candidates)')
    done()

    step(2, 'score frameworks (PPAFM simulation of every candidate, correlation over scale, rotation, mirror, shift)')
    if a.reuse and os.path.exists(CORE):
        log(f'  reusing {CORE}')
    elif not run_scorer([SCORER, 'rank_candidates.py', folder, libglob, CORE, '--scales', a.scales, '--cfg', 'old', '--mask', '1', '--linear', '1'] + size_args, 'scoring'):
        sys.exit(1)
    done()

    step(3, 'rank')
    core = json.load(open(CORE))
    D = distinct(core['stage1']); S = summary(D)
    mols = {}
    for i, (k, sc, px) in enumerate(D[:3]):
        mols[k] = mol_of(k, LIBDIRS)
        log(f'  #{i + 1} {k.removesuffix(".xyz"):24s} {formula_of(mols[k]) if mols[k] is not None else "?":10s} {sc:.3f}')
    log(f'  margin {S["margin"]:+.3f}  z {S["z"]:.1f}  P(correct) {S["p_correct"]:.2f}  -> ' + ('ACCEPT' if S['accept'] else 'low confidence'))
    done()

    sgres, sg_msg, best_name = None, None, None
    top = D[0][0].removesuffix('.xyz')
    if a.sidegroups:
        step(4, 'side groups (CH3, C2H5, OH, OCH3, CHO, NH2, Cl, Br, ring N at every edge site)')
        sgdir = R(f'library/sg_identify_{base}')
        shutil.rmtree(sgdir, ignore_errors=True); os.makedirs(sgdir)
        LIBDIRS.append(sgdir)
        n = 0
        old, sys.stdout = sys.stdout, Tee()
        try:
            for k, _, _ in D[:3]:
                n += sidegroups.variants(find(k, LIBDIRS), sgdir, list(sidegroups.GROUPS))
        finally:
            sys.stdout = old
        log(f'  {n} side-group variants for the top 3 frameworks')
        if not os.path.exists(os.path.join(sgdir, f'{top}__H.xyz')):
            sg_msg = 'side-group variants could not be built'; log('  ' + sg_msg)
        else:
            sgpat = os.path.relpath(os.path.join(sgdir, '*.xyz'), HERE)
            if a.reuse and os.path.exists(SG):
                log(f'  reusing {SG}')
            elif not run_scorer([SCORER, 'rank_candidates.py', folder, sgpat, SG, '--scales', a.scales, '--cfg', 'old', '--mask', '1', '--linear', '1'] + size_args, 'side-group scoring'):
                sys.exit(1)
            S1 = json.load(open(SG))['stage1']
            bare = S1[top + '__H.xyz'][0]
            best_name, best = max(((k, v[0]) for k, v in S1.items() if k.startswith(top + '__') and not k.endswith('__H.xyz')), key=lambda kv: kv[1])
            gain = best - bare
            sgres = dict(core=top, best_variant=best_name.removesuffix('.xyz'), gain=gain, p_group=p_group(gain), present=bool(gain > SIDEGROUP_GAIN), bare_score=bare, best_score=best)
            log(f'  best side-group variant {sgres["best_variant"]} gain {gain:+.3f} P(group) {sgres["p_group"]:.2f} -> ' + ('present' if sgres['present'] else 'none'))
        done()
    else:
        step(4, 'side groups: skipped (use --sidegroups)'); done()

    step(5, 'real vs simulated slices')
    images = {}

    # large molecules are not centred after alignment: show the whole 192 px field instead of the central 140
    crop = '192' if mols[D[0][0]] is not None and mols[D[0][0]].GetNumHeavyAtoms() > 28 else '140'

    def sbs(rj, name, png, title):
        if run_scorer([SCORER, 'sidebyside.py', folder, rj, name, os.path.join(out, png), '--title', title, '--crop', crop] + size_args, png):
            images[png.removesuffix('.png')] = png
        else:
            log(f'  warning: {png} not produced; the report omits it')

    r10 = min(9, len(D) - 1)
    sbs(CORE, D[0][0], 'sbs_top1.png', f'Best candidate: {top}   score {D[0][1]:.2f}')
    sbs(CORE, D[r10][0], 'sbs_rank10.png', f'Rank {r10 + 1} (wrong candidate): {D[r10][0].removesuffix(".xyz")}   score {D[r10][1]:.2f}')
    if sgres and sgres['present']:
        sbs(SG, best_name, 'sbs_group.png', f'With a side group ({sgres["best_variant"].split("__")[1]})   score {sgres["best_score"]:.2f}')
        sbs(SG, top + '__H.xyz', 'sbs_bare.png', f'Bare framework: {top}   score {sgres["bare_score"]:.2f}')
    done()

    step(6, 'report')
    cands = []
    for i, (k, sc, px) in enumerate(D[:3]):
        m = mols[k]
        cands.append(dict(rank=i + 1, name=k.removesuffix('.xyz'), formula=formula_of(m) if m is not None else '?',
                          smiles=Chem.MolToSmiles(m) if m is not None else '?', score=sc, px=px, gap_to_top=D[0][1] - sc))
    dm, dl = [mols[k] for k, _, _ in D[:3]], [f'{c["rank"]}. {c["name"]}  {c["formula"]}  score {c["score"]:.3f}' for c in cands]
    if sgres and sgres['present']:
        dm.append(mol_of(best_name, LIBDIRS)); dl.append(f'+ group: {sgres["best_variant"]}  gain {sgres["gain"]:+.3f}')
    draw(dm, dl, os.path.join(out, 'structures.png')); images['structures'] = 'structures.png'
    rep = dict(folder=folder, n_slices=len(imgs), settings=dict(library=a.library, scales=a.scales, size=a.size), candidates=cands,
               margin=S['margin'], z=S['z'], p_correct=S['p_correct'], accept=S['accept'], sidegroup=sgres, images=images)
    json.dump(rep, open(os.path.join(out, 'report.json'), 'w'), indent=1)
    path = write_html(out, base, a, imgs, rep, cands, sgres, sg_msg)
    done()
    log(f'report: {path}')


def write_html(out, base, a, imgs, rep, cands, sgres, sg_msg):
    I = rep['images']
    fig = lambda key, cap: f'<figure><img src="{b64(os.path.join(out, I[key]))}"><figcaption>{cap}</figcaption></figure>' if key in I else ''
    thumbs = []
    for f in imgs[:10]:
        im = Image.open(f).convert('RGB'); im = im.resize((max(1, round(im.width * 140 / im.height)), 140))
        buf = io.BytesIO(); im.save(buf, 'PNG')
        thumbs.append(f'<img src="data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}" title="{os.path.basename(f)}">')
    c0 = cands[0]
    badge = '<span class="badge ok">ACCEPT</span>' if rep['accept'] else '<span class="badge warn">LOW CONFIDENCE</span>'
    rows = ''.join(f'<tr><td>{c["rank"]}</td><td>{c["name"]}</td><td>{c["formula"]}</td><td><code>{c["smiles"]}</code></td><td>{c["score"]:.3f}</td><td>{c["gap_to_top"]:.3f}</td></tr>' for c in cands)
    sg = ''
    if a.sidegroups:
        if sgres:
            v = 'side group present' if sgres['present'] else 'no side group'
            sg = (f'<section id="sidegroup"><h2>Side group check</h2><p>Best variant <b>{sgres["best_variant"]}</b>: score gain {sgres["gain"]:+.3f} over the bare framework, '
                  f'P(group) {sgres["p_group"]:.2f}. Verdict: <b>{v}</b>.</p>'
                  + (f'<div class="pair">{fig("sbs_bare", "without the group")}{fig("sbs_group", "with the group")}</div>' if sgres['present'] else '') + '</section>')
        else:
            sg = f'<section id="sidegroup"><h2>Side group check</h2><p>{sg_msg}</p></section>'
    html = f'''<!doctype html><html><head><meta charset="utf-8"><title>Structure proposal: {base}</title><style>
body{{background:#ffffff;color:#1f2328;font-family:system-ui,-apple-system,"Segoe UI",Helvetica,Arial,sans-serif;max-width:1100px;margin:0 auto;padding:24px 32px;line-height:1.5}}
h1{{margin:0}} h2{{border-bottom:1px solid #d0d7de;padding-bottom:4px;margin-top:36px}} .sub{{color:#656d76}}
img{{max-width:100%;border-radius:4px}} figure{{margin:12px 0}} figcaption{{color:#656d76;font-size:14px}}
#input img{{height:140px;margin-right:8px}} .big{{font-size:30px;font-weight:600}} .pair{{display:flex;gap:16px}} .pair figure{{flex:1}}
.badge{{padding:3px 12px;border-radius:12px;font-weight:700;font-size:16px;color:#ffffff;vertical-align:middle}} .ok{{background:#1a7f37}} .warn{{background:#bf8700}}
table{{border-collapse:collapse;width:100%}} td,th{{border-bottom:1px solid #d0d7de;padding:6px 10px;text-align:left}} code{{font-size:12px;word-break:break-all}}
</style></head><body>
<section id="header"><h1>Structure proposal: {base}</h1>
<div class="sub">library {rep["settings"]["library"]} · scales {rep["settings"]["scales"]} · size {rep["settings"]["size"] or "all frames"} · {datetime.date.today().isoformat()}</div></section>
<section id="input"><h2>Input slices ({rep["n_slices"]})</h2>{"".join(thumbs)}</section>
<section id="verdict"><h2>Verdict</h2><div class="big">{c0["name"]} &nbsp; {c0["formula"]} &nbsp; {badge}</div>
<p>margin {rep["margin"]:+.3f} · z {rep["z"]:.1f} · P(correct) {rep["p_correct"]:.2f}</p>
<p class="sub">P(correct) is calibrated on 64 simulated trials, half with the true molecule absent.</p></section>
<section id="structures"><h2>Proposed structures</h2>{fig("structures", "Top 3 candidates" + (" and the best side-group variant" if sgres and sgres["present"] else ""))}
<table><tr><th>rank</th><th>name</th><th>formula</th><th>SMILES</th><th>score</th><th>gap to top</th></tr>{rows}</table></section>
<section id="sbs"><h2>Real vs simulated</h2>{fig("sbs_top1", "Real slices (top) and simulated slices of the proposed molecule (bottom), aligned by the scorer")}{fig("sbs_rank10", "Same, for the 10th-ranked candidate")}</section>
{sg}
</body></html>'''
    p = os.path.join(out, 'report.html')
    open(p, 'w').write(html)
    return p


if __name__ == '__main__':
    main()

"""Clean light-mode result figures for the demo video, built from the identify.py outputs (report.json) of TS270 and TS332.
Writes video/figs/verdict_TS270.png and video/figs/sidegroup_TS332.png (1920x1000). Needs RDKit + matplotlib (omtra python)."""
import json, os, re, shutil, subprocess
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from rdkit import Chem
from rdkit.Chem import Draw

HERE = os.path.dirname(os.path.abspath(__file__))
AFM = os.path.abspath(os.path.join(HERE, '..', '..', 'afm14'))
INK, MUTED, GREEN, AMBER, GRAY, LINE = '#1f2328', '#656d76', '#1a7f37', '#bf8700', '#afb8c1', '#d0d7de'
RUN = lambda t: os.path.join(AFM, 'runs', 'identify', f'cpt_CPT_{t}' if t.startswith('TS') else t)   # t: CPT tag (TS270) or a full folder name (raw_meteorite2, TOAT_exp)
plt.rcParams['font.family'] = 'DejaVu Sans'


def mol_image(smiles, size=900):
    m = Chem.MolFromSmiles(smiles)
    for a in m.GetAtoms():                      # bond perception from xyz can leave +/- charges on open-shell frameworks; draw the skeleton only
        a.SetFormalCharge(0); a.SetNoImplicit(False)
    o = Draw.MolDrawOptions(); o.bondLineWidth = 4; o.padding = 0.08; o.setBackgroundColour((1, 1, 1, 1))
    d = Draw.rdMolDraw2D.MolDraw2DCairo(size, size); d.SetDrawOptions(o); d.DrawMolecule(m); d.FinishDrawing()
    import io; from PIL import Image
    return np.asarray(Image.open(io.BytesIO(d.GetDrawingText())).convert('RGB'))


def mathformula(f):
    return '$\\mathbf{' + re.sub(r'(\d+)', r'_{\1}', f) + '}$'


def canvas():
    fig = plt.figure(figsize=(19.2, 10), dpi=100, facecolor='white')
    return fig, fig.add_axes([0, 0, 1, 1], facecolor='white')


def badge(ax, x, y, text, color, w=0.2, h=0.085, size=40):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0,rounding_size=0.02', fc=color, ec='none', transform=ax.transAxes))
    ax.text(x + w / 2, y + h / 2, text, ha='center', va='center', color='white', fontsize=size, fontweight='bold', transform=ax.transAxes)


def verdict(t='TS270'):
    r = json.load(open(os.path.join(RUN(t), 'report.json'))); c = r['candidates'][0]
    fig, ax = canvas(); ax.axis('off')
    img = fig.add_axes([0.04, 0.08, 0.46, 0.84]); img.imshow(mol_image(c['smiles'])); img.axis('off')
    x = 0.55
    ax.text(x, 0.80, 'Proposed structure', fontsize=30, color=MUTED, transform=ax.transAxes)
    ax.text(x, 0.64, mathformula(c['formula']), fontsize=96, color=INK, transform=ax.transAxes, va='center')
    ax.text(x, 0.53, c['name'], fontsize=26, color=MUTED, transform=ax.transAxes)
    p = r['p_correct']
    ax.add_patch(FancyBboxPatch((x, 0.37), 0.38, 0.045, boxstyle='round,pad=0,rounding_size=0.02', fc='#eaeef2', ec='none', transform=ax.transAxes))
    ax.add_patch(FancyBboxPatch((x, 0.37), 0.38 * p, 0.045, boxstyle='round,pad=0,rounding_size=0.02', fc=GREEN if r['accept'] else AMBER, ec='none', transform=ax.transAxes))
    ax.text(x, 0.29, f'{p * 100:.0f} % chance this is right', fontsize=36, color=INK, fontweight='bold', transform=ax.transAxes)
    ax.text(x, 0.235, f'margin {r["margin"]:+.3f}   ·   z {r["z"]:.1f}', fontsize=22, color=MUTED, transform=ax.transAxes)
    if not r['accept']:
        ax.text(x, 0.175, 'lead too small: no commitment', fontsize=24, color=AMBER, transform=ax.transAxes)
    badge(ax, x, 0.07, 'ACCEPT' if r['accept'] else 'LOW CONFIDENCE', GREEN if r['accept'] else AMBER, w=0.2 if r['accept'] else 0.34)
    fig.savefig(os.path.join(HERE, 'figs', f'verdict_{t}.png'), facecolor='white'); plt.close(fig)


def sidegroup(t='TS332'):
    r = json.load(open(os.path.join(RUN(t), 'report.json'))); g = r['sidegroup']
    xyz = os.path.join(AFM, 'library', f'sg_identify_cpt_CPT_{t}', g['best_variant'] + '.xyz')
    smi = open(xyz).read().split('\n')[1].split()[0]
    fig, ax = canvas(); ax.axis('off')
    bx = fig.add_axes([0.07, 0.16, 0.36, 0.62], facecolor='white')
    vals = [g['bare_score'], g['best_score']]; cols = [GRAY, GREEN if g['present'] else GRAY]
    bx.bar([0, 1], vals, width=0.62, color=cols)
    bx.set_xlim(-0.6, 1.6); bx.set_ylim(0, 1)
    bx.set_xticks([0, 1]); bx.set_xticklabels(['bare\nframework', 'with a\nside group'], fontsize=26, color=INK)
    bx.set_yticks([]); [s.set_visible(False) for s in bx.spines.values()]; bx.spines['bottom'].set_visible(True); bx.spines['bottom'].set_color(LINE)
    bx.tick_params(axis='x', length=0, pad=12)
    for i, v in enumerate(vals):
        bx.text(i, v + 0.02, f'{v:.2f}', ha='center', fontsize=40, fontweight='bold', color=INK)
    bx.annotate('', xy=(1.43, vals[1]), xytext=(1.43, vals[0]), arrowprops=dict(arrowstyle='<->', color=INK, lw=2.5))
    bx.text(1.47, (vals[0] + vals[1]) / 2, f'+{g["gain"]:.2f}', fontsize=34, color=GREEN, fontweight='bold', va='center')
    ax.text(0.07, 0.86, 'How well the simulation matches the image', fontsize=28, color=MUTED, transform=ax.transAxes)
    x = 0.55
    img = fig.add_axes([0.50, 0.30, 0.46, 0.56]); img.imshow(mol_image(smi)); img.axis('off')
    ax.text(x + 0.02, 0.24, 'Side group present' if g['present'] else 'No side group', fontsize=46, fontweight='bold', color=GREEN if g['present'] else AMBER, transform=ax.transAxes)
    ax.text(x + 0.02, 0.16, 'its exact type is not resolved' if g['present'] else '', fontsize=28, color=MUTED, transform=ax.transAxes)
    fig.savefig(os.path.join(HERE, 'figs', f'sidegroup_{t}.png'), facecolor='white'); plt.close(fig)


def sbs_first_slice(t='TS332'):
    """Landscape real | simulated | overlay panels for the first real slice only (the 2-slice report figure is too tall for a video frame)."""
    scorer = os.environ.get('SCORER_PY', os.path.expanduser('~/Documents/hackaton/Graph-AFM/.venv/bin/python'))
    g = json.load(open(os.path.join(RUN(t), 'report.json')))['sidegroup']
    folder = os.path.join(AFM, '..', 'hrafm', f'cpt_CPT_{t}')
    if all(os.path.exists(os.path.join(HERE, 'figs', f'sbs_{k}_{t}.png')) for k in ('bare', 'group')) and not os.environ.get('REGEN_SBS'):
        return   # needs the GPU: reuse the panels unless REGEN_SBS=1
    for tag, name, title in (('bare', g['core'] + '__H.xyz', f'Bare framework   score {g["bare_score"]:.2f}'),
                             ('group', g['best_variant'] + '.xyz', f'With a side group   score {g["best_score"]:.2f}')):
        subprocess.run([scorer, 'sidebyside.py', folder, os.path.join(RUN(t), 'sg.json'), name, os.path.join(HERE, 'figs', f'sbs_{tag}_{t}.png'),
                        '--title', title, '--crop', '192', '--slices', '1'], cwd=AFM, check=True, stdout=subprocess.DEVNULL)


def main():
    os.makedirs(os.path.join(HERE, 'figs'), exist_ok=True)
    for t in ('TS270', 'raw_meteorite2', 'TOAT_exp'):
        shutil.copy(os.path.join(RUN(t), 'sbs_top1.png'), os.path.join(HERE, 'figs', f'sbs_top1_{t}.png'))
    verdict('TS270'); verdict('raw_meteorite2'); verdict('TOAT_exp'); sidegroup('TS332'); sbs_first_slice('TS332')


if __name__ == '__main__':
    main()

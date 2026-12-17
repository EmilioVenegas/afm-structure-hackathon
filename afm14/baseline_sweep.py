import sys, itertools, numpy as np, torch
sys.path.insert(0,'../Graph-AFM/scripts'); sys.path.insert(0,'.')
import os; os.chdir('../Graph-AFM/scripts')
from predict_real import *
sys.path.insert(0,'../../afm14')
from evalgraph import *
xyz,cls=read_xyz('../data/ptcda.xyz')
raw=load_stack('../../hrafm/PTCDA', r'_Z(\d+)\.png', 15)
rows=[]
for inv,rev,start,w in itertools.product([False,True],[False,True],range(0,6),['random','y','z']):
    st=255-raw if inv else raw
    zi=list(range(start,start+10)); zi=zi[::-1] if rev else zi
    torch.manual_seed(0)
    X,out,box=run(st,zi,[w],192); g=out[w]
    if len(g.atoms)<3: continue
    P=g.array(xyz=True)
    r=evaluate(P[:,:2],[a.class_index for a in g.atoms],xyz,cls)
    rows.append((r['recall_heavy'],r['recall'],inv,rev,start,w,fmt(r)))
rows.sort(key=lambda x:-x[0])
for r in rows[:8]: print(r[2:])

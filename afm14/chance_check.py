import sys,numpy as np,torch,itertools
from evalgraph import *
import realdata as rd
xyz,cls=read_xyz('../Graph-AFM/data/ptcda.xyz')
ref=xyz[:,:2]-xyz[:,:2].mean(0); w,h=(ref.max(0)-ref.min(0))
rng=np.random.default_rng(1)
def chance(n,tol,trials=80):
    rs=[]
    for _ in range(trials):
        p=rng.uniform(-0.65,0.65,(n,2))*[w,h]; c=rng.choice(5,n,p=[.15,.6,.05,.15,.05])
        keep=[]
        for i in range(n):
            if all(np.linalg.norm(p[i]-p[j])>1.0 for j in keep): keep.append(i)
        rs.append(evaluate(p[keep],c[keep],xyz,cls,tol=tol)['recall_heavy'])
    return np.mean(rs),np.percentile(rs,95),np.max(rs)
stack=rd.load_stack('../hrafm/PTCDA','*_Z*.png')
models={'pretrained':'random','ft_step1000':'runs/ft1/step1000.pth','ft_step1250':'runs/ft1/step1250.pth'}
for tol in (0.6,0.4):
    cm=chance(35,tol); print(f'tol {tol}: chance(35 atoms) heavy-recall mean {cm[0]:.2f} p95 {cm[1]:.2f} max {cm[2]:.2f}',flush=True)
    for name,m in models.items():
        model=rd.load_model(m,'cuda'); rows=[]
        for inv,rev,start in itertools.product([True,False],[False,True],[0,2,4]):
            zi=list(range(start,start+10))[::-1 if rev else 1]
            X,box=rd.prepare(stack,zi,invert=inv); P,c,_=rd.predict(model,X,box)
            if len(c)<3: continue
            r=evaluate(P[:,:2],c,xyz,cls,tol=tol); rows.append((r['recall_heavy'],r['n_pred'],r['precision']))
        rows.sort(reverse=True); a=np.array(rows)
        print(f'  {name:12s} best heavy-recall {a[0,0]:.2f} (n_pred {int(a[0,1])}) | median over {len(a)} cfgs {np.median(a[:,0]):.2f} | #cfgs above chance p95: {(a[:,0]>cm[1]).sum()}',flush=True)

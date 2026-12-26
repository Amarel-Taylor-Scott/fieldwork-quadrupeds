"""Estimate a changing tangent from a partially visible midline.

Use an exponentially relaxing slope. Its integral is linear in both
coefficients. Pick decay and temporal detail by alternating the two
development strides. The final interval cannot enter this search.
"""
from itertools import product
from argparse import ArgumentParser
from pathlib import Path
import numpy as np
from tools.settings import configure, ROOT, read, encode, file_hash


def basis(x,phase,scale,order):
    modes=[np.ones_like(phase)]
    for k in range(1,order+1):
        a=2*np.pi*k*phase
        modes.extend([np.sin(a),np.cos(a)])
    rise=scale*(-np.expm1(-x/scale))
    return np.column_stack([f*w for f in (rise,x) for w in modes])


def solve(X,y,weight,p):
    penalties=np.full(X.shape[1],weight)
    penalties[::X.shape[1]//2]=p['ridge']
    W=np.ones(len(X))
    for _ in range(p['iterations']):
        Wt=X.T*W
        beta=np.linalg.solve(Wt@X+np.diag(penalties),Wt@y)
        W=p['huber']/np.maximum(np.abs(X@beta-y),p['huber'])
    return beta


def build():
    settings=configure('extension','tracking','posture')[1]
    key=settings['posture']['profile']
    c=settings['tracking']['marks'][key]
    p=settings['extension']['envelope']
    raw=read(ROOT/'studies/outline.json')
    timing=read(ROOT/'studies/stride.json')
    if c['sha256']!=raw['sha256'] or timing['sha256']!=c['sha256'] or timing['frames'][1]>=c['check'][0]:
        raise ValueError('Unknown source for the midline')
    trial=timing['choice']['travel']
    training=[row for row in raw['samples'] if timing['frames'][0]<=row['frame']<=timing['frames'][1]]
    if raw['stations']!=p['stations']:
        raise ValueError('Sampling positions differ')
    depths=np.array([row['depth'] for row in training],float)
    count=np.isfinite(depths).sum(axis=0)
    r,col=np.where(np.isfinite(depths)&(count>=p['minCount']))
    frame=np.array([row['frame'] for row in training])[r]
    left=frame<=c['fit'][1]
    if not 0<left.sum()<len(left):
        raise ValueError('Both training intervals are required')
    phase=(frame-c['swingCenter'])/trial['cycle']
    x,y=np.asarray(raw['stations'])[col],depths[r,col]
    grid=[]
    for scale,order,weight in product(p['decay'],p['harmonics'],p['penalty']):
        X=basis(x,phase,scale,order)
        errors=[]
        for use in (left,~left):
            beta=solve(X[use],y[use],weight,p)
            errors.append(float(np.abs(X[~use]@beta-y[~use]).mean()))
        grid.append((np.mean(errors),scale,order,weight))
    error,scale,order,weight=min(grid)
    X=basis(x,phase,scale,order)
    beta=solve(X,y,weight,p)
    return dict(source=c['source'],sha256=c['sha256'],frames=timing['frames'],stations=raw['stations'],
                accepted=count.tolist(),n=len(y),trials=len(grid),validation=round(float(error),p['digits']),
                scale=scale,order=order,weight=weight,components=beta.reshape(2,-1).round(p['digits']).tolist(),
                limit=float(np.max(x)),**{k:p[k] for k in ('flex','residual','minSlopeFit','maxSlopeFit')})


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'studies/sweep.json')
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    result=build()
    if args.verify:
        if read(args.output)!=result:
            raise ValueError('Curve differs from the installed fit')
    else:
        with args.output.open('xb') as f:
            f.write(encode(result)+b'\n')
    print(result)
    print(args.output.name,file_hash(args.output))

"""Fit bounded, endpoint-preserving swing curves from earlier toe marks."""
from argparse import ArgumentParser
from collections import Counter
import csv
from pathlib import Path
from statistics import median
from math import pi, sin, hypot
from . import trail
from tools.settings import ROOT, configure, file_hash, digest, encode, read


def marks(name,first,last):
    with (ROOT/'studies/marks'/name).open() as file:
        items=[{k:int(v) for k,v in r.items()} for r in csv.DictReader(file)]
    keys=[(r['frame'],r['leg']) for r in items]
    if not items or keys!=sorted(set(keys)) or any(not first<=i<=last or j not in range(4) for i,j in keys):
        raise ValueError('Missing, unsorted or out-of-window swing marks')
    return items


def label(stamps,rows,track,cal,profile):
    examples=[]
    for r in stamps:
        i,j=r['frame'],r['leg']
        events=[v for v in rows if v['leg']==j]
        lo=next((s for s in reversed(events) if s['last']<i),None)
        hi=next((s for s in events if s['first']>i),None)
        if (not lo or not hi or any(s['first']<=i<=s['last'] for s in events)
            or hi['pan']<=lo['pan'] or not 0<hi['pair']):
            raise ValueError('Expected one complete swing between two contacts')
        a,b=lo['last'],hi['first']
        q=(i-a)/(b-a)
        # The apparent floor can slope across the panning view. Estimate it
        # from the same foot before and after the swing.
        def floor(s):
            return median(k['y']-track[k['frame']]['pan'][1] for k in s['points'])
        ground=(1-q)*floor(lo)+q*floor(hi)+track[i]['pan'][1]
        forward=(r['x']-track[i]['pan'][0]-lo['pan'])/(hi['pan']-lo['pan'])
        lift=(ground-r['y'])/(cal['scales'][i]*profile['gait']['clearance'])
        examples.append(dict(**r,phase=q,advance=forward,lift=lift,ground=ground,
                             previous=a,next=b,swing=hi['pair']))
    return examples


def curve(q,model):
    from .footsteps import ease
    phase=2*q-1
    advance=ease(q)+(4*q*(1-q))**3*(model['arc']+phase*model['tilt'])
    lift=sin(q*pi)**2*(model['height']+phase*model['lean'])
    return advance,lift


def monotone(a,b,c):
    # Divide the derivative by q² (1-q)². The remaining polynomial is
    # quadratic in u = 2q-1. Test the end points and interior extremum.
    def f(u):
        return 30+64*(-3*u*(a+b*u)+b*(1-u*u)/2)
    at=[-1,1]
    if b and abs(3*a)<abs(7*b):
        at.append(-3*a/(7*b))
    return min(f(u) for u in at)>c['minAdvance']


def grid(c):
    start=c.get('start',-(c['steps']-1)*c['increment']/2)
    return [start+k*c['increment'] for k in range(c['steps'])]


def regress(data,c,baseline):
    groups=Counter(r['swing'] for r in data)
    if len(groups)<c['minSwings']:
        raise ValueError('Too few swings to fit')
    # One vote per swing, independent of the number of visible toes.
    result={}
    for attr,skew,target,default in [('arc','tilt','advance',0.),('height','lean','lift',baseline)]:
        h=c[attr]
        samples=[]
        for r in data:
            q=r['phase']
            amp=(4*q*(1-q))**3 if attr=='arc' else sin(pi*q)**2
            origin=q**3*(10+q*(6*q-15)) if attr=='arc' else 0.
            samples.append((r[target]-origin,amp,amp*(2*q-1),1/groups[r['swing']]))
        def loss(a,b):
            error=sum(w*(hypot(h['lossScale'],y-a*x-b*z)-h['lossScale']) for y,x,z,w in samples)
            return error/len(groups)+h['penalty']*((a-default)**2+b*b)
        def allowed(a,b):
            return monotone(a,b,c) if attr=='arc' else a>abs(b)
        _,u,v=min((loss(a,b),a,b) for a in grid(h) for b in grid(c[skew]) if allowed(a,b))
        result[attr]=round(u,c['digits'])
        result[skew]=round(v,c['digits'])
    return result


def inputs():
    from .footsteps import plan
    t,drive,p,track,_,cal,_,_=plan(report=False)
    c=trail.settings()[1]['swing']
    stamps=marks(c['inputs'],t['first'],t['fitEnd'])
    data=label(stamps,trail.positions(through=t['fitEnd'],truncate=True),track,cal,p)
    return t,drive,p,c,data


def fit():
    t,drive,p,c,data=inputs()
    models=[]
    for j,base in enumerate(drive['lift']):
        rows=[r for r in data if r['leg']//2==j]
        models.append(regress(rows,c,base))
    info=dict(shot=t['sha256'],end=t['fitEnd'],inputs=file_hash(ROOT/'studies/marks'/c['inputs']),
              settings=digest(c),examples=digest(data),baseline=drive['lift'])
    return dict(source=info,models=models)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    model=fit()
    target=args.output or ROOT/'studies'/trail.settings()[1]['swing']['model']
    if args.verify:
        if read(target)!=model:
            raise ValueError('Stored swing fit differs from the earlier examples')
    else:
        with target.open('xb') as f:
            f.write(encode(model)+b'\n')
    print(target.name,file_hash(target),model['models'])

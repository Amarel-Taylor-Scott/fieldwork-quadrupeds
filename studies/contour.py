"""Periodic, side-view motion features. Fit the first two strides only."""
from argparse import ArgumentParser
import csv
from pathlib import Path
import numpy as np
from tools.settings import ROOT, configure, read, encode, file_hash
from .transfer import marks


def model(x,y,q,order,penalty,power):
    def design(sample):
        basis=[np.ones_like(sample)]
        for k in range(1,order+1):
            axis=2*np.pi*k*sample
            basis.extend([np.cos(axis),np.sin(axis)])
        return np.column_stack(basis)
    damp=np.diag(np.r_[0,np.repeat(np.arange(1,order+1)**power,2)])
    X=design(x)
    beta=np.linalg.solve(X.T@X+penalty*damp,X.T@y)
    return design(q)@beta


def select(x,y,group,c):
    r=c['regression']
    candidates=[]
    for b in r['bands']:
        for penalty in r['penalty']:
            errors=[]
            for name in np.unique(group):
                train=group!=name
                estimate=model(x[train],y[train],x[~train],b,penalty,r['power'])
                errors.extend(abs(y[~train]-estimate))
            candidates.append((np.mean(errors),b,penalty))
    error,b,p=min(candidates)
    sample=model(x,y,np.linspace(0,1,c['samples']+1),b,p,r['power'])
    if abs(sample[0]-sample[-1])>r['tolerance'] or not np.isfinite(sample).all():
        raise ValueError('Invalid periodic fit')
    return dict(samples=sample.round(c['digits']).tolist(),order=b,penalty=p,
        validation=round(float(error),c['digits']),pairs=len(y))


def build():
    settings=configure('posture','tracking','profiles')[1]
    c=settings['posture']
    key=c['profile']
    profile=settings['profiles'][key]
    config=settings['tracking']['marks'][key]
    trial=read(ROOT/'studies/stride.json')
    if trial['sha256']!=config['sha256'] or trial['frames'][1]>=config['check'][0]:
        raise ValueError('Unexpected source or split')
    a,z=trial['frames']
    source=ROOT/'studies/marks/posterior.csv'
    main={int(r['frame']):r for r in marks(key,config) if a<=int(r['frame'])<=z}
    with source.open() as handle:
        extra=[r for r in csv.DictReader(handle) if a<=int(r['frame'])<=z]
    if list(main)!=[int(r['frame']) for r in extra]:
        raise ValueError('The sample clocks differ')
    tracks={k:[] for k in ['extension','hockDrop','tilt','bend']}
    for r in extra:
        frame=int(r['frame'])
        base=main[frame]
        group='fit' if frame<=config['fit'][1] else 'review'
        phase=(frame-config['swingCenter'])/trial['choice']['travel']['cycle']
        h=config['heading']
        span=h*(int(base['nose_x'])-int(base['tail_x']))
        if not span>0:
            raise ValueError('Bad reference length')
        X,Y=int(r['hock_x']),int(r['hock_y'])
        U,V=int(r['back_x']),int(r['back_y'])
        tracks['extension'].append((phase,-h*(X-int(base['tail_x']))/span,group))
        tracks['hockDrop'].append((phase,(Y-V)/span,group))
        slope=np.arctan2(int(base['withers_y'])-V,-h*(U-int(base['withers_x'])))
        tracks['tilt'].append((phase,slope,group))
        if bool(r['end_x'])!=bool(r['end_y']):
            raise ValueError('Incomplete point')
        if r['end_x']:
            angle=np.arctan2(int(r['end_y'])-Y,h*(int(r['end_x'])-X))
            tracks['bend'].append((phase,angle,group))
    curves={}
    for name,data in tracks.items():
        x,y,groups=map(np.array,zip(*data))
        curves[name]=select(x,y,groups,c)
    rest=np.arctan2(c['back'][1]-config['withers'][1],c['back'][2]-config['withers'][2])
    return dict(profile=key,source=config['source'],frames=[a,z],sha256=trial['sha256'],
        curves=curves,back=c['back'],driver=c['driver'],rest=float(rest),tail=profile['tail']['base'],
        span=profile['tail']['base'][2]-profile['neck']['origin'][2]-profile['nose']['center'][2],
        limits=c['limit'],gain=c['gain'])


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'studies/path.json')
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    result=build()
    if args.verify:
        if read(args.output)!=result:
            raise ValueError('The movement was fitted with another selection')
    else:
        with args.output.open('xb') as f:
            f.write(encode(result)+b'\n')
    for name,v in result['curves'].items():
        print(name,v['pairs'],v['order'],v['penalty'],v['validation'],min(v['samples']),max(v['samples']))
    print(file_hash(args.output))

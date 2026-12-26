"""Measure two lines on a side silhouette. The first two strides set scale."""
from argparse import ArgumentParser
from pathlib import Path
import math
from tools.settings import configure, read, encode, ROOT, file_hash, digest
from tools.marks import load
from .cadence import parameters, frames


def setup():
    spec,pose,mask,_=parameters()
    key=spec['profile']
    stop=spec['trainingThrough']
    early={p['frame']:p for p in load(key+'.csv') if p['frame']<=stop}
    extra={p['frame']:p for p in load('posterior.csv') if p['frame']<=stop}
    if early.keys()!=extra.keys() or not early:
        raise ValueError('Expected paired landmarks in calibration')
    labels={i:{**r,**extra[i]} for i,r in early.items()}
    cfg=configure('axis')[1]['axis']
    evidence=dict(video=pose['sha256'],begin=spec['first'],end=spec['last'],through=stop,
                  scale=digest(list(labels.values())),mask=digest(mask),preset=digest(cfg['extract']))
    return spec,pose,mask,labels,cfg,evidence


def observe(video):
    import numpy as np
    import cv2 as cv
    from .appendage import segment
    from .replay import rounded
    cv.setNumThreads(1)
    spec,c,m,early,cfg,evidence=setup()
    q=cfg['extract']
    if file_hash(video)!=c['sha256']:
        raise ValueError('Incorrect study file')
    side=-c['heading']
    scale=np.median([[side*(p[k+'_x']-p['nose_x']) for k in ('withers','back','tail')]
                     for p in early.values()],axis=0)
    u,v,span=scale
    if not 0<u<v<span:
        raise ValueError('Landmark order reversed')
    samples={}
    for i,im in frames(video,spec['first'],spec['last'],(c['height'],c['width']),c['fps']):
        y,x=np.nonzero(segment(im,m))
        axis=side*x
        head=np.percentile(axis,m['edgePercent'])
        nose=y[axis<head+q['noseBand']]
        shoulder=y[abs(axis-head-u)<=m['band']]
        rump=y[abs(axis-head-v)<=m['band']]
        if min(len(nose),len(shoulder),len(rump))<q['minPoints']:
            raise ValueError('Unusable silhouette')
        a,b=[np.percentile(line,m['topPercent']) for line in (shoulder,rump)]
        angle=math.atan2(a-b,v-u)
        drop=(np.median(nose)-a)/span
        samples[i]=np.array([angle,drop])
    if list(samples)!=list(range(spec['first'],spec['last']+1)):
        raise ValueError('Incomplete camera coverage')
    residual=[]
    for i,r in early.items():
        h=side*(r['tail_x']-r['nose_x'])
        target=[math.atan2(r['withers_y']-r['back_y'],side*(r['back_x']-r['withers_x'])),
                (r['nose_y']-r['withers_y'])/h]
        residual.append(target-samples[i])
    bias=np.median(residual,axis=0)
    values=np.stack(list(samples.values()))+bias
    kernel=q['smooth']
    def neighbors(a,i,r):
        return a[np.arange(i-r,i+r+1).clip(0,len(a)-1)]
    if len(kernel)%2!=1 or min(kernel)<0 or sum(kernel)<q['floor']:
        raise ValueError('Unexpected filter')
    median=np.stack([np.median(neighbors(values,i,q['medianRadius']),axis=0) for i in range(len(values))])
    result=[]
    for j,i in enumerate(samples):
        angle,drop=np.average(neighbors(median,j,len(kernel)//2),weights=kernel,axis=0)
        if abs(angle)>q['maxAngle'] or not q['range'][0]<=drop<=q['range'][1]:
            raise ValueError('Uncertain dorsal mask at frame '+str(i))
        result.append(dict(frame=i,tilt=angle,drop=drop))
    return rounded(dict(evidence=evidence,source=c['source'],scale=scale.tolist(),bias=bias.tolist(),rows=result),m['digits'])


def camera():
    spec,c,m,early,cfg,evidence=setup()
    data=read(ROOT/'studies'/cfg['measurement'])
    if evidence!=data['evidence'] or [r['frame'] for r in data['rows']]!=list(range(spec['first'],spec['last']+1)):
        raise ValueError('Silhouette settings changed')
    return data


def replay(clip):
    """Attach pitch corrections to a pose without changing the step clock."""
    data=camera()
    cfg=configure('axis')[1]['axis']
    fit=read(ROOT/'studies'/cfg['fit'])
    d=fit['controls']
    if (fit['input']!=file_hash(ROOT/'studies'/cfg['measurement'])
        or fit['settings']!=file_hash(ROOT/'config/axis.json')
        or fit['source']!=clip['take'] or data['evidence']['video']!=clip['take']
        or fit['base']!=clip['id'] or clip['id']!=cfg['baseline']
        or len(d)!=len(clip['frames']) or clip['start']!=data['evidence']['begin']):
        raise ValueError('Recompute the posture controls')
    limits=cfg['estimate']['bounds']
    if any(set(row)!=set(limits) or any(not a<=row[k]<=b for k,(a,b) in limits.items()) for row in d):
        raise ValueError('An axial rotation is missing or outside its range')
    frames=[{**frame,**r} for frame,r in zip(clip['frames'],d,strict=True)]
    return {**clip,'id':cfg['clip'],'axial':True,'title':'Five swings · Head and spine','short':'Head and spine',
            'frames':frames,'detail':'The camera measures the back line and muzzle height throughout this shot. '
            'Spine, neck and head follow those changes together. The first two strides set scale. '
            'The paw follows the same toe edge estimates as before. This reconstruction uses the recording.'}


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('video',type=Path)
    parser.add_argument('--verify',action='store_true')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    result=observe(args.video)
    path=args.output or ROOT/'studies'/setup()[4]['measurement']
    if args.verify:
        if result!=read(path):
            raise ValueError('Camera measurements changed')
    else:
        with path.open('xb') as f:
            f.write(encode(result)+b'\n')
    print(len(result['rows']),result['scale'],result['bias'])

"""Recover a pinna exposure trace and check for a reflection on the other side.

The image masks are specific to this one shot. Their thresholds and windows
were selected after visual inspection. They do not estimate a 3D angle.
"""
from argparse import ArgumentParser
import csv
from statistics import mean, median
from pathlib import Path
from itertools import pairwise
from math import hypot
import json
from tools.settings import ROOT, CFG, read, configure, digest, file_hash

COLUMNS=['frame','glint_x','glint_y','glint_px','ear_px']


def settings():
    _,all_settings=configure('attention-study','portrait','blinks')
    a=all_settings['attention-study']
    source=all_settings['portrait']['source']
    reference=all_settings['blinks']
    if reference['source']!=source['sha256'] or reference['rate']!=source['rate']:
        raise ValueError('Reference mismatch')
    if a['frameSpan']!=[reference['events'][k][pos] for k,pos in zip(a['events'],('first','last'),strict=True)]:
        raise ValueError('Review the full recorded interval')
    return a,source,reference


def inspect(video):
    import cv2 as cv
    import numpy as np
    a,source,_=settings()
    if file_hash(video)!=source['sha256']:
        raise ValueError('Use the exact reference edition')
    cv.setNumThreads(1)
    start,end=a['frameSpan']
    rate=source['rate'][0]/source['rate'][1]
    c=a['reflection']
    e=a['exposure']
    eye_x,eye_y,right,lower=c['roi']
    x,y,x1,y1=e['roi']
    kernel=np.ones((1+2*e['radius'],)*2,'uint8')
    rows=[]
    cap=cv.VideoCapture(str(video),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1])
    try:
        if not cap.set(cv.CAP_PROP_POS_FRAMES,start):
            raise ValueError('Cannot locate the first requested frame')
        for f in range(start,end+1):
            ok,im=cap.read()
            if not ok or abs(cap.get(cv.CAP_PROP_POS_MSEC)*rate/1000-f)>.01:
                raise ValueError('Missing frame or changed presentation time')
            patch=im[eye_y:lower,eye_x:right]
            b,_,r=cv.split(patch)
            mask=(patch>np.array(c['channels'])).all(axis=2)&(b>r.astype(float)*c['blueRatio'])
            n,_,stats,centers=cv.connectedComponentsWithStats(mask.astype('uint8'),8)
            spots=[(int(stats[i,4]),round(centers[i,0])+eye_x,round(centers[i,1])+eye_y) for i in range(1,n)]
            size,xg,yg=max(spots,default=(0,None,None))
            b,g,r=cv.split(im[y:y1,x:x1])
            exposed=(r>e['red'])&(r>g.astype(float)*e['ratio'])&(b<r)
            filtered=cv.morphologyEx(exposed.astype('uint8'),cv.MORPH_OPEN,kernel)
            rows.append(dict(zip(COLUMNS,(f,xg,yg,size,int(filtered.sum())),strict=True)))
    finally:
        cap.release()
    return rows


def table(path):
    with path.open() as fp:
        return [{k:int(row[k]) if row[k] else None for k in COLUMNS} for row in csv.DictReader(fp)]


def linear(t,p,q):
    return p[1]+(q[1]-p[1])*(t-p[0])/(q[0]-p[0])


def fit(rows):
    a,source,reference=settings()
    e=a['exposure']
    c=a['reflection']
    if [r['frame'] for r in rows]!=list(range(a['frameSpan'][0],a['frameSpan'][1]+1)):
        raise ValueError('Each frame needs a measurement')
    if any(r['ear_px']<0 or r['glint_px']<0 for r in rows):
        raise ValueError('Negative mask area')
    events={k:reference['events'][k] for k in a['events']}
    omitted={f for event in events.values() for f,_ in event['excluded']}
    usable={r['frame']:r for r in rows if r['frame'] not in omitted}
    gleam={f:r for f,r in usable.items() if c['pixels'][0]<=r['glint_px']<=c['pixels'][1]}
    x,y,w,h=c['roi']
    for r in gleam.values():
        if not(x<=r['glint_x']<w and y<=r['glint_y']<h):
            raise ValueError('Reflection outside search area')
    for (i,u),(j,v) in pairwise(gleam.items()):
        if hypot(u['glint_x']-v['glint_x'],u['glint_y']-v['glint_y'])>c['trackStep']*(j-i):
            raise ValueError('Check reflection identity and speed')
    response={}
    for name,event in events.items():
        closed=[f for f,gap,*_ in event['samples'] if gap==0]
        opposite=[f for f in closed if f in gleam]
        response[name]=dict(closed=closed,otherReflection=opposite,
                            independent=len(closed)>=c['minimumFrames'] and opposite==closed)
    # Fix the initial and terminal states on training frames only.
    # Intervening skipped frames are a check on interpolation within the shot.
    train=[f for f in usable if (f-a['frameSpan'][0])%e['stride']==0 or f==a['frameSpan'][1]]
    check=[f for f in usable if f not in train]
    def base(span):
        low,high=span
        pts=[f for f in train if low<=f<=high]
        return [median(pts),median(usable[f]['ear_px'] for f in pts)]
    start,end=map(base,e['open'])
    down=base(e['folded'])[1]
    if min(start[1],end[1])-down<e['contrast']:
        raise ValueError('The reference no longer separates folded and upright ear states')
    def exposed(f):
        return linear(min(end[0],max(start[0],f)),start,end)
    def scalar(f):
        return min(1,max(0,(exposed(f)-usable[f]['ear_px'])/(exposed(f)-down)))
    values=[scalar(f) for f in train]
    def smooth(i):
        if i==0 or i==len(values)-1:return values[i]
        return values[i]+e['blend']*(values[i-1]+values[i+1]-2*values[i])
    keys=[[f,round(smooth(i),e['digits'])] for i,f in enumerate(train)]
    def estimate(f):
        return next(linear(f,p,q) for p,q in pairwise(keys) if p[0]<=f<=q[0])
    def loss(predict):
        return round(mean(abs(scalar(f)-predict(f)) for f in check),e['digits'])
    return dict(source=source['sha256'],measurements=digest(rows),config=digest(a),
                windows=response,reflections=len(gleam),omitted=sorted(omitted),keys=keys,
                baseline=[start,end],minimum=down,
                check=dict(frames=check,still=loss(lambda f:0),constant=loss(lambda f:median(values)),linear=loss(estimate)))


def run(video=None,create=False):
    a,_,_=settings()
    data=ROOT/'studies/marks'/a['marks']
    model=CFG/a['model']
    if create:
        if not video or data.exists() or model.exists():
            raise ValueError('Use a source video and fresh output paths')
        rows=inspect(video)
        result=fit(rows)
        with data.open('x') as f:
            w=csv.DictWriter(f,fieldnames=COLUMNS,lineterminator='\n')
            w.writeheader()
            w.writerows(rows)
        with model.open('x') as f:
            json.dump(result,f,indent=2,allow_nan=False)
            f.write('\n')
    rows=table(data)
    if video and not create and rows!=inspect(video):
        raise ValueError('Changed masks')
    result=fit(rows)
    if result!=read(model):
        raise ValueError('Changed motion trace')
    print(result['windows'],result['reflections'],len(result['keys']),'keys')
    print(result['check'])


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('--video',type=Path)
    p.add_argument('--create',action='store_true')
    args=p.parse_args()
    run(args.video,args.create)

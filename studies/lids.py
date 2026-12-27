"""Measure a blink in source time. Unknown lid edges remain unknown."""
from argparse import ArgumentParser
import csv
from functools import lru_cache
from itertools import product
import math
from pathlib import Path
from statistics import median
from tools.settings import ROOT, CFG, digest, file_hash, configure, read, encode

KEYS=('close','squeeze','open')


@lru_cache
def settings():
    _,data=configure('portrait','display','profiles')
    c=data['portrait']
    if not all(a>c['fit']['end'] and b>=a for a,b in c['review']):
        raise ValueError('Conflicting measurement intervals')
    return c,data['display']['detail'],data['profiles']['fox']


def smooth(x):
    v=min(1,max(0,x))
    return v*v*(3-2*v)


def fraction(t,params):
    """Fraction of the central lid gap that is visible."""
    close,hold,up=(params[k] for k in KEYS)
    if close<=0 or hold<0 or up<=0:
        raise ValueError('Invalid blink duration')
    if t<close:
        return 1-smooth(t/close)
    return smooth((t-close-hold)/up)


def table(name):
    with (ROOT/'studies/marks'/name).open() as f:
        return list(csv.DictReader(f))


def apertures(rows,window):
    cfg=settings()[0]
    c=cfg['estimate']
    frames=[int(r['frame']) for r in rows]
    if frames!=list(range(window['start'],window['end']+1)):
        raise ValueError('Unexpected timeline')
    track=[]
    w,h=[cfg['source'][k] for k in ('width','height')]
    for frame,row in zip(frames,rows):
        kind=row['visibility']
        empty=[row[k]=='' for k in ('x','top','bottom')]
        if kind in ('repeat','obscured') and all(empty):
            continue
        if kind not in ('clear','soft') or any(empty):
            raise ValueError('Mismatched visibility at '+str(frame))
        x,top,bottom=[int(row[k]) for k in ('x','top','bottom')]
        if not (0<=x<w and 0<=top<=bottom<h):
            raise ValueError('Lid marks out of frame')
        track.append(dict(frame=frame,x=x,top=top,bottom=bottom,gap=bottom-top,weight=c[kind]))
    def rest(pair):
        points=[r['gap'] for r in track if pair[0]<=r['frame']<=pair[1] and r['weight']==c['clear']]
        if len(points)<c['minEndpoint'] or min(points)<=0:
            raise ValueError('Insufficient open observations')
        return median(points)
    before,after=rest(window['before']),rest(window['after'])
    start,end=window['transition']
    if not window['start']<=window['cue']<=start<end<=window['end']:
        raise ValueError('Invalid cue or perspective change')
    for sample in track:
        f=sample['frame']
        span=before+(after-before)*smooth((f-start)/(end-start))
        sample.update(scale=span,value=sample['gap']/span)
    return track


def score(track,cue,param):
    rate=settings()[0]['source']['rate']
    residual=[r['gap']-r['scale']*fraction((r['frame']-cue)*rate[1]/rate[0],param) for r in track]
    return dict(samples=len(track),meanAbsolute=sum(map(abs,residual))/len(track),peak=max(map(abs,residual)),
                bias=sum(residual)/len(track),residual=residual)


def fit_clock(track,window,c,prior,rate):
    def choices(bounds):
        a,b=bounds
        return [i/c['partitions'] for i in range(round(a*c['partitions']),round(b*c['partitions'])+1)]
    # Search in fractional source frames. Times in the saved model are seconds.
    terms=[((r['frame']-window['cue'])*rate[1]/rate[0],r['value'],r['weight']) for r in track]
    total=sum(r[2] for r in terms)
    strength=c['loss']
    def cost(items):
        param=dict(zip(KEYS,(x*rate[1]/rate[0] for x in items)))
        robust=sum(w*strength*(math.hypot(v-fraction(t,param),strength)-strength) for t,v,w in terms)/total
        penalty=sum(((param[k]-prior[k])*rate[0]/rate[1])**2 for k in KEYS)
        return robust+c['regularizer']*penalty/len(KEYS)
    options=[choices(c[k]) for k in KEYS]
    best=min(product(*options),key=cost)
    return {k:round(v*rate[1]/rate[0],c['digits']) for k,v in zip(KEYS,best)}


def edge_points(name,frame):
    records=table(name)
    if any(int(r['frame'])!=frame for r in records):
        raise ValueError('Check contour frame')
    knots=[tuple(int(r[k]) for k in ('x','top','bottom')) for r in records]
    if ([r[0] for r in knots]!=sorted({r[0] for r in knots}) or
        len(knots)<settings()[0]['meridian']['minKnots'] or
        any(a>=b for _,a,b in knots[1:-1]) or any(k[1]!=k[2] for k in [knots[0],knots[-1]])):
        raise ValueError('Invalid eye edge')
    return knots


def contour(points,digits):
    # Center on the observed corner chord. Heights are measured in half-widths.
    left,base,_=points[0]
    right,end,_=points[-1]
    half=(right-left)/2
    rows=[]
    for x,a,b in points:
        t=(x-left)/(right-left)
        y=base*(1-t)+end*t
        rows.append([round(v,digits) for v in (2*t-1,(y-a)/half,(y-b)/half)])
    return dict(samples=rows,tilt=round((base-end)/(right-left),digits))


def fit():
    spec,detail,_=settings()
    fit=spec['fit']
    meridian=spec['meridian']
    study=table(fit['marks'])
    track=apertures(study,fit)
    prior={k:detail[k] for k in KEYS}
    profile=edge_points(meridian['marks'],meridian['column'])
    timing=fit_clock(track,fit,spec['estimate'],prior,spec['source']['rate'])
    edge=contour(profile,spec['estimate']['digits'])
    evidence=dict(source=spec['source']['sha256'],timing=digest(study),outline=digest(profile),
                  fit=digest({k:spec[k] for k in ['estimate','fit','meridian','source']}))
    return dict(fox=dict(clock=timing,outline=edge,prior=prior,evidence=evidence))


def report(track,cue,model):
    old=score(track,cue,model['prior'])
    new=score(track,cue,model['clock'])
    print(cue,model['clock'],old['samples'],'visible, MAE px',old['meanAbsolute'],new['meanAbsolute'])
    return dict(old=old,new=new)


def verify_source(video,window=None,recipe=None):
    import cv2 as cv
    cfg=settings()[0]
    source=cfg['source']
    if file_hash(video)!=source['sha256']:
        raise ValueError('Use the exact reference specified in the settings')
    cv.setNumThreads(1)
    cap=cv.VideoCapture(str(video),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1])
    window=window or cfg['fit']
    first,last=window['start'],window['end']
    recipe={**cfg['estimate'],**(recipe or {})}
    x,y,w,h=recipe['probe']
    num,den=source['rate']
    previous=None
    duplicates=[]
    try:
        if (abs(cap.get(cv.CAP_PROP_FPS)-num/den)>recipe['timeTolerance'] or
                not cap.set(cv.CAP_PROP_POS_FRAMES,first)):
            raise ValueError('Frame rate or seeking differs')
        for i in range(first,last+1):
            ok,im=cap.read()
            if (not ok or im.shape[:2]!=(source['height'],source['width']) or
                    abs(cap.get(cv.CAP_PROP_POS_MSEC)/1000-i*den/num)>recipe['timeTolerance']):
                raise ValueError('Check geometry and presentation times')
            g=cv.cvtColor(im[y:y+h,x:x+w],cv.COLOR_BGR2GRAY)
            if previous is not None and cv.absdiff(g,previous).mean()<recipe['duplicate']:
                duplicates.append(i)
            previous=g
    finally:
        cap.release()
    if duplicates!=[int(r['frame']) for r in table(window['marks']) if r['visibility']=='repeat']:
        raise ValueError('Repeated frames have changed')
    print('Near repeats',duplicates)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--video',type=Path)
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    if args.video:
        verify_source(args.video)
    data=fit()
    spec=settings()[0]
    target=CFG/spec['model']
    if args.verify:
        if read(target)!=data:
            raise ValueError('Blink model differs')
    else:
        with target.open('x') as f:
            import json
            json.dump(data,f,indent=2,allow_nan=False)
            f.write('\n')
    window=spec['fit']
    report(apertures(table(window['marks']),window),window['cue'],data['fox'])
    print(target.name,file_hash(target))

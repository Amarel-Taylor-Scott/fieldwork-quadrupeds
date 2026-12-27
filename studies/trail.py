"""Measure the return of hind paws to forepaw positions in a panning side view.

Frame intervals and starting points come from reviewing the original pass.
Never concatenate the slow section or carry a coordinate through occlusion.
Outputs include a second camera estimate to show sensitivity to parallax.
"""
import csv
import math
from argparse import ArgumentParser
from pathlib import Path
from statistics import median
from tools.settings import configure, ROOT, read, file_hash, digest, encode
from .cadence import frames


def rounded(item,digits):
    """Round a numeric tree without importing a model or an image library."""
    if isinstance(item,float):
        return round(item,digits)
    if isinstance(item,dict):
        return {k:rounded(v,digits) for k,v in item.items()}
    if isinstance(item,(list,tuple)):
        return [rounded(v,digits) for v in item]
    return item


def settings():
    cfg=configure('trail')[1]['trail']
    t=cfg['take']
    if not (t['first']<t['fitEnd']<t['pause'][0]<=t['pause'][1]<t['reviewStart']<t['last']):
        raise ValueError('Invalid time intervals')
    masks={k:cfg[k] for k in ('region','flow','paws','digits')}
    ev=dict(video=t['sha256'],size=[t['width'],t['height']],rate=t['rate'],
            interval=[t['first'],t['last']],measurement=digest(masks))
    return t,cfg,ev


def events(t):
    path=ROOT/'studies/marks'/t['marks']
    with path.open(encoding='utf8') as f:
        labels=[{k:int(v) for k,v in row.items()} for row in csv.DictReader(f)]
    last={}
    ids=set()
    for r in labels:
        i=r['leg']
        key=(i,r['pair'])
        if (key in ids or i not in range(4) or not t['first']<=r['first']<=r['probe']<=r['last']<=t['last']
            or not last.get(i,t['first']-1)<r['first'] or not 0<=r['x']<t['width'] or not 0<=r['y']<t['height']):
            raise ValueError('Invalid or overlapping observation')
        ids.add(key)
        last[i]=r['last']
    if set(last)!=set(range(4)):
        raise ValueError('Expected all four feet')
    return labels


def coat(im,c):
    import numpy as np
    import cv2 as cv
    h,s,v=cv.split(cv.cvtColor(im,cv.COLOR_BGR2HSV))
    mask=(h>c['hue'][0])&(h<c['hue'][1])&(s>c['saturation'])&(v>=c['value'])
    mask[:c['y'][0]]=False
    mask[c['y'][1]:]=False
    kernel=cv.getStructuringElement(cv.MORPH_ELLIPSE,(c['close'],)*2)
    n,lab,stats,_=cv.connectedComponentsWithStats(cv.morphologyEx(mask.astype('uint8'),cv.MORPH_CLOSE,kernel))
    if n<=1 or max(stats[1:,cv.CC_STAT_AREA])<c['minArea']:
        raise ValueError('Insufficient coat area')
    y,x=np.nonzero(lab==1+np.argmax(stats[1:,cv.CC_STAT_AREA]))
    return [float(np.median(x)),float(np.median(y))],float(np.percentile(x,c['front'])),float(np.percentile(y,c['ventral']))


def movement(a,b,center,c):
    import numpy as np
    import cv2 as cv
    mask=np.zeros_like(a)
    mask[c['top']:c['end'],c['left']:-c['right']]=255
    x,y=map(int,center)
    l,t,r,low=c['exclude']
    mask[max(0,y-t):y+low,max(0,x-l):x+r]=0
    points=cv.goodFeaturesToTrack(a,c['corners'],c['quality'],c['gap'],mask=mask,blockSize=c['block'])
    if points is None or len(points)<c['inliers']:
        raise ValueError('Insufficient background texture')
    q,ok,err=cv.calcOpticalFlowPyrLK(a,b,points,None,winSize=(c['window'],)*2,maxLevel=c['maxLevel'])
    match=(ok[:,0]==1)&(err[:,0]<c['error'])
    anchors=points[match,0]
    if len(anchors)<c['inliers']:
        raise ValueError('Uncertain camera displacement')
    delta=q[match,0]-anchors
    residual=np.linalg.norm(delta-np.median(delta,axis=0),axis=1)
    agree=residual<c['limit']
    near=anchors[:,1]>c['nearY']
    if agree.sum()<c['inliers'] or near.sum()<c['minNear']:
        raise ValueError('Insufficient independent background support')
    pan=np.median(delta[agree],axis=0)
    alternative=np.median(delta[near],axis=0)
    if max(np.linalg.norm(pan),np.linalg.norm(alternative))>c['maxPan']:
        raise ValueError('Camera cut or unstable measurement')
    return pan,alternative,int(agree.sum()),float(np.median(residual))


def candidates(gray,center,floor,c):
    import cv2 as cv
    import numpy as np
    before,offset,after,height=c['window']
    start=max(0,int(center[0]-before))
    line=int(floor+offset)
    patch=gray[line:line+height,start:int(center[0]+after)]
    dark=(patch<c['dark']).astype('uint8')
    n,labels,stats,_=cv.connectedComponentsWithStats(dark)
    result=[]
    for j,(_,_,_,depth,size) in enumerate(stats[1:],1):
        if not c['minHeight']<=depth<=c['maxHeight'] or size<c['size']:
            continue
        y,x=np.nonzero(labels==j)
        foot=int(y.max())
        front=start+np.percentile(x[y>foot-c['edge']],c['tip'])
        result.append([float(front),line+foot])
    return sorted(result)


def measure(path):
    import cv2 as cv
    import numpy as np
    t,cfg,ev=settings()
    if file_hash(path)!=t['sha256']:
        raise ValueError('The camera measurement requires the original marked encode')
    cv.setNumThreads(1)
    axis=np.zeros(2)
    near=np.zeros(2)
    records=[]
    prev=None
    position=None
    for i,im in frames(path,t['first'],t['last'],(t['height'],t['width']),t['rate']):
        gray=cv.cvtColor(im,cv.COLOR_BGR2GRAY)
        center,tip,edge=coat(im,cfg['region'])
        count=error=None
        if prev is not None:
            if math.dist(position,center)>cfg['region']['maxJump']:
                raise ValueError('Uncertain tracking at '+str(i))
            drift,lower,count,error=movement(prev,gray,position,cfg['flow'])
            axis+=drift
            near+=lower
        feet=candidates(gray,center,edge,cfg['paws'])
        records.append(dict(frame=i,center=center,front=tip,pan=axis.tolist(),lower=near.tolist(),
                            inliers=count,error=error,feet=feet))
        position=center
        prev=gray
    return rounded(dict(source=t['source'],evidence=ev,rows=records),cfg['digits'])


def tracks():
    t,c,ev=settings()
    data=read(ROOT/'studies'/t['detected'])
    if (data['evidence']!=ev or [r['frame'] for r in data['rows']]!=list(range(t['first'],t['last']+1))):
        raise ValueError('Missing or stale camera data')
    return {r['frame']:r for r in data['rows']}


def positions(through=None,truncate=False):
    """Use the indicated toe to locate candidate pixels at nearby times."""
    t,c,_=settings()
    data=tracks()
    p=c['paws']
    rows=[]
    for r in events(t):
        if through is not None and r['last']>through:
            if not truncate or r['probe']>through:
                continue
            r={**r,'last':through}
        guide=data[r['probe']]['pan']
        x,y=r['x']-guide[0],r['y']-guide[1]
        points=[]
        for i in range(r['first'],r['last']+1):
            d=data[i]
            a,b=d['pan']
            options=[(math.hypot((u-a-x)/p['horizontal'],(v-b-y)/p['vertical']),u,v) for u,v in d['feet']]
            if not options:
                continue
            score,u,v=min(options)
            if score>1:
                continue
            points.append(dict(frame=i,x=u,y=v,pan=u-a,lower=u-d['lower'][0]))
        if not any(k['frame']==r['probe'] for k in points):
            raise ValueError('Missing probe at '+str(r['probe']))
        averages={key:median(k[key] for k in points) for key in ['pan','lower']}
        drift=max(k['pan'] for k in points)-min(k['pan'] for k in points)
        rows.append(dict(**r,points=points,**averages,drift=drift))
    return rows


def compare(rows=None):
    t,c,_=settings()
    data=positions() if rows is None else rows
    reports=[]
    for a in data:
        if a['leg']>=2:
            continue
        b=next((r for r in data if r['pair']==a['pair'] and r['leg']==a['leg']+2),None)
        if b is None or min(len(a['points']),len(b['points']))<c['paws']['trackSamples']:
            continue
        if b['first']<=a['last']:
            raise ValueError('Contact intervals overlap')
        split=('early' if b['last']<=t['fitEnd'] else 'later' if a['first']>=t['reviewStart'] else 'transition')
        reports.append(dict(pair=a['pair'],leg=a['leg'],interval=split,pan=b['pan']-a['pan'],
                            lower=b['lower']-a['lower'],first=a['first'],last=b['last'],
                            samples=[len(a['points']),len(b['points'])]))
    if sum(r['interval']=='early' for r in reports)<c['paws']['fitPairs']:
        raise ValueError('Too few calibration pairs')
    return reports


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('video',type=Path,nargs='?')
    parser.add_argument('--verify',action='store_true')
    parser.add_argument('--output',type=Path)
    a=parser.parse_args()
    t,c,ev=settings()
    if a.video:
        result=measure(a.video)
        out=a.output or ROOT/'studies'/t['detected']
        if a.verify:
            if read(out)!=result:
                raise ValueError('Measured camera or feet have changed')
        else:
            with out.open('xb') as f:
                f.write(encode(result)+b'\n')
        print(out.name,file_hash(out))
    elif a.verify or a.output:
        parser.error('Supply a video to measure')
    else:
        rows=positions()
        pairs=compare(rows)
        print('Intervals',len(rows),'points',sum(len(r['points']) for r in rows),'pairs',len(pairs))
        for row in pairs:
            print(row['interval'],row['pair'],row['samples'],round(row['pan'],3),round(row['lower'],3))

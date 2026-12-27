"""Estimate head and back motion in a panning view. Save coordinates only.

The coat center, the scale track and the time interval come from the contact
study. All muzzle templates come from the earlier walk. Depth, gaze and the
pose in the turn cannot be recovered from these observations.
"""
from argparse import ArgumentParser
from math import atan2,acos,cos,sin
from pathlib import Path
from statistics import median
from . import trail
from .footsteps import clamp,plan,value
from tools.settings import ROOT,digest,encode,file_hash,read
from tools.marks import load


def parameters():
    t,cfg,ev=trail.settings()
    c=cfg['profileFit']
    controls=('archive','brush','result','controls')
    image={k:v for k,v in c.items() if k not in controls}
    inputs=[ROOT/'studies'/t['detected']]+[ROOT/'studies/marks'/cfg['drive'][k] for k in ('scaleLabels','calibration')]
    source=dict(**ev,end=t['fitEnd'],settings=digest(image),
                inputs={f.name:file_hash(f) for f in inputs})
    return t,c,source


def upper(im,center,root,scale,c):
    """Measure two upper edges using three masks and test their agreement."""
    import cv2 as cv
    import numpy as np
    x,y=map(round,center)
    l,u,r,b=c['box']
    clip=im[y-u:y+b,x-l:x+r]
    if clip.shape[:2]!=(u+b,l+r):
        raise ValueError('Clipped body measurement')
    h,s,v=cv.split(cv.cvtColor(clip,cv.COLOR_BGR2HSV))
    hue=(h>c['hue'][0])&(h<c['hue'][1])
    kernel=cv.getStructuringElement(cv.MORPH_ELLIPSE,(c['level'],c['level']))
    w=round(scale*c['width'])
    votes=[]
    for saturation,light in c['tests']:
        mask=hue&(s>saturation)&(v>light)
        n,labels,stats,_=cv.connectedComponentsWithStats(cv.morphologyEx(mask.astype('uint8'),cv.MORPH_CLOSE,kernel))
        pair=[]
        if n>1:
            body=labels==1+int(np.argmax(stats[1:,cv.CC_STAT_AREA]))
            for name in ('back','shoulder'):
                px=round(root-scale*c[name]['point'][2])-(x-l)
                region=body[:,px-w:px+w+1]
                good=region.sum(axis=0)>=c['height']*scale
                if good.sum()<c['minColumns']:
                    break
                pair.append(y-u+float(np.median(np.argmax(region[:,good],axis=0))))
        if len(pair)==2:
            votes.append(pair)
    if len(votes)<c['minVotes']:
        return None
    differences=[a-b for a,b in votes]
    if max(differences)-min(differences)>c['delta']*scale:
        return None
    return votes


def locate(images,track,cal,c,labels,t):
    import cv2 as cv
    import numpy as np
    if not labels or any(r['frame']>t['fitEnd'] for r in labels):
        raise ValueError('Muzzle templates must precede the turn')
    left,top,wide,high=c['crop']
    a,b,d,e=c['template']
    rates=cal['scales']
    templates={}
    xbias=median(r['nose_x']-track[r['frame']]['front'] for r in labels)
    ybias=median(r['nose_y']-track[r['frame']]['center'][1] for r in labels)
    for r in labels:
        i=r['frame']
        x,y,im=images[i]
        u,v=r['nose_x']-x,r['nose_y']-y
        patch=im[v-a:v+d,u-b:u+e]
        if patch.shape!=(a+d,b+e):
            raise ValueError('Clipped muzzle patch')
        templates[i]=patch

    def match(i):
        x,y,im=images[i]
        factor=rates[i]/cal['scale']
        xmin,xmax=[round(n*factor) for n in c['horizontal']]
        ymin,ymax=[round(n*factor) for n in c['vertical']]
        votes=[]
        for j,template in templates.items():
            if i<=t['fitEnd'] and abs(i-j)<c['margin']:
                continue
            u,z,w,v=[round(q*rates[i]/rates[j]) for q in (a,b,d,e)]
            q=cv.resize(template,(z+v,u+w))
            result=cv.matchTemplate(im,q,cv.TM_CCOEFF_NORMED)
            patch=result[top+ymin-u:top+ymax-u,left+xmin-z:left+xmax-z]
            if patch.shape!=(ymax-ymin,xmax-xmin):
                raise ValueError('Search window outside image')
            votes.append(patch)
        if len(votes)<c['neighbors']:
            raise ValueError('Too few independent patches for a vote')
        scores=np.sort(np.array(votes),axis=0)[-c['neighbors']:].mean(0)
        yy,xx=np.mgrid[ymin:ymax,xmin:xmax]
        px,py=c['penalty']
        width,height=c['window']
        cost=px*((xx/factor-xbias)/width)**2+py*((yy/factor-ybias)/height)**2
        q,j=np.unravel_index(np.argmax(scores-cost),scores.shape)
        score=round(float(scores[q,j]),c['digits'])
        if score<c['minimum']:
            return score,None
        return score,[int(x+left+xmin+j),int(y+top+ymin+q)]
    return {i:match(i) for i in images}


def measure(video):
    import cv2 as cv
    cv.setNumThreads(1)
    t,c,ev=parameters()
    if file_hash(video)!=t['sha256']:
        raise ValueError('Wrong edition')
    _,drive,_,track,_,cal,_,_=plan(report=False)
    left,top,w,h=c['crop']
    images,backs={},{}
    for i,im in trail.frames(video,t['first'],t['last'],(t['height'],t['width']),t['rate']):
        record=track[i]
        x=int(record['front'])-left
        y=int(record['center'][1])-top
        clip=im[y:y+h,x:x+w]
        if clip.shape[:2]!=(h,w):
            raise ValueError('Search crop incomplete')
        images[i]=(x,y,cv.cvtColor(clip,cv.COLOR_BGR2GRAY).astype('float32'))
        backs[i]=upper(im,record['center'],cal['origin'][i]+record['pan'][0],cal['scales'][i],c['upper'])
    readings=locate(images,track,cal,c,load(drive['calibration']),t)
    return dict(source=ev,frames=[dict(frame=i,upper=backs[i],score=s,muzzle=p) for i,(s,p) in readings.items()])


def records():
    t,c,ev=parameters()
    saved=read(ROOT/'studies'/c['archive'])
    rows=saved['frames']
    if saved['source']!=ev or [r['frame'] for r in rows]!=list(range(t['first'],t['last']+1)):
        raise ValueError('Image measurements changed or incomplete')
    if any((r['score']<c['minimum'])!=(r['muzzle'] is None) for r in rows):
        raise ValueError('Invalid confidence flag')
    return rows


def brush_fit(t,c,roots,labels):
    """Fit a near and a far tangent to the projected brush center."""
    if any(row['frame']>t['fitEnd'] for row in labels):
        raise ValueError('Only earlier tail marks may set the shape')
    slopes=[[],[]]
    for r in labels:
        root=roots[r['frame']]
        x,y=root['tail_x'],root['tail_y']
        for d,k in enumerate(('inner','outer')):
            x1,y1=r[k+'_x'],r[k+'_y']
            if x1 is None and y1 is None:
                continue
            if x1 is None or y1 is None or x<=x1:
                raise ValueError('Invalid brush sample')
            slopes[d].append(atan2(y-y1,x-x1))
            x,y=x1,y1
    if any(len(v)<c['neighbors'] for v in slopes):
        raise ValueError('Not enough early brush observations')
    return [median(v) for v in slopes]


def lowpass(points,track,c):
    """Median rejection and smoothing in body units. Fill only the driver."""
    n=c['window']
    selected={i:median(x for k,x in points.items() if abs(i-k)<=n) for i in points}
    if not selected:
        raise ValueError('No valid measurements')
    raw={i:value(selected,i) for i in track}
    kernel=c['kernel']
    if not sum(kernel) or len(kernel)%2!=1 or min(kernel)<0:
        raise ValueError('Invalid smoothing kernel')
    a,b=min(track),max(track)
    return {i:sum(w*raw[clamp(i+j-len(kernel)//2,a,b)] for j,w in enumerate(kernel))/sum(kernel) for i in track}


def skull_fit(t,ctrl,profile,rows):
    """Estimate projected inclination from visible ear bases and dark tips."""
    if len(rows)<ctrl['minSkull'] or any(r['frame']>t['fitEnd'] for r in rows):
        raise ValueError('Use the earlier clear ear bases only')
    if any(r['tip_x']<=r['ear_x'] or r['tip_y']<=r['ear_y'] for r in rows):
        raise ValueError('Expected a lowered head facing forward')
    observed=median(atan2(r['tip_y']-r['ear_y'],r['tip_x']-r['ear_x']) for r in rows)
    ear,nose=profile['ears']['root'],profile['nose']['center']
    return atan2(ear[1]-nose[1],ear[2]-nose[2])-observed


def return_path(t,drive,ctrl,cal,track,obs,profile,pitch,found):
    """Suggest a yaw from transient foreshortening after the muzzle reappears.

    The forward image coordinate is measured relative to the fitted trunk.
    Only the initial deficit is used. The return ends when the projected
    length returns to the scatter band from the first walk. An orthographic
    lever is an approximation, and the direction of the turn is inferred.
    """
    c=ctrl['returnFit']
    extent={r['frame']:(r['muzzle'][0]-track[r['frame']]['pan'][0]-cal['origin'][r['frame']])/cal['scales'][r['frame']]
            for r in obs if r['muzzle']}
    early=[v for i,v in extent.items() if i<=t['fitEnd']]
    normal=median(early)
    scatter=median(abs(v-normal) for v in early)
    neck=profile['neck']
    nose=profile['nose']['center']
    lever=-cos(pitch)*nose[2]-sin(pitch)*nose[1]+c['neckShare']*(neck['base'][2]-neck['origin'][2])
    if lever<=0 or not 0<=c['gain']<=1:
        raise ValueError('Check projected head and neck length')
    end=next((i for i,v in extent.items() if i>=found and normal-v<=c['deadband']*scatter),None)
    if end is None:
        raise ValueError('No recovered profile')
    def fraction(v):
        short=max(0,normal-v-c['deadband']*scatter)
        angle=acos(clamp(1-short/lever))
        return clamp(c['gain']*angle/abs(drive['turn']))
    samples={i:(fraction(extent[i]) if i<end else 0.) for i in extent if i>=found}
    return lowpass(samples,track,ctrl)


def surface_path(track,cal):
    """Project the height of the forepaw trail under the center of the trunk.

    Use the same forward votes as the horizontal estimator. Interpolate in
    stabilized image distance so a pause does not move the ground.
    """
    profile={}
    for vote in cal['votes'].values():
        x=vote['estimate']
        heights=[]
        for i in vote['frames']:
            r=track[i]
            u,v=min(r['feet'],key=lambda p:abs(p[0]-r['pan'][0]-x))
            heights.append(v-r['pan'][1])
        profile[x]=median(heights)
    return {i:value(profile,cal['origin'][i])+r['pan'][1] for i,r in track.items()}


def solve():
    t,c,ev=parameters()
    _,drive,profile,track,_,cal,_,_=plan(report=False)
    ctrl=c['controls']
    head=[r for r in load(ctrl['ear']) if r['frame']<=t['fitEnd']]
    pitch=skull_fit(t,ctrl,profile,head)
    ground=surface_path(track,cal)
    early=load(drive['calibration'])
    later=load(drive['scaleLabels'])
    tail={r['frame']:r['tail_y'] for r in early+later}
    brush=load(c['brush'])
    fit=[r for r in brush if r['frame']<=t['fitEnd']]
    roots={r['frame']:r for r in early+later if r['frame']<=t['fitEnd']}
    angles=brush_fit(t,c,roots,fit)
    back,neck,match={},{},{}
    p=c['upper']['back']['point']
    q=c['upper']['shoulder']['point']
    neutral=atan2(q[1]-p[1],p[2]-q[2])
    observations=records()
    for r in observations:
        i=r['frame']
        scale=cal['scales'][i]
        if r['upper']:
            back[i]=atan2(median(u-v for u,v in r['upper']),scale*(p[2]-q[2]))-neutral
        if r['muzzle']:
            neck[i]=(r['muzzle'][1]-value(tail,i))/scale
        match[i]=int(bool(r['muzzle']))
    a,b=t['pause']
    if any(match[i] for i in range(a,b+1)):
        raise ValueError('Unexpected matches during the hidden turn')
    lost=max(i for i in track if i<a and match[i])+1
    found=min(i for i in track if i>b and match[i])
    turn=[[lost+d for d in ctrl['entrance']],[found+d for d in ctrl['exit']]]
    if not t['first']<=turn[0][0]<turn[0][1]<=turn[1][0]<turn[1][1]<=t['last']:
        raise ValueError('Non-monotone turn')
    residual=return_path(t,drive,ctrl,cal,track,observations,profile,pitch,found)
    spine=lowpass(back,track,ctrl)
    nose=lowpass(neck,track,ctrl)
    weights=lowpass(match,track,ctrl)
    ridge=lowpass({i:(ground[i]-h)/cal['scales'][i] for i,h in tail.items()},track,ctrl)
    frames=[dict(frame=i,back=spine[i],drop=nose[i],weight=weights[i],ridge=ridge[i],residual=residual[i] if i>=turn[1][0] else 0) for i in track]
    return trail.rounded(dict(source=digest(dict(config=c,video=ev,marks=fit,ears=head,ground=ground,readings=observations)),
                        brush=angles,turn=turn,pitch=pitch,frames=frames),trail.settings()[1]['digits'])


if __name__=='__main__':
    args=ArgumentParser(description=__doc__)
    args.add_argument('--video',type=Path)
    args.add_argument('--output',type=Path)
    args.add_argument('--verify',action='store_true')
    p=args.parse_args()
    t,c,_=parameters()
    target=p.output or ROOT/'studies'/c['archive' if p.video else 'result']
    data=measure(p.video) if p.video else solve()
    if p.verify:
        if read(target)!=data:
            raise ValueError('Unexpected observations or motion')
    else:
        with target.open('xb') as f:
            f.write(encode(data)+b'\n')
    print(target.name,file_hash(target),len(data['frames']))

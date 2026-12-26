"""Exploratory limb timing and toe outline on a side-view take.

Developed after looking at the final two swings. The detector sees the
video and early examples. It never reads the continuation landmarks.
"""
from argparse import ArgumentParser
from pathlib import Path
import math
import statistics
from tools.settings import configure, read, file_hash, digest, ROOT, encode
from .cadence import clocks, parameters
from .patches import examples, crops, options, predict, angle


def tip(patch,estimate,q):
    """Trace the end of a dark connected region in a fan from the carpus."""
    import cv2 as cv
    import numpy as np
    image,origin,_=patch
    wrist=estimate[0]
    x,y=estimate[1]-wrist
    base=np.arctan2(y,x)
    theta=np.linspace(base-q['arc'],base+q['arc'],q['rays'])
    ray=np.stack([np.cos(theta),np.sin(theta)],axis=-1)
    dist=np.arange(q['extent']+1,dtype='float32')
    xy=wrist-origin+ray[:,None,:]*dist[:,None]
    blurred=cv.GaussianBlur(image,(0,0),q['sigma'])
    dark=cv.remap(blurred,xy.astype('float32'),None,cv.INTER_LINEAR)
    # Once a ray reaches grass it stops. This excludes a separate foot or
    # a shadow further down the ray. Blurring allows for gaps from hair.
    reachable=np.cumprod(dark>q['floor'],axis=1)
    span=reachable.sum(1)
    strength=(reachable*dark).sum(1)
    score=span+q['support']*(strength-span)-((theta-base)/q['turn'])**2
    vote=np.exp((score-score.max())/q['temperature'])
    length=np.average(np.maximum(0,span-q['margin']),weights=vote)
    direction=np.average(ray,axis=0,weights=vote)
    end=wrist+length*direction/np.linalg.norm(direction)
    motion=np.linalg.norm(end-estimate[1])
    estimated=np.stack([wrist,end])
    diff=math.atan2(direction[1],direction[0])-base
    difference=math.atan2(math.sin(diff),math.cos(diff))
    if motion>q['travel'] or abs(difference)>q['maxTurn'] or length<=0:
        return estimate,0.
    strength=min(1,length/q['validLength'])*min(1,float(dark.max())/q['full'])
    gain=strength*q['gain']
    return estimate+gain*(estimated-estimate),float(gain)


def votes(bank,cycle,phases,center,minimum,score):
    """Match every example once per swing, then take a median lag."""
    candidates={}
    for (i,_),matches in bank.items():
        group=candidates.setdefault(round(phases[i]),{})
        for _,k,_,_,quality,_ in matches:
            if quality>=score:
                group.setdefault(k,[]).append((quality,i))
    shifts={}
    for j,group in sorted(candidates.items()):
        offsets=[]
        for k,values in sorted(group.items()):
            _,i=max(values)
            expected=center+cycle*(j-1+phases[k]-round(phases[k]))
            offsets.append(i-expected)
        if len(offsets)>=minimum:
            shifts[j]=dict(shift=statistics.median(offsets),n=len(offsets))
    return shifts


def clock(fixed,cycle,shifts,recipe,gate):
    a,b=recipe['start'],recipe['stop']
    if not 0<=a<b<=1:
        raise ValueError('Invalid timing interval')
    if fixed<=gate:
        return fixed
    first=math.floor(fixed)
    if first+a<gate:
        a=gate-first
        b=a+(1-a)*b
    z=max(0,min(1,(fixed-first-a)/(b-a)))
    z=z*z*(3-2*z)
    shift=lambda i:shifts.get(i,{}).get('shift',0)
    return fixed-((1-z)*shift(first)+z*shift(first+1))/cycle


def settings():
    spec,p,anchor,path=parameters()
    cfg=configure('patches','outline')[1]
    opts=cfg['patches']
    c={**p,'id':spec['profile']}
    templates=examples(c,spec)
    patchfile=ROOT/'studies'/opts['matching']['result']
    first=read(patchfile)
    if (first['through']!=spec['trainingThrough'] or first['examples']!=digest(templates)
        or first['clock']!=file_hash(ROOT/'studies'/spec['fit']['result']) or first['video']!=p['sha256']
        or first['image']!=spec['image']['sha256']):
        raise ValueError('Changed input, measurement or examples')
    evidence=dict(source=p['source'],video=p['sha256'],image=spec['image']['sha256'],through=spec['trainingThrough'],
                  templates=first['examples'],patches=file_hash(patchfile),preset=digest(cfg))
    hand=[r for r in templates if r['toe_x'] is not None]
    return spec,c,anchor,path['cycle'],opts,first,cfg['outline'],hand,evidence


def measure(small,large):
    spec,c,anchor,cycle,opts,first,k,hand,evidence=settings()
    m,v=opts['matching'],k['vote']
    setting=first['winner']['setting']
    patches=crops(small,large,spec,c,anchor,opts['crop'])
    phases={i:q for i,(_,q) in enumerate(clocks(),spec['first'])}
    center=c['swingCenter']
    phases.update({r['frame']:1+(r['frame']-center)/cycle for r in hand})
    frames=[i for i,q in phases.items() if i>spec['trainingThrough'] and abs(q-round(q))<=v['window']]
    bank=dict(options(frames,hand,phases,cycle,patches,{**m,'spread':v['spread']},[setting[0]]))
    shifts=votes(bank,cycle,phases,center,v['minimum'],v['score'])
    controls=[]
    origin=first['anchor']
    for (i,_),matches in sorted(bank.items()):
        j=round(phases[i])
        if j not in shifts:
            continue
        local=i-center-(j-1)*cycle-shifts[j]['shift']
        if abs(local)>m['window']*cycle:
            continue
        allowed=[]
        for _,a,*item in matches:
            error=abs(local-(phases[a]-round(phases[a]))*cycle)
            if error<=m['spread']:
                allowed.append((error,a,*item))
        if not allowed:
            continue
        est,quality,example=predict(allowed,setting)
        xy,gain=tip(patches[i],est,k['ray'])
        withers=patches[i][2]+origin[:2]
        reach=c['heading']*(xy[1,0]-withers[0])/origin[2]
        drop=(xy[0,1]-withers[1])/origin[2]
        controls.append(dict(frame=i,template=example,confidence=quality,angle=angle(xy,c),reach=reach,
                             drop=drop,gain=gain,estimate=xy.tolist()))
    from .replay import rounded
    return rounded(dict(evidence=evidence,votes=[dict(swing=j,**u) for j,u in shifts.items()],
                        matches=controls),m['digits'])


def controls():
    from .patches import smooth
    spec,c,_,cycle,opts,_,k,hand,evidence=settings()
    result=read(ROOT/'studies'/k['result'])
    if result['evidence']!=evidence:
        raise ValueError('Rebuild the outline for this preset')
    votes=result['votes']
    shifts={r['swing']:r for r in votes}
    m,v=opts['matching'],k['vote']
    if (len(shifts)!=len(votes) or not shifts or any(
        not (v['minimum']<=r['n']<=len(hand) and abs(r['shift'])<=v['spread']) for r in votes)):
        raise ValueError('Invalid swing estimate')
    fixed=[q for q,_ in clocks()]
    gate=fixed[spec['trainingThrough']-spec['first']]
    phases=[clock(q,cycle,shifts,v,gate) for q in fixed]
    rate=[cycle*(b-a) for a,b in zip(phases,phases[1:])]
    if (not all(spec['fit']['minRate']<=t<=spec['fit']['maxRate'] for t in rate) or
        any(p!=q for p,q in zip(phases,fixed,strict=True) if q<=gate)):
        raise ValueError('Clock update out of range')
    driver={**opts['driver'],**k['driver']}
    rows={r['frame']:r for r in result['matches']}
    valid={r['frame'] for r in hand}
    if (len(rows)!=len(result['matches']) or not rows or min(rows)<=spec['trainingThrough'] or
        max(rows)>spec['last'] or any(r['template'] not in valid for r in rows.values())):
        raise ValueError('Invalid outline sample')
    return phases,*smooth(rows,m,driver,c)


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('small',type=Path)
    p.add_argument('large',type=Path)
    p.add_argument('--verify',action='store_true')
    p.add_argument('--output',type=Path)
    args=p.parse_args()
    result=measure(args.small,args.large)
    target=args.output or ROOT/'studies'/configure('outline')[1]['outline']['result']
    if args.verify:
        if read(target)!=result:
            raise ValueError('Measurements changed')
    else:
        with target.open('xb') as f:
            f.write(encode(result)+b'\n')
    print(result['votes'],len(result['matches']))

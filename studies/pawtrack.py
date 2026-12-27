"""Locate moving toes in one panning shot using the earlier swings.

A template belongs to one example from a single swing. Each source swing
casts at most one vote at any pixel. The tracker cannot see the later manual
swing labels. Motion and raw candidate checks use the same video.
"""
from argparse import ArgumentParser
from collections import defaultdict
from copy import deepcopy
from math import hypot,isfinite
from pathlib import Path
from . import bearing,flight,footsteps,trail
from .footsteps import clamp,ease,window
from tools.settings import ROOT,digest,encode,file_hash,read


def windows(path,c):
    """Use complete, short swings. Leave the stop, entry and exit alone."""
    for leg,steps in enumerate(path):
        for a,b in zip(steps,steps[1:]):
            if a['kind']==b['kind']=='visible' and b['start']-a['end']<=c['longest']:
                yield leg,a['end'],b['start']


def source():
    t,drive,p,track,_,cal,x,slots=footsteps.plan(report=False)
    cfg=trail.settings()[1]
    c=cfg['pawTrack']
    extended,_=footsteps.release_schedule(t,drive,p,x,cal,slots)
    path,_=footsteps.support_schedule(t,drive,p,x,extended,cfg['passage'])
    models=read(ROOT/'studies'/cfg['swing']['model'])['models']
    ground=bearing.surface_path(track,cal)
    probes=flight.inputs()[-1]
    if any(v['frame']>t['fitEnd'] or v['next']>t['fitEnd'] for v in probes):
        raise ValueError('Appearance templates must come from earlier swings')
    targets=[]
    for j,a,b in windows(path,c):
        pivot=p['fore' if j<2 else 'hind'][-1][2]
        for i in range(a+1,b):
            r=footsteps.samples(i,path[j],'trace',drive,p,x[i],models)
            scale=cal['scales'][i]
            u=cal['origin'][i]+track[i]['pan'][0]+scale*(cal['toe']-pivot-r['offset'])
            y=ground[i]-r['height']*scale
            targets.append(dict(frame=i,leg=j,release=a,landing=b,phase=r['progress'],x0=u,y0=y,scale=scale))
    targets.sort(key=lambda r:(r['frame'],r['leg']))
    info=dict(shot=t['sha256'],fitEnd=t['fitEnd'],examples=digest(probes),search=digest(targets),
              detector=digest({k:v for k,v in c.items() if k not in ['motion','clip','output']}))
    return t,c,info,targets,probes,cal['scales']


def eligible(r,g,c):
    # Exclude the entire query swing from the appearance library, including
    # its first and last sightings even when a release has been delayed.
    return (r['leg']//2==g['leg']//2 and not r['previous']<g['frame']<r['next']
            and (r['leg'],r['next'])!=(g['leg'],g['landing'])
            and abs(g['phase']-r['phase'])<=c['phaseLimit']*c['phase'])


def measure(video):
    import numpy as np
    import cv2 as cv
    cv.setNumThreads(1)
    t,c,info,targets,probes,scales=source()
    if file_hash(video)!=t['sha256']:
        raise ValueError('Wrong recording for the paw study')
    left,top,right,bottom=c['patch']
    w,h=c['search']
    dx,dy=c['spatialCost']
    count=c['votes']
    yy,xx=np.mgrid[-h:h+1,-w:w+1]
    library=[]
    rows=[]
    # Cache only grayscale frames with a bounded lifetime. No image data
    # leaves this function.
    frames={i:cv.cvtColor(im,cv.COLOR_BGR2GRAY) for i,im in
            trail.frames(video,t['first'],t['last'],(t['height'],t['width']),t['rate'])}
    for r in probes:
        i,u,v=r['frame'],r['x'],r['y']
        patch=frames[i][v-top:v+bottom,u-left:u+right]
        if patch.shape!=(top+bottom,left+right):
            raise ValueError('Clipped template')
        library.append((r,patch))
    for g in targets:
        votes={}
        i=g['frame']
        x,y=round(g['x0']),round(g['y0'])
        for r,pattern in library:
            if not eligible(r,g,c):
                continue
            l,u,b,d=[round(k*g['scale']/scales[r['frame']]) for k in c['patch']]
            image=frames[i][y-h-u:y+h+d,x-w-l:x+w+b]
            if image.shape!=(2*h+u+d,2*w+l+b):
                raise ValueError('Truncated search area')
            patch=cv.resize(pattern,(l+b,u+d))
            score=cv.matchTemplate(image,patch,cv.TM_CCOEFF_NORMED)
            score-=c['phaseCost']*((g['phase']-r['phase'])/c['phase'])**2
            origin=r['leg'],r['next']
            votes[origin]=score if origin not in votes else np.maximum(votes[origin],score)
        if len(votes)<count:
            raise ValueError('Too few independent swing examples')
        similarity=np.sort(np.array(list(votes.values())),axis=0)[-count:].mean(0)
        selection=similarity-dx*((x+xx-g['x0'])/w)**2-dy*((y+yy-g['y0'])/h)**2
        iy,ix=np.unravel_index(np.argmax(selection),selection.shape)
        rows.append(dict(frame=i,leg=g['leg'],x=int(x+xx[iy,ix]),y=int(y+yy[iy,ix]),
                         score=round(float(similarity[iy,ix]),c['digits']),votes=len(votes)))
    return dict(source=info,rows=rows)


def observations():
    t,c,info,targets,_,_=source()
    saved=read(ROOT/'studies'/c['output'])
    if saved['source']!=info:
        raise ValueError('Regenerate the toe observations from the matching video')
    grouped=defaultdict(list)
    for g,r in zip(targets,saved['rows'],strict=True):
        if any(r[k]!=g[k] for k in ('frame','leg')) or r['votes']<c['votes']:
            raise ValueError('Unmatched swing observation')
        if any(abs(r[k]-round(g[k+'0']))>w for k,w in zip('xy',c['search'],strict=True)):
            raise ValueError('Outside tracking region')
        if not isfinite(r['score']) or r['score']>1:
            raise ValueError('Invalid appearance score')
        grouped[g['leg'],g['release'],g['landing']].append({**g,**r})
    return t,c,grouped


def solve(matrix):
    """Eliminate a small positive definite normal system with a right column."""
    for i,row in enumerate(matrix):
        if not row[i]>0:
            raise ValueError('Singular correction')
        row=matrix[i]=[x/row[i] for x in row]
        for j,other in enumerate(matrix):
            if i!=j:
                matrix[j]=[a-other[i]*b for a,b in zip(other,row,strict=True)]
    return [r[-1] for r in matrix]


def curve(rows,c):
    """Estimate one smooth fore-aft residual for a whole visible swing.

    Iteratively reweighted least squares with pseudo-Huber loss limits the
    influence of a foot that crosses the search window. The shape tapers
    at both contacts. Only horizontal image positions drive the correction.
    """
    penalty=c['penalty']
    if not penalty or min(penalty)<=0 or c['loss']<=0:
        raise ValueError('Missing regularization')
    def dot(a,b):
        return sum(x*y for x,y in zip(a,b,strict=True))
    def design(r):
        q=r['phase']
        e=ease(q/c['edge'])*ease((1-q)/c['edge'])
        return [e*(2*q-1)**i for i in range(len(penalty))]
    def cap(x):
        return clamp(x,-c['cap'],c['cap'])
    rows=[(cap((r['x']-r['x0'])/r['scale']),design(r),window(r['score'],c['confidence'])) for r in rows]
    if sum(w>0 for _,_,w in rows)<c['minSamples']:
        return [0.]*len(rows)
    params=[0.]*len(penalty)
    for _ in range(c['iterations']):
        system=[[p if i==j else 0. for j in range(len(penalty)+1)] for i,p in enumerate(penalty)]
        for target,v,trust in rows:
            weight=trust*c['loss']/hypot(c['loss'],target-dot(v,params))
            for i,u in enumerate(v):
                for j,f in enumerate(v+[target]):
                    system[i][j]+=u*f*weight
        params=solve(system)
    return [cap(dot(v,params)) for _,v,_ in rows]


def constrain(points,delta,c):
    """Limit late retraction and the change in speed between image frames."""
    if len(delta)+2!=len(points) or points[-1]<=points[0]:
        raise ValueError('Expected a forward swing with two anchors')
    # Progress is monotone until the landing zone. A toe may travel just
    # beyond the print and draw back during the last part of the swing.
    goal=[points[0]]
    for j,(p,u) in enumerate(zip(points[1:-1],delta,strict=True),1):
        late=j/(len(points)-1)>1-c['release']
        upper=points[-1]+(c['overshoot'] if late else 0.)
        goal.append(clamp(p+u,goal[-1],upper))
    goal.append(points[-1])
    def changes(seq):
        ext=[seq[0],*seq,seq[-1]]
        return [z-2*y+x for x,y,z in zip(ext,ext[1:],ext[2:])]
    current=changes(points)
    limit=c['acceleration']*max(map(abs,current))
    # Project only the offending triples of positions. Shrinking the
    # whole curve to tame one hard approach also loses the early reach.
    n=len(points)
    for _ in range(c['maxPasses']):
        goal[1]=min(goal[1],goal[0]+limit)
        goal[-2]=clamp(goal[-2],goal[-1]-limit,goal[-1]+limit)
        for j in range(1,n-1):
            midpoint=(goal[j-1]+goal[j+1])/2
            goal[j]=clamp(goal[j],midpoint-limit/2,midpoint+limit/2)
        if max(map(abs,changes(goal)))<=limit+c['error']:
            break
    else:
        raise ValueError('Failed to bound the change in paw speed')
    if any(b<a-c['error'] for a,b in zip(goal,goal[1:-1])) or max(goal)>points[-1]+c['overshoot']+c['error']:
        raise ValueError('Invalid paw advance')
    return [b-a for a,b in zip(points[1:-1],goal[1:-1],strict=True)]


def refine(clip):
    t,c,groups=observations()
    if clip['take']!=t['sha256'] or clip['start']!=t['first'] or clip['fps']!=t['rate']:
        raise ValueError('Check the input clock')
    out=deepcopy(clip)
    out.update(id=c['clip'],short='Moving paws',title='Snow · Moving paws',
        detail='The snow walk follows the moving toes between prints. Patches from earlier steps locate a paw. The correction adjusts forward travel and keeps the previous contact sites. Lift and lateral motion are inferred.')
    out['support']['smooth']=True
    for (leg,start,stop),rows in groups.items():
        frames=out['frames'][start-t['first']:stop-t['first']+1]
        points=[r['distance']-r['limbs'][leg]['offset'] for r in frames]
        if not frames[0]['limbs'][leg]['down'] or not frames[-1]['limbs'][leg]['down']:
            raise ValueError('Missing support anchor')
        change=constrain(points,curve(rows,c['motion']),c['motion'])
        for q,r,dx in zip(frames[1:-1],rows,change,strict=True):
            limb=q['limbs'][leg]
            if limb['down'] or limb['progress']!=r['phase']:
                raise ValueError('Trying to move a planted paw or an unpaired swing')
            limb['offset']-=dx
    return out


def run():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('video',type=Path)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    c=trail.settings()[1]['pawTrack']
    path=args.output or ROOT/'studies'/c['output']
    report=measure(args.video)
    if args.verify:
        if read(path)!=report:
            raise ValueError('Stored measurements differ from this run')
    else:
        with path.open('xb') as f:
            f.write(encode(report)+b'\n')
    print(path.name,file_hash(path),len(report['rows']))


if __name__=='__main__':
    run()

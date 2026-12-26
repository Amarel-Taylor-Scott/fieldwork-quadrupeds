"""Estimate near paw crossings of a bright line in a rolling side view.

This preset is tied to one camera and encode. A crossing is a visible gap.
It is not a pressure reading or a guarantee of a stance phase.
"""
from pathlib import Path
import argparse
from tools.settings import ROOT, configure, encode, file_hash, read
from tools.marks import load


def region(image, c):
    import cv2 as cv
    import numpy as np
    band=image[c['row']:c['stop']]
    h,s,v=cv.split(cv.cvtColor(band,cv.COLOR_BGR2HSV))
    selected=((h<c['hueBelow'])|(h>c['hueAbove']))&(s>c['saturation'])&(v>c['value'])
    kernel=np.ones((c['close'],)*2,np.uint8)
    mask=cv.morphologyEx(selected.astype('uint8'),cv.MORPH_CLOSE,kernel)
    _,labels,stats,_=cv.connectedComponentsWithStats(mask)
    if len(stats)<2:
        raise ValueError('Could not locate the coat')
    k=1+np.argmax(stats[1:,cv.CC_STAT_AREA])
    if stats[k,cv.CC_STAT_AREA]<c['minArea']:
        raise ValueError('Uncertain center of coat')
    y,x=np.nonzero(labels==k)
    return int(np.median(x)),int(np.median(y))+c['row']


def line(image,mx,my,c):
    import numpy as np
    import cv2 as cv
    grey=cv.cvtColor(image,cv.COLOR_BGR2GRAY)
    # Start with the lower edge. Refine against inliers along the entire
    # frame, then measure the local stripe width near the moving animal.
    lower=np.max(np.where(grey[my:]>c['threshold'],np.arange(my,len(grey))[:,None],-1),axis=0)
    x=np.arange(len(lower))
    pick=(lower>my+c['below'])&(lower<my+c['above'])
    for _ in range(c['passes']):
        if pick.sum()<c['samples']:
            raise ValueError('No reliable stripe')
        fit=np.polyfit(x[pick],lower[pick],1)
        pick=(lower>=0)&(np.abs(np.polyval(fit,x)-lower)<c['window'])
    if pick.sum()<c['samples'] or abs(fit[0])>c['slopeLimit']:
        raise ValueError('Unsupported angle of view')
    center=np.polyval(fit,mx)
    u=np.arange(-c['halfWidth'],c['halfWidth'])
    offsets=np.arange(c['offset'][0],c['offset'][1]+1)
    scan=np.rint(center+fit[0]*u[None,:]+offsets[:,None]).astype(int)
    if (u+mx).min()<0 or (u+mx).max()>=grey.shape[1] or scan.min()<0 or scan.max()>=grey.shape[0]:
        raise ValueError('Subject at image boundary')
    aligned=grey[scan,u+mx]
    bright=np.flatnonzero(np.median(aligned,axis=1)>c['white'])
    if not len(bright) or bright[-1]-bright[0]<c['probe'][-1]:
        raise ValueError('Line too narrow')
    top=bright[0]
    sample=aligned[top+c['probe'][0]:top+c['probe'][1]].mean(axis=0)
    edges=np.diff(np.r_[0,np.asarray(sample<c['dark'],dtype=int),0])
    gaps=[]
    for a,b in zip(np.flatnonzero(edges==1),np.flatnonzero(edges==-1),strict=True):
        if c['width'][0]<=b-a<=c['width'][1]:
            dx=float((u[a]+u[b-1])/2)
            gap_y=center+fit[0]*dx+offsets[top]+c['probe'][0]
            gaps.append(dict(dx=dx,y=float(gap_y),width=int(b-a)))
    return float(fit[0]),gaps


def detect(rows,c,heading):
    """Follow a backward-moving gap, rejecting simultaneous leg crossings."""
    groups=[]
    active=[]
    for frame,row in rows.items():
        candidates=[p for p in row['gaps'] if heading*p['dx']>=c['maxTail']]
        # An interrupted run cannot be joined to a later run.
        matching=[]
        if active:
            prev=active[-1]['gap']['dx']
            matching=[p for p in candidates if -c['largestMove']<=heading*(p['dx']-prev)<=c['maxPause']]
        if len(matching)!=1:
            if len(active)>=c['samples']:
                groups.append(active)
            active=[]
            if groups and frame-groups[-1][0]['frame']<c['repeatAfter']:
                continue
            matching=[p for p in candidates if heading*p['dx']>=c['minLead']]
        if len(matching)==1:
            active.append(dict(frame=frame,gap=matching[0]))
    if len(active)>=c['samples']:
        groups.append(active)
    return groups


def observe(path):
    import cv2 as cv
    spec=configure('stripe')[1]['stripe']
    take,c=spec['take'],spec['event']
    if file_hash(path)!=take['sha256']:
        raise ValueError('Choose the exact source encode')
    video=cv.VideoCapture(str(path),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1])
    rows={}
    try:
        if video.get(cv.CAP_PROP_FPS)!=take['fps'] or not video.set(cv.CAP_PROP_POS_FRAMES,take['first']):
            raise ValueError('Video clock changed')
        for frame in range(take['first'],take['last']+1):
            ok,im=video.read()
            if not ok or im.shape[:2]!=(take['height'],take['width']):
                raise ValueError('Invalid frame '+str(frame))
            x,y=region(im,spec['region'])
            if rows and abs(x-rows[frame-1]['x'])>spec['region']['maxShift']:
                raise ValueError('Ambiguous track at '+str(frame))
            slope,gaps=line(im,x,y,spec['line'])
            rows[frame]=dict(x=x,y=y,slope=slope,gaps=gaps)
    finally:
        video.release()
    groups=detect(rows,c,take['heading'])
    # Manual marks have no influence on the selection or search windows.
    marks=load(take['marks'])
    picked=[r['frame'] for group in groups for r in group]
    if picked!=[m['frame'] for m in marks]:
        raise ValueError('Check candidate frames '+str(picked))
    errors=[]
    out=[]
    for n,group in enumerate(groups):
        for item in group:
            frame,g=item['frame'],item['gap']
            row=rows[frame]
            x=row['x']+g['dx']
            errors.append(abs(marks[len(out)]['gap_x']-x))
            out.append(dict(frame=frame,event=n,slope=round(row['slope'],c['digits']),fore_x=x,
                            fore_y=round(g['y'],c['digits']),width=g['width']))
    if not errors or max(errors)>c['visualTolerance']:
        raise ValueError('Review visual picks')
    if any(group[0]['frame']<=take['fitThrough']<group[-1]['frame'] for group in groups):
        raise ValueError('A crossing spans the split')
    return dict(source=take['source'],sha256=take['sha256'],frames=[take['first'],take['last']],
                camera=[[r['x'],r['y'],round(r['slope'],c['digits'])] for r in rows.values()],
                marks=file_hash(ROOT/'studies/marks'/take['marks']),observations=out,
                check=dict(count=len(out),runs=len(groups),max=max(errors),mean=round(sum(errors)/len(errors),c['digits'])))


def combine(c):
    take=c['take']
    evidence=read(ROOT/'studies'/take['detected'])
    path=ROOT/'studies/marks'/take['marks']
    if (file_hash(path)!=evidence['marks'] or take['sha256']!=evidence['sha256']
        or take['source']!=evidence['source'] or [take['first'],take['last']]!=evidence['frames']):
        raise ValueError('Video or manual marks differ')
    result=[]
    for a,b in zip(load(take['marks']),evidence['observations'],strict=True):
        if a['frame']!=b['frame'] or abs(a['gap_x']-b['fore_x'])>c['event']['visualTolerance']:
            raise ValueError('Mismatched marks')
        result.append({**a,**b})
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('--verify',action='store_true')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    result=observe(args.source)
    path=args.output or ROOT/'studies'/configure('stripe')[1]['stripe']['take']['detected']
    if args.verify:
        if result!=read(path):
            raise ValueError('Stored stripe observations differ')
    else:
        with path.open('xb') as f:
            f.write(encode(result)+b'\n')
    print(path.name,result['check'])

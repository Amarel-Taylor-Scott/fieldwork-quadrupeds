"""Estimate eyelid travel in a moving camera using nearby fur as a reference."""
import argparse
from statistics import median
from pathlib import Path
import json
from .lids import settings, apertures, table, verify_source
from tools.settings import read, digest


def local_change(before,after,origin,goal,p):
    """Robust local affine fit, independent of pixels inside the eye region."""
    import cv2 as cv
    import numpy as np
    r=np.array(p['radius'],float)
    mask=np.zeros(before.shape,np.uint8)
    for scale,value in [(p['outer'],255),(1,0)]:
        cv.ellipse(mask,tuple(origin.round().astype(int)),tuple(np.rint(r*scale).astype(int)),0,0,360,value,-1)
    starts=cv.goodFeaturesToTrack(before,maxCorners=p['features'],qualityLevel=p['quality'],
                                  minDistance=p['spacing'],mask=mask)
    if starts is None or len(starts)<p['inliers']:
        return None
    kw=dict(winSize=(p['patch'],)*2,maxLevel=p['levels'])
    ends,fw,err=cv.calcOpticalFlowPyrLK(before,after,starts,None,**kw)
    back,bw,_=cv.calcOpticalFlowPyrLK(after,before,ends,None,**kw)
    starts,ends,back=(v[:,0] for v in (starts,ends,back))
    keep=(fw[:,0]>0)&(bw[:,0]>0)&(err[:,0]<=p['error'])
    keep&=(np.linalg.norm(back-starts,axis=1)<=p['roundTrip'])
    keep&=(np.linalg.norm((ends-goal)/r,axis=1)>=1)
    k=int(keep.sum())
    if k<p['inliers']:
        return None
    a=np.column_stack(((starts[keep]-origin)/r,np.ones(k)))
    b=ends[keep]-goal
    weights=np.ones((k,1))
    for _ in range(p['iterations']):
        wa=weights*a
        if np.linalg.cond(wa)>p['condition']:
            return None
        fit=np.linalg.lstsq(wa,weights*b,rcond=None)[0]
        residual=np.linalg.norm(a@fit-b,axis=1)
        weights=(1+(residual[:,None]/p['scale'])**2)**(-.5)
    k=int(np.sum(residual<=p['scale']))
    transform=np.eye(3)
    transform[:2,:2]=fit[:2].T/r
    transform[:2,2]=fit[2]+goal-transform[:2,:2]@origin
    lo,hi=p['bounds']
    if k<p['inliers'] or not lo<=np.linalg.det(transform[:2,:2])<=hi:
        return None
    return transform,k,float(np.median(residual))


def motion(video,window,p):
    """Track reference rays both ways between two clear readings."""
    import cv2 as cv
    import numpy as np
    track=apertures(table(window['marks']),window)
    valid=[r for r in track if window['cue']<=r['frame']<=window['after'][0]]
    if [r['frame'] for r in valid[::len(valid)-1]]!=[window['cue'],window['after'][0]]:
        raise ValueError('Both anchors are required')
    start,end=valid[0]['frame'],valid[-1]['frame']
    centers=[(r['x'],(r['top']+r['bottom'])/2) for r in valid]
    fs=[r['frame'] for r in valid]
    frames=np.arange(start,end+1)
    centers=np.column_stack([np.interp(frames,fs,col) for col in zip(*centers)])
    prev=None
    cap=cv.VideoCapture(str(video),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1])
    poses=[np.eye(3)]
    links=[]
    try:
        if not cap.set(cv.CAP_PROP_POS_FRAMES,start):
            raise ValueError('Seeking failed')
        for i,frame in enumerate(frames):
            ok,im=cap.read()
            if not ok:
                raise ValueError('End of recording')
            img=cv.cvtColor(im,cv.COLOR_BGR2GRAY)
            if i:
                step=local_change(prev,img,centers[i-1],centers[i],p)
                if step is None:
                    return dict(broken=int(frame),links=links,points=[])
                m,count,error=step
                poses.append(m@poses[-1])
                links.append([int(frame),count,round(error,p['precision'])])
            prev=img
    finally:
        cap.release()
    points=[]
    for row in valid:
        f=row['frame']
        left=poses[f-start]
        right=left@np.linalg.inv(poses[-1])
        def ray(pose,ref):
            centre=np.array([ref['x'],(ref['top']+ref['bottom'])/2,1])
            x,y,_=pose@centre
            return y+(row['x']-x)*pose[1,0]/pose[0,0]
        a,b=ray(left,valid[0]),ray(right,valid[-1])
        # Only the centre uses optical flow. The scale comes from the
        # marked open samples on both sides of the event.
        centre=a+(b-a)*(f-start)/(end-start)
        travel=row['scale']-row['gap']
        top=row['top']-centre+row['scale']/2
        low=centre+row['scale']/2-row['bottom']
        approved=(row['value']<=p['nearClosed'] and abs(a-b)<=p['disagreement']
                  and p['share'][0]<=top/travel<=p['share'][1])
        def num(x):
            return round(float(x),p['precision'])
        points.append(dict(frame=f,fromStart=num(a),fromEnd=num(b),upper=num(top),lower=num(low),
                           share=num(top/travel) if approved else None))
    return dict(links=links,points=points)


def measure(video):
    import cv2 as cv
    cv.setNumThreads(1)
    c=settings()[0]
    p=c['tracking']
    rows={}
    for k in ['turn',*c['replays']]:
        w=c['fit'] if k=='turn' else c['later'][k]
        verify_source(video,w,None if k=='turn' else c['later'])
        track=motion(video,w,p)
        track['marks']=digest(table(w['marks']))
        rows[k]=track
        print(k,'failed link',track.get('broken'),'usable',
              [(r['frame'],r['share']) for r in track['points'] if r['share'] is not None])
    usable=[r['share'] for t in rows.values() for r in t['points'] if r['share'] is not None]
    return dict(source=c['source']['sha256'],tracking=digest(p),events=rows,
                samples=len(usable),upper=median(usable) if usable else None)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    result=measure(args.video)
    if args.output.exists():
        if read(args.output)!=result:
            raise ValueError('Tracking differs. Inspect the new run using a separate output path.')
    else:
        with args.output.open('x') as f:
            json.dump(result,f,allow_nan=False,indent=2)
            f.write('\n')
    print('Estimated fraction from the upper lid',result['upper'])

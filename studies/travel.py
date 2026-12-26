"""Measure projected ground travel with sparse flow and a moving reference point.

Use the camera motion on visible ground outside the moving mask. Keep only
tracks that return to their origin when motion is estimated in reverse.
"""
from argparse import ArgumentParser
from pathlib import Path
import numpy as np
from tools.settings import ROOT, configure, file_hash, encode, read
from .align import point
from .transfer import marks,window


def survey(source,key):
    import cv2
    cfg=configure('travel','tracking','alignment','profiles')[1]
    p,c,feature,s=(
        cfg['travel'][key],cfg['tracking']['marks'][key],cfg['alignment'][key],cfg['profiles'][key])
    if file_hash(source)!=c['sha256']:
        raise ValueError('Wrong file hash')
    timing=read(ROOT/'studies/spacing.json')
    if timing['sha256']!=c['sha256'] or timing['framesRead'][-1]>=c['check'][0]:
        raise ValueError('Inconsistent timing measurement')
    width,height=c['width'],c['height']
    x,y=np.meshgrid(np.arange(p['xMin'],width-p['xMargin'],p['strideX']),
                    np.arange(p['yMin'],height-p['yMargin'],p['strideY']))
    grid=np.column_stack((x.ravel(),y.ravel())).astype('float32')
    def track(a,b,points):
        return cv2.calcOpticalFlowPyrLK(a,b,points,None,winSize=(p['window'],p['window']),maxLevel=p['depth'])[:2]
    start,stop=c['fit'][0],c['review'][1]
    if stop>=c['check'][0]:
        raise ValueError('Travel measurement crosses the final interval')
    video=cv2.VideoCapture(str(source))
    rows=[]
    try:
        if not video.set(cv2.CAP_PROP_POS_FRAMES,start):
            raise ValueError('Seek failed')
        for i in range(start,stop+1):
            ok,img=video.read()
            if not ok or img.shape[:2]!=(height,width):
                raise ValueError('Invalid frame '+str(i))
            gray=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
            x0,y0=point(img,feature,anchor=True)
            if i>start:
                outside=(grid[:,0]<px-p['left'])|(grid[:,0]>px+p['right'])
                region=np.abs(grid[:,1]-py-p['floor'])<p['rowRadius']
                to,mask=track(prev,gray,grid)
                back,mask2=track(gray,prev,to)
                valid=(mask.ravel()>0)&(mask2.ravel()>0)&(np.linalg.norm(back-grid,axis=1)<p['maxResidual'])
                use=outside&region&valid
                if use.sum()<p['minTracks']:
                    raise ValueError('Insufficient camera reference on frame '+str(i))
                background=float(np.median(to[use,0]-grid[use,0]))
                measured=c['heading']*(x0-px-background)
                rows.append(dict(end=i,tracks=int(use.sum()),pixels=round(measured,p['digits'])))
            prev=gray
            px,py=x0,y0
    finally:
        video.release()
    # Calibration length comes only from annotations in the first interval.
    span=np.median([c['heading']*(int(r['nose_x'])-int(r['tail_x'])) for r in window(marks(key,c),c['fit'])])
    reference=s['tail']['base'][2]-s['neck']['origin'][2]-s['nose']['center'][2]
    steps=[]
    for name in ['fit','review']:
        a,b=c[name]
        data=[r['pixels'] for r in rows if a<r['end']<=b]
        speed=sum(data)/len(data)
        steps.append(dict(segment=name,frames=[a,b],pairs=len(data),pixelsPerFrame=round(speed,p['digits']),
                          projectedLength=round(speed*timing['cycle']*reference/span,p['digits'])))
    if min(r['projectedLength'] for r in steps)<=0:
        raise ValueError('Direction mismatch')
    return dict(sha256=c['sha256'],source=c['source'],cycle=timing['cycle'],span=float(span),segments=steps,measurements=rows)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('--profile',default='fox')
    parser.add_argument('--output',type=Path,default=ROOT/'studies/travel.json')
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    result=survey(args.source,args.profile)
    if args.verify:
        if read(args.output)!=result:
            raise ValueError('The published timing differs from this measurement')
    else:
        with args.output.open('xb') as f:
            f.write(encode(result)+b'\n')
    print(result['segments'])

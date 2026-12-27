"""Measure a small highlight on a dark muzzle, within a marked search corridor."""
from argparse import ArgumentParser
import csv
from pathlib import Path
from math import hypot
from tools.settings import ROOT, file_hash, configure

FIELDS=['frame','x','y','intensity','contrast']


def measure(video,c,source,ignored):
    import cv2 as cv
    import numpy as np
    if file_hash(video)!=source['sha256']:
        raise ValueError('Unexpected video')
    cv.setNumThreads(1)
    cap=cv.VideoCapture(str(video),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1])
    rows=[]
    previous=None
    rate=source['rate'][0]/source['rate'][1]
    anchors,cx,cy=zip(*c['guide'])
    w,h=c['roi']
    width,height=c['box']
    try:
        if not cap.set(cv.CAP_PROP_POS_FRAMES,c['first']):
            raise ValueError('Seeking failed')
        for f in range(c['first'],c['last']+1):
            ok,im=cap.read()
            if not ok or abs(cap.get(cv.CAP_PROP_POS_MSEC)*rate/1000-f)>.01:
                raise ValueError('Unexpected frame time')
            x,y=[round(np.interp(f,anchors,line)) for line in [cx,cy]]
            patch=cv.cvtColor(im[y-h:y+h,x-w:x+w],cv.COLOR_BGR2GRAY).astype('float32')
            bright=cv.GaussianBlur(patch,tuple(c['kernel']),c['sigma'][0],sigmaY=c['sigma'][1])
            upper,lower=c['offset']
            peak=bright-(np.roll(bright,upper,axis=0)+np.roll(bright,-lower,axis=0))/2
            lo,hi=c['intensity']
            peak[(bright<lo)|(bright>hi)]=-np.inf
            roi=peak[h-height:h+height,w-width:w+width]
            top,left=np.unravel_index(roi.argmax(),roi.shape)
            i,j=int(left)-width,int(top)-height
            px,score=float(bright[h+j,w+i]),float(roi[top,left])
            if not score>c['contrast']:
                raise ValueError('Check weak highlight at frame '+str(f))
            values=[f,x+i,y+j,round(px,1),round(score,1)]
            if f not in ignored:
                if previous and hypot(previous[1]-values[1],previous[2]-values[2])>(f-previous[0])*c['speed']:
                    raise ValueError('Check highlight correspondence at '+str(f)+' '+str([previous,values]))
                previous=values
            rows.append(values)
    finally:
        cap.release()
    return rows


def run(video,create=False):
    _,s=configure('orientation-study','portrait','blinks')
    a=s['orientation-study']
    path=ROOT/'studies/marks'/a['light']
    ignored={f for k in a['recordings']['glance']['eyes'] for f,_ in s['blinks']['events'][k]['excluded']}
    result=measure(video,a['window'],s['portrait']['source'],ignored)
    if create:
        with path.open('x') as out:
            writer=csv.writer(out,lineterminator='\n')
            writer.writerows([FIELDS,*result])
    with path.open() as fp:
        if list(csv.reader(fp))!=[FIELDS,*[list(map(str,row)) for row in result]]:
            raise ValueError('Motion measurements changed')
    print('Measured',len(result),'consecutive reflections')


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('video',type=Path)
    p.add_argument('--create',action='store_true')
    args=p.parse_args()
    run(args.video,args.create)

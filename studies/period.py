"""Check local video identities and measure the repeated limb cycle."""
import argparse
import cv2
import numpy as np
from tools.settings import configure, file_hash
from pathlib import Path


def report(path, spec):
    if file_hash(path) != spec['sha256']:
        raise ValueError('This reference has a different frame clock or encoding')
    video=cv2.VideoCapture(str(path))
    try:
        if not np.isclose(video.get(cv2.CAP_PROP_FPS), spec['fps']):
            raise ValueError('Unexpected frame rate')
        if 'repeat' not in spec:
            return {'identity':spec['sha256'], 'fps':video.get(cv2.CAP_PROP_FPS)}
        c=spec['repeat']
        first,stop=c['extent']
        x0,y0,x1,y1=c['domain']
        _,last=c['bounds']
        data=[]
        for frame in range(stop+last):
            ok,image=video.read()
            if not ok:
                raise ValueError('Missing frames in range')
            if frame>=first:
                small=cv2.resize(cv2.cvtColor(image,cv2.COLOR_BGR2GRAY),tuple(c['sample']),interpolation=cv2.INTER_AREA)
                data.append(small[y0:y1,x0:x1])
        signal=np.array(data,dtype=np.float32)
        end=stop-first
        scores=[(float(np.sqrt(np.mean((signal[:end]-signal[k:k+end])**2))),k)
                for k in range(c['bounds'][0],last+1)]
        order=sorted(scores)
        return {'identity':spec['sha256'], 'lag':order[0][1], 'rmse':order[0][0],
                'next':order[1], 'offsets':len(scores), 'frames':end}
    finally:
        video.release()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fit',type=Path)
    parser.add_argument('--check',type=Path)
    args=parser.parse_args()
    spec=configure('footfalls')[1]['footfalls']
    value=report(args.fit,spec['fit'])
    if value['lag']!=spec['fit']['period']:
        raise ValueError('Unexpected interval')
    print(value)
    if args.check:
        print(report(args.check,spec['check']))

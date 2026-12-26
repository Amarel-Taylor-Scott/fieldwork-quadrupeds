"""Measure the projected midline of a visible appendage on a contrast background."""
from argparse import ArgumentParser
from pathlib import Path
import numpy as np
from tools.settings import ROOT,configure,read,file_hash,encode
from .transfer import marks


def segment(img,p):
    import cv2
    channels=dict(zip(('blue','green','red'),cv2.split(img.astype('float32'))))
    ref=channels.pop(p['channel'])
    field=np.maximum.reduce(list(channels.values()))-ref
    binary=cv2.morphologyEx((field>=p['chromaFloor']).astype(np.uint8),cv2.MORPH_CLOSE,
                            np.ones((p['smoothPixels'],)*field.ndim,np.uint8))
    n,labels,stats,_=cv2.connectedComponentsWithStats(binary)
    if n<=1:
        raise ValueError('No foreground component')
    return labels==1+np.argmax(stats[1:,cv2.CC_STAT_AREA])


def trace(img,row,c,p):
    """The uppermost connected band beyond the marked attachment.

    Reject partial observations at the image edge and joined bands that
    cannot be separated from a leg. Unseen centers stay missing.
    """
    origin=int(row['tail_x'])
    y0=int(row['tail_y'])
    span=c['heading']*(int(row['nose_x'])-origin)
    if not span>0:
        raise ValueError('Unusable frame orientation')
    points=[]
    last=(0.,0.)
    for t in p['stations']:
        x=int(round(origin-c['heading']*t*span))
        a,b=x-p['spread'],x+1+p['spread']
        value=None
        if 0<=a<b<=img.shape[1]:
            occupied=np.median(img[:,a:b],axis=1)>0
            bounds=np.flatnonzero(np.diff(np.pad(occupied.astype(int),(1,1)))).reshape(-1,2)
            for top,bottom in bounds:
                width=(bottom-top)/span
                if width<p['floor']:
                    continue
                if width>p['limit'] or not top or bottom==len(occupied):
                    break
                v=((top+bottom-1)/2-y0)/span
                if abs(v-last[1])>p['maxSlope']*(t-last[0]):
                    break
                value=round(v,p['digits'])
                last=t,value
                break
        points.append(value)
    return points


def run(source):
    import cv2
    settings=configure('extension','alignment','posture','tracking')[1]
    p=settings['extension']['envelope']
    key=settings['posture']['profile']
    c=settings['tracking']['marks'][key]
    if file_hash(source)!=c['sha256']:
        raise ValueError('Wrong recording')
    table=marks(key,c)
    frames={int(row['frame']):row for row in table}
    v=cv2.VideoCapture(str(source))
    out=[]
    try:
        start=min(frames)
        if not v.set(cv2.CAP_PROP_POS_FRAMES,start):
            raise ValueError('Cannot seek in video')
        for k in range(start,max(frames)+1):
            ok,img=v.read()
            if not ok or img.shape[:2]!=(c['height'],c['width']):
                raise ValueError('Bad recording')
            if k not in frames:
                continue
            mask=segment(img,settings['alignment'][key])
            out.append(dict(frame=k,depth=trace(mask,frames[k],c,p)))
    finally:
        v.release()
    return dict(profile=key,sha256=c['sha256'],source=c['source'],stations=p['stations'],samples=out)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('--output',type=Path,default=ROOT/'studies/outline.json')
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    output=run(args.source)
    if args.verify:
        if read(args.output)!=output:
            raise ValueError('Mismatched sample')
    else:
        with args.output.open('xb') as f:
            f.write(encode(output)+b'\n')
    print(args.output.name,file_hash(args.output))

"""Estimate spacing between two swings in the first part of a side-view recording.

The preset below is specific to one dark leg crossing a green background.
It accepts an exact local recording and reads no landmark coordinates.
"""
from pathlib import Path
from argparse import ArgumentParser
import numpy as np
from tools.settings import ROOT, configure, file_hash, read, encode


def point(img, p, anchor=False):
    import cv2
    channel=dict(zip(('blue','green','red'),cv2.split(img.astype('float32'))))
    ref=channel.pop(p['channel'])
    chroma=np.maximum.reduce(list(channel.values()))-ref
    window=np.ones((p['smoothPixels'],)*chroma.ndim, np.uint8)
    binary=cv2.morphologyEx((chroma>=p['chromaFloor']).astype(np.uint8),cv2.MORPH_CLOSE,window)
    n,labels,stats,_=cv2.connectedComponentsWithStats(binary)
    if n<=1:
        raise ValueError('No moving region')
    i=1+np.argmax(stats[1:,cv2.CC_STAT_AREA])
    if stats[i,cv2.CC_STAT_AREA]<p['componentFloor']:
        raise ValueError('Insufficient colour contrast')
    y,x=np.nonzero(labels==i)
    x0=int(np.percentile(x,p['edgePercent'])+p['anchorShift'])
    band=y[np.abs(x-x0)<=p['band']]
    if not len(band):
        raise ValueError('Anchor leaves the mask')
    y0=int(np.percentile(band,p['topPercent']))
    if anchor:
        return x0,y0
    dx,dy=x-x0,y-y0
    keep=(dx>p['startX'])&(dx<p['endX'])&(dy>p['startY'])&(dy<p['endY'])
    w=np.maximum(p['cutoff']-ref[y[keep],x[keep]],0)*((dy[keep]-p['originY'])/p['scaleY'])**p['power']
    if w.sum()<p['minMass']:
        raise ValueError('No dark region at the expected distance from the anchor')
    return np.average(np.column_stack((dx[keep],dy[keep])),weights=w,axis=0)


def offset(features,lags,count,threshold):
    a=features[:count]
    scores=np.array([np.linalg.norm(a-features[k:k+count],axis=1).mean() for k in lags])
    best=int(np.argmin(scores))
    if best==0 or best==len(lags)-1 or not np.isfinite(scores).all():
        raise ValueError('No interior minimum in search window')
    before,v,after=scores[best-1:best+2]
    curvature=before+after-2*v
    if min(scores[0],scores[-1])-v<threshold or curvature<=0:
        raise ValueError('Ambiguous lag')
    # Vertex of the parabola through three unit-spaced samples.
    return lags[best]+(before-after)/(2*curvature),scores


def fit(key,source):
    import cv2
    config=configure('tracking','alignment')[1]
    c=config['tracking']['marks'][key]
    p=config['alignment'][key]
    if file_hash(source)!=c['sha256']:
        raise ValueError('The supplied copy does not match the frame reference')
    a,b=p['template']
    base=c['cycle']*p['offset']
    lags=list(range(base-p['margin'],base+p['margin']+1))
    end=b+lags[-1]
    if not (c['fit'][0]<=a<b<=c['fit'][1]<a+lags[0] and end<c['check'][0]):
        raise ValueError('The timing fit would cross a reserved interval')
    video=cv2.VideoCapture(str(source))
    features=[]
    try:
        if not video.set(cv2.CAP_PROP_POS_FRAMES,a):
            raise ValueError('Could not seek in the source file')
        for k in range(a,end+1):
            ok,image=video.read()
            if not ok or image.shape[:2]!=(c['height'],c['width']):
                raise ValueError(f'Bad frame {k}')
            features.append(point(image,p))
    finally:
        video.release()
    lag,scores=offset(np.asarray(features),lags,b-a+1,p['minContrast'])
    return dict(profile=key,sha256=c['sha256'],source=c['source'],framesRead=[a,end],
                template=p['template'],lags=lags,pixelErrors=scores.round(p['digits']).tolist(),
                cycle=round(float(lag/p['offset']),p['digits']),fixed=c['cycle'],feature=p['feature'])


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('--profile',default='fox')
    parser.add_argument('--output',type=Path,default=ROOT/'studies/spacing.json')
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    result=fit(args.profile,args.source)
    if args.verify:
        if read(args.output)!=result:
            raise SystemExit('Timing does not match the saved measurement')
    else:
        with args.output.open('xb') as stream:
            stream.write(encode(result)+b'\n')
    print(result)

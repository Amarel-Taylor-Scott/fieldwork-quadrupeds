"""Match a short visible foreleg swing to later appearances in an HD encode.

The slow and fast clocks are equivalent encodes of the same take. Only one
sample at the lower rate is used for the gait. The second file supplies detail.
"""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction
import math
from pathlib import Path
from tools.settings import ROOT, read, configure, file_hash, encode


def parameters():
    configs=configure('tracking','alignment','cadence')[1]
    spec=configs['cadence']
    profile=spec['profile']
    c=configs['tracking']['marks'][profile]
    original=read(ROOT/'studies/stride.json')
    if (c['sha256']!=original['sha256'] or original['frames'][1]!=spec['trainingThrough']
        or c['check'][1]!=spec['developmentThrough'] or spec['first']!=c['fit'][0]):
        raise ValueError('Check the fitting and review intervals')
    return spec,c,configs['alignment'][profile],original['choice']['travel']


def frames(video,lo,hi,dims,rate):
    import cv2 as cv
    cap=cv.VideoCapture(str(video),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1])
    try:
        if not cap.isOpened() or abs(cap.get(cv.CAP_PROP_FPS)-rate)>1/rate:
            raise ValueError('Frame rate differs')
        if not cap.set(cv.CAP_PROP_POS_FRAMES,lo):
            raise ValueError('Seek failed')
        for i in range(lo,hi+1):
            ok,im=cap.read()
            if not ok or im.shape[:2]!=dims:
                raise ValueError('Failed frame '+str(i))
            yield i,im
    finally:
        cap.release()


def measurement(small,large):
    from .align import point,offset
    import cv2 as cv
    import numpy as np
    spec,c,p,travel=parameters()
    q,h=spec['fit'],spec['image']
    if file_hash(small)!=c['sha256'] or file_hash(large)!=h['sha256']:
        raise ValueError('This measurement needs both exact copies')
    factor=h['width']//c['width']
    if (h['height']!=c['height']*factor or h['width']!=c['width']*factor or factor<1):
        raise ValueError('Expected a common image scale')
    # Scale the spatial axes only. Color and quantile thresholds stay fixed.
    recipe=p.copy()
    for k in ['smoothPixels','anchorShift','band','startX','endX','startY','endY','originY','scaleY']:
        recipe[k]*=factor
    recipe['componentFloor']*=factor**2
    a,b=spec['first'],spec['last']
    stride=h['framesPerSample']
    def gray(im):
        return cv.resize(cv.cvtColor(im,cv.COLOR_BGR2GRAY),tuple(h['probe']),interpolation=cv.INTER_AREA)
    reference={i:gray(im) for i,im in frames(small,a,b,(c['height'],c['width']),c['fps'])}
    shifts=h['shifts']
    samples={}
    features=[]
    prior=None
    changes=[[],[]]
    cv.setNumThreads(1)
    for i,im in frames(large,a*stride+min(shifts),b*stride+max(shifts),
                       (h['height'],h['width']),float(Fraction(*h['sampleRate']))):
        light=samples[i]=gray(im)
        if prior is not None:
            changes[int(i%stride==0)].append(float(cv.absdiff(prior,light).mean()))
        prior=light
        if i%stride or not a<=i//stride<=b:
            continue
        features.append(point(im,recipe)/factor)
    diff=np.asarray([[cv.absdiff(s,samples[i*stride+j]).mean() for j in shifts] for i,s in reference.items()])
    best=np.min(diff,axis=1)
    if np.max(best)>h['maxDifference']:
        raise ValueError('The two encodes might be out of sync')
    k=Counter(shifts[x] for x in diff.argmin(axis=1))
    digits=q['digits']
    matched=dict(count=len(features),offsets=[[j,k[j]] for j in shifts],worst=round(float(best.max()),digits),
                 changes=[round(float(np.median(arr)),digits) for arr in changes])
    template,finish=q['template']
    if not (c['fit'][0]<=template<c['swingCenter']<finish<=c['fit'][1]):
        raise ValueError('Template outside the first stride')
    signatures=np.asarray(features[template-a:])
    intervals=[]
    for index in range(1,q['intervals']+1):
        guess=round(index*travel['cycle'])
        lags=list(range(guess-q['radius'],guess+q['radius']+1))
        if finish+lags[-1]>b:
            raise ValueError('Incomplete timing window')
        lag,scores=offset(signatures,lags,finish-template+1,q['minContrast'])
        intervals.append(dict(index=index,first=template+lags[0],last=finish+lags[-1],
                              shift=round(float(lag),digits),errors=scores.round(digits).tolist()))
    return dict(source=c['source'],sha256=c['sha256'],image=h['sha256'],match=matched,
                template=q['template'],base=travel['cycle'],windows=intervals)


def retime(frame,result,c,fit):
    """Smoothly correct phase between swings without a velocity step."""
    cycle=result['base']
    elapsed=(frame-c['swingCenter'])/cycle
    fixed=1+elapsed
    shifts=[0]+[r['shift']-r['index']*cycle for r in result['windows']]
    t=min(len(shifts)-1,max(0,elapsed))
    i=math.floor(t)
    u=(t-i-fit['correctionStart'])/(fit['correctionEnd']-fit['correctionStart'])
    u=min(1,max(0,u))
    u=u*u*(3-2*u)
    delta=shifts[i]+(shifts[min(i+1,len(shifts)-1)]-shifts[i])*u
    return fixed,fixed-delta*fit['imageWeight']/cycle


def clocks():
    spec,c,p,path=parameters()
    q=spec['fit']
    result=read(ROOT/'studies'/q['result'])
    if (result['sha256']!=c['sha256'] or result['image']!=spec['image']['sha256'] or
        result['base']!=path['cycle'] or result['template']!=q['template'] or
        [x['index'] for x in result['windows']]!=list(range(1,q['intervals']+1))):
        raise ValueError('Use timing measured for these exact inputs')
    if not 0<=q['correctionStart']<q['correctionEnd']<=1 or not 0<=q['imageWeight']<=1:
        raise ValueError('Invalid clock interpolation')
    pairs=[retime(f,result,c,q) for f in range(spec['first'],spec['last']+1)]
    rates=[(b[1]-a[1])*path['cycle'] for a,b in zip(pairs,pairs[1:])]
    if not all(q['minRate']<=r<=q['maxRate'] for r in rates):
        raise ValueError('Non-monotone or abrupt changes in the source clock')
    return pairs


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('low',type=Path)
    parser.add_argument('high',type=Path)
    parser.add_argument('--verify',action='store_true')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    result=measurement(args.low,args.high)
    path=args.output or ROOT/'studies'/parameters()[0]['fit']['result']
    if args.verify:
        if read(path)!=result:
            raise ValueError('Image timing changed')
    else:
        with path.open('xb') as f:
            f.write(encode(result)+b'\n')
    print(result['match'],[w['shift'] for w in result['windows']])
    if not args.output:
        print(len(clocks()),'paired samples')

"""Estimate relative footfall timing from three labeled areas on a fixed shot.

An annotator indicates a planted toe in two consecutive contacts and a
third one in between. Each area has its own contrast and motion threshold.
The transition is where the local patch settles into its later appearance.
"""
import argparse
import cv2
import numpy as np
from pathlib import Path
from tools.settings import ROOT, configure, file_hash, read, encode


def estimate(values, cfg):
    k=max(cfg['minSide'],round(len(values)*cfg['edgeFraction']))
    if k*2>=len(values) or cfg['settle']>k:
        raise ValueError('Too short to establish both sides of the transition')
    anchor=np.median(values[-k:],axis=0)
    distance=np.sqrt(np.mean((values-anchor)**2,axis=(1,2)))
    before,after=float(np.median(distance[:k])),float(np.median(distance[-k:]))
    if before-after<cfg['minSignal']:
        raise ValueError('The area lacks contrast against the reference toe')
    normalized=(before-distance)/(before-after)
    found=[]
    for level in cfg['thresholds']:
        # Use the final sustained rise. Ignore a second moving foot that
        # might have passed over this location earlier in the window.
        for j in range(len(distance)-cfg['settle'],0,-1):
            if normalized[j-1]<level and np.all(normalized[j:j+cfg['settle']]>=level):
                found.append(float(j-1+(level-normalized[j-1])/(normalized[j]-normalized[j-1])))
                break
        else:
            raise ValueError('No stable arrival in this area')
    if not (min(found)>=cfg['minSide'] and max(found)<=len(distance)-cfg['minSide']):
        raise ValueError('An arrival lies too close to the edge')
    return found,before-after


def extract(path,spec,cfg):
    if file_hash(path)!=spec['sha256']:
        raise ValueError('Use the matching local encoding or relabel the regions')
    events=spec['events']
    if [v['role'] for v in events] not in (['fore','hind','fore'],['hind','fore','hind']):
        raise ValueError('Use consecutive contacts on one side')
    video=cv2.VideoCapture(str(path))
    try:
        hz=video.get(cv2.CAP_PROP_FPS)
        if not hz>0:
            raise ValueError('Invalid timebase')
        arrays=[[] for _ in events]
        for frame in range(max(v['cursor'] for v in events)+1):
            ok,image=video.read()
            if not ok:
                raise ValueError('Incomplete reference')
            for v,patches in zip(events,arrays,strict=True):
                if not v['cursor']-v['lookback']<=frame<=v['cursor']:
                    continue
                x,y,w=v['x'],v['y'],v['radius']
                h=w//2
                if w<2 or x<w or y<h or x+w>image.shape[1] or y+h>image.shape[0]:
                    raise ValueError('Contact area outside image')
                roi=image[y-h:y+h,x-w:x+w]
                patches.append(cv2.cvtColor(roi,cv2.COLOR_BGR2GRAY))
    finally:
        video.release()
    records=[]
    for item,values in zip(events,arrays,strict=True):
        offsets,contrast=estimate(np.asarray(values,dtype=np.float64),cfg)
        stamps=[item['cursor']-item['lookback']+offset for offset in offsets]
        records.append(dict(role=item['role'],frame=float(np.median(stamps)),
                            band=[min(stamps),max(stamps)],contrast=contrast))
    a,b,c=[v['frame'] for v in records]
    if not a<b<c:
        raise ValueError('Unexpected order')
    period=c-a
    if any((r['band'][1]-r['band'][0])/period>cfg['temporalBand'] for r in records):
        raise ValueError('Contact changes excessively with threshold')
    start=a if records[0]['role']=='hind' else b
    end=b if records[0]['role']=='hind' else c
    precision=cfg['digits']
    def clean(v):
        if isinstance(v,float):
            return round(v,precision)
        if isinstance(v,dict):
            return {k:clean(x) for k,x in v.items()}
        if isinstance(v,list):
            return list(map(clean,v))
        return v
    return clean(dict(sha256=spec['sha256'],source=spec['source'],fps=hz,
                     start=start,period=period,arrive=(end-start)/period,events=records))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('crossing',type=Path)
    parser.add_argument('slow',type=Path)
    parser.add_argument('--verify',action='store_true')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    config=configure('landings')[1]['landings']
    result={name:extract(getattr(args,name),config[name],config['probe']) for name in ['crossing','slow']}
    if args.verify:
        if read(ROOT/'studies/landings.json')!=result:
            raise ValueError('Timing result differs')
    elif args.output:
        with args.output.open('xb') as f:
            f.write(encode(result)+b'\n')
    print(result)

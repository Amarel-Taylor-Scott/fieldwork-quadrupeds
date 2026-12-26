"""Estimate the direction of a visible distal segment from local contrast.

The location tracker supplies the pivot. This module examines directions
around the fitted periodic bend. The second calibration swing chooses
the angular search settings. Its labels also contributed to the original
bend curve, so that interval is a training diagnostic.
"""
from pathlib import Path
from argparse import ArgumentParser
from itertools import product
import math
from .coupling import context, gather, bank
from .patches import predict
from .axis import camera
from .cadence import parameters
from tools.settings import configure, ROOT, read, encode, digest, file_hash


def setup():
    cfg=configure('lever')[1]['lever']
    spec,c,m,early,axis,tracking,ev,recipe,clock=context()
    guide=read(ROOT/'config/coordination.json')[spec['profile']]
    calibrated=ROOT/'studies'/tracking['measurement']
    if (guide['sha256']!=ev['video'] or guide['frames'][1]>ev['through'] or
        read(calibrated)['evidence']!=ev):
        raise ValueError('The source and timing must match the calibrated bend')
    evidence=dict(input=file_hash(calibrated),preset=digest(cfg['detection']),prior=digest(guide))
    return spec,c,m,early,axis,tracking,recipe,clock,guide,cfg,evidence


def scan(image,origin,prior,heading,offset,length,config):
    """Contrast between a band and its two flanks over a range of angles."""
    import numpy as np
    import cv2 as cv
    q=config
    angles=prior+np.linspace(-q['arc'],q['arc'],q['steps'])
    forward=np.stack([heading*np.sin(angles),np.cos(angles)],axis=1)
    across=np.stack([forward[:,1],-forward[:,0]],axis=1)
    ray=origin+forward[:,None,:]*np.arange(q['first'],length+1)[None,:,None]
    def at(shift):
        xy=ray+across[:,None,:]*shift
        return cv.remap(image,xy.astype('float32'),None,cv.INTER_LINEAR)
    width=q['width']
    core=(at(0)*2+at(width)+at(-width))/4
    contrast=core-(at(-offset)+at(offset))/2
    return angles,core.mean(1),contrast.mean(1)


def estimate(prior,scan,weight,penalty,temperature):
    import numpy as np
    angles,core,contrast=scan
    score=weight*core+(1-weight)*contrast-penalty*(angles-prior)**2
    mask=np.exp((score-score.max())/temperature)
    return float(np.average(angles,weights=mask)),float(np.average(contrast,weights=mask))


def measure(video):
    import numpy as np
    from .replay import rounded
    spec,c,m,early,axis,tracking,recipe,clock,guide,cfg,ev=setup()
    q=cfg['detection']
    base=camera()
    settings=tracking['observations']
    data,images=gather(video,spec,c,m,base['scale'],settings,axis['extract'])
    side=-c['heading']
    bias=np.median([data[i]['front']-side*r['nose_x'] for i,r in early.items()])
    field=images['hock']
    del images
    phases=dict(enumerate(clock,spec['first']))
    curve=guide['curves']['bend']['samples']
    knots=np.linspace(0,1,len(curve))
    def prior(i):
        return math.pi/2-np.interp(phases[i]%1,knots,curve)
    for i,(_,_,origin) in field.items():
        origin[0]=round(side*(data[i]['front']-bias+base['scale'][-1]))
    def points(row):
        return np.array([[row['hock_x'],row['hock_y']]],dtype=float)
    hock=read(ROOT/'studies'/tracking['measurement'])['calibration']['hock']['setting']
    limits={**recipe,**settings['hock'],'radius':[hock[0]],'iterations':settings['hock']['iterations'] if hock[1] else 0}
    hits=bank(points,field,early,phases,c,parameters()[-1]['cycle'],limits)
    pivots={i:predict(items,hock)[0][0] for (i,_),items in hits.items()}
    examples={}
    for i,row in early.items():
        if i<c['review'][0] or row['end_x'] is None:
            continue
        examples[i]=math.atan2(c['heading']*(row['end_x']-row['hock_x']),row['end_y']-row['hock_y'])
    if len(examples)<q['minimum'] or not examples.keys()<=pivots.keys():
        raise ValueError('Insufficient visible segments')
    choices=[]
    for offset,length in product(q['offsets'],q['lengths']):
        scans={i:scan(field[i][0],pivots[i],prior(i),c['heading'],offset,length,q) for i in examples}
        for variant in product(q['weights'],q['penalties'],q['temperatures']):
            loss=[]
            for i,observed in examples.items():
                value,_=estimate(prior(i),scans[i],*variant)
                loss.append(abs(math.degrees(observed-value)))
            choices.append((sum(loss)/len(loss),[offset,length,*variant]))
    score,winner=min(choices)
    offset,length,*settings=winner
    rows=[]
    for i,xy in sorted(pivots.items()):
        if i<=spec['trainingThrough']:
            continue
        base=prior(i)
        rays=scan(field[i][0],xy,base,c['heading'],offset,length,q)
        direction,strength=estimate(base,rays,*settings)
        rows.append(dict(frame=i,angle=direction,change=direction-base,strength=strength))
    return rounded(dict(source=c['source'],evidence=ev,examples=len(examples),trials=len(choices),
        choice=winner,mae=score,rows=rows),q['digits'])


def controls():
    spec,c,_,_,_,_,_,_,_,cfg,evidence=setup()
    result=read(ROOT/'studies'/cfg['measurement'])
    q=cfg['detection']
    rows={r['frame']:r for r in result['rows']}
    if (result['evidence']!=evidence or len(rows)!=len(result['rows']) or
        min(rows)<=spec['trainingThrough'] or max(rows)>spec['last']):
        raise ValueError('The distal tracker is stale')
    weights=q['coefficients']
    if len(weights)%2!=1 or min(weights)<0 or not sum(weights) or q['start']>=q['full']:
        raise ValueError('Invalid angular filter')
    def value(r):
        reliability=min(1,max(0,(r['strength']-q['start'])/(q['full']-q['start'])))
        if not math.isfinite(r['change']) or abs(r['change'])>q['arc']:
            raise ValueError('Direction outside the measured fan')
        return reliability*r['change']
    signals={}
    for i in rows:
        total=sum(w*value(rows[j]) for p,w in enumerate(weights) if (j:=i+p-len(weights)//2) in rows)
        signals[i]=total/sum(weights)
    return signals


def replay(source):
    cfg=configure('lever')[1]['lever']
    base=configure('coupling')[1]['coupling']
    if source['id']!=base['clip']:
        raise ValueError('Apply the angular correction to the full-body replay')
    changes=controls()
    frames=[]
    for i,row in enumerate(source['frames'],source['start']):
        if 'hind' in row:
            row={**row,'hind':{**row['hind'],'change':changes.get(i,0.)}}
        frames.append(row)
    return {**source,'id':cfg['clip'],'frames':frames,'rear':{**source['rear'],**cfg['rear']},
            'title':'Five swings · Whole stride','short':'Whole stride',
            'detail':'The head, back and paws follow the footage. Contrast along the lower hind leg '
            'guides rotation about the paw. The comparison uses images and earlier review of these same swings.'}


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('video',type=Path)
    p.add_argument('--verify',action='store_true')
    p.add_argument('--output',type=Path)
    args=p.parse_args()
    result=measure(args.video)
    output=args.output or ROOT/'studies'/configure('lever')[1]['lever']['measurement']
    if args.verify:
        if result!=read(output):
            raise ValueError('Measured angles changed')
    else:
        with output.open('xb') as f:
            f.write(encode(result)+b'\n')
    print(result['examples'],result['trials'],result['choice'],result['mae'],len(result['rows']))

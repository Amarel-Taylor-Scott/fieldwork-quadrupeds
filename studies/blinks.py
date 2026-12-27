"""Score preserved predictions first, then fit separate cues for this recording."""
import argparse
import json
from statistics import median
from .lids import settings, apertures, score, contour, edge_points, fit_clock, table
from .lid_seal import expected
from tools.settings import ROOT, CFG, read, digest, file_hash


def highlights(c):
    """Measure both lids relative to the line through the visible corners."""
    cfg=c['anchors']
    marked=table(cfg['marks'])
    track={r['frame']:r for r in apertures(table(c['fit']['marks']),c['fit'])}
    steps=[]
    for row in marked:
        f=int(row['frame'])
        if row['visibility'] not in cfg['visibility'] or f not in track:
            raise ValueError('Invalid corner observation')
        r=track[f]
        x,y,a,b=(int(row[k]) for k in ('xMedial','yMedial','xLateral','yLateral'))
        if not x<r['x']<a or not (0<=y<c['source']['height'] and 0<=b<c['source']['height']):
            raise ValueError('Corner chord misses the observed meridian')
        baseline=y+(b-y)*(r['x']-x)/(a-x)
        steps.append(dict(frame=f,upper=baseline-r['top'],lower=r['bottom']-baseline))
    if [s['frame'] for s in steps]!=sorted(set(s['frame'] for s in steps)):
        raise ValueError('Corner marks must be in source order')
    start=next(s for s in steps if s['frame']==cfg['cue'])
    for s in steps:
        a=start['upper']-s['upper']
        b=start['lower']-s['lower']
        if s['frame']>start['frame'] and min(a,b)>0 and a+b>=cfg['minTravel']:
            s['share']=a/(a+b)
    used=[s['share'] for s in steps if 'share' in s]
    if len(used)<c['estimate']['minEndpoint']:
        raise ValueError('Too few distinct lid movements')
    digits=c['estimate']['digits']
    return dict(upper=round(median(used),digits),samples=len(used),
                range=[round(f(used),digits) for f in [min,max]],
                measurements=[{k:round(v,digits) for k,v in r.items()} for r in steps],marks=digest(marked))


def check(c):
    base=ROOT/'studies'
    a=c['anchors']
    freeze=read(base/a['seal'])
    if expected()!=freeze:
        raise ValueError('The initial timing changed after review')
    flow=read(base/a['flow'])
    if flow['source']!=freeze['source'] or flow['tracking']!=digest(c['tracking']):
        raise ValueError('Wrong view for tracking')
    if any([c['later'][name][k] for k in ('start','end')]!=pair
           for name,pair in zip(c['replays'],c['review'],strict=True)):
        raise ValueError('The two review windows must match the preserved schedule')
    if a['events']!=[a['reference'],*c['replays']]:
        raise ValueError('The replay list has changed')
    return freeze,flow


def learn():
    c=settings()[0]
    a=c['anchors']
    freeze,flow=check(c)
    rate=c['source']['rate']
    model=read(CFG/c['model'])['fox']
    digits=c['estimate']['digits']
    comparison=edge_points(c['later']['profile'],freeze['contourFrame'])
    source=c['source']
    study=dict(columns=['frame','gap','scale','x','top','bottom'],credit=source['credit'],title=source['shot'],url=source['url'],rate=rate,
               source=source['sha256'],seal=digest(freeze),model=freeze['model'],flow=digest(flow),
               profile=contour(comparison,digits),corners=highlights(c),events={})
    for name in a['events']:
        first=name==a['reference']
        w=c['fit'] if first else c['later'][name]
        rows=table(w['marks'])
        if flow['events'][name]['marks']!=digest(rows):
            raise ValueError('Recheck tracking for '+name)
        marks=apertures(rows,w)
        cue=w['cue']
        def error(params,shift=0):
            out=score(marks,cue+shift,params)
            return {k:round(v,digits) for k,v in out.items() if k!='residual'}
        # Both predictions are fixed before the new event is fitted.
        predictions={k:error(model[k]) for k in freeze['predicted']}
        sensitivity={k:[error(model[k],shift)['meanAbsolute']
                        for shift in (-a['step'],a['step'])] for k in freeze['predicted']}
        if not first:
            for k,values in freeze['predicted'].items():
                loss=sum(abs(r['gap']-r['scale']*values[max(0,r['frame']-cue)]) for r in marks)/len(marks)
                if abs(loss-predictions[k]['meanAbsolute'])>source['height']*10**-digits:
                    raise ValueError('Recomputed score and preserved response disagree')
        clock=model['clock'] if first else fit_clock(marks,w,{**c['estimate'],**c['replays'][name]},model['prior'],rate)
        entry=dict(clock=clock,first=w['start'],last=w['end'],cue=cue,marks=digest(rows),
                   samples=[[r['frame'],r['gap'],round(r['scale'],digits),r['x'],r['top'],r['bottom']] for r in marks],
                   soft=[int(r['frame']) for r in rows if r['visibility']=='soft'],
                   excluded=[[int(r['frame']),r['visibility']]for r in rows if not r['x']],
                   prediction=predictions,sensitivity=sensitivity,fit=error(clock))
        study['events'][name]=entry
    return study


def run(verify):
    c=settings()[0]
    dest=CFG/c['anchors']['output']
    result=learn()
    if verify:
        if read(dest)!=result:
            raise ValueError('Eyelid data differs from the marks')
    else:
        with dest.open('x') as f:
            json.dump(result,f,indent=2,allow_nan=False)
            f.write('\n')
    for name,row in result['events'].items():
        print(name,len(row['samples']),row['clock'],'prior, turn, own fit MAE in pixels',
              [r['meanAbsolute'] for r in [*row['prediction'].values(),row['fit']]])
    print('Upper share',result['corners']['upper'],result['corners']['samples'],'marks')
    print(dest.name,file_hash(dest))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify',action='store_true')
    run(parser.parse_args().verify)

"""Infer one visible paw from local templates. The pixels stay on disk.

Fit a patch library on the first swing, tune on the second, and combine
the early examples for inference on later frames. No future coordinates
are consumed by the tracker. The camera and coat preset is clip specific.
"""
from pathlib import Path
from argparse import ArgumentParser
from itertools import product
import math

from tools.settings import ROOT, configure, encode, read, file_hash, digest
from tools.marks import load
from .cadence import frames, parameters, clocks


def examples(c,spec):
    return [r for r in load(c['id']+'.csv') if r['frame']<=spec['trainingThrough']]


def crops(small,large,spec,c,anchor,recipe):
    import cv2 as cv
    import numpy as np
    from .align import point
    cv.setNumThreads(1)
    h=spec['image']
    if file_hash(small)!=c['sha256'] or file_hash(large)!=h['sha256']:
        raise ValueError('Unexpected video')
    factor=h['width']//c['width']
    a,b=spec['first'],spec['last']
    refs={i:np.array(point(im,anchor,True)) for i,im in frames(small,a,b,(c['height'],c['width']),c['fps'])}
    w,d=recipe['width'],recipe['height']
    stride=h['framesPerSample']
    out={}
    for index,im in frames(large,stride*a,stride*b,(h['height'],h['width']),h['sampleRate'][0]/h['sampleRate'][1]):
        if index%stride:
            continue
        i=index//stride
        x,y=refs[i]
        left=max(0,min(c['width']-w,x-recipe['left']))
        top=max(0,min(c['height']-d,y+recipe['top']))
        patch=im[top*factor:(top+d)*factor,left*factor:(left+w)*factor]
        clipped=cv.resize(patch,(w,d),interpolation=cv.INTER_AREA)
        gray=cv.cvtColor(clipped,cv.COLOR_BGR2GRAY).astype('float32')
        normalized=np.clip((recipe['dark']-gray)/recipe['contrast'],0,1)
        smooth=cv.GaussianBlur(normalized,(recipe['blur'],)*2,recipe['sigma'])
        out[i]=(smooth,np.asarray([left,top]),refs[i])
    return out


def coords(row):
    import numpy as np
    return np.array([[row[k+'_x'],row[k+'_y']] for k in ['carpus','toe']],dtype=float)


def angle(points,c):
    x,y=points[1]-points[0]
    return math.atan2(y,c['heading']*x)


def locate(patches,template,frame,radius,m,points=coords):
    """Find the best local translation. Discard low-contrast false matches."""
    import cv2 as cv
    import numpy as np
    source,offset,ref=patches[template['frame']]
    image,origin,anchor=patches[frame]
    pos=points(template)
    middle=np.rint(pos.mean(0)).astype(int)
    u,v=middle-offset-radius
    size=2*radius+1
    if min(u,v)<0 or v+size>source.shape[0] or u+size>source.shape[1]:
        return
    tile=source[v:v+size,u:u+size]
    if tile.std()<m['minSigma']:
        return
    dx,dy=m['horizontal'],m['vertical']
    x,y=middle-ref+anchor-origin-radius
    x0,y0=max(0,x-dx),max(0,y-dy)
    area=image[y0:y+dy+size,x0:x+dx+size]
    if min(area.shape)<size:
        return
    corr=cv.matchTemplate(area,tile,cv.TM_CCOEFF_NORMED)
    _,score,_,(i,j)=cv.minMaxLoc(corr)
    x,y=x0+i,y0+j
    found=image[y:y+size,x:x+size]
    if found.std()<m['minSigma'] or score<m['scoreFloor']:
        return
    local=pos-middle+radius
    first=local+origin+[x,y]
    if np.linalg.norm((first-anchor)-(pos-ref),axis=1).max()>m['maxDrift']:
        return
    # A small rigid correction is optional. The validation interval chooses
    # its strength. A failed fit simply retains the translation.
    corrected=first
    confidence=score
    if not m['iterations']:
        return first,corrected,score,confidence
    identity=np.eye(2,3,dtype='float32')
    stop=(cv.TERM_CRITERIA_EPS|cv.TERM_CRITERIA_COUNT,m['iterations'],m['epsilon'])
    try:
        value,transform=cv.findTransformECC(tile,found,identity,cv.MOTION_EUCLIDEAN,stop,None,m['blur'])
        turn=math.atan2(transform[1,0],transform[0,0])
        q=local@transform[:,:2].T+transform[:,2]+origin+[x,y]
        if value>score and abs(turn)<=m['maxTurn'] and np.linalg.norm(q-first,axis=1).max()<=m['maxMotion']:
            confidence,corrected=value,q
    except cv.error:
        pass
    return first,corrected,score,confidence


def options(frameset,templates,phases,period,patches,m,radii):
    def swing(i):
        return phases[i]-round(phases[i])
    for i in frameset:
        for radius in radii:
            answers=[]
            for t in templates:
                a=t['frame']
                lag=period*abs(swing(i)-swing(a))
                if lag>m['spread']:
                    continue
                hit=locate(patches,t,i,radius,m)
                if hit is not None:
                    answers.append((lag,a,*hit))
            if answers:
                yield (i,radius),answers


def predict(matches,config):
    import numpy as np
    _,turn,penalty,temperature=config
    values=[]
    for lag,key,p,q,before,after in matches:
        weight=before+turn*(after-before)
        values.append((weight-penalty*lag,weight,key,p+turn*(q-p)))
    best=max(values,key=lambda x:x[0])
    mass=np.exp([(x[0]-best[0])/temperature for x in values])
    return np.average([x[-1] for x in values],axis=0,weights=mass),best[1],best[2]


def tune(early,checks,phases,cycle,patches,m,c):
    import numpy as np
    bank=dict(options([r['frame'] for r in checks],early,phases,cycle,patches,m,m['radius']))
    trials=[]
    for setting in product(m['radius'],m['turn'],m['penalty'],m['temperature']):
        rows=[]
        for item in checks:
            matches=bank.get((item['frame'],setting[0]))
            if not matches:
                break
            observed=coords(item)
            estimate,_,_=predict(matches,setting)
            delta=angle(observed,c)-angle(estimate,c)
            deg=abs(math.degrees(math.atan2(math.sin(delta),math.cos(delta))))
            wrist,toe=np.linalg.norm(observed-estimate,axis=1)
            rows.append((wrist,toe,deg))
        if len(rows)!=len(checks):
            continue
        a,b,d=map(float,np.mean(rows,axis=0))
        cost=(a+b)/(2*m['distanceUnit'])+d/m['angleUnit']
        trials.append(dict(setting=list(setting),score=cost,angle=d,carpus=a,toe=b))
    if not trials:
        raise ValueError('Every candidate missed a required observation')
    return min(trials,key=lambda item:item['score']),trials


def train(low,high):
    import numpy as np
    spec,p,anchor,travel=parameters()
    c={**p,'id':spec['profile']}
    k=configure('patches')[1]['patches']
    m=k['matching']
    source=examples(c,spec)
    hand=[r for r in source if r['toe_x'] is not None]
    early=[r for r in hand if r['frame']<=c['fit'][1]]
    checks=[r for r in hand if r['frame']>=c['review'][0]]
    if (min(len(early),len(checks))<m['minimum'] or len(hand)!=len(early)+len(checks)
        or max(r['frame'] for r in hand)>=c['check'][0]):
        raise ValueError('Check the fitting partition')
    patches=crops(low,high,spec,c,anchor,k['crop'])
    # Rank using the reference clock alone. Even a fraction of a fitted
    # future shift would leak information into the final validation frame.
    cycle=travel['cycle']
    training={r['frame']:1+(r['frame']-c['swingCenter'])/cycle for r in hand}
    winner,trials=tune(early,checks,training,cycle,patches,m,c)
    setting=winner['setting']
    phases={i:v for i,(_,v) in enumerate(clocks(),spec['first'])}
    phases.update(training)
    calibration=np.median([[r['withers_x']-patches[r['frame']][2][0],
                            r['withers_y']-patches[r['frame']][2][1],
                            c['heading']*(r['nose_x']-r['tail_x'])] for r in source],axis=0)
    candidates=[i for i,q in phases.items() if i>spec['trainingThrough'] and abs(q-round(q))<=m['window']]
    results=[]
    for (i,_),matches in options(candidates,hand,phases,cycle,patches,m,[setting[0]]):
        est,score,template=predict(matches,setting)
        center=patches[i][2]+calibration[:2]
        reach=c['heading']*(est[1,0]-center[0])/calibration[2]
        drop=(est[0,1]-center[1])/calibration[2]
        results.append(dict(frame=i,template=template,confidence=score,angle=angle(est,c),reach=reach,
                            drop=drop,estimate=est.tolist()))
    count=math.prod(len(m[k]) for k in ['radius','turn','penalty','temperature'])
    result=dict(source=c['source'],video=c['sha256'],image=spec['image']['sha256'],
                through=spec['trainingThrough'],examples=digest(source),clock=file_hash(ROOT/'studies'/spec['fit']['result']),
                train=len(early),validation=len(checks),templates=len(hand),anchor=calibration.tolist(),
                trials=count,complete=len(trials),winner=winner,eligible=len(candidates),matches=results)
    from .replay import rounded
    return rounded(result,m['digits'])


def controls():
    """Ship bounded, smoothed instructions, with no evidence outside the track."""
    spec,p,_,_=parameters()
    c=configure('patches')[1]['patches']
    m,d=c['matching'],c['driver']
    data=read(ROOT/'studies'/m['result'])
    if (data['through']!=spec['trainingThrough'] or
        data['clock']!=file_hash(ROOT/'studies'/spec['fit']['result']) or
        data['video']!=p['sha256'] or data['image']!=spec['image']['sha256'] or
        data['examples']!=digest(examples({**p,'id':spec['profile']},spec))):
        raise ValueError('Changed tracking evidence or fitting set')
    rows={r['frame']:r for r in data['matches']}
    if (len(rows)!=len(data['matches']) or not rows or min(rows)<=spec['trainingThrough'] or
        max(rows)>spec['last'] or any(r['template']>spec['trainingThrough'] for r in rows.values())):
        raise ValueError('Unrecognized measurement interval')
    return smooth(rows,m,d,p)


def smooth(rows,m,d,p):
    def gain(r):
        v=(r['confidence']-m['scoreFloor'])/(m['scoreFull']-m['scoreFloor'])
        return max(0,min(1,v))
    kernel=d['smooth']
    if not len(kernel)%2 or min(kernel)<0 or not sum(kernel):
        raise ValueError('Use a nonzero, odd smoothing kernel')
    signals={}
    for i in rows:
        sample=[]
        for k,w in enumerate(kernel):
            j=i+k-len(kernel)//2
            if j in rows:
                sample.append((rows[j],gain(rows[j])*w))
        total=sum(w for _,w in sample)
        if total>0:
            signals[i]={k:sum(v[k]*w for v,w in sample)/total for k in ['angle','reach','drop']}
            signals[i]['weight']=total/sum(kernel)
    driver={**d,'anchor':p['withers'],'bone':p['driver']}
    return signals,driver


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('low',type=Path)
    parser.add_argument('high',type=Path)
    parser.add_argument('--verify',action='store_true')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    result=train(args.low,args.high)
    path=args.output or ROOT/'studies'/configure('patches')[1]['patches']['matching']['result']
    if args.verify:
        if read(path)!=result:
            raise ValueError('Tracking results have changed')
    else:
        with path.open('xb') as f:
            f.write(encode(result)+b'\n')
    print(result['winner'],result['complete'],len(result['matches']),result['eligible'])

"""A clip-specific experiment after inspecting the late failures.

Restrict muzzle search to the upper body. Track the tail base and the
visible hock separately, using early images and their local coordinates.
The public data contain pose targets and error summaries only.
"""
from pathlib import Path
from argparse import ArgumentParser
from itertools import product
from tools.settings import ROOT, configure, digest, encode, file_hash, read
from .axis import setup, camera
from .patches import locate, predict
from .cadence import frames, parameters
from .outline import controls as timings


def context():
    spec,profile,mask,examples,axis,ev=setup()
    a=configure('patches','coupling')[1]
    cfg=a['coupling']
    clock=timings()[0]
    details={**ev,'clock':digest(clock),'tracking':digest(a['patches']),
             'observations':digest(cfg['observations'])}
    return spec,profile,mask,examples,axis,cfg,details,a['patches']['matching'],clock


def gather(video,spec,c,m,scale,q,extract):
    import cv2 as cv
    import numpy as np
    from .appendage import segment
    if file_hash(video)!=c['sha256']:
        raise ValueError('Unexpected camera input')
    u,v,span=scale
    side=-c['heading']
    records={}
    fields={'tail':{},'hock':{}}
    cv.setNumThreads(1)
    for i,img in frames(video,spec['first'],spec['last'],(c['height'],c['width']),c['fps']):
        y,x=np.nonzero(segment(img,m))
        axis=side*x
        def front(data):
            return np.percentile(data,m['edgePercent'])
        def top(z):
            column=y[abs(axis-z)<=m['band']]
            if len(column)<extract['minPoints']:
                raise ValueError('Missing dorsal contour')
            return np.percentile(column,m['topPercent'])
        initial=front(axis)
        mask=y<top(initial+u)+q['maskHeight']*span
        head=front(axis[mask])
        samples=y[mask&(axis<=head+extract['noseBand'])]
        if len(samples)<extract['minPoints']:
            raise ValueError('No visible snout')
        back=top(head+v)
        records[i]=dict(front=head,withers=top(head+u),back=back,nose=np.median(samples),excluded=head-initial)
        gray=cv.cvtColor(img,cv.COLOR_BGR2GRAY).astype('float32')
        sources={'tail':gray/q['luma'],'hock':np.clip((q['dark']-gray)/q['contrast'],0,1)}
        for name,plane in sources.items():
            smooth=cv.GaussianBlur(plane,(q['blur'],)*2,q['sigma'])
            fields[name][i]=[smooth,np.array([0,0]),np.rint([side*(head+span),back]).astype(int)]
    return records,fields


def bank(points,images,early,phases,c,cycle,recipe):
    """Rank a location using only examples from earlier strides."""
    choices={}
    for i in phases:
        if i<c['review'][0]:
            continue
        for radius in recipe['radius']:
            hits=[]
            for k,t in early.items():
                if i<=c['review'][1] and k>c['fit'][1]:
                    continue
                distance=phases[i]-phases[k]
                lag=cycle*abs(distance-round(distance))
                if lag>recipe['spread']:
                    continue
                match=locate(images,t,i,radius,recipe,points)
                if match is not None:
                    hits.append((lag,k,*match))
            if hits:
                choices[i,radius]=hits
    return choices


def learn(name,images,early,phases,c,cycle,recipe):
    import numpy as np
    def points(row):
        return np.array([[row[name+'_x'],row[name+'_y']]],dtype=float)
    matches=bank(points,images,early,phases,c,cycle,recipe)
    valid=[i for i in early if c['review'][0]<=i<=c['review'][1]]
    fits=[]
    trials=list(product(recipe['radius'],recipe['turn'],recipe['penalty'],recipe['temperature']))
    for setting in trials:
        errors=[]
        for i in valid:
            if (i,setting[0]) not in matches:
                break
            xy,_,_=predict(matches[i,setting[0]],setting)
            errors.append(abs(xy[0]-points(early[i])[0]))
        if len(errors)==len(valid):
            avg=np.mean(errors,axis=0)
            fits.append((float(avg.sum()),list(setting),avg.tolist()))
    if not fits:
        raise ValueError('No setting covered the validation interval')
    _,setting,mae=min(fits)
    track={}
    for i,radius in matches:
        if i<=c['review'][1] or radius!=setting[0]:
            continue
        xy,score,k=predict(matches[i,radius],setting)
        track[i]=dict(xy=xy[0],score=score,frame=k)
    return track,dict(trials=len(trials),eligible=len(fits),valid=len(valid),setting=setting,mae=mae,found=len(track))


def measure(video):
    import math
    import numpy as np
    from .replay import rounded
    spec,c,m,early,axis,cfg,ev,recipe,clock=context()
    q=cfg['observations']
    base=camera()
    u,v,span=base['scale']
    side=-c['heading']
    cycle=parameters()[-1]['cycle']
    data,fields=gather(video,spec,c,m,base['scale'],q,axis['extract'])
    shift=np.median([data[i]['front']-side*r['nose_x'] for i,r in early.items()])
    phases=dict(enumerate(clock,spec['first']))
    for source in fields.values():
        for i,(_,_,origin) in source.items():
            origin[0]=round(side*(data[i]['front']-shift+span))
    reports,tracks={},{}
    for name,images in fields.items():
        tracks[name],reports[name]=learn(name,images,early,phases,c,cycle,{**recipe,**q[name]})
    weights=q['smooth']
    radius=len(weights)//2
    if list(data)!=list(phases):
        raise ValueError('Some camera frames are missing')
    if len(weights)%2!=1 or min(weights)<0 or sum(weights)<=q['floor']:
        raise ValueError('Invalid smoothing kernel')
    def smooth(table,i):
        return np.average([table[max(spec['first'],min(spec['last'],i+j-radius))]for j in range(len(weights))],
                          weights=weights,axis=0)
    sizes={}
    for i,r in data.items():
        source=tracks['tail'].get(i)
        dist=span
        if source:
            length=side*source['xy'][0]-r['front']+shift
            if q['scaleRange'][0]*span<=length<=q['scaleRange'][1]*span:
                dist=length+(span-length)*q['defaultWeight']
        sizes[i]=dist
    motion={}
    hind={}
    for i,r in data.items():
        scale=smooth(sizes,i)
        a=math.atan2(r['withers']-r['back'],v-u)+base['bias'][0]
        d=(r['nose']-r['withers'])/scale+base['bias'][1]
        motion[i]=np.array([a,d,scale])
        item=tracks['hock'].get(i)
        if item:
            x,y=item['xy']
            weight=np.clip((item['score']-q['hock']['start'])/(q['hock']['full']-q['hock']['start']),0,1)
            if weight>q['floor']:
                hind[i]=np.array([(side*x-r['front']+shift)/scale-1,(y-r['back'])/scale,1])*weight
    rows=[]
    for i,r in data.items():
        angle,drop,length=smooth(motion,i)
        p=dict(frame=i,tilt=angle,drop=drop,length=length)
        if i>spec['trainingThrough']:
            block=[(h,w)for j,w in enumerate(weights) if (h:=hind.get(i+j-radius)) is not None]
            if block and any(abs(i-j)<=q['hock']['fill'] for j in hind):
                dz,dy,weight=sum(h*w for h,w in block)
                if weight>q['floor']:
                    p['hind']=dict(extension=dz/weight,drop=dy/weight,weight=weight/sum(weights))
        rows.append(p)
    return rounded(dict(source=c['source'],evidence=ev,calibration=reports,rows=rows),q['digits'])


def replay(clip):
    spec,c,_,_,axis,cfg,evidence,_,_=context()
    data=read(ROOT/'studies'/cfg['measurement'])
    fit=read(ROOT/'studies'/cfg['fit'])
    if (data['evidence']!=evidence or fit['input']!=file_hash(ROOT/'studies'/cfg['measurement'])
        or fit['settings']!=file_hash(ROOT/'config/axis.json') or fit['preset']!=file_hash(ROOT/'config/coupling.json')
        or fit['source']!=clip['take'] or c['sha256']!=clip['take']
        or fit['base']!=clip['id'] or clip['id']!=cfg['baseline']
        or clip['start']!=spec['first'] or len(clip['frames'])!=spec['last']-spec['first']+1):
        raise ValueError('Recompute the coupled observations and pose fit')
    limits={**axis['estimate']['bounds'],'bob':[cfg['heave']['min'],cfg['heave']['max']]}
    frames=[]
    for i,(frame,r,row) in enumerate(zip(clip['frames'],data['rows'],fit['controls'],strict=True),spec['first']):
        if (r['frame']!=i or set(row)!=set(limits) or any(not a<=row[k]<=b for k,(a,b) in limits.items())):
            raise ValueError('Invalid frame or rotation')
        result={**frame,**row}
        if 'hind' in r:
            if i<=spec['trainingThrough'] or not 0<r['hind']['weight']<=1:
                raise ValueError('Invalid rear track')
            result['hind']=r['hind']
        frames.append(result)
    return {**clip,'id':cfg['clip'],'axial':True,'frames':frames,'rear':cfg['hind'],
            'driver':{**clip['driver'],**cfg['driver']},
            'title':'Five swings · Whole body','short':'Whole body',
            'detail':'Exploratory. The muzzle stays in the upper part of the silhouette. Local patches '
            'track the hock and tail base. The hind lever can turn over a planted pad. '
            'The full shot was visible during development.'}


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('video',type=Path)
    p.add_argument('--verify',action='store_true')
    p.add_argument('--output',type=Path)
    args=p.parse_args()
    result=measure(args.video)
    output=args.output or ROOT/'studies'/configure('coupling')[1]['coupling']['measurement']
    if args.verify:
        if result!=read(output):
            raise ValueError('Measured targets changed')
    else:
        with output.open('xb') as f:
            f.write(encode(result)+b'\n')
    print(result['calibration'])

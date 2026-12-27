"""Fit a camera-relative head motion to nose displacement from one eye.

A single view does not determine 3D joint angles. This explicitly assumes a
pinhole camera, fixed distance to the eye and no extra head roll. Fit alternate
observations and report 2D residuals on the intervening visible frames.
"""
from argparse import ArgumentParser
from itertools import pairwise
from math import cos, sin, radians, dist
from statistics import mean
import json
from tools.settings import configure, CFG, read, digest
from .lids import table


def clamp(x,a=0,b=1):
    return min(b,max(a,x))


def vector(model,side):
    eye=model['eyes']
    x,y,z=eye['pivot']
    a=eye['angle']
    dx,dy,dz=model['nose']['center']
    return [dx-side*(x+sin(a)*eye['rise']),dy-y,dz-z+cos(a)*eye['rise']]


def project(offset,view,pose):
    yaw,pitch=pose
    x,y,z=offset
    a=radians(view['angle'])-yaw
    b=-radians(view['above'])
    y,z=y*cos(pitch)-z*sin(pitch),z*cos(pitch)+y*sin(pitch)
    x,z=x*cos(a)+z*sin(a),z*cos(a)-x*sin(a)
    y,z=y*cos(b)-z*sin(b),z*cos(b)+y*sin(b)
    scale=-view['focal']/(z+view['distance'])
    return [x*scale,y*scale]


def fit(observed,offset,view,start,settings):
    step=settings['increment']
    limits=[settings['yaw'],settings['pitch']]
    def cost(p):
        mismatch=dist(observed,project(offset,view,p))/view['focal']
        drift=dist(p,start)*settings['regularize']
        return mismatch*mismatch+drift*drift
    # Bounded pattern search. Each sample begins at the last accepted pose.
    p=list(start)
    scales=[(b-a)/4 for a,b in limits]
    for _ in range(settings['iterations']):
        trial=[p]
        for x in (-1,0,1):
            for y in (-1,0,1):
                trial.append([clamp(val+q*h,*bound)
                              for val,q,h,bound in zip(p,(x,y),scales,limits,strict=True)])
        target=min(trial,key=cost)
        if p==target:
            scales=[v/2 for v in scales]
            if max(scales)<step:break
        p=target
    return p


def at(keys,f):
    for (i,*a),(j,*b) in pairwise(keys):
        if f<=j:
            t=clamp((f-i)/(j-i))
            return [x+t*(y-x) for x,y in zip(a,b,strict=True)]
    return keys[-1][1:]


def build(s,key,evaluate):
    cfg=s['orientation-study']
    c=cfg['fit']
    view=cfg['recordings'][key]
    profile=s['profiles']['fox']
    pts=table(cfg['anchors' if key=='turn' else 'light'])
    ref=s['blinks']['events']
    eyes={f:[x,(a+b)/2] for name in view['eyes'] for f,_,_,x,a,b in ref[name]['samples']}
    delta=vector(profile,view['side'])
    trace={}
    for p in pts:
        f=int(p['frame'])
        if f not in eyes:
            if not any(f==i for n in view['eyes'] for i,_ in ref[n]['excluded']):
                raise ValueError('Unpaired nasal mark')
            continue
        x,y=eyes[f]
        ox,oy=view['offset']
        trace[f]=[int(p['x'])+ox-x,int(p['y'])+oy-y]
    if [min(trace),max(trace)]!=view['span'] or list(trace)!=sorted(trace):
        raise ValueError('Check source windows')
    observations=list(trace)
    train=sorted(set(observations[::c['step']]+[observations[-1]]))
    check=[f for f in trace if f not in train]
    previous=c['first']
    samples=[]
    for f in train:
        # The far eye has turned out of view. A second seed chooses the
        # profile solution when a frontal projection also fits the pair.
        if f==view.get('profileStart'):
            previous=view['profilePose']
        previous=fit(trace[f],delta,view,previous,c)
        samples.append(previous)
    keys=[]
    for i,(f,pair) in enumerate(zip(train,samples,strict=True)):
        sweight=c['soften'] if 0<i<len(train)-1 else 0
        def smooth(j):
            if not sweight:return pair[j]
            estimate=at([[train[k],*samples[k]] for k in (i-1,i+1)],f)
            return pair[j]+sweight*(estimate[j]-pair[j])
        keys.append([f,*[round(smooth(j),c['precision']) for j in range(2)],*eyes[f]])
    peak=max(dist(a[1:3],b[1:3])/(b[0]-a[0]) for a,b in pairwise(keys))
    if peak>c['speedLimit']:
        raise ValueError('Check fitted angular speed')
    def loss(frames,trajectory):
        errors=[dist(trace[f],project(delta,view,at(trajectory,f)[:2])) for f in frames]
        return dict(count=len(errors),mean=round(mean(errors),3),worst=round(max(errors),3))
    result=dict(calibration=view,sourceMarks=digest(pts),keys=keys,
                peak=round(peak,c['precision']),fit=loss(train,keys))
    if evaluate:
        result['check']=dict(frames=check,still=loss(check,[keys[0]]),
            endpoints=loss(check,[keys[0],keys[-1]]),motion=loss(check,keys))
    return result


def learn(evaluate=True):
    _,s=configure('profiles','orientation-study','blinks')
    c=s['orientation-study']
    result=dict(source=s['blinks']['source'],config=digest(c),columns=['frame','yaw','pitch','eyeX','eyeY'],
                sessions={k:build(s,k,evaluate) for k in c['recordings']})
    return result,CFG/c['output']


def run(action):
    result,dest=learn(action!='fit')
    for k,v in result['sessions'].items():
        print(k,'training',v['fit'],'peak change',v['peak'])
        print('yaw, pitch',[(row[0],round(row[1],3),round(row[2],3)) for row in v['keys'][::max(1,len(v['keys'])//8)]])
        if 'check' in v:print(v['check'])
    if action=='create':
        with dest.open('x') as fp:
            json.dump(result,fp,indent=2,allow_nan=False)
            fp.write('\n')
    elif action=='verify' and result!=read(dest):
        raise ValueError('Motion differs from registered points')


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['fit','create','verify'])
    run(p.parse_args().action)

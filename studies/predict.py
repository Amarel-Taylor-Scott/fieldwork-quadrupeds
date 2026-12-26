"""Use an accepted checkpoint on local motion capture or a continuous fox track."""
from pathlib import Path
import argparse
import csv
import math

import numpy as np
from . import forecast, portable, classify, geometry
from .store import Registry, create
from tools.settings import DATA,read,encode,digest,file_hash,checked_path


def model(folder,name):
    implementation=read(folder/'implementation.json')
    modules=[forecast,geometry] if name=='forecast' else [portable,classify]
    for module in modules:
        src=Path(module.__file__)
        if file_hash(src)!=implementation['files']['studies/'+src.name]:
            raise ValueError('Return to the matching feature implementation for '+src.name)
    info=read(folder/(name+'-selection.json'))
    with np.load(folder/(name+'.npz'),allow_pickle=False) as archive:
        weights=dict(archive)
    if not all(np.isfinite(array).all() for array in weights.values()):
        raise ValueError('Non-finite coefficient in active model')
    return info,weights


def past(item,c):
    """Features up to each observed frame, including the final available frame."""
    z=item['target']
    n=c['history']
    if len(z)<n or n<2 or not np.isfinite(z).all():
        raise ValueError('A full finite history is required')
    views=np.lib.stride_tricks.sliding_window_view(z,n,axis=0).swapaxes(1,2)
    r,b,head=(item[k] for k in ['root','chest','head'])
    up=c['up']
    facing=b-r
    facing[:,up]=0
    lengths=np.linalg.norm(facing,axis=1,keepdims=True)
    if np.any(lengths<=0):
        raise ValueError('Missing facing direction')
    facing/=lengths
    velocity=forecast.backward((r+b)/2)*c['rate']
    forward=(velocity*facing).sum(1)
    side=np.cross(facing,velocity)[:,up]
    yaw=np.cross(facing[:-1],facing[1:])[:,up]
    pitch=b[:,up]-r[:,up]
    context=np.column_stack([pitch,forecast.backward(pitch)*c['rate'],forward,abs(side),
                             np.r_[0.,abs(yaw)]*c['rate'],head[:,up]-b[:,up],velocity[:,up]])
    # The reflection helper mirrors the y field as well, even though
    # prediction only uses x and body. Use the last observed paw vector.
    data=dict(x=views.reshape(len(views),-1).copy(),body=context[n-1:],y=z[n-1:])
    if not all(np.isfinite(q).all() for q in data.values()):
        raise ValueError('Non-finite motion')
    return data


def trajectory(folder,path):
    info,w=model(folder,'forecast')
    c=info['settings']
    source=geometry.extract_capture(path,c)
    signals=past(source,c)
    values=forecast.apply(w,signals,info['selected'],c)
    if not np.isfinite(values).all():
        raise ValueError('Invalid forecast')
    return dict(kind='forecast',fps=c['rate'],firstObservedEnd=c['history']-1,horizon=c['horizon'],
                units='source coordinates divided by reference length',referenceLength=c['reference_length'],
                columns=[axis+' '+name for axis in ('along','height') for name in c['labels']],
                rows=values.tolist())


def observations(path,fps):
    if not math.isfinite(fps) or fps<=0:
        raise ValueError('Supply the source frame rate')
    fields=['frame','track','cx','cy','width','height']
    with path.open('r',encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if not reader.fieldnames or any(k not in reader.fieldnames for k in fields):
            raise ValueError('Use frame,track,cx,cy,width,height columns')
        data=list(reader)
    if len(data)<2:
        raise ValueError('Supply a contiguous track with at least two boxes')
    obs=np.asarray([[float(row[k]) for k in fields[2:]] for row in data])
    frame=np.asarray([int(row['frame']) for row in data])
    track=[row['track'].strip() for row in data]
    if not np.isfinite(obs).all() or np.any(obs[:,2:]<=0) or frame[0]<0 or not all(track):
        raise ValueError('Use positive sizes and non-negative source frame numbers')
    if len(set(track))!=1 or np.any(np.diff(frame)!=1):
        raise ValueError('Give each contiguous track its own file')
    return dict(observation=obs,track=track,frame=frame,fps=fps)


def activity(folder,path,fps):
    info,w=model(folder,'activity')
    c,choice=info['settings'],info['winner']
    if choice['signal'] not in ('box','baseline'):
        raise ValueError('This checkpoint also requires pixel motion')
    item=observations(path,fps)
    x=classify.features(item,c)[choice['signal']]
    y=portable.estimate(w,x,c['smooth'])
    return dict(kind='activity',fps=fps,first=int(item['frame'][0]),classes=c['classes'],
                context='offline, uses adjacent frames on both sides',rows=y.tolist())


def write(result,path=None):
    parent=DATA/'predictions'
    target=checked_path(parent,path or digest(result)+'.json')
    if not target.exists():
        create(target,encode(result)+b'\n')
    elif read(target)!=result:
        raise FileExistsError('Choose a new prediction name')
    return target


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    modes=p.add_subparsers(dest='mode',required=True)
    for mode in ['trajectory','activity']:
        sub=modes.add_parser(mode)
        sub.add_argument('input',type=Path)
        sub.add_argument('--name',help='New JSON filename within the predictions folder')
        if mode=='activity':
            sub.add_argument('--fps',required=True,type=float)
    args=p.parse_args()
    key=file_hash(args.input)
    folder,record=Registry().current()
    value=trajectory(folder,args.input) if args.mode=='trajectory' else activity(folder,args.input,args.fps)
    if file_hash(args.input)!=key:
        raise ValueError('Source changed during evaluation')
    result={**value,'source':key,'checkpoint':folder.name}
    path=write(result,args.name)
    print(path.name,'rows',len(result['rows']),'sha256',file_hash(path))

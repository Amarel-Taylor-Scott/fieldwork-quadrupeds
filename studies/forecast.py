"""Timeline-safe forecasts for eight paw coordinates from recorded trajectories."""
from __future__ import annotations
from pathlib import Path
import argparse
import json
import os
import tempfile
import numpy as np
from .ingest import load, guard, inventory
from tools.settings import DATA, digest, encode, read, file_hash, configure


def backward(x):
    return np.diff(x,axis=0,prepend=x[:1])


def history(item,c):
    # All features are available as of the last observed frame. A central
    # difference at that boundary would leak the first unobserved frame.
    z=item['target']
    n,h=c['history'],c['horizon']
    windows=np.lib.stride_tricks.sliding_window_view(z,n+h,axis=0).swapaxes(1,2)
    x,y=windows[:,:n],windows[:,-1]
    r,b,head=item['root'],item['chest'],item['head']
    up=c['up']
    unit=b-r
    unit[:,up]=0
    unit/=np.linalg.norm(unit,axis=1,keepdims=True)
    velocity=backward((b+r)/2)*c['rate']
    forward=(velocity*unit).sum(1)
    side=np.cross(unit,velocity)[:,up]
    yaw=np.cross(np.roll(unit,1,axis=0),unit)[:,up]
    yaw[0]=0
    pitch=b[:,up]-r[:,up]
    context=np.column_stack((pitch,c['rate']*backward(pitch),forward,abs(side),
                             abs(yaw)*c['rate'],head[:,up]-b[:,up],velocity[:,up]))
    return dict(x=x.reshape(len(y),-1).copy(),y=y.copy(),body=context[n-1:-h].copy())


def dataset(data):
    data=list(data)
    return {k:np.concatenate([r[k] for r in data]) for k in ['x','y','body']}


def design(data,c,variant):
    x=data['x']
    if variant=='context':
        return np.column_stack([x,data['body']])
    return x


def reflected(data,c):
    k=len(c['swap'])
    return dict(x=data['x'].reshape(len(data['x']),-1,k)[:,:,c['swap']].reshape(data['x'].shape),
                y=data['y'][:,c['swap']],body=data['body'])


def standard(data,c,variant):
    aug=variant!='raw'
    if aug:
        data=dataset([data,reflected(data,c)])
    x=design(data,c,variant)
    y=data['y']
    mu,sd=x.mean(0),x.std(0)
    sd[sd<c['eps']]=1.
    return (x-mu)/sd,y-y.mean(0),dict(mu=mu,sd=sd,bias=y.mean(0))


def project(z,settings,c):
    if not settings['hidden']:
        return z
    rng=np.random.default_rng(c['seed'])
    directions=rng.standard_normal((z.shape[1],settings['hidden']))
    phi=rng.uniform(0,2*np.pi,settings['hidden'])
    phase=z@directions*(settings['bandwidth']/np.sqrt(z.shape[1]))+phi
    return np.column_stack((z,np.cos(phase)))


def fit(data,setting,c):
    z,y,model=standard(data,c,setting['variant'])
    z=project(z,setting,c)
    scale=setting['penalty']
    # Ridge uses mergeable sums. A change in normalization refits from
    # cached per-take tensors, without modifying any previous run.
    gram=z.T@z
    rhs=z.T@y
    model['weights']=np.linalg.solve(gram+scale*np.eye(len(gram)),rhs)
    return model


def apply(model,data,setting,c):
    def predict(source):
        inputs=design(source,c,setting['variant'])
        z=(inputs-model['mu'])/model['sd']
        return project(z,setting,c)@model['weights']+model['bias']
    straight=predict(data)
    if setting['variant']=='raw':
        return straight
    return (straight+predict(reflected(data,c))[:,c['swap']])/2


def candidates(c):
    for variant in c['packets']:
        for reg in c['penalties']:
            yield dict(variant=variant,penalty=reg,hidden=0,bandwidth=0.)
    for variant in [s for s in c['packets'] if s!='raw']:
        for width in c['hidden']:
            for scale in c['bandwidth']:
                for penalty in c['ridgeGrid']:
                    yield dict(variant=variant,penalty=penalty,hidden=width,bandwidth=scale)


def rmse(x,y):
    return float(np.sqrt(np.mean((x-y)**2)))


def by_take(result,truth,files):
    out={}
    start=0
    for key,item in files.items():
        end=start+len(item['y'])
        out[key]=rmse(result[start:end],truth[start:end])
        start=end
    if start!=len(truth):
        raise ValueError('File boundaries disagree')
    return out


def report(training,previous,validation,c):
    v=dataset(validation.values())
    trials=[]
    base=dict(variant='raw',penalty=c['penalty'],hidden=0,bandwidth=0.)
    prior=fit(previous,base,c)
    prior_result=apply(prior,v,base,c)
    for cfg in candidates(c):
        m=fit(training,cfg,c)
        pred=apply(m,v,cfg,c)
        per=by_take(pred,v['y'],validation)
        trials.append(dict(setting=cfg,rmse=rmse(pred,v['y']),per_take=per,mean_take=float(np.mean(list(per.values())))))
        print(cfg,trials[-1]['rmse'],flush=True)
    chosen=min(trials,key=lambda t:(t['rmse'],t['mean_take']))
    return dict(prior=base,prior_error=rmse(prior_result,v['y']),
                prior_by_take=by_take(prior_result,v['y'],validation),trials=trials,selected=chosen['setting'],
                val_error=chosen['rmse'],validation_windows=len(v['y']),training_windows=len(training['y']))


def score(rows,prior,predicted,settings,c):
    data=dataset(rows.values())
    y=data['y']
    size=y.shape[1]
    last=data['x'][:,-size:]
    linear=last+c['horizon']*(last-data['x'][:,-size*2:-size])
    refs=dict(last=last,linear=linear,prior=apply(prior,data,settings['prior'],c),
              current=apply(predicted,data,settings['selected'],c))
    by={k:by_take(v,y,rows) for k,v in refs.items()}
    summary={k:rmse(v,y) for k,v in refs.items()}
    average={k:float(np.mean(list(v.values()))) for k,v in by.items()}
    details={name:{k:v[name] for k,v in by.items()} for name in rows}
    return dict(windows=len(y),rmse=summary,mean_take=average,details=details,
                current_better_than_prior=sum(v['current']<v['prior'] for v in details.values()),
                by_coordinate=np.sqrt(np.mean((refs['current']-y)**2,axis=0)).tolist())


def collect(rows,c,split):
    return {r['file']:history(load('trajectory',r),c) for r in rows if r['split']==split}


def init():
    settings=configure('processing','selection')[1]
    c={**settings['processing']['trajectory'],**settings['selection']['forecast']}
    rows=inventory('trajectory')
    guard(rows)
    if sorted(set(r['split'] for r in rows))!=sorted(c['tiers']):
        raise ValueError('Unexpected data split')
    train=collect(rows,c,'train')
    if not set(c['previousTraining']).issubset(train):
        raise ValueError('An old training source left the training partition')
    validation=collect(rows,c,'validation')
    previous=dataset([train[k] for k in c['previousTraining']])
    training=dataset(train.values())
    fingerprint=digest([c,rows,file_hash(__file__),file_hash(Path(__file__).with_name('geometry.py')),file_hash(Path(__file__).with_name('ingest.py'))])
    root=DATA/'runs'/'forecast'/fingerprint
    root.mkdir(parents=True,exist_ok=True)
    return root,rows,c,previous,training,validation


def run(holdout=False):
    root,rows,c,previous,training,validation=init()
    path=root/'selection.json'
    if not path.exists():
        if holdout:
            raise ValueError('Freeze selection first')
        info=report(training,previous,validation,c)
        with path.open('xb') as f:
            f.write(encode(dict(**info,settings=c,key=root.name,partition=[(r['file'],r['split'],r['sha256']) for r in rows])))
    info=read(path)
    if info['key']!=root.name:
        raise ValueError('Selection identity mismatch')
    model=fit(training,info['selected'],c)
    weights=root/'model.npz'
    if not weights.is_file():
        with tempfile.NamedTemporaryFile(dir=root,delete=False) as f:
            np.savez_compressed(f,**model)
        os.replace(f.name,weights)
    with np.load(weights,allow_pickle=False) as stored:
        for k,v in model.items():
            if not np.allclose(v,stored[k],atol=c['eps'],rtol=c['eps']):
                raise ValueError('Stored model differs from deterministic refit')
    print('Frozen',root.name,'old',info['prior_error'],'new',info['val_error'],info['selected'],flush=True)
    if holdout:
        out=root/'holdout.json'
        if not out.is_file():
            prior=fit(previous,info['prior'],c)
            scores={k:score(collect(rows,c,k),prior,model,info,c) for k in ['test','legacy_review']}
            with out.open('xb') as f:
                f.write(encode(dict(freeze=digest(info),scores=scores)))
        observed=read(out)
        if observed['freeze']!=digest(info):
            raise ValueError('Unrecognized holdout report')
        for k,x in observed['scores'].items():
            print(k,x['windows'],x['rmse'],x['current_better_than_prior'],flush=True)
    return root


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--holdout',action='store_true')
    run(parser.parse_args().holdout)

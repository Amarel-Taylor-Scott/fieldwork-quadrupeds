"""Group-aware activity classification at supplied boxes, with source-level scoring."""
from __future__ import annotations
from pathlib import Path
import argparse
import json
import numpy as np
from scipy.ndimage import uniform_filter1d
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from .ingest import inventory, guard, load
from tools.settings import DATA, configure, digest, encode, file_hash, read


def features(item, c):
    raw = item['observation']
    if np.unique(item['track']).size != 1 or np.any(np.diff(item['frame']) != 1):
        raise ValueError('Split coverage gaps or multiple tracks before temporal smoothing')
    center = raw[:,:2]
    width, height = raw[:,2], raw[:,3]
    flow = raw[:,4:]
    idx = np.arange(len(raw))
    box, pixels, rates = [], [], []
    for radius in c['temporal']:
        lo,hi = (idx-radius).clip(min=0),(idx+radius).clip(max=len(raw)-1)
        span = 2*radius+1
        filtered = lambda z: uniform_filter1d(z,span,axis=0,mode='nearest')
        gain = float(item['fps'])/((hi-lo)*filtered(height))
        vel = np.abs(center[hi]-center[lo])*gain[:,None]
        speed = np.linalg.norm(vel,axis=1)
        rates.append(speed)
        delta = np.column_stack([np.abs(width[hi]-width[lo]),np.abs(height[hi]-height[lo])])*gain[:,None]
        box.extend([vel,speed,delta,filtered(width/height)])
        pixels.extend([filtered(flow),np.sqrt(np.maximum(0,filtered(flow**2)-filtered(flow)**2))])
    return {'box':np.column_stack(box),'flow':np.column_stack(pixels),
            'both':np.column_stack(box+pixels),'baseline':np.median(rates,axis=0)}


def cases(c,split):
    rows=inventory('observation')
    guard(rows)
    for r in rows:
        if r['split'] != split:
            continue
        item=load('observation',r)
        yield dict(group=r['group'],name=Path(r['video']).stem,signals=features(item,c),y=item['label'],
                   fps=float(item['fps']),first=int(item['frame'][0]),key=str(item['key']))


def fit(items, cfg, c):
    if cfg['model']=='rule':
        return None
    field=cfg['signal']
    x=np.concatenate([item['signals'][field] for item in items])
    y=np.concatenate([item['y'] for item in items])
    if cfg['model']=='trees':
        model=ExtraTreesClassifier(n_estimators=c['trees'], max_depth=cfg['depth'],
           min_samples_leaf=c['min_samples'], class_weight='balanced', n_jobs=c['parallelism'],
           random_state=c['seed'])
    elif cfg['model']=='logit':
        model=make_pipeline(StandardScaler(),LogisticRegression(class_weight='balanced',
             C=cfg['C'],max_iter=c['solverIterations'],random_state=c['seed']))
    else:
        raise KeyError(cfg['model'])
    return model.fit(x[y>=0],y[y>=0])


def infer(model,item,cfg,c):
    if model is None:
        return np.digitize(item['signals']['baseline'],c['baseline_speeds'])
    # Smoothing is per contiguous track, with no access to target labels.
    probs=model.predict_proba(item['signals'][cfg['signal']])
    probs=uniform_filter1d(probs,c['smooth'],axis=0,mode='nearest')
    return model.classes_[np.argmax(probs,axis=1)]


def measures(matrix):
    m=np.asarray(matrix)
    denom=m.sum(axis=1)+m.sum(axis=0)
    per=np.divide(2.*np.diag(m),denom,out=np.zeros(len(m)),where=denom>0)
    return dict(frames=int(m.sum()),accuracy=float(np.trace(m)/m.sum()),macro_f1=float(per.mean()),
                f1=per.tolist(),confusion=m.tolist())


def score(rows,c):
    labels=np.arange(len(c['classes']))
    clips={}
    for item,pred in rows:
        valid=item['y']>=0
        if not valid.any():
            continue
        mat=confusion_matrix(item['y'][valid],pred[valid],labels=labels)
        clips[item['name']]=dict(**measures(mat),event=item['group'],unknown=int((~valid).sum()))
    events={k:measures(np.sum([a['confusion'] for a in clips.values() if a['event']==k],axis=0)) for k in sorted({x['event'] for x in clips.values()})}
    result=measures(np.sum([v['confusion'] for v in events.values()],axis=0))
    result.update(mean_event_accuracy=float(np.mean([v['accuracy'] for v in events.values()])),
                  clips=clips,events=events)
    return result


def validate(train,cfg,c):
    folds=sorted(set(i['group'] for i in train))
    predictions=[]
    for fold in folds:
        model=fit([i for i in train if i['group']!=fold],cfg,c)
        for item in train:
            if item['group']==fold:
                predictions.append((item,infer(model,item,cfg,c)))
    return score(predictions,c)


def candidates(c):
    yield dict(model='rule',signal='baseline')
    for field in ['box','flow','both']:
        for reg in c['penalties']:
            yield dict(model='logit',signal=field,C=reg)
        for limit in c['tree_depth']:
            yield dict(model='trees',signal=field,depth=limit)


def validate_grouped(c,train):
    trials=[]
    for cfg in candidates(c):
        res=validate(train,cfg,c)
        print(cfg,'macro F1 %.5f frame accuracy %.5f mean event accuracy %.5f'%(res['macro_f1'],res['accuracy'],res['mean_event_accuracy']),flush=True)
        trials.append(dict(config=cfg,validation=res))
    # Determine every comparison model before loading the official holdout.
    selected={key:max((t for t in trials if t['config']['signal']==key),
          key=lambda t:(t['validation']['macro_f1'],t['validation']['mean_event_accuracy']))['config']
          for key in ('baseline','box','flow','both')}
    winner=max(trials,key=lambda t:(t['validation']['macro_f1'],t['validation']['mean_event_accuracy']))['config']
    return dict(inputs=[r['key'] for r in train],classes=c['classes'],version=file_hash(__file__),
                settings=c,selected=selected,winner=winner,trials=trials)


def evaluate(frozen,c,train):
    if frozen['version']!=file_hash(__file__) or frozen['settings']!=c or frozen['inputs']!=[i['key'] for i in train]:
        raise ValueError('A setting, source or evaluator changed after selection')
    test=list(cases(c,'test'))
    if set(i['group'] for i in train)&set(i['group'] for i in test):
        raise ValueError('Event contamination')
    results,preview={},{}
    for name,cfg in frozen['selected'].items():
        model=fit(train,cfg,c)
        rows=[(item,infer(model,item,cfg,c)) for item in test]
        results[name]=score(rows,c)
        if cfg==frozen['winner']:
            for item,pred in rows:
                preview[item['name']]=dict(first=item['first'],fps=item['fps'],reference=item['y'].tolist(),estimate=pred.tolist())
        print(name,cfg,results[name]['macro_f1'],results[name]['accuracy'],flush=True)
    return dict(freeze=digest(frozen),winner=frozen['winner'],test=results,
                inputs=[r['key'] for r in test],preview=preview)


def run(holdout=False):
    settings=configure('processing','selection')[1]
    c={**settings['processing']['observation'],**settings['selection']['activity']}
    train=list(cases(c,'train'))
    root=DATA/'runs'/'activity'/digest([file_hash(__file__),c,[i['key'] for i in train]])
    root.mkdir(exist_ok=True,parents=True)
    freeze=root/'selection.json'
    if not freeze.is_file():
        if holdout:
            raise ValueError('Run grouped selection first')
        report=validate_grouped(c,train)
        with freeze.open('xb') as f:
            f.write(encode(report))
    frozen=read(freeze)
    print('selection',root.name,frozen['winner'],flush=True)
    if holdout:
        out=root/'holdout.json'
        if not out.exists():
            result=evaluate(frozen,c,train)
            with out.open('xb') as f:
                f.write(encode(result))
        if read(out)['freeze']!=digest(frozen):
            raise ValueError('Unexpected selection fingerprint')
    return root


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--holdout',action='store_true')
    run(parser.parse_args().holdout)

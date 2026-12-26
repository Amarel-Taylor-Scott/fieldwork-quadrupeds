"""Prepare, freeze, review and explicitly activate a measured motion study."""
from argparse import ArgumentParser
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
import scipy
import sklearn

from tools.grid import GridLedger
from tools.settings import ROOT, DATA, configure, digest, encode, file_hash, read
from . import classify, forecast, ingest, replay, portable, sources
from .store import Registry, create


def settings():
    return configure('supervision','selection','processing','replay','posture','audit')


def prepare(fetch=False):
    audit=settings()[1]['supervision']['audit']
    result={}
    for kind in audit['kinds']:
        raw=sources.run(kind,fetch)
        rows=ingest.inventory(kind)
        ingest.guard(rows)
        parts={}
        records=[]
        for row in rows:
            path,_=ingest.shard(kind,row,True)
            item=ingest.load(kind,row)
            for name,x in item.items():
                if x.dtype.kind in 'fc' and not np.isfinite(x).all():
                    raise ValueError('Non-finite values in '+name)
            key=row.get('group',path.stem)
            parts.setdefault(row['split'],set()).add(key)
            records.append(dict(group=key,split=row['split'],key=path.stem,
                                sources=item['source'].tolist(),hash=file_hash(path)))
        sizes={name:len(groups) for name,groups in parts.items()}
        if sizes.get('train',0)<audit['minTrainGroups'] or sizes.get('test',0)<audit['minTestRecordings']:
            raise ValueError('Insufficient independent groups')
        if kind=='trajectory' and sizes.get('validation',0)<audit['minValidationRecordings']:
            raise ValueError('Insufficient validation recordings')
        result[kind]=records
        print(kind,raw,sizes,flush=True)
    return result


def match(actual,expected,tolerance):
    if type(actual)!=type(expected):
        raise ValueError('Inconsistent result types')
    if isinstance(expected,dict):
        if actual.keys()!=expected.keys():
            raise ValueError('Inconsistent fields')
        for key in expected:
            match(actual[key],expected[key],tolerance)
    elif isinstance(expected,list):
        for a,b in zip(actual,expected,strict=True):
            match(a,b,tolerance)
    elif isinstance(expected,float):
        if not math.isclose(actual,expected,rel_tol=tolerance,abs_tol=tolerance):
            raise ValueError('Cannot reproduce a score')
    elif actual!=expected:
        raise ValueError('Stored record differs from current evaluation')


def save_model(target,model):
    if any(not np.isfinite(v).all() for v in model.values()):
        raise ValueError('Invalid model values')
    with target.open('xb') as f:
        np.savez_compressed(f,**model)
    with np.load(target,allow_pickle=False) as stored:
        for name,v in model.items():
            if not np.array_equal(stored[name],v):
                raise ValueError('Unexpected model data')
        return dict(stored)


def frozen(folder,group,target):
    selection,report=replay.reports(folder)
    for name,item in [('selection',selection),('holdout',report)]:
        create(target/(group+'-'+name+'.json'),encode(item))
    return selection,report


def activity(target,audit):
    root=classify.run(True)
    info,hold=frozen(root,'activity',target)
    c=info['settings']
    train=list(classify.cases(c,'train'))
    test=list(classify.cases(c,'test'))
    chosen=info['winner']
    winner=max(info['trials'],key=lambda t:(t['validation']['macro_f1'],t['validation']['mean_event_accuracy']))
    if winner['config']!=chosen or chosen!=info['selected'][chosen['signal']]:
        raise ValueError('Classification differs from grouped validation')
    match(classify.validate(train,chosen,c),winner['validation'],audit['tolerance'])
    match(classify.evaluate(info,c,train),hold,audit['tolerance'])
    fitted=classify.fit(train,chosen,c)
    values=save_model(target/'activity.npz',portable.pack(fitted,chosen,c))
    count=portable.validate(values,train+test,chosen,c,lambda x:classify.infer(fitted,x,chosen,c))
    baseline=hold['test']['baseline']
    current=hold['test'][chosen['signal']]
    cv=winner['validation']['macro_f1']
    prior=next(t['validation'] for t in info['trials'] if t['config']['model']=='rule')
    return dict(validationF1=cv,priorF1=prior['macro_f1'],activitySamples=count,
                testAccuracy=current['accuracy'],testF1=current['macro_f1'],
                priorTestF1=baseline['macro_f1'],priorTestAccuracy=baseline['accuracy'])


def prediction(target,audit):
    root,rows,c,previous,train,val=forecast.init()
    info,hold=frozen(forecast.run(True),'forecast',target)
    winner=min(info['trials'],key=lambda t:(t['rmse'],t['mean_take']))
    if winner['setting']!=info['selected'] or info['settings']!=c or info['key']!=root.name:
        raise ValueError('Forecast differs from validation')
    prior=forecast.fit(previous,info['prior'],c)
    with np.load(root/'model.npz',allow_pickle=False) as trained:
        model=save_model(target/'forecast.npz',dict(trained))
    proof=forecast.score(val,prior,model,info,c)
    match(proof['rmse']['current'],info['val_error'],audit['tolerance'])
    match(proof['rmse']['prior'],info['prior_error'],audit['tolerance'])
    for split in ('test','legacy_review'):
        observed=forecast.score(forecast.collect(rows,c,split),prior,model,info,c)
        match(observed,hold['scores'][split],audit['tolerance'])
    test=hold['scores']['test']
    return dict(validationRMSE=info['val_error'],priorRMSE=info['prior_error'],
                testRMSE=test['rmse']['current'],priorTestRMSE=test['rmse']['prior'],
                forecastWindows=test['windows'],forecastTakes=len(test['details']))


def playback(target,audit):
    private=replay.export(True)
    public=replay.export(False)
    share={row['id'] for row in public['clips']}
    if 'activity' in public['summary'] or any(row.startswith('track-') for row in share):
        raise ValueError('Unexpected activity material in the portable preview')
    if [row for row in private['clips'] if row['id'] in share]!=public['clips']:
        raise ValueError('The two sets of previews do not agree')
    for name,value in [('research',private),('studies',public)]:
        create(target/(name+'.json'),encode(value)+b'\n')
    args=['node','tools/audit-replay.mjs','--dense','--from',str(target/'research.json')]
    run=subprocess.run(args,cwd=ROOT,stdout=subprocess.PIPE,timeout=audit['timeout'])
    records=json.loads(run.stdout)
    create(target/'playback.json',encode(records))
    if len(private['clips'])!=len(records):
        raise ValueError('Incomplete review')
    tests={name:all(v is True for v in r['gates'].values()) for name,r in records.items()}
    return dict(playback=all(tests.values()) and run.returncode==0,
                poses=sum(r['frames'] for r in records.values()),triangles=sum(r['triangles'] for r in records.values()),
                reversed=sum(r['reversed'] for r in records.values()),
                slip=max((r['slipFraction'] or 0) for r in records.values()))


def signature(audit):
    files={}
    for pattern in audit['artifacts']:
        matches=sorted(ROOT.glob(pattern))
        if not matches:
            raise ValueError('Missing implementation for '+pattern)
        for path in matches:
            files[str(path.relative_to(ROOT))]=file_hash(path)
    return dict(files=files,numpy=np.__version__,scipy=scipy.__version__,sklearn=sklearn.__version__,
                python=sys.version.split()[0],node=subprocess.check_output(['node','--version'],text=True).strip())


def review(registry):
    grid,spec=settings()
    audit=spec['supervision']['audit']
    regime=spec['supervision']['registry']['regime']
    ledger=GridLedger(grid)
    key=ledger.register(grid.cell(),regime)
    inputs=prepare()
    cohorts={k:[(r['group'],r['split'],r['sources']) for r in rows if k=='observation' or r['split']!='train']
             for k,rows in inputs.items()}
    ledger.advance(key,'applicable')
    implementation=signature(audit)
    ledger.advance(key,'proposed')
    with tempfile.TemporaryDirectory(dir=registry.root) as temp:
        target=Path(temp)
        ledger.advance(key,'dispatched')
        create(target/'grid.json',encode(grid.spec))
        create(target/'inputs.json',encode(inputs))
        create(target/'implementation.json',encode(implementation))
        a=activity(target,audit)
        p=prediction(target,audit)
        q=playback(target,audit)
        scores={**a,**p,**q}
        gates=dict(grouped=a['validationF1']>a['priorF1'],
                   validation=p['validationRMSE']<p['priorRMSE'],
                   accuracy=a['testAccuracy']-a['priorTestAccuracy']>=audit['newAccuracyFloor'],
                   macroF1=a['testF1']-a['priorTestF1']>=audit['newF1Floor'],
                   error=p['priorTestRMSE']-p['testRMSE']>=audit['newErrorFloor'],
                   animation=q['playback'],consistent=implementation==signature(audit))
        row=ledger.advance(key,'evaluated',scores)
        passed=all(gates.values())
        if passed:
            row=ledger.advance(key,'verified')
        result=dict(ledger=row,passed=passed,gates=gates,scores=scores,evaluation=digest(cohorts))
        identifier=registry.keep(target,result)
    print('checkpoint',identifier)
    print('scores',scores)
    print('checks',gates)
    if not passed:
        raise ValueError('Saved for review. Activation blocked.')
    return identifier


def main():
    parser=ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(required=True,dest='command')
    prep=subs.add_parser('prepare')
    prep.add_argument('--fetch',action='store_true')
    for name in ('select','review','history','verify'):
        subs.add_parser(name)
    for name in ('accept','rollback'):
        subs.add_parser(name).add_argument('id')
    export=subs.add_parser('export')
    export.add_argument('--research',action='store_true')
    export.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    registry=Registry()
    if args.command=='prepare':
        prepare(args.fetch)
    elif args.command=='select':
        prepare()
        classify.run()
        forecast.run()
    elif args.command=='review':
        review(registry)
    elif args.command=='history':
        registry.list()
    elif args.command=='verify':
        path,record=registry.current()
        print('active',path.name,record['scores'])
    elif args.command=='export':
        path,record=registry.current()
        if args.research and not args.output.resolve().is_relative_to(DATA):
            raise ValueError('Keep activity previews within the private data folder')
        src=path/('research.json' if args.research else 'studies.json')
        create(args.output,src.read_bytes())
        print(path.name,file_hash(args.output))
    else:
        print(registry.activate(args.id,args.command))


if __name__=='__main__':
    main()

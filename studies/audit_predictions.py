"""Replay both inference interfaces from measured inputs and frozen results."""
from tempfile import TemporaryDirectory
from pathlib import Path
import csv

import numpy as np
from . import forecast, ingest
from .predict import trajectory,activity,past
from .store import Registry
from tools.settings import configure,read


def audit(folder):
    result={}
    eps=configure('supervision')[1]['supervision']['audit']['tolerance']
    cfg=read(folder/'forecast-selection.json')['settings']
    tests=read(folder/'forecast-holdout.json')['scores']['test']
    n,h=cfg['history'],cfg['horizon']
    worst=0.
    errors=[]
    for row in ingest.inventory('trajectory'):
        if row['file'] not in tests['details']:
            continue
        path=next(iter(ingest.locations('trajectory',row)))
        target=ingest.load('trajectory',row)
        source=forecast.history(target,cfg)
        inference=past(target,cfg)
        for key in ['x','body']:
            np.testing.assert_allclose(inference[key][:-h],source[key],rtol=0,atol=eps)
            # A truncated prefix must produce identical features with no
            # readings at or beyond the prediction target.
            index=len(source[key])//2
            prefix=past({k:target[k][:index+n] for k in ['target','root','chest','head']},cfg)
            np.testing.assert_allclose(inference[key][index],prefix[key][-1],rtol=0,atol=eps)
        prediction=np.asarray(trajectory(folder,path)['rows'])
        if len(prediction)!=len(source['y'])+h:
            raise ValueError('Incorrect prediction interval')
        err=forecast.rmse(prediction[:-h],source['y'])
        errors.append(prediction[:-h]-source['y'])
        difference=abs(err-tests['details'][row['file']]['current'])
        worst=max(worst,difference)
        if not difference<=eps:
            raise ValueError('Forecast changed')
    if len(errors)!=len(tests['details']):
        raise ValueError('Missing prediction source')
    error=np.concatenate(errors)
    result.update(files=len(errors),forecastPairs=len(error),unscoredFuture=len(errors)*h,
                  rmse=float(np.sqrt(np.mean(error**2))),maxDifference=worst)
    check=read(folder/'activity-holdout.json')['preview']
    counts=[]
    with TemporaryDirectory() as tmp:
        for row in ingest.inventory('observation'):
            key=Path(row['video']).stem
            if key not in check:
                continue
            data=ingest.load('observation',row)
            boxes=Path(tmp)/'boxes.csv'
            with boxes.open('w',newline='') as f:
                writer=csv.writer(f)
                writer.writerow(['frame','track','cx','cy','width','height'])
                for frame,track,v in zip(data['frame'],data['track'],data['observation'],strict=True):
                    writer.writerow([frame,track,*v[:4]])
            record=activity(folder,boxes,float(data['fps']))
            if record['first']!=check[key]['first'] or record['rows']!=check[key]['estimate']:
                raise ValueError('Activity inference changed')
            counts.append(len(record['rows']))
    if len(counts)!=len(check):
        raise ValueError('Missing tracked event')
    return {**result,'boxTracks':len(counts),'boxEstimates':sum(counts)}


if __name__=='__main__':
    folder,_=Registry().current()
    print(folder.name,audit(folder))

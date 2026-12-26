"""Make the small, image-free observations used by the comparison view."""
import csv
import argparse
from tools.settings import ROOT,configure,read,encode,file_hash


def load(name):
    with (ROOT/'studies/marks'/name).open() as f:
        rows=[{k:int(v) if v else None for k,v in r.items()} for r in csv.DictReader(f)]
    if not rows or any(a['frame']>=b['frame'] for a,b in zip(rows,rows[1:])):
        raise ValueError('Missing or reordered marks')
    return rows


def build():
    _,cfg=configure('footfalls','tracking','posture','comparison','strides')
    c=cfg['comparison']
    sets={}
    key=cfg['posture']['profile']
    fox=cfg['tracking']['marks'][key]
    front=load(key+'.csv')
    rear=load('posterior.csv')
    if [x['frame'] for x in front]!=[x['frame'] for x in rear]:
        raise ValueError('Mismatched observation times')
    sets[key]=dict(marks=[{**a,**b} for a,b in zip(front,rear,strict=True)],name=fox['creator'],
                   start=fox['check'][0],carry=fox['heading'],withers=fox['withers'],neck=fox['driver'],
                   back=cfg['posture']['back'],spine=cfg['posture']['driver'],sha256=fox['sha256'],
                   url=fox['source'],kind='angle')
    profiles=cfg['footfalls']
    if file_hash(ROOT/'studies/marks'/profiles['fit']['marks'])!=cfg['strides'][profiles['profile']]['marks']:
        raise ValueError('Refresh measured strides before generating the observation file')
    for k,group in [('profile','fit'),('crossing','check')]:
        entry=profiles[group]
        sets[k]=dict(marks=load(entry['marks']),name=entry['author'],start=entry['first'],
                     carry=entry['heading'],floor=entry['floor'],gradient=entry['gradient'],sha256=entry['sha256'],
                     url=entry['source'],kind='travel')
    for seq in c['sequences'].values():
        ref=seq['baseline']['clip']
        seq['set']=ref if ref in sets else seq['species']
    return {**c,'sets':sets}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    target=ROOT/'assets/landmarks.json'
    payload=build()
    if args.verify:
        if read(target)!=payload:
            raise ValueError('Stored observations changed')
    else:
        target.write_bytes(encode(payload)+b'\n')
    print(target.name,file_hash(target))

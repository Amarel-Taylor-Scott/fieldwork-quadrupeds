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
    timeline=configure('cadence')[1]['cadence']
    review=timeline['review']
    hd=timeline['image']
    timing=read(ROOT/'studies'/timeline['fit']['result'])
    ratio=hd['width']/fox['width']
    if (timing['image']!=hd['sha256'] or timing['sha256']!=fox['sha256']
        or timing['match']['count']!=timeline['last']-timeline['first']+1
        or ratio!=hd['height']/fox['height'] or hd['framesPerSample']<=0):
        raise ValueError('Unverified camera scale or timing')
    sets[key]['editions']=[dict(sha256=hd['sha256'],scale=ratio,frames=hd['framesPerSample'],
                               rate=hd['sampleRate'],size=[hd['width'],hd['height']])]
    later=load(review['marks'])
    a,b=review['window']
    if (timeline['profile']!=key or a<=fox['check'][1] or b>timeline['last']
        or [v['frame'] for v in later]!=list(range(a,b+1,review['spacing']))):
        raise ValueError('Missing or overlapping later observations')
    axial=configure('axis')[1]['axis']
    rear2=load(axial['review'])
    if [r['frame'] for r in rear2]!=[r['frame'] for r in later]:
        raise ValueError('Missing hind landmark records')
    combined=sets[key]['marks']+[{**p,**r} for p,r in zip(later,rear2,strict=True)]
    for r in combined:
        for joint in ('carpus','toe','hock','end','back','withers','nose','tail'):
            if (r[joint+'_x'] is None)!=(r[joint+'_y'] is None):
                raise ValueError('Incomplete coordinates')
        if r['end_x'] is not None and r['hock_x'] is None:
            raise ValueError('A lower segment requires a hock')
    sets[review['baseline']]={**sets[key],'start':a,'marks':combined}
    sets[axial['baseline']]=sets[review['baseline']]
    profiles=cfg['footfalls']
    if file_hash(ROOT/'studies/marks'/profiles['fit']['marks'])!=cfg['strides'][profiles['profile']]['marks']:
        raise ValueError('Refresh measured strides before generating the observation file')
    for k,group in [('profile','fit'),('crossing','check')]:
        entry=profiles[group]
        sets[k]=dict(marks=load(entry['marks']),name=entry['author'],start=entry['first'],
                     carry=entry['heading'],floor=entry['floor'],gradient=entry['gradient'],sha256=entry['sha256'],
                     url=entry['source'],kind='travel')
    from studies.stripe import combine
    stripe=configure('stripe')[1]['stripe']
    take,model=stripe['take'],stripe['model']
    track=read(ROOT/'studies'/take['detected'])['camera']
    if len(track)!=take['last']-take['first']+1:
        raise ValueError('Incomplete camera track')
    sets[take['id']]=dict(view={**stripe['camera'],'positions':track},marks=combine(stripe),name=take['creator'],start=take['fitThrough']+1,
        carry=take['heading'],sha256=take['sha256'],url=take['source'],kind='stripe',
        padFraction=model['padFraction'],minBody=model['minBody'],maxBody=model['maxBody'])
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

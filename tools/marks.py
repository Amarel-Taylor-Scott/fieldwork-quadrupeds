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


def footsteps():
    from statistics import median
    from studies import trail
    from studies.footsteps import plan
    take,_,_,track,rows,cal,_,_=plan()
    cfg=trail.settings()[1]
    lo,hi=take['first'],take['last']
    parts=cfg['parts']
    if len(parts)!=4 or len(set(parts))!=len(parts):
        raise ValueError('A distinct marker is required for each paw')
    marks={}
    for i in range(lo,hi+1):
        marks[i]=dict(frame=i,span=cal['scales'][i]*cal['span'],origin=cal['origin'][i]+track[i]['pan'][0],
                      pan=track[i]['pan'][0],lower=track[i]['lower'][0])
    for r in rows:
        part=parts[r['leg']]
        for q in r['points']:
            dest=marks[q['frame']]
            if part+'_x' in dest:
                raise ValueError('Two marks for a single paw')
            dest.update({part+'_x':q['x'],part+'_y':q['y'],part+'_pair':r['pair']})
    pairs=trail.compare(rows)
    for pair in pairs:
        pair['windows']=[[r['first'],r['last']] for r in sorted(rows,key=lambda r:r['leg']) if r['pair']==pair['pair']]
    # Estimate the substrate at the trunk origin for the local video
    # crop and the tail-height comparison. Only the separate forepaw
    # votes feed the stance and spine drivers.
    ground=[(p['frame'],p['y']-track[p['frame']]['pan'][1]) for r in rows for p in r['points']]
    def snow_line(i):
        return track[i]['pan'][1]+median(y for k,y in ground if abs(i-k)<=cfg['camera']['groundRadius'])
    axes=[[m['origin'],snow_line(i),m['span']] for i,m in marks.items()]
    view=dict(**cfg['camera'],positions=[[*r['center'],0] for r in track.values()],axes=axes)
    return dict(kind='trail',parts=parts,span=cal['span'],marks=list(marks.values()),pairs=pairs,
                fitEnd=take['fitEnd'],pause=take['pause'],start=take['reviewStart'],view=view,
                carry=take['heading'],url=take['source'],name=take['credit'],sha256=take['sha256'])


def swings(base):
    """Combine both groups only for inspection, after the fit has been saved."""
    from studies import flight, trail
    from studies.footsteps import plan
    take,_,profile,track,rows,cal,_,_=plan()
    cfg=trail.settings()[1]
    stamps=flight.marks(cfg['swing']['inputs'],take['first'],take['fitEnd'])
    stamps+=flight.marks(cfg['recovery']['later'],take['reviewStart'],take['last'])
    labels=flight.label(stamps,rows,track,cal,profile)
    parts=base['parts']
    marks={v['frame']:{k:v[k] for k in ('frame','origin','span')} for v in base['marks']}
    paw=configure('mechanics')[1]['mechanics']['paw']
    neutral=profile['pads']['radius']*(1+paw['hingeHeight'])
    for r in labels:
        dest=marks[r['frame']]
        part=parts[r['leg']]
        for key in ('x','y','ground','previous','next'):
            dest[part+'_'+key]=r[key]
    out={k:v for k,v in base.items() if k not in ('pairs','marks','kind')}
    return dict(**out,kind='flight',marks=list(marks.values()),neutral=neutral)


def whole_walk(base,flight):
    """Combine sightings without filling gaps. Each dot keeps its source frame."""
    from studies import bearing
    from studies.footsteps import plan
    t,config,_=bearing.parameters()
    _,drive,_,_,_,cal,_,_=plan(report=False)
    roots={r['frame']:r for r in load(drive['calibration'])+load(drive['scaleLabels'])}
    brush={r['frame']:r for r in load(config['brush'])}
    ears={r['frame']:r for r in load(config['controls']['ear'])}
    if any(i not in roots or any(v is None for v in r.values()) or
           r['tip_x']<=r['ear_x'] or r['tip_y']<=r['ear_y'] for i,r in ears.items()):
        raise ValueError('Missing or invalid ear-to-nose projection')
    if roots.keys()!=brush.keys():
        raise ValueError('Missing brush coordinates')
    near=config['upper']['back']
    far=config['upper']['shoulder']
    offsets={}
    marks=[]
    for photo,plant,air in zip(bearing.records(),base['marks'],flight['marks'],strict=True):
        i=photo['frame']
        if i!=plant['frame'] or i!=air['frame']:
            raise ValueError('Unmatched observations')
        dest={k:plant[k] for k in ('frame','origin','span')}
        for key in base['parts']:
            x,y=key+'_x',key+'_y'
            if x in plant and x in air:
                raise ValueError('A toe can have only one mark per frame')
            for src in (plant,air):
                if x in src:
                    dest[x]=src[x]
                    dest[y]=src[y]
        if i in ears:
            dest.update(ears[i])
        if i in roots:
            dest['ground']=base['view']['axes'][i-t['first']][1]
            dest.update(roots[i])
            dest.update(brush[i])
            for k in ('inner','outer'):
                x=dest[k+'_x']
                if x is None:
                    continue
                offset=dest['tail_x']-x
                if offset<=0 or offset!=offsets.setdefault(k,offset):
                    raise ValueError('Inconsistent tail section')
        if photo['upper']:
            pairs=sorted(photo['upper'],key=lambda p:p[0]-p[1])
            for key,anchor,v in zip(('rearEdge','frontEdge'),(near,far),pairs[len(pairs)//2],strict=True):
                dest[key+'_x']=dest['origin']-anchor['point'][2]*cal['scales'][i]
                dest[key+'_y']=v
        marks.append(dest)
    context={k:v for k,v in base.items() if k not in ('pairs','marks','kind')}
    return dict(**context,rate=t['rate'],kind='walk',marks=marks,offsets=offsets,back=near,shoulder=far)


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
    tracks=configure('trail')[1]['trail']
    base=footsteps()
    sets[tracks['drive']['original']]=base
    flight=swings(base)
    sets[tracks['foreSight']['clip']]=flight
    sets['bearing']=whole_walk(base,flight)
    for seq in c['sequences'].values():
        ref=seq['baseline']['clip']
        seq.setdefault('set',ref if ref in sets else seq['species'])
        if seq['set'] not in sets:
            raise ValueError('Missing comparison data')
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

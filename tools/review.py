"""Run the project's numerical checks and retain a verifiable report for each."""
import argparse
import json
from pathlib import Path
import subprocess
from .settings import ROOT, file_hash, read, encode, digest


def signature(paths):
    files={p.relative_to(ROOT).as_posix():file_hash(p) for rule in paths
           for p in ROOT.glob(rule) if p.is_file()}
    return digest(files)


def summarize(rows):
    motion=rows['motion']['rows']
    ids=set(motion)
    if not ids or ids!=set(read(ROOT/'config/profiles.json')):
        raise ValueError('Incomplete species coverage')
    for name in ['tissue','runtime','visage']:
        if set(rows[name])!=ids:
            raise ValueError('Species differ in '+name)
    tissues=rows['tissue']
    layers=[t[k] for t in tissues.values() for k in ('skin','fat','inner')]
    playback=rows['replay']
    if set(playback)!={r['id'] for r in read(ROOT/'assets/studies.json')['clips']}:
        raise ValueError('Unexpected replay data')
    story,framing,contact=rows['story'],rows['framing'],rows['props']
    actors=story['people']
    if not actors or story['detail']!=1 or framing['frames']!=story['steps']:
        raise ValueError('Insufficient film coverage')
    gates=dict(
        joints=all(m['poses']['pass'] and all(g['pass'] for g in m['contact'].values()) for m in motion.values()),
        mesh=all(s['areaMin']>0 and not s['reversedRelativeToNormals'] and not s['extreme']
                 for m in motion.values() for s in m['surfaces'].values()),
        tissue=all(t['passed'] and min(t['depth'])>0 for t in tissues.values()),
        clock=rows['clock']['pass'],
        runtime=all(r['passed'] for r in rows['runtime'].values()),
        face=all(all(r['gates'].values()) for r in rows['visage'].values()),
        framing=framing['passed'],
        projection=rows['projection']['passed'],
        contact=bool(contact) and all(v['passed'] for v in contact.values()),
        story=all(story['gates'].values()),
        replay=all(all(v is True for v in r['gates'].values()) for r in playback.values()))
    result=dict(gates=gates,
        projection=rows['projection']['stats'],
        poseSamples=sum(m['poses']['poses'] for m in motion.values()),
        supportSlipFraction={k:{g:c['supportSlipFraction'] for g,c in m['contact'].items()} for k,m in motion.items()},
        tissue=dict(poses=sum(t['skin']['surfaces'] for t in tissues.values()),
                   triangles=sum(s['triangles'] for s in layers),reversed=sum(s['reversed'] for s in layers),
                   crossedPairs=sum(sum(r['crossed']) for r in tissues.values())),
        faceSamples=sum(r['samples'] for r in rows['visage'].values()),
        runtimePairs=sum(r['count'] for r in rows['runtime'].values()),
        skinRMSE={k:r['skin']['rmse'] for k,r in rows['clock']['results'].items()},
        replay={k:{s:v[s] for s in ('frames','reversed','slipFraction')} for k,v in playback.items()},
        film=dict(frames=story['steps'],rate=story['fps'],cast=list(actors),shots=len(story['cuts']),
              sampledTriangles=sum(a['triangles'] for a in actors.values()),
              reversed=sum(a['reversed'] for a in actors.values()),matched=framing['cuts'],
              checks=sum(a['pairs'] for a in framing['ground'].values()),
              props={k:{f:v[f] for f in ['samples','min','max','deepest','delta']} for k,v in contact.items()}))
    return result


def run(folder):
    folder=folder.resolve()
    config=read(ROOT/'config/review.json')
    key=signature(config['source'])
    work=folder/key
    work.mkdir(parents=True,exist_ok=True)
    rows={}
    for name,params in config['checks'].items():
        if signature(config['source'])!=key:
            raise ValueError('Project changed. Start again to review the new version.')
        path=work/(name+'.json')
        if not path.exists():
            print('Running',name,flush=True)
            value=subprocess.run(['node',*params],cwd=ROOT,check=True,stdout=subprocess.PIPE)
            record=dict(source=key,script=params,report=json.loads(value.stdout))
            record['checksum']=digest(record)
            with path.open('xb') as output:
                output.write(encode(record))
        item=read(path)
        checksum=item.pop('checksum')
        if item['source']!=key or item['script']!=params or digest(item)!=checksum:
            raise ValueError('Invalid cached result for '+name)
        print(name,checksum,flush=True)
        rows[name]=item['report']
    summary=summarize(rows)
    if signature(config['source'])!=key:
        raise ValueError('Implementation changed during review')
    receipt=dict(source=key,summary=summary)
    out=work/'summary.json'
    if out.exists():
        if read(out)!=receipt:
            raise ValueError('Existing summary differs')
    else:
        with out.open('x',encoding='utf8') as f:
            json.dump(receipt,f,allow_nan=False,indent=2)
            f.write('\n')
    print('Report',out,flush=True)
    if not all(summary['gates'].values()):
        raise ValueError('Failed checks in summary')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=ROOT/'dist/reviews')
    run(p.parse_args().out)

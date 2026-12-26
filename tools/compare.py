"""Make a private synchronized film comparison from a matching local recording."""
from pathlib import Path
from .settings import ROOT, DATA, configure, file_hash, checked_path, read
from .screen import screen,movie
import argparse
import base64
import csv
import json
import subprocess
import tempfile


VARIANTS={'original':'Original','fitted':'Film fit','aligned':'Timed trot','tuned':'Foot placement'}


def posterior(c,travel):
    result=json.loads(subprocess.check_output(['node','tools/measure-pair.mjs','--guide','--detail'],cwd=ROOT))
    guided=next(item for item in read(ROOT/'assets/studies.json')['clips'] if item['id']=='guided')
    if guided['travel']!=travel:
        # The playback library rounds its controls for distribution. For
        # this comparison use the unrounded calibration retained on disk.
        if any(round(travel[k],configure('replay')[1]['replay']['digits'])!=v for k,v in guided['travel'].items()):
            raise ValueError('Rebuild the demonstration clips before recording')
    fit=read(ROOT/'config/coordination.json')[configure('posture')[1]['posture']['profile']]
    gain=min((read(ROOT/'studies'/(name+'.json')) for name in ['tuning','refinement']),key=lambda r:r['score'])['gain']
    variants=[dict(id='before',title='Front only',cycle=travel['cycle'],transfer=1,travel=travel),
              dict(id='after',title='Full stride',cycle=travel['cycle'],transfer=1,travel=travel,guide={**fit,'gain':gain})]
    coord={}
    with (ROOT/'studies/marks/posterior.csv').open() as f:
        for row in csv.DictReader(f):
            if row['end_x']:
                coord[int(row['frame'])]=[int(row[k]) for k in ['hock_x','hock_y','end_x','end_y']]
    metrics={}
    for name in ('fit','review','check'):
        a,b=c[name]
        items=[]
        for x,y in zip(result['before']['scores'],result['after']['scores'],strict=True):
            if a<=x['frame']<=b:
                def value(v):
                    return dict(angle=v['pose']['bend'],timePoint=v['pose']['phase'])
                items.append(dict(frame=x['frame'],before=value(x),after=value(y),
                    observed=dict(angle=x['data']['bend']) if 'bend' in x['data'] else {}))
        left,right=[result[side]['result'][name]['metrics'] for side in ['before','after']]
        errors={k:dict(pairs=left[k]['pairs'],before=left[k]['mae'],after=right[k]['mae']) for k in left}
        metrics[name]=dict(scores=items,errors=errors)
    return coord,metrics,variants


def run(key,source,out,variant='fitted',against='original',hind=False):
    config=configure('tracking','exports')[1]
    c=config['tracking']['marks'][key]
    render=config['exports']['compare']
    if file_hash(source)!=c['sha256']:
        raise ValueError('Wrong recording. Recheck the frame numbers and marks for this copy.')
    with (ROOT/'studies/marks'/(key+'.csv')).open() as stream:
        coords={int(row['frame']):[int(row[k]) for k in ['carpus_x','carpus_y','toe_x','toe_y']]
                for row in csv.DictReader(stream) if row['toe_x']}
    if variant==against:
        raise ValueError('Choose two different variants')
    spacing=read(ROOT/'studies/spacing.json')
    tuned=read(ROOT/'studies/stride.json')['choice']['travel']
    variants=[dict(id=name,title=VARIANTS[name],cycle={'aligned':spacing['cycle'],'tuned':tuned['cycle']}.get(name,c['cycle']),
                   travel=tuned if name=='tuned' else None,transfer=int(name!='original')) for name in [against,variant]]
    start,end=c['fit'][0],c['check'][1]
    width,height=render['width'],render['height']
    stats=json.loads(subprocess.check_output(['node','tools/measure.mjs','--detail'],cwd=ROOT))[key]
    if hind:
        coords,stats,variants=posterior(c,tuned)
        c={**c,'leg':configure('posture')[1]['posture']['leg']}
    count=(end-start+1)*render['slow']
    target=checked_path(DATA/'comparisons',out)
    with tempfile.TemporaryDirectory() as root:
        subprocess.run(['ffmpeg','-v','error','-nostdin','-threads','1','-i',str(source),'-an','-filter_threads','1',
           '-vf',f"select='between(n,{start},{end})'",'-fps_mode','passthrough','-start_number',str(start),str(Path(root)/'%d.png')],check=True)
        with screen('tools/compare.html',width,height,'!!window.setup') as page:
            page.evaluate('args=>window.setup(args)',dict(key=key,c=c,render=render,stats=stats,variants=variants,hind=hind))
            with movie(target,width,height,render['fps'],count) as write:
                for f in range(start,end+1):
                    raw=base64.b64encode((Path(root)/f'{f}.png').read_bytes()).decode()
                    result=page.evaluate('args=>window.shot(args)',[f,raw,coords.get(f)])
                    write(result,render['slow'])
                    if (f-start)%render['fps']==0:
                        print('Source frame',f,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('--profile',default='fox')
    parser.add_argument('--name',default='Trot.mp4')
    parser.add_argument('--variant',choices=VARIANTS,default='fitted')
    parser.add_argument('--against',choices=VARIANTS,default='original')
    parser.add_argument('--hind',action='store_true')
    args=parser.parse_args()
    run(args.profile,args.source,args.name,args.variant,args.against,args.hind)

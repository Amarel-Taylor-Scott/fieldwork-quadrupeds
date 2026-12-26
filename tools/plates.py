"""Render an annotated comparison with optional, local-only reference video."""
from pathlib import Path
from argparse import ArgumentParser
from urllib.parse import urlencode
from .settings import DATA, ROOT, configure, read, file_hash
from .screen import screen, movie
from .segments import write_image


def render(output,key,metric,index,recording=None,show=None,repeat=None,still=None,lens='full',layer=None,reel=False):
    cfg=configure('plates')[1]['plates']
    output=output.resolve()
    if output.exists():
        raise FileExistsError('Choose a new comparison output')
    if output.suffix.lower()!=('.png' if still is not None else '.mp4'):
        raise ValueError('Use .png for one frame or .mp4 for a movie')
    observed=read(ROOT/'assets/landmarks.json')
    if reel:
        key=cfg['reel']['take']
    seq=observed['sequences'][key]
    if reel:
        index=next(i for i,item in enumerate(seq['variants']) if item['clip']==cfg['reel']['clip'])
        chapters=cfg['reel']['chapters']
        metric=chapters[0]['axis']
        if (any(r['axis'] not in seq['metrics'] for r in chapters)
            or any(b['frame']<=a['frame'] for a,b in zip(chapters,chapters[1:]))):
            raise ValueError('Check the camera and measurement list')
    if not 0<=index<len(seq['variants']) or (metric and metric not in seq['metrics']):
        raise ValueError('Choose a valid variant and metric')
    if recording:
        if not output.is_relative_to(DATA):
            raise ValueError('Keep comparisons with source footage in the private study directory')
        source=observed['sets'][seq['set']]
        if file_hash(recording) not in [source['sha256'],*[v['sha256'] for v in source.get('editions',[])]]:
            raise ValueError('Recording differs from the measured copy')
    w,h=cfg['width'],cfg['height']
    n=cfg['repeats'] if repeat is None else repeat
    if n<1 or w*h<=0 or w*9!=h*16:
        raise ValueError('Check scale and timing')
    entry='compare.html?'+urlencode(dict(take=key,lens=lens,view=layer or cfg['surface'],
        variant=seq['variants'][index]['clip'],axis=metric or seq['metrics'][0],overlay=show or cfg['overlay']))
    with screen(entry,w,h,'!!window.compare') as p:
        p.wait_for_function('k=>compare.ready&&compare.study.targets[1].clip===k',arg=seq['variants'][index]['clip'])
        if p.locator('#view').input_value()!=(layer or cfg['surface']):
            raise ValueError('Unknown tissue layer')
        if recording:
            p.locator('#reference').set_input_files(recording)
            p.wait_for_function('()=>compare.local===compare.frame')
        p.add_script_tag(path=ROOT/'tools/plate.mjs')
        options=dict(config=cfg,video=bool(recording))
        first,last=p.evaluate('o=>plate(o)',options)
        if reel and (chapters[0]['frame']!=first or chapters[-1]['frame']>last):
            raise ValueError('Check the coverage of this comparison')
        current=None
        def seek(f):
            nonlocal current
            if reel:
                shot=next(r for r in reversed(chapters) if r['frame']<=f)
                if shot!=current:
                    for field,control in [('view','view'),('axis','axis'),('overlay','over'),('lens','lens')]:
                        if p.locator('#'+control).input_value()!=shot[field]:
                            p.select_option('#'+control,shot[field])
                    p.evaluate('o=>plate(o)',options)
                    current=shot
            p.evaluate('i=>compare.seek(i)',f)
            if recording:
                p.wait_for_function('i=>compare.local===i',arg=f)
        if still is not None:
            if not first<=still<=last:
                raise ValueError('Frame outside recording')
            seek(still)
            output.parent.mkdir(parents=True,exist_ok=True)
            def save(path):
                with output.open('xb') as dst:
                    dst.write(path.read_bytes())
            write_image(p,still,save)
        else:
            with movie(output,w,h,cfg['fps'],n*(last-first+1)) as writer:
                for f in range(first,last+1):
                    seek(f)
                    write_image(p,f,lambda path:writer(path,n))
                    if (f-first)%cfg['interval']==0:
                        print('Source frame',f,flush=True)
    print(output.name,file_hash(output))


if __name__=='__main__':
    c=configure('plates')[1]['plates']
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--recording',type=Path)
    parser.add_argument('--take',default=c['take'])
    parser.add_argument('--quantity')
    parser.add_argument('--variant',type=int,default=0)
    parser.add_argument('--repeat',type=int)
    parser.add_argument('--overlay',choices=['chain','both','none','pins'])
    parser.add_argument('--still',type=int)
    parser.add_argument('--lens',choices=['full','follow'],default='full')
    parser.add_argument('--layer')
    parser.add_argument('--reel',action='store_true',help='Render the preset sequence of camera and layer changes')
    args=parser.parse_args()
    render(args.output,args.take,args.quantity,args.variant,args.recording,args.overlay,args.repeat,args.still,args.lens,args.layer,args.reel)

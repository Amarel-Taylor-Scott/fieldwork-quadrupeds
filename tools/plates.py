"""Render an annotated comparison with optional, local-only reference video."""
from pathlib import Path
import os
import shutil
import tempfile
import struct
from argparse import ArgumentParser
from urllib.parse import urlencode
from .settings import DATA, ROOT, configure, read, file_hash, digest, encode
from .screen import screen, movie, PNG_SIGNATURE
from .segments import write_image


def plan_key(entry,recording,preset,repeat):
    paths=['compare.html','compare.css','src/*.mjs','config/*.json','vendor/*.js','assets/*.json',
           'assets/*.mesh','assets/forms.bin','assets/surface.wasm','tools/plate.mjs','tools/plates.py',
           'tools/screen.py','tools/segments.py']
    inputs={f.relative_to(ROOT).as_posix():file_hash(f) for pattern in paths for f in ROOT.glob(pattern)}
    return digest(dict(entry=entry,local=file_hash(recording) if recording else None,
                       backend=os.environ.get('FIELDWORK_GL','auto'),inputs=inputs,preset=preset,repeat=repeat))


def saved(folder,job,f,w,h):
    """Every comparison uses a direct pose seek, so any frame can be resumed."""
    image=folder/'frame.png'
    note=folder/'receipt.json'
    if folder.is_symlink() or not folder.is_dir() or any(p.is_symlink() or not p.is_file() for p in (image,note)):
        raise ValueError('Unexpected frame directory')
    with image.open('rb') as data:
        prefix=data.read(24)
    if (not prefix.startswith(PNG_SIGNATURE) or prefix[12:16]!=b'IHDR' or
            len(prefix)!=24 or struct.unpack('>II',prefix[16:])!=(w,h)):
        raise ValueError('Frame size changed')
    if read(note)!=dict(job=job,frame=f,image=file_hash(image)):
        raise ValueError('Stored comparison differs. Preserve it and choose a new work directory.')
    return image


def checkpoint(folder,job,f,w,h,write):
    if folder.exists():
        return saved(folder,job,f,w,h)
    if shutil.disk_usage(folder.parent).free<configure('exports')[1]['exports']['segments']['reserve']:
        raise OSError('Insufficient space for another comparison frame')
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        path=Path(tmp)/'ready'
        path.mkdir()
        image=path/'frame.png'
        write(image)
        (path/'receipt.json').write_bytes(encode(dict(job=job,frame=f,image=file_hash(image))))
        saved(path,job,f,w,h)
        path.rename(folder)
    return saved(folder,job,f,w,h)


def render(output,key,metric,index,recording=None,show=None,repeat=None,still=None,lens='full',layer=None,reel=False,work=None):
    cfg=configure('plates')[1]['plates']
    output=output.resolve()
    if output.exists():
        raise FileExistsError('Choose a new comparison output')
    if output.suffix.lower()!=('.png' if still is not None else '.mp4'):
        raise ValueError('Use .png for one frame or .mp4 for a movie')
    observed=read(ROOT/'assets/landmarks.json')
    if reel:
        preset=cfg['reel' if reel is True else reel]
        key=preset['take']
    seq=observed['sequences'][key]
    if reel:
        index=next(i for i,item in enumerate(seq['variants']) if item['clip']==preset['clip'])
        chapters=preset['chapters']
        metric=chapters[0]['axis']
        if (any(r['axis'] not in seq['metrics'] for r in chapters)
            or any(b['frame']<=a['frame'] for a,b in zip(chapters,chapters[1:]))):
            raise ValueError('Check the camera and measurement list')
    if not 0<=index<len(seq['variants']) or (metric and metric not in seq['metrics']):
        raise ValueError('Choose a valid variant and metric')
    if work:
        if still is not None:
            raise ValueError('Checkpoints apply to movies')
        work=work.resolve()
        if recording and not work.is_relative_to(DATA):
            raise ValueError('Keep local comparison frames in the private study directory')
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
    if work:
        job=plan_key(entry,recording,reel,n)
        cache=work/job
        if cache.is_symlink():
            raise ValueError('Unexpected comparison directory')
        cache.mkdir(parents=True,exist_ok=True)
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
        elif work:
            def capture(dest):
                seek(f)
                write_image(p,f,lambda path:shutil.copyfile(path,dest))
            images=[]
            for f in range(first,last+1):
                folder=cache/str(f)
                reused=folder.exists()
                images.append(checkpoint(folder,job,f,w,h,capture))
                if (f-first)%cfg['interval']==0:
                    print('Reused' if reused else 'Saved',f,flush=True)
            if job!=plan_key(entry,recording,reel,n):
                raise ValueError('Renderer inputs changed during capture')
            with movie(output,w,h,cfg['fps'],n*len(images)) as writer:
                for f,image in enumerate(images,first):
                    writer(saved(image.parent,job,f,w,h),n)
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
    parser.add_argument('--work',type=Path,help='Resume verified comparison PNGs from a local directory')
    parser.add_argument('--take',default=c['take'])
    parser.add_argument('--quantity')
    parser.add_argument('--variant',type=int,default=0)
    parser.add_argument('--repeat',type=int)
    parser.add_argument('--overlay',choices=['chain','both','none','pins'])
    parser.add_argument('--still',type=int)
    parser.add_argument('--lens',choices=['full','follow'],default='full')
    parser.add_argument('--layer')
    choices=parser.add_mutually_exclusive_group()
    choices.add_argument('--reel',action='store_true',help='Render the original whole-stride comparison')
    choices.add_argument('--snow',dest='reel',action='store_const',const='snow',help='Render the snow walk with six camera and layer choices')
    args=parser.parse_args()
    render(args.output,args.take,args.quantity,args.variant,args.recording,args.overlay,args.repeat,args.still,args.lens,args.layer,args.reel,args.work)

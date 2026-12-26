"""Render an entire story, one shot or a still in an isolated browser."""
from pathlib import Path
from argparse import ArgumentParser
import base64
import math
import json
import time
from .settings import ROOT, configure, file_hash
from .screen import screen, movie
from .segments import render as segmented, write_image, frames


def read_story(src):
    limits=configure('acting')[1]['acting']['limits']
    if src.stat().st_size>limits['maxSource']:
        raise ValueError("Story file is too large")
    def invalid(value):
        raise ValueError("Non-finite input "+value)
    return json.loads(src.read_text(encoding='utf8'),parse_constant=invalid)


def interval(sequence,shot,at,length):
    if shot:
        match=next((row for row in sequence['shots'] if row['shot']['id']==shot),None)
        if not match:
            raise ValueError('Unknown shot '+shot)
        base,stop=match['start'],match['end']
    else:
        base,stop=0,sequence['duration']
    if not math.isfinite(at) or at<0 or base+at>=stop:
        raise ValueError('Choose a time in the selected interval')
    start=base+at
    if length is not None:
        if not math.isfinite(length) or length<=0:
            raise ValueError('Choose a positive duration')
        stop=min(stop,start+length)
    return start,stop


def main():
    c=configure('exports','woods')[1]
    defaults=c['exports']['film']
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path,help='New .mp4 or .png file')
    parser.add_argument('--story',type=Path,default=ROOT/'stories/a-small-return.json')
    parser.add_argument('--shot',help='Shot ID. Times then refer to the start of that shot.')
    parser.add_argument('--at',type=float,default=0)
    parser.add_argument('--duration',type=float)
    parser.add_argument('--work-dir',type=Path,help='Retain completed MP4 segments and resume this exact job here')
    parser.add_argument('--detail',choices=['compact','studio','cinema'],default=defaults['detail'])
    parser.add_argument('--rays',choices=['off','auto','face','near','joints','all'],default=defaults['rays'])
    for key in ['width','height','fps','samples']:
        parser.add_argument('--'+key,type=int,default=defaults[key])
    parser.add_argument('--shutter',type=float,default=defaults['shutter'])
    parser.add_argument('--captions',action='store_true')
    parser.add_argument('--no-titles',action='store_true')
    parser.add_argument('--no-depth',action='store_true')
    args=parser.parse_args()
    out=args.output
    if out.exists() or out.is_symlink():
        parser.error('Choose an unused file name')
    if out.suffix.lower() not in ('.mp4','.png'):
        parser.error('Output must have an .mp4 or .png extension')
    cfg=c['woods']['render']
    if args.width*args.height>cfg['maxPixels'] or min(args.width,args.height,args.fps)<=0:
        parser.error("Unsupported size or frame rate")
    if not 1<=args.samples<=defaults['limit'] or not 0<=args.shutter<=1:
        parser.error("Check the sample count and shutter fraction")
    opts=dict(titles=not args.no_titles,captions=args.captions,depth=not args.no_depth,rays=args.rays,
              continuous=True,samples=args.samples,shutter=args.shutter,fps=args.fps)
    story=read_story(args.story)
    print(story['title'],file_hash(args.story),args.detail,opts,flush=True)
    if args.work_dir and out.suffix.lower()!='.mp4':
        parser.error('A resumable render needs an MP4 output')
    if out.suffix.lower()=='.mp4' and (args.width%2 or args.height%2):
        parser.error('Use even movie dimensions')
    with screen('tools/frames.html',args.width,args.height,'!!window.prepare') as page:
        sequence=page.evaluate('p=>prepare(p)',[story,args.detail])
        driver=page.evaluate("""()=>{const gl=film.renderer.getContext();
            const info=gl.getExtension('WEBGL_debug_renderer_info');
            return gl.getParameter(info?info.UNMASKED_RENDERER_WEBGL:gl.RENDERER)
        }""")
        print('Renderer',driver,flush=True)
        start,stop=interval(sequence,args.shot,args.at,args.duration)
        def sample(t):
            return page.evaluate('p=>show(p)',[t,opts])
        if out.suffix.lower()=='.png':
            raw=base64.b64decode(sample(start).split(',')[1],validate=True)
            out.parent.mkdir(exist_ok=True,parents=True)
            with out.open('xb') as f:
                f.write(raw)
        elif not args.work_dir:
            count=frames(stop-start,args.fps)
            with movie(out,args.width,args.height,args.fps,count) as write:
                then=time.monotonic()
                for k in range(count):
                    write_image(page,[start+k/args.fps,opts],write)
                    if k%defaults['interval']==0:
                        print(f'{k+1}/{count} at {time.monotonic()-then:.1f}s',flush=True)
    if args.work_dir:
        segmented(args.work_dir,out,story,args.detail,{**opts,'finish':False},args.width,args.height,start,stop)
    print(out.name,file_hash(out),flush=True)


if __name__=='__main__':
    main()

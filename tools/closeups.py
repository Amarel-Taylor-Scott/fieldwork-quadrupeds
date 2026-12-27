"""Render a silent portrait from numerical cues, or a separate local comparison."""
import argparse
import base64
import contextlib
from fractions import Fraction
from pathlib import Path
import struct
import subprocess
import time

from .screen import screen, movie, PNG_SIGNATURE
from .settings import configure, file_hash, checked_path, DATA


def arrange(data,recipe,paired=False,proof=False):
    rate=Fraction(*data['rate'])
    events=data['events']
    shots=[dict(recipe['comparison'],id='comparison')] if paired else recipe['shots']
    rows=[]
    for shot in shots:
        if not isinstance(shot['scale'],int) or shot['scale']<1:
            raise ValueError('Expected a positive integer exposure count')
        slow=1 if paired else shot['scale']
        names=shot['takes']
        groups=[[name] for name in names] if paired else [names]
        for group in groups:
            if any(events[a]['last']+1!=events[b]['first'] for a,b in zip(group,group[1:])):
                raise ValueError('Do not interpolate over a cut')
            first,last=events[group[0]]['first'],events[group[-1]]['last']
            span=(last-first)*slow
            for step in range(span+1):
                f=first+step/slow
                if proof and f not in shot['proof']:
                    continue
                take=next(k for k in reversed(group) if events[k]['first']<=f)
                rows.append(dict(id=shot['id'],take=take,f=f,progress=step/span,
                                 seconds=float(step/rate),left=float((span-step)/rate)))
    return rows,rate


def image_bytes(stream):
    if stream.read(len(PNG_SIGNATURE))!=PNG_SIGNATURE:
        raise ValueError('Missing reference frame')
    data=bytearray(PNG_SIGNATURE)
    while True:
        tag=stream.read(8)
        size,kind=struct.unpack('>I4s',tag)
        block=stream.read(size+4)
        if len(block)!=size+4:
            raise ValueError('Truncated reference frame')
        data.extend(tag);data.extend(block)
        if kind==b'IEND':
            return data


@contextlib.contextmanager
def reference(source,rows,data):
    # Decode in display order. Never seek by rounded seconds or copy audio.
    if not source:
        yield None
        return
    if file_hash(source)!=data['source']:
        raise ValueError('Check the identity of the marked clip')
    frames=[int(r['f']) for r in rows]
    if frames!=sorted(set(frames)):
        raise ValueError('Expected a unique ascending reference sequence')
    expr='+'.join('eq(n,'+str(f)+')' for f in frames)
    command=['ffmpeg','-v','error','-nostdin','-threads','2','-i',str(source),'-an','-sn','-dn',
             '-filter_threads','1','-vf',"select='"+expr+"'",'-fps_mode','passthrough',
             '-frames:v',str(len(rows)),'-threads','2','-c:v','png','-compression_level','1','-f','image2pipe','-']
    with subprocess.Popen(command,stdout=subprocess.PIPE) as decoder:
        try:
            yield decoder.stdout
            if decoder.stdout.read(1) or decoder.wait():
                raise RuntimeError('Frame selection failed')
        finally:
            if decoder.poll() is None:
                decoder.terminate()


def render(args):
    conf=configure('exports','closeups','blinks','woods')[1]
    recipe,data=conf['closeups'],conf['blinks']
    if args.proof and args.reference:
        raise ValueError('Review sheets only contain original renders')
    if args.clean and args.reference:
        raise ValueError('Keep the source and model labels on comparisons')
    target=checked_path(DATA/'comparisons',args.output) if args.reference else Path(args.output)
    if target.exists() or target.is_symlink():
        raise FileExistsError('Choose a new output name')
    if not args.proof and target.suffix.lower()!='.mp4':
        raise ValueError('Choose a new MP4 path or supply --proof for stills')
    w,h=args.width,args.height
    if w%2 or h%2 or min(w,h)<=0 or w*h>conf['woods']['render']['maxPixels']:
        raise ValueError('Check the width and height')
    rows,rate=arrange(data,recipe,bool(args.reference),args.proof)
    repeats=recipe['comparison']['scale'] if args.reference else 1
    if args.proof:
        target.mkdir(parents=True,exist_ok=False)
    count=len(rows)*repeats
    print('frames',count,'fps',rate,'seconds',float(count/rate),flush=True)
    start=time.monotonic()
    with screen('tools/frames.html',w,h,'!!window.makeStudy') as page:
        page.evaluate('args=>makeStudy(args)',dict(width=w,height=h,detail=args.detail,recipe=recipe,clean=args.clean))
        output=contextlib.nullcontext() if args.proof else movie(target,w,h,rate,count)
        rays=0
        try:
            with output as put,reference(args.reference,rows,data) as source:
                for i,row in enumerate(rows):
                    if source is not None:
                        payload=dict(row,source=base64.b64encode(image_bytes(source)).decode('ascii'))
                        image=page.evaluate('args=>closeups.pair(args)',payload)
                    else:
                        image=page.evaluate('args=>closeups.frame(args)',row)
                    rays+=image['rays']
                    if args.proof:
                        path=target/(row['id']+'-'+str(int(row['f']))+'.png')
                        with path.open('xb') as fp:
                            fp.write(base64.b64decode(image['uri'].split(',')[1],validate=True))
                    else:
                        put(image['uri'],repeats)
                    if args.proof or i%conf['exports']['film']['interval']==0 or i==len(rows)-1:
                        print(i+1,row['id'],row['f'],rays,'rays',round(time.monotonic()-start,1),flush=True)
        finally:
            page.evaluate('closeups.dispose()')
    if not args.proof:
        print(target.name,target.stat().st_size,file_hash(target),flush=True)


def main():
    defaults=configure('exports')[1]['exports']['film']
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',help='New film, proof directory, or comparison filename')
    parser.add_argument('--detail',choices=['compact','studio','cinema'],default=defaults['detail'])
    parser.add_argument('--width',type=int,default=defaults['width'])
    parser.add_argument('--height',type=int,default=defaults['height'])
    parser.add_argument('--clean',action='store_true',help='Omit the titles and fades')
    parser.add_argument('--proof',action='store_true',help='Render selected images to a new directory')
    parser.add_argument('--reference',type=Path,help='Verified video for a separate, private comparison')
    render(parser.parse_args())


if __name__=='__main__':
    main()

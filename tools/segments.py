"""Restart a long local render from verified video and tissue checkpoints."""
from pathlib import Path
from fractions import Fraction
import gzip
import json
import math
import os
import shutil
import subprocess
import tempfile
import time

from .screen import screen, movie, probe
from .settings import ROOT, configure, digest, file_hash, encode, read


def source_key(story,quality,options,width,height,at,stop):
    paths=['src/*.mjs','tools/frames.html','tools/render.py','tools/segments.py','tools/screen.py',
           'assets/*.mesh','assets/forms.bin','assets/surface.wasm','vendor/*.js','config/*.json']
    files={p.relative_to(ROOT).as_posix():file_hash(p) for pattern in paths for p in ROOT.glob(pattern)}
    return dict(doc=digest(story),quality=quality,options=options,width=width,height=height,at=at,stop=stop,
                inputs=digest(files),backend=os.environ.get('FIELDWORK_GL','auto'))


def frames(seconds,fps):
    return max(1,math.ceil(math.nextafter(seconds*fps,0)))


def partition(count,size):
    if size<=0 or count<=0:
        raise ValueError('Invalid render span')
    return [(k,min(count,k+size)) for k in range(0,count,size)]


def check(path,info,count):
    streams=probe(path)
    if len(streams)==1:
        s=streams[0]
        fps=info['options']['fps']
        if s['codec_type']=='video' and s['codec_name']=='h264' and int(s['nb_frames'])==count and (
             s['width'],s['height'],Fraction(s['r_frame_rate']))==(info['width'],info['height'],fps) and (
             abs(float(s['duration'])*fps-count)<.5):
            return
    raise ValueError('Video dimensions, duration, codec or count changed')


def previous(folder,job,start,end,source):
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError('Unexpected segment path')
    paths=[folder/n for n in ('video.mp4','state.gz','receipt.json')]
    if not all(p.is_file() and not p.is_symlink() for p in paths):
        raise ValueError('Missing segment files')
    video,state,receipt=paths
    record=read(receipt)
    expected=dict(job=digest(job),first=start,stop=end,source=source,video=file_hash(video),state=file_hash(state))
    if record!=expected:
        raise ValueError('Segment content or origin differs. Keep this directory and choose another work directory.')
    check(video,job,end-start)
    return digest(record)


def restore(path,c):
    with gzip.open(path,'rb') as archive:
        data=archive.read(c['maxStateBytes']+1)
    if len(data)>c['maxStateBytes']:
        raise ValueError('Checkpoint exceeds the configured size')
    return json.loads(data)


def join(output,folders,info,count):
    # Names are generated from numeric offsets within a single directory.
    # Folder names in the caller's path are never included in an ffconcat file.
    output=output.resolve()
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(exist_ok=True,parents=True)
    base=folders[0].parent
    with tempfile.NamedTemporaryFile('w',suffix='.txt',dir=base) as files,tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        files.write('ffconcat version 1.0\n')
        fps=info['options']['fps']
        for folder in folders:
            if folder.parent!=base or not folder.name.isdigit():
                raise ValueError('Invalid part name')
            note=read(folder/'receipt.json')
            files.write(f"file {folder.name}/video.mp4\n")
            files.write(f"duration {(note['stop']-note['first'])/fps:.12f}\n")
        files.flush()
        dest=Path(tmp)/'master.mp4'
        subprocess.run(['ffmpeg','-v','error','-nostdin','-f','concat','-safe','1','-i',files.name,'-map','0:v',
            '-an','-c:v','copy','-movflags','+faststart',str(dest)],check=True)
        check(dest,info,count)
        os.link(dest,output)


def write_image(page,sample,write):
    with page.expect_download() as event:
        url=page.evaluate('p=>saveFrame(p)',sample)
    item=event.value
    try:
        # Copy only after the download has completed. Chromium owns the
        # temporary directory and also cleans it when this context closes.
        path=Path(item.path())
        write(path)
        path.unlink(missing_ok=True)
    finally:
        page.evaluate('u=>URL.revokeObjectURL(u)',url)


def produce(folder,prior,job,start,end,source,story,settings):
    w,h=job['width'],job['height']
    options=job['options']
    fps=options['fps']
    config=settings['segments']
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        directory=Path(tmp)
        video,state=directory/'video.mp4',directory/'state.gz'
        with screen('tools/frames.html',w,h,'!!window.prepare') as page:
            page.evaluate('p=>prepare(p)',[story,job['quality']])
            if prior is not None:
                doc=restore(prior/'state.gz',config)
                page.evaluate('p=>restore(p)',[doc,options])
            with movie(video,w,h,fps,end-start) as write:
                then=time.monotonic()
                for k in range(start,end):
                    write_image(page,[job['at']+k/fps,options],write)
                    if (k-start)%settings['film']['interval']==0:
                        print('frame',k+1,'segment elapsed',round(time.monotonic()-then,2),flush=True)
            data=encode(page.evaluate('()=>capture()'))
            if len(data)>config['maxStateBytes']:
                raise ValueError('Checkpoint exceeds the configured size')
            state.write_bytes(gzip.compress(data,compresslevel=1,mtime=0))
        check(video,job,end-start)
        rec=dict(job=digest(job),first=start,stop=end,source=source,video=file_hash(video),state=file_hash(state))
        (directory/'receipt.json').write_bytes(encode(rec))
        directory.rename(folder)


def render(work,output,story,quality,options,width,height,at,stop):
    config=configure('exports')[1]['exports']
    c=config['segments']
    work=work.resolve()
    work.mkdir(parents=True,exist_ok=True)
    info=source_key(story,quality,options,width,height,at,stop)
    if output.is_symlink() or output.exists():
        raise FileExistsError(output)
    name=work/'render.json'
    count=frames(stop-at,options['fps'])
    spans=partition(count,options['fps']*c['seconds'])
    if name.exists():
        if name.is_symlink() or read(name)!=info:
            raise ValueError('Render parameters changed. Choose a separate work directory.')
    else:
        if any(work.iterdir()):
            raise ValueError('Choose an empty work directory')
        with name.open('xb') as f:
            f.write(encode(info))
    folders=[]
    source=None
    print('Render key',digest(info),count,'frames in',len(spans),'parts',flush=True)
    for start,end in spans:
        folder=work/str(start)
        if not folder.exists():
            for attempt in range(1,c['attempts']+1):
                if shutil.disk_usage(work).free<c['reserve']:
                    raise OSError('Insufficient working space')
                if source_key(story,quality,options,width,height,at,stop)!=info:
                    raise RuntimeError('The source changed during the render')
                try:
                    produce(folder,folders[-1] if folders else None,info,start,end,source,story,config)
                    break
                except Exception as error:
                    print('Failed segment',start,'attempt',attempt,str(error)[:512],flush=True)
                    if attempt==c['attempts']:
                        raise
        else:
            print('Check existing segment',start,flush=True)
        source=previous(folder,info,start,end,source)
        folders.append(folder)
        print(f'Verified {end}/{count} frames',flush=True)
    join(output,folders,info,count)

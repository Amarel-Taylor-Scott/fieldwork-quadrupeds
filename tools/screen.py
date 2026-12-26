"""Local-only Chromium rendering and frame-checked silent movie output."""
from contextlib import contextmanager
from pathlib import Path
from .site import public_path
from .settings import configure
import base64
from fractions import Fraction
import json
import os
import shutil
import subprocess
import tempfile

SITE = 'https://fieldwork.invalid/'
PNG_SIGNATURE = bytes.fromhex('89504e470d0a1a0a')


def serve(route):
    url=route.request.url
    if not url.startswith(SITE) or route.request.method!='GET':
        return route.abort()
    try:
        path,mime=public_path(url,internal=True)
    except ValueError:
        return route.abort()
    return route.fulfill(path=path,content_type=mime)


@contextmanager
def screen(entry,w,h,ready):
    from playwright.sync_api import sync_playwright
    cfg=configure('exports')[1]['exports']['movie']
    with sync_playwright() as pw:
        exe=os.environ.get('FIELDWORK_CHROME') or shutil.which('google-chrome') or shutil.which('chromium')
        args=['--disable-background-networking','--enable-webgl']
        if os.environ.get('FIELDWORK_GL')=='desktop':
            args+=['--use-gl=angle','--use-angle=gl','--ozone-platform=x11','--enable-gpu']
        elif os.environ.get('FIELDWORK_GL')=='software':
            args+=['--use-angle=swiftshader']
        browser=pw.chromium.launch(executable_path=exe,args=args)
        try:
            page=browser.new_page(viewport={'width':w,'height':h},service_workers='block')
            page.set_default_timeout(cfg['timeout'])
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('console',lambda e:errors.append(e.text) if e.type=='error' else None)
            page.route('**/*',serve)
            page.goto(SITE+entry)
            page.wait_for_function(ready)
            yield page
            if errors:
                raise RuntimeError('Browser errors\n'+'\n'.join(errors))
        finally:
            browser.close()


def probe(path):
    command=['ffprobe','-loglevel','error','-show_entries','stream=codec_type,codec_name,width,height,nb_frames,r_frame_rate,duration',
             '-of','json',str(path)]
    return json.loads(subprocess.check_output(command))['streams']


@contextmanager
def movie(path,width,height,fps,count,quality=None):
    c=configure('exports')[1]['exports']['movie']
    if width%2 or height%2 or fps<=0 or count<=0:
        raise ValueError('Use even dimensions and a positive duration and frame rate')
    path=Path(path).resolve()
    if path.exists():
        raise FileExistsError('Choose a new output name for '+path.name)
    path.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as root:
        dest=Path(root)/'film.mp4'
        args=['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-f','image2pipe','-c:v','png','-framerate',str(fps),'-i','-',
              '-an','-c:v',c['codec'],'-threads',str(c['threads']),'-preset',c['preset'],'-crf',str(quality or c['quality']),
              '-pix_fmt',c['pixelFormat'],'-movflags','+faststart',str(dest)]
        encoder=subprocess.Popen(args,stdin=subprocess.PIPE)
        def frame(uri,repeats=1):
            if isinstance(uri,Path):
                with uri.open('rb') as source:
                    if source.read(len(PNG_SIGNATURE))!=PNG_SIGNATURE:
                        raise ValueError('Expected PNG bytes')
                    for _ in range(repeats):
                        source.seek(0)
                        shutil.copyfileobj(source,encoder.stdin)
                return
            prefix,buf=uri.split(',',1)
            if prefix!='data:image/png;base64':
                raise ValueError('Expected a PNG frame')
            raw=base64.b64decode(buf,validate=True)
            for _ in range(repeats):
                encoder.stdin.write(raw)
        try:
            yield frame
        finally:
            try:
                encoder.stdin.close()
            finally:
                result=encoder.wait()
        if result:
            raise RuntimeError('Encoding failed')
        streams=probe(dest)
        if len(streams)!=1 or streams[0]['codec_type']!='video' or int(streams[0]['nb_frames'])!=count or (
                streams[0]['width'],streams[0]['height'])!=(width,height) or Fraction(streams[0]['r_frame_rate'])!=fps:
            raise RuntimeError('Encoded file failed the frame check')
        os.link(dest,path)
        print(path.name,streams[0],flush=True)

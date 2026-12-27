"""Render deterministic frames from the offline page and stream them to libx264."""
from pathlib import Path
import argparse
import json
import subprocess
import time
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parent
config=json.loads((root/'settings.json').read_text())['movie']
args=argparse.ArgumentParser(description=__doc__)
args.add_argument('--index',default=0,type=int,help='zero-based line index in sample.geojson')
args.add_argument('--output',type=Path,default=root,help='directory for replay.mp4 and poster.jpg')
options=args.parse_args()
options.output.mkdir(exist_ok=True,parents=True)
out=options.output/'replay.mp4'
started=time.monotonic()
frame_count=config['fps']*config['seconds']
hold=config['holdFrames']
active=frame_count-2*hold-1
assert active>0
command=['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y',
         '-f','image2pipe','-framerate',str(config['fps']),'-vcodec','mjpeg','-i','-',
         '-an','-vcodec','libx264','-preset',config['preset'],'-threads',str(config['threads']),
         '-crf',str(config['crf']),'-pix_fmt','yuv420p','-movflags','+faststart',str(out)]
with sync_playwright() as engine:
    browser=engine.chromium.launch(args=['--disable-gpu'])
    page=browser.new_page(viewport={k:config[k] for k in ('width','height')},offline=True)
    page.goto((root/'index.html').as_uri()+'#film')
    page.evaluate('background.decode()')
    page.evaluate('i=>{if(!archive[i]) throw Error("Unknown line"); $("lines").value=i; select();}',options.index)
    page.evaluate('f=>seek(f)',config['poster'])
    page.screenshot(type='jpeg',quality=config['quality'],path=options.output/'poster.jpg')
    with subprocess.Popen(command,stdin=subprocess.PIPE) as encoder:
        for i in range(frame_count):
            page.evaluate('f=>seek(f)',min(1,max(0,(i-hold)/active)))
            encoder.stdin.write(page.screenshot(type='jpeg',quality=config['quality']))
        encoder.stdin.close()
        if encoder.wait()!=0:
            raise RuntimeError('Encoding failed')
    browser.close()
streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(out)]))['streams']
assert len(streams)==1 and streams[0]['codec_name']=='h264'
assert int(streams[0]['nb_frames'])==frame_count
assert streams[0]['width']==config['width'] and streams[0]['height']==config['height']
print(f'{frame_count} frames, {out.stat().st_size} bytes, {time.monotonic()-started:.2f} seconds')

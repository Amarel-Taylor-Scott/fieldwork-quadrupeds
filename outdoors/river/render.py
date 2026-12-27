from pathlib import Path
from playwright.sync_api import sync_playwright
import argparse,base64,subprocess,time,resource,os
p=argparse.ArgumentParser()
p.add_argument('out',type=Path)
p.add_argument('variants',nargs='+',choices=['river','rigid','flat','simple'])
p.add_argument('--width',type=int,default=1280)
p.add_argument('--height',type=int,default=720)
p.add_argument('--fps',type=int,default=24)
p.add_argument('--seconds',type=int,default=16)
p.add_argument('--stills',action='store_true')
a=p.parse_args();out=a.out.resolve();out.mkdir(exist_ok=True,parents=True)
html=out/'capture.html'
subprocess.run(['node','build.mjs','capture',str(html)],check=True)
with sync_playwright() as api:
 b=api.chromium.launch(executable_path=os.environ.get('CHROME') or (str(Path('/opt/google/chrome/chrome')) if Path('/opt/google/chrome/chrome').exists() else None),headless=True,args=['--enable-unsafe-swiftshader','--use-angle=swiftshader','--no-first-run','--disable-background-networking'])
 page=b.new_page(viewport={'width':a.width,'height':a.height})
 page.on('console',lambda x:print(x.type,x.text[:650],flush=True) if x.type=='error' else None)
 page.on('pageerror',lambda x:print('error',str(x)[:400],flush=True))
 page.goto(html.as_uri(),timeout=90000)
 page.wait_for_function('!!window.take',timeout=90000)
 for name in a.variants:
  start=time.monotonic()
  if not a.stills:
   cmd=['ffmpeg','-hide_banner','-nostdin','-v','error','-n','-framerate',str(a.fps),'-f','image2pipe','-vcodec','mjpeg','-i','-','-c:v','libx264','-threads','3','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',str(out/(name+'.mp4'))]
   proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
  N=a.seconds*a.fps
  frames=[0,N//4,N//2,3*N//4] if a.stills else range(N)
  for j,i in enumerate(frames):
   data=base64.b64decode(page.evaluate('args=>take(...args)',[name,i/N,a.width,a.height]))
   if a.stills or i in [0,N//2]: (out/f'{name}-{i}.jpg').write_bytes(data)
   if not a.stills:proc.stdin.write(data)
   if j%a.fps==0 or j==len(frames)-1:print(name,i,round(time.monotonic()-start,2),resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)
  if not a.stills:
   proc.stdin.close()
   assert proc.wait()==0
 b.close()

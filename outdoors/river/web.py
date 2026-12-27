"""Create smaller playback copies after the four master renders."""
from pathlib import Path
import subprocess,sys
masters,dest=map(Path,sys.argv[1:])
dest.mkdir(parents=True,exist_ok=False)
# The river needs two passes to preserve the moving background in the web transfer budget.
# Paper takes have a large static field and use a constant quality setting.
for name in ('river','rigid','flat','simple'):
    paper=name in ('flat','simple')
    source=masters/('scored.mp4' if name=='river' else name+'.mp4')
    for phase in ([None] if paper else [1,2]):
        out=dest/(name+'.mp4')
        options=['-crf','29','-preset','medium','-b:a','96k'] if paper else [
          '-preset','slow','-vf','hqdn3d=2.2:1.6:4:3','-b:v','342k','-pass',str(phase),
          '-passlogfile',str(dest/name),'-b:a','80k']
        output=['-f','null','-'] if phase==1 else ['-movflags','+faststart',str(out)]
        subprocess.run(['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-n','-i',str(source),
          '-map','0:v','-map','0:a?','-c:v','libx264','-threads','3','-c:a','aac','-pix_fmt','yuv420p',*options,*output],check=True)

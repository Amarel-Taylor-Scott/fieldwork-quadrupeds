"""Mix existing original stems in the current working directory, keeping both silent films."""
import hashlib,json,subprocess,wave,math,sys
from pathlib import Path
import numpy as np
here=Path(__file__).resolve().parent
cfg=json.loads((here/'mix.json').read_text())
out=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else here
out.mkdir(exist_ok=True,parents=True)
def run(args):
    return subprocess.check_output(args)
def ff(*args):
    return run(['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-n',*map(str,args)])
def probe(filename):
    return json.loads(run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(filename)]))
sr=cfg['sampleRate']
report={}
def save(file,duration,video=False):
    info=probe(file)
    streams={s['codec_type']:s for s in info['streams']}
    assert ('video' in streams)==video and 'audio' in streams
    assert streams['audio']['channels']==2 and int(streams['audio']['sample_rate'])==sr
    assert abs(float(info['format']['duration'])-duration)<1/int(streams['video']['r_frame_rate'].split('/')[0]) if video else abs(float(info['format']['duration'])-duration)<1/10
    pcm=np.frombuffer(ff('-i',file,'-vn','-f','f32le','-'),dtype='<f4')
    peak=float(np.max(abs(pcm)))
    assert 0<peak<1 and np.isfinite(pcm).all()
    report[file.name]=dict(seconds=float(info['format']['duration']),channels=2,rate=sr,peakDBFS=round(20*math.log10(peak),2),
        sha256=hashlib.sha256(file.read_bytes()).hexdigest())
    if video:
        decoded=ff('-i',file,'-map','0:v','-c:v','copy','-f','hash','-')
        original=ff('-i',silent,'-map','0:v','-c:v','copy','-f','hash','-')
        assert decoded==original
        report[file.name]['unchangedVideo']=True
for name,c in cfg['projects'].items():
    silent=here.parent/c['silent']
    seconds=float(probe(silent)['format']['duration'])
    assert c['fade']<seconds<=cfg['stemSeconds']
    audio=['-c:a','aac','-b:a',cfg['bitrate'],'-movflags','+faststart']
    for stem in ['music','fx']:
        filename=name+'_'+stem
        source=Path(filename+'.wav')
        with wave.open(str(source),'r') as w:
            assert w.getnchannels()==2 and w.getframerate()==sr and w.getnframes()==sr*cfg['stemSeconds']
        dest=out/(filename+'.m4a')
        ff('-i',source,*audio,dest)
        save(dest,cfg['stemSeconds'])
    dest=out/(name+'.mp4')
    filters=(f"[1:a]volume={c['musicGain']}[m];[2:a]volume={c['effectGain']}[f];"
             f"[m][f]amix=inputs=2:normalize=0,atrim=duration={seconds},afade=t=out:st={seconds-c['fade']}:d={c['fade']}[mix]")
    ff('-i',silent,'-i',name+'_music.wav','-i',name+'_fx.wav','-filter_complex',filters,
        '-map','0:v:0','-map','[mix]','-c:v','copy',*audio,dest)
    save(dest,seconds,True)
(out/'checks.json').write_text(json.dumps(report,indent=2)+'\n')
print({file:(m['seconds'],m['peakDBFS']) for file,m in report.items()})

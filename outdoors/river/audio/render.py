"""Render the composition and check the actual PCM and AAC outputs."""
import hashlib
import json
import subprocess
import sys
import wave
from pathlib import Path
import numpy as np
from score import render
from effects import fx

def command(*args):
    return subprocess.check_output(['ffmpeg','-nostdin','-loglevel','error','-n',*map(str,args)])

def report(file, audio, config):
    frames = config['framesPerSecond'] * config['seconds']
    if audio.shape != (frames, config['channels']) or not np.isfinite(audio).all():
        raise ValueError(f'Invalid audio in {file.name}')
    peak = np.max(np.abs(audio))
    if not 0 < peak < 1:
        raise ValueError(f'Silent or clipped track {file.name}')
    def db(x):
        return round(float(20*np.log10(x)),config['precision']) if x else None
    delta = np.diff(audio,axis=0)
    return dict(frames=frames,peak_dBFS=db(peak),rms_dBFS=db(np.sqrt(np.mean(audio**2))),
                seam_step_dBFS=db(np.abs(audio[-1]-audio[0]).max()),
                largest_inside_step_dBFS=db(np.abs(delta).max()),
                sha256=hashlib.sha256(file.read_bytes()).hexdigest())

def main(out):
    cfg=json.loads(Path(__file__).with_name('settings.json').read_text())
    rate=cfg['framesPerSecond']
    settings=cfg['mix']
    args=(rate,cfg['seconds'],cfg['seed'])
    def level(values,target):
        if not np.isfinite(values).all() or not np.abs(values).max():
            raise ValueError('Invalid source')
        return values/np.abs(values).max()*target
    music=level(render(*args),settings['music'])
    water=level(fx(*args),settings['water'])
    mix=level(music+water*settings['waterInMix'],settings['mix'])
    tracks=(music,water,mix)
    out.mkdir(exist_ok=True,parents=True)
    checks={}
    for name,values in zip(cfg['tracks'],tracks,strict=True):
        wav=out/(name+'.wav')
        m4a=out/(name+'.m4a')
        if not np.isfinite(values).all() or np.max(np.abs(values))>=1:
            raise ValueError(name)
        pcm=np.rint(values*np.iinfo(np.int16).max).astype('<i2')
        with wav.open('xb') as raw, wave.open(raw,'wb') as w:
            w.setnchannels(cfg['channels'])
            w.setframerate(rate)
            w.setsampwidth(pcm.itemsize)
            w.writeframes(pcm.tobytes())
        checks[wav.name]=report(wav,pcm.astype(float)/(-np.iinfo(np.int16).min),cfg)
        command('-i',wav,'-c:a','aac','-b:a',cfg['bitrate'],'-movflags','+faststart',m4a)
        decoded=command('-i',m4a,'-f','f32le','-')
        checks[m4a.name]=report(m4a,np.frombuffer(decoded,'<f4').reshape(-1,cfg['channels']),cfg)
    with (out/'checks.json').open('x') as f:
        json.dump(checks,f,sort_keys=True,indent=2)
        f.write('\n')

if __name__=='__main__':
    main(Path(sys.argv[1]))

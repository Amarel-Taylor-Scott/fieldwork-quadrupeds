"""Extract motion proposals from a camera-trap archive without unpacking the whole collection."""
import argparse
from fractions import Fraction
from hashlib import sha256, file_digest
from pathlib import Path
from zipfile import ZipFile
import tempfile
import subprocess
import json
import os
import numpy as np
from tools.settings import DATA, configure, digest, encode, file_hash, read


def decode(path,c):
    cmd=['ffprobe','-v','error','-select_streams','v:0','-show_entries',
         'stream=r_frame_rate,width,height,duration,nb_frames','-of','json',str(path)]
    meta=json.loads(subprocess.check_output(cmd,timeout=c['probeTimeout']))['streams'][0]
    fps=Fraction(meta['r_frame_rate'])
    if fps<=0 or float(meta['duration'])<=0:
        raise ValueError('Invalid source clock')
    shape=(c['height'],c['width'])
    filt=f"fps={c['fps']},scale={shape[1]}:{shape[0]}:flags=area"
    cmd=['ffmpeg','-v','error','-nostdin','-threads',str(c['threads']),'-i',str(path),
         '-map','0:v:0','-an','-sn','-dn','-vf',filt,'-pix_fmt',c['codec'],
         '-threads',str(c['threads']),'-f',c['format'],'pipe:1']
    frames=np.frombuffer(subprocess.check_output(cmd,timeout=c['decodeTimeout']),dtype='u1').reshape(-1,*shape)
    if abs(len(frames)-float(meta['duration'])*c['fps'])>1:
        raise ValueError('Decoded frame clock differs from probe')
    return meta,frames


def proposals(frames,c):
    import cv2 as cv
    cv.setNumThreads(c['threads'])
    v,h=frames.shape[1:]
    crop=np.s_[round(v*c['edge']):round(v*(1-c['edge'])),:]
    template=np.quantile(frames,c['backgroundQuantile'],axis=0).astype('u1')[crop]
    mask=np.ones((c['kernel'],c['kernel']),'u1')
    samples=[]
    previous=frames[0][crop]
    for frame in frames:
        data=frame[crop]
        motion=cv.absdiff(data,previous)
        foreground=cv.absdiff(data,template)
        ids=cv.GaussianBlur(foreground,(c['blur'],)*2,0)>c['threshold']
        regions=cv.morphologyEx(ids.astype('u1'),cv.MORPH_CLOSE,mask)
        _,_,stats,centroids=cv.connectedComponentsWithStats(regions)
        best,row=0,[0.]*7
        for (x,y,w,z,area),point in zip(stats[1:],centroids[1:]):
            if area<c['minArea'] or area>ids.size*c['maxFraction']:
                continue
            weight=motion[y:y+z,x:x+w].mean()
            merit=area*(1+weight)
            if merit>best:
                best=merit
                row=[float(point[0])/h,float(point[1]+round(v*c['edge']))/v,float(w)/h,float(z)/v,
                     float(area)/ids.size,float(weight),1.]
        samples.append([*row,float(motion.mean()),float(ids.mean())])
        previous=data
    return np.asarray(samples)


def run(archive,review=None):
    c=configure('stream')[1]['stream']
    root=DATA/'derived'/'sequence'
    root.mkdir(parents=True,exist_ok=True)
    if archive.stat().st_size!=c['expected']:
        raise ValueError('Archive size mismatch')
    with archive.open('rb') as f:
        if file_digest(f,'md5').hexdigest()!=c['digest']:
            raise ValueError('Mismatch with the archive checksum')
    if review:
        review.mkdir(exist_ok=True,parents=True)
    records=[]
    with ZipFile(archive) as collection:
        for index,member in enumerate(sorted(collection.infolist(),key=lambda item:item.filename)):
            if member.is_dir():
                continue
            if member.file_size>c['budgetBytes']:
                raise ValueError('Oversize member')
            raw=collection.read(member)
            source=sha256(raw).hexdigest()
            key=digest([c,file_hash(__file__),source])
            out=root/(key+'.npz')
            if not out.is_file():
                with tempfile.NamedTemporaryFile(suffix='.mov') as clip:
                    clip.write(raw)
                    clip.flush()
                    meta,frames=decode(Path(clip.name),c)
                values=proposals(frames,c)
                with tempfile.NamedTemporaryFile(dir=root,delete=False) as temp:
                    np.savez_compressed(temp,proposal=values,meta=json.dumps(meta,sort_keys=True),key=key,sha256=source)
                os.replace(temp.name,out)
                if review:
                    # A private contact sheet is built by FFmpeg for source review.
                    picked=frames[np.asarray([round(q*(len(frames)-1)) for q in c['sampleSheet']])]
                    subprocess.run(['ffmpeg','-v','error','-nostdin','-f',c['format'],'-pix_fmt',c['codec'],
                       '-video_size',f"{c['width']}x{c['height']}",'-i','pipe:0',
                       '-filter_threads',str(c['threads']),'-vf',f"scale=185:-1,tile={len(picked)}x1",
                       '-frames:v','1','-y',str(review/f'{index:03}.png')],input=picked.tobytes(),check=True)
            with np.load(out,allow_pickle=False) as shard:
                if str(shard['key'])!=key or str(shard['sha256'])!=source:
                    raise ValueError('Mismatched feature cache')
                meta=json.loads(str(shard['meta']))
                values=shard['proposal']
            row=dict(index=index,sha256=source,key=key,file=member.filename,meta=meta,sampled=len(values),
                     occupied=int(values[:,6].sum()),mean_delta=float(values[:,7].mean()),mean_support=float(values[:,8].mean()))
            records.append(row)
            print(index,row['sampled'],row['occupied'],round(row['mean_delta'],2),flush=True)
    out=root/(digest(records)+'.json')
    if not out.exists():
        out.write_bytes(encode(records))
    print('complete',out.name,'clips',len(records),'unique',len({a['sha256'] for a in records}),
          'source_seconds',sum(float(a['meta']['duration']) for a in records))
    return records


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path)
    parser.add_argument('--review',type=Path)
    args=parser.parse_args()
    run(args.archive,args.review)

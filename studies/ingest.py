"""Extract versioned motion signals from local source files. Raw media stays local."""
from __future__ import annotations
import argparse
import os
import tempfile
from pathlib import Path
import numpy as np
from .geometry import extract_capture
from tools.settings import DATA, CFG, configure, read, digest, file_hash, checked_path

HERE = Path(__file__).parent


def inventory(kind):
    if kind == 'trajectory':
        return read(CFG / 'trajectories.json')
    if kind == 'observation':
        return read(CFG / 'observations.json')['files']
    raise KeyError(kind)


def guard(rows):
    seen, groups = set(), {}
    for r in rows:
        fingerprint = r.get('sha256', r.get('video_hash'))
        if not fingerprint or fingerprint in seen:
            raise ValueError('Missing or duplicate source fingerprint')
        seen.add(fingerprint)
        if groups.setdefault(r.get('group', fingerprint), r['split']) != r['split']:
            raise ValueError('One event occurs in different splits')


def locations(kind, row):
    if kind == 'trajectory':
        return {checked_path(DATA/'capture', row['file']): row['sha256']}
    base = DATA/'mammalps'
    return {checked_path(base, row['video']): row['video_hash'],
            checked_path(base/'json', Path(row['split'])/Path(row['annotation']).name): row['annotation_hash']}


def extract_observation(video, annotation, row, c):
    import cv2 as cv
    cv.setNumThreads(c['parallelism'])
    movie = cv.VideoCapture(str(video))
    if not movie.isOpened() or not np.isclose(movie.get(cv.CAP_PROP_FPS), row['fps']):
        raise ValueError(f'Unexpected source frame rate in {video.name}')
    labels = read(annotation)
    info = labels['info']
    if len(labels['frames']) != row['frames']:
        raise ValueError('Annotation frame count mismatch')
    w, h = info['width'], info['height']
    resolution, reduction = c['resolution'], c['reduction']
    data, actions, ids, tracks = [], [], [], []
    prev = None
    # Use the same spatial rectangle in both frames. Recentering each box
    # independently would erase translational motion from the flow field.
    try:
        for j, frame in enumerate(labels['frames']):
            ok, rgb = movie.read()
            if not ok or frame['frame_id'] != j or rgb.shape[:2] != (h, w):
                raise ValueError(f'Clock or resolution mismatch in {video.name} at {j}')
            grey = cv.resize(cv.cvtColor(rgb, cv.COLOR_BGR2GRAY), (w//reduction, h//reduction), interpolation=cv.INTER_AREA)
            for d in frame['detections']:
                meta = d['attributes']
                if meta['Species'] != c['target'] or d.get('outside', False):
                    continue
                x, y, z, t = d['bbox']
                a, b = z-x, t-y
                if a <= 0 or b <= 0:
                    raise ValueError('Empty crop')
                mx, my = a*c['margin'], b*c['margin']
                xl, yt = max(0, int((x-mx)/reduction)), max(0, int((y-my)/reduction))
                xr, yb = min(w//reduction, int(np.ceil((z+mx)/reduction))), min(h//reduction, int(np.ceil((t+my)/reduction)))
                crop = np.s_[yt:yb, xl:xr]
                size = (resolution, resolution)
                current = cv.resize(grey[crop], size, interpolation=cv.INTER_LINEAR)
                last = current if prev is None else cv.resize(prev[crop], size, interpolation=cv.INTER_LINEAR)
                flow = cv.calcOpticalFlowFarneback(last,current,None,c['flow_scale'],c['levels'],c['window'],
                                                     c['iterations'],c['polynomial'],c['sigma'],0)
                # Velocities in box heights per second are independent of resolution.
                flow *= np.array([xr-xl, yb-yt])*row['fps']*reduction/(resolution*b)
                mag = np.linalg.norm(flow, axis=-1)
                res = cv.absdiff(last, current)/c['pixel_limit']
                med = np.median(flow, axis=(0,1))
                stats = [*abs(med), np.linalg.norm(med), mag.mean(), mag.std(),
                         *np.quantile(mag, [c['lower_quantile'],c['upper_quantile']]),
                         np.mean(np.linalg.norm(flow-med, axis=-1)),
                         res.mean(), np.mean(res>c['surface_cutoff'])]
                data.append([(x+z)/2, (y+t)/2, a, b, *stats])
                actions.append(c['label_map'][meta['Action']])
                ids.append(j)
                tracks.append(d['track_id'])
            prev = grey
        if movie.grab():
            raise ValueError(f'Video longer than annotation in {video.name}')
    finally:
        movie.release()
    signals = np.asarray(data)
    if not np.isfinite(signals).all() or len(signals) != sum(row['actions'].values()):
        raise ValueError(f'Unexpected observations in {video.name}, {len(signals)}')
    return dict(observation=signals, frame=ids, track=tracks, label=actions, fps=row['fps'])


def shard(kind, row, verify=True):
    c = configure('processing')[1]['processing'][kind]
    files = locations(kind, row)
    deps = [Path(__file__), HERE/'geometry.py']
    key = digest([kind, list(files.values()), c, row.get('fps'), [file_hash(d) for d in deps]])
    out = DATA/'derived'/kind/(key+'.npz')
    if verify:
        for f, expected in files.items():
            if file_hash(f) != expected:
                raise ValueError(f'Changed source {f.name}')
    if out.is_file():
        return out, 'reused'
    if not verify:
        raise FileNotFoundError('Run ingest for '+str(next(iter(files)).name))
    if kind == 'trajectory':
        data = extract_capture(next(iter(files)), c)
    else:
        data = extract_observation(*files.keys(), row, c)
    out.parent.mkdir(parents=True, exist_ok=True)
    # Readers see either a finished shard or no shard at all.
    with tempfile.NamedTemporaryFile(dir=out.parent, delete=False) as temp:
        np.savez_compressed(temp, key=key, source=list(files.values()), **data)
        temp.flush()
        os.fsync(temp.fileno())
    os.replace(temp.name,out)
    return out, 'extracted'


def load(kind, row):
    p,_ = shard(kind,row,False)
    with np.load(p, allow_pickle=False) as data:
        if str(data['key']) != p.stem or list(data['source']) != list(locations(kind,row).values()):
            raise ValueError('Mismatched cache metadata')
        return dict(data)


def run(kind):
    rows = inventory(kind)
    guard(rows)
    for row in rows:
        p, action = shard(kind,row)
        print(action, next(iter(locations(kind,row))).name, p.stem, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=['observation','trajectory'])
    run(parser.parse_args().kind)

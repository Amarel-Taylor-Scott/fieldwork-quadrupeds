"""Estimate a carpus-to-toe angle and wrist height from side-view marks.

Only visible training pairs contribute. The time base is the recording's
playback clock. Phase and view direction are tagged once for each sequence.
"""
from pathlib import Path
import csv
import argparse
import numpy as np
from scipy.interpolate import PchipInterpolator
from tools.settings import ROOT, configure, encode, file_hash, read

HERE = Path(__file__).resolve().parent


def marks(key, cfg):
    path = HERE / 'marks' / (key+'.csv')
    with path.open() as f:
        rows = list(csv.DictReader(f))
    seen = set()
    for row in rows:
        frame = int(row['frame'])
        if frame in seen:
            raise ValueError('Duplicate frame')
        seen.add(frame)
        for name,v in row.items():
            if name == 'frame':
                continue
            if not v and name.startswith(('carpus_', 'toe_')):
                continue
            if not 0 <= float(v) < cfg['width' if name.endswith('_x') else 'height']:
                raise ValueError('Mark outside the frame')
        if sum(not row[k] for k in row if k.startswith(('carpus_', 'toe_'))) not in (0,4):
            raise ValueError('Mark the pair or leave all four fields blank')
    return rows


def window(rows, bounds):
    a,b = bounds
    return [r for r in rows if a <= int(r['frame']) <= b]


def estimate(rows, c, profile, flow):
    # A second-difference penalty suppresses isolated annotation noise.
    def field(key):
        return np.array([float(r[key]) for r in rows if r['toe_x']])
    hand = c['heading']
    q = (field('frame') - c['swingCenter']) / (c['cycle']*(1-flow[c['action']+'Duty'])) + .5
    if len(q) < 4 or min(q)<0 or max(q)>1 or (np.diff(q)<=0).any():
        raise ValueError('A monotone swing with visible distal pairs is required')
    dx = hand*(field('toe_x')-field('carpus_x'))
    dy = field('toe_y')-field('carpus_y')
    angle = np.unwrap(np.arctan2(dy,dx))
    span = profile['tail']['base'][2]-profile['neck']['origin'][2]-profile['nose']['center'][2]
    scale = span/(hand*(field('nose_x')-field('tail_x')))
    height = c['withersHeight']-(field('carpus_y')-field('withers_y'))*scale
    def curve(y):
        D = np.diff(np.eye(len(q)), n=2, axis=0)
        z = np.linalg.solve(np.eye(len(q))+c['regularizer']*D.T@D, y)
        x = np.linspace(0,1,c['sampleCount']+1)
        return np.round(PchipInterpolator(q,z)(np.clip(x,q[0],q[-1])),7).tolist()
    # The gaze itself is not periodic. Retain the average head carriage and
    # only the harmonic synchronous with footfalls. The two halves of a trot
    # swap sides. A head turn in the source must not repeat every stride.
    fields = lambda name: np.asarray([float(r[name]) for r in rows])
    phases = (fields('frame')-c['swingCenter'])/c['cycle']
    drop = (fields('nose_y')-fields('withers_y'))/(hand*(fields('nose_x')-fields('tail_x')))
    def basis(t):
        v=2*np.pi*c['headHarmonics']*t
        return np.column_stack([np.ones_like(t),np.cos(v),np.sin(v)])
    features=basis(phases)
    penalty=c['headPenalty']*np.diag([0,1,1])
    coefs=np.linalg.solve(features.T@features+penalty,features.T@drop)
    projected=basis(np.linspace(0,1,c['sampleCount']+1))@coefs
    neck=profile['neck']
    offset=neck['origin'][1]+profile['nose']['center'][1]-c['withers'][1]
    lever=neck['base'][2]-neck['origin'][2]
    sensitivity=c['neckShare']*lever-profile['nose']['center'][2]
    adjustment=c['dropGain']*(-projected*span-offset-c['idleDip']*lever)/sensitivity
    pitch=np.clip(adjustment,-c['maxPitch'],c['maxPitch']).round(7).tolist()
    controls = {k:c[k] for k in ('advance','enter','leave','clearance','floorPower','maxRotation','angleGain','liftGain','action')}
    return {**controls, 'pitch':pitch, 'neckShare':c['neckShare'], 'angle':curve(angle),'height':curve(height),
            'frames':[int(n) for n in field('frame')], 'source':c['source']}


def build():
    grid, data = configure('tracking','profiles','dynamics')
    fits = {}
    for key,c in data['tracking']['marks'].items():
        if not (c['fit'][1]<c['review'][0] <= c['review'][1]<c['check'][0]):
            raise ValueError('Overlapping segments')
        train = window(marks(key,c),c['fit'])
        profiles,flow=data['profiles'],data['dynamics']['flow']
        fits[key] = estimate(train,c,profiles[key],flow)
    return fits


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',default=ROOT/'config/transfer.json',type=Path)
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    fits=build()
    if args.verify:
        if read(args.output)!=fits:
            raise SystemExit('The installed curves differ from the training marks')
    else:
        args.output.write_bytes(encode(fits)+b'\n')
    print(args.output.name,file_hash(args.output))

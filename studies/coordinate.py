"""Build the accepted motion profiles from versioned fits and link their inputs."""
from argparse import ArgumentParser
from pathlib import Path
from tools.settings import ROOT, read, encode, file_hash
from .contour import build as rebuild


def build():
    raw=read(ROOT/'studies/path.json')
    if raw!=rebuild():
        raise ValueError('The periodic fit has changed')
    choices=[read(ROOT/'studies'/(name+'.json')) for name in ['tuning','refinement']]
    placement=read(ROOT/'studies/stride.json')
    for result in choices:
        if result['fit']!=raw['frames'] or raw['frames']!=placement['frames']:
            raise ValueError('Different fitting windows')
    best=min(choices,key=lambda row:row['score'])
    profile=raw['profile']
    sweep=read(ROOT/'studies/sweep.json')
    if sweep['frames']!=raw['frames'] or sweep['sha256']!=raw['sha256']:
        raise ValueError('The tail fit used a different interval')
    return {profile:{**raw,'sweep':sweep,'opening':read(ROOT/'config/extension.json')['opening'],'gain':best['gain'],'fore':placement['choice']['travel']['anchor'],
                     'action':read(ROOT/'config/tracking.json')['marks'][profile]['action']}}


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'config/coordination.json')
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    result=build()
    if args.verify:
        if read(args.output)!=result:
            raise ValueError('The installed coordination data differs')
    else:
        with args.output.open('xb') as f:
            f.write(encode(result)+b'\n')
    print(args.output.name,file_hash(args.output))

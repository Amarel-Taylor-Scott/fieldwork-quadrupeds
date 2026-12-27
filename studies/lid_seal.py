"""Save or verify the first blink's full response before measuring a later blink."""
import json
from .lids import settings, fraction
from tools.settings import ROOT, CFG, read, file_hash


def expected():
    cfg=settings()[0]
    path=CFG/cfg['model']
    model=read(path)['fox']
    n,d=cfg['source']['rate']
    digits=cfg['estimate']['digits']
    frames=max(end-start for start,end in cfg['review'])
    response={name:[round(fraction(i*d/n,model[name]),digits)
                    for i in range(frames+1)] for name in ('prior','clock')}
    return dict(source=cfg['source']['sha256'],model=file_hash(path),review=cfg['review'],
        cue='Last open sample before sustained closure. Use the same cue in both predictions.',
        scale='Median clear aperture on each side. Smooth interpolation if the view changes.',
        exclude=['repeat','obscured'],rate=[n,d],predicted=response,
        contourFrame=cfg['meridian']['comparison'])


def seal():
    path=ROOT/'studies/lid-seal.json'
    value=expected()
    if not path.exists():
        with path.open('x') as f:
            json.dump(value,f,indent=2,allow_nan=False)
            f.write('\n')
    if read(path)!=value:
        raise ValueError('A later measurement must keep the first response intact')
    print(path.name,file_hash(path))


if __name__=='__main__':
    seal()

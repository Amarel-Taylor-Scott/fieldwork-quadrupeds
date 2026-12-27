"""Validate a new local render by comparing the lossless PCM hashes and levels."""
import json
from pathlib import Path
import sys
import hashlib

def check(path):
    expected=json.loads(Path(__file__).with_name('checks.json').read_text())
    observed=json.loads((path/'checks.json').read_text())
    if set(expected)!=set(observed):
        raise ValueError('Track list differs')
    for name,reference in expected.items():
        file=path/name
        actual=observed[name]
        if hashlib.sha256(file.read_bytes()).hexdigest()!=actual['sha256']:
            raise ValueError(f'File changed after encoding {name}')
        if actual['frames']!=reference['frames'] or actual['peak_dBFS']>=0:
            raise ValueError(f'Frame count or peak check failed for {name}')
        if actual['seam_step_dBFS'] is not None and actual['seam_step_dBFS']>actual['largest_inside_step_dBFS']:
            raise ValueError(f'Seam exceeds every interior step on {name}')
        same=actual['sha256']==reference['sha256']
        if file.suffix=='.wav' and not same:
            raise ValueError(f'PCM differs from reference for {name}. Compare Python and NumPy versions.')
        print(name, 'identical' if same else 'encoder bytes differ, decoded checks passed')

if __name__=='__main__':
    check(Path(sys.argv[1]))

"""Rebuild the optional freestanding WebAssembly accelerator with Zig."""
import argparse
import os
from pathlib import Path
import subprocess
from .settings import ROOT, file_hash

EXPORTS = ['deformTime', 'normals', 'subdivide', 'pack', 'relax', 'straighten', 'shadow', '__heap_base']


def compile_kernel(compiler):
    target = ROOT/'assets'/'surface.wasm'
    args = [compiler,'c++','-target','wasm32-freestanding','-O3','-std=c++17',
            '-nostdlib','-ffreestanding','-fno-exceptions','-fno-rtti','-ffp-contract=off',
            '-Wl,--no-entry','-Wl,--export-memory','-Wl,--strip-all']
    args += ['-Wl,--export='+name for name in EXPORTS]
    args += ['native/surface.cpp','-o',str(target)]
    subprocess.run(args,cwd=ROOT,check=True)
    target.chmod(0o644)
    print(target.name,file_hash(target))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--zig', default=os.getenv('ZIG','zig'))
    compile_kernel(p.parse_args().zig)

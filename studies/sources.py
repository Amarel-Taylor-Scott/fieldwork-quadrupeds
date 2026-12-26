"""Fetch only the listed public training files, or verify an existing local copy."""
from argparse import ArgumentParser
from pathlib import Path
import hashlib
import os
import re
import shutil
import tempfile
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
from .ingest import inventory, locations, guard
from tools.settings import ROOT, DATA, read, configure, file_hash


def resources(kind,c):
    rows=inventory(kind)
    guard(rows)
    ids=set()
    metadata=read(ROOT/'config/observations.json')
    for row in rows:
        targets=locations(kind,row)
        if kind=='trajectory':
            remote=[(row['source'],row['size'])]
        else:
            base=c[kind]+metadata['revision']+'/'
            remote=[(base+row['video'],row['bytes']),(base+row['annotation'],None)]
        for (path,expected),(url,size) in zip(targets.items(),remote,strict=True):
            parts=urlsplit(url)
            if not url.startswith(c[kind]) or '..' in parts.path.split('/') or parts.query or parts.fragment:
                raise ValueError('Unexpected source for '+path.name)
            if path in ids or not re.fullmatch(r'[a-f0-9]{64}',expected) or not path.is_relative_to(DATA):
                raise ValueError('Duplicate destination, missing checksum or unsafe data directory')
            ids.add(path)
            yield path,expected,url,size


def obtain(item,c,fetch):
    path,expected,url,size=item
    if path.exists():
        if file_hash(path)!=expected:
            raise ValueError('Local copy differs. Preserving '+path.name)
        return 'verified'
    if not fetch:
        raise FileNotFoundError('Missing '+path.name+' (supply it locally or use --fetch)')
    limit=size or c['metadataLimit']
    path.parent.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(path.parent).free<limit+c['reserve']:
        raise OSError('Insufficient storage for '+path.name)
    h=hashlib.sha256()
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        target=Path(temp)/'download'
        with target.open('xb') as out, urlopen(Request(url,headers={'Accept-Encoding':'identity'}),timeout=c['timeout']) as response:
            if response.status!=200 or urlsplit(response.geturl()).scheme!='https':
                raise OSError('Unexpected response for '+path.name)
            while block:=response.read(c['chunk']):
                if out.tell()+len(block)>limit:
                    raise ValueError('Too many bytes for '+path.name)
                h.update(block)
                out.write(block)
            out.flush()
            os.fsync(out.fileno())
        if (size and target.stat().st_size!=size) or h.hexdigest()!=expected:
            raise ValueError('Checksum or size differs for '+path.name)
        os.link(target,path)
    return 'fetched'


def run(kind,fetch=False):
    c=configure('supervision')[1]['supervision']['fetch']
    stats={'verified':0,'fetched':0,'bytes':0}
    for item in resources(kind,c):
        stats[obtain(item,c,fetch)]+=1
        stats['bytes']+=item[0].stat().st_size
    return stats


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('kind',choices=['observation','trajectory'])
    parser.add_argument('--fetch',action='store_true',help='Download missing items using the public manifest')
    args=parser.parse_args()
    print(run(args.kind,args.fetch))

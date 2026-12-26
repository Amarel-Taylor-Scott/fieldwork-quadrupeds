"""Content-verified local bundles with append-only activation and restoration."""
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import tempfile

from tools.settings import DATA, checked_path, configure, digest, encode, file_hash, read
from tools.grid import GridLedger, NodeGrid


def create(path,payload):
    """Commit a single completed file without replacing another writer's work."""
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent) as f:
        f.write(payload)
        f.flush()
        os.fsync(f.fileno())
        os.link(f.name,path)


def fingerprint(folder):
    rows={}
    for p in sorted(folder.iterdir()):
        if not p.is_file() or p.is_symlink():
            raise ValueError('Only regular files may be archived')
        if p.name!='manifest.json':
            rows[p.name]=file_hash(p)
    return rows


class Registry:
    def __init__(self,base=DATA):
        config=configure('supervision')[1]['supervision']['registry']
        self.root=checked_path(base,config['folder'])
        self.steps=checked_path(base,config['history'])
        self.root.mkdir(parents=True,exist_ok=True)
        self.steps.mkdir(parents=True,exist_ok=True)

    def fetch(self,key):
        if not re.fullmatch('[a-f0-9]+',key) or len(key)!=len(digest(None)):
            raise ValueError('Use the full checkpoint identifier')
        folder=checked_path(self.root,key)
        rec=read(folder/'manifest.json')
        if digest(rec)!=key or fingerprint(folder)!=rec['files']:
            raise ValueError('Checkpoint contents disagree with the identifier')
        return folder,rec

    def keep(self,staging,record):
        result={**record,'files':fingerprint(staging)}
        key=digest(result)
        create(staging/'manifest.json',encode(result))
        target=self.root/key
        if not target.exists():
            try:
                staging.rename(target)
            except OSError:
                if not target.exists():
                    raise
        self.fetch(key)
        return key

    def history(self):
        events=[]
        previous=None
        for index,f in enumerate(sorted(self.steps.glob('*.json')),1):
            rec=read(f)
            code=digest(rec)
            if rec['previous']!=previous or f.name!=self.entry(index) or rec['ordinal']!=index:
                raise ValueError('The decision history is inconsistent')
            if rec['digest']!=digest({k:v for k,v in rec.items() if k!='digest'}):
                raise ValueError('Decision checksum failed')
            events.append(rec)
            previous=code
        return events

    def entry(self,index):
        digits=configure('supervision')[1]['supervision']['audit']['recordDigits']
        return str(index).zfill(digits)+'.json'

    def current(self):
        events=self.history()
        if not events:
            raise ValueError('No active checkpoint')
        return self.fetch(events[-1]['checkpoint'])

    def list(self):
        events=self.history()
        for path in sorted(self.root.iterdir()):
            if not path.is_dir() or len(path.name)!=len(digest(None)):
                continue
            _,rec=self.fetch(path.name)
            print(path.name,rec['ledger']['state'],rec['scores'])
        for event in events:
            print(event['ordinal'],event['at'],event['action'],event['checkpoint'])
        print('active',events[-1]['checkpoint'] if events else 'none')

    def activate(self,key,action):
        events=self.history()
        folder,rec=self.fetch(key)
        if not rec['passed'] or rec['ledger']['state']!='verified':
            raise ValueError('Cannot activate an unverified candidate')
        if action=='rollback':
            if not any(x['checkpoint']==key and x['action']=='accept' for x in events):
                raise ValueError('Only a previously accepted result can be restored')
        elif action=='accept':
            if events:
                _,prior=self.fetch(events[-1]['checkpoint'])
                if rec['evaluation']!=prior['evaluation']:
                    raise ValueError('Evaluation cohort changed. Start an independent registry.')
                old,new=prior['scores'],rec['scores']
                if new['validationF1']<old['validationF1'] or new['validationRMSE']>old['validationRMSE']:
                    raise ValueError('Validation regressed against the active checkpoint')
        else:
            raise ValueError('Unknown decision')
        if events and events[-1]['checkpoint']==key:
            return events[-1]
        grid=NodeGrid(read(folder/'grid.json'))
        ledger=GridLedger(grid)
        code=ledger.register(rec['ledger']['cell'],rec['ledger']['regime'])
        for step in rec['ledger']['history'][1:]:
            ledger.advance(code,step)
        result=ledger.advance(code,'promoted',rec['scores'])
        i=len(events)+1
        item=dict(ordinal=i,at=datetime.now(timezone.utc).isoformat(),action=action,
                  checkpoint=key,previous=digest(events[-1]) if events else None,
                  cell=result['cell_id'],states=result['history'])
        item['digest']=digest(item)
        create(self.steps/self.entry(i),encode(item))
        self.current()
        return item

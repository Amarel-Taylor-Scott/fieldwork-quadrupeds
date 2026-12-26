"""No footage, network access or numerical dependencies required."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from tools.grid import GridLedger
from tools.bundle import modules, PAGES, shell
from tools.marks import build as observations
from tools.settings import ROOT, CFG, read, file_hash, digest, configure, checked_path
from tools.site import public_path
from studies.store import Registry, create


class Distribution(unittest.TestCase):
    def test_mesh_receipts(self):
        grid,settings=configure('profiles','material')
        self.assertTrue(grid.cell_id(grid.cell()))
        receipts=read(ROOT/'assets/index.json')
        self.assertEqual(receipts.keys(),settings['profiles'].keys())
        for key,spec in settings['profiles'].items():
            self.assertEqual(receipts[key]['sha256'],file_hash(ROOT/'assets'/(key+'.mesh')))
            self.assertEqual(receipts[key]['source'],digest([spec,settings['material']]))
        receipt=read(ROOT/'assets/forms.json')
        self.assertEqual(receipt,dict(source=digest(configure('profiles','forms')[1]),
                                      sha256=file_hash(ROOT/'assets/forms.bin')))

    def test_marks_and_storyboard(self):
        self.assertEqual(observations(),read(ROOT/'assets/landmarks.json'))
        manifest=read(ROOT/'assets/storyboard/index.json')
        path=ROOT/'stories/a-small-return.json'
        self.assertEqual(file_hash(path),manifest['source'])
        self.assertEqual({r['id'] for r in read(path)['shots']},manifest['images'].keys())
        for name,identity in manifest['images'].items():
            self.assertEqual(identity,file_hash(ROOT/'assets/storyboard'/(name+'.webp')))

    def test_offline_entrypoints_are_resolved(self):
        scripts=modules()
        for name,(_,_,entry) in PAGES.items():
            html,styles=shell(name)
            self.assertTrue(styles.strip())
            self.assertEqual(html.count('@@BOOT@@'),1)
            self.assertIn('fieldwork/src/'+entry+'.mjs',scripts)
            self.assertNotIn('src="./src/',html)
        for path in scripts:
            self.assertTrue(path.startswith(('fieldwork/src/','fieldwork/vendor/')))

    def test_viewer_paths(self):
        self.assertEqual(public_path('/')[0],ROOT/'index.html')
        self.assertEqual(public_path('https://fieldwork.invalid/src/index.mjs?test')[1],'text/javascript')
        self.assertEqual(public_path('/assets/surface.wasm')[1],'application/wasm')
        for target in ['/.private/runs', '/.git/config','/tools/site.py','/src/../LICENSE',
                       '/assets/%2e%2e/config/acting.json','/assets//..%2f.private/model.npz',
                       '/studies/marks/fox.csv','/tools/frames.html']:
            with self.subTest(path=target),self.assertRaises(ValueError):
                public_path(target)

    def test_reference_identity_and_split(self):
        for records in [read(CFG/'trajectories.json'),read(CFG/'observations.json')['files']]:
            names=set()
            groups={}
            for r in records:
                key=r.get('sha256',r.get('video_hash'))
                self.assertEqual(len(bytes.fromhex(key)),hashlib.sha256().digest_size)
                self.assertNotIn(key,names)
                names.add(key)
                self.assertEqual(groups.setdefault(r.get('group',key),r['split']),r['split'])
        check=read(CFG/'footfalls.json')
        self.assertNotEqual(check['fit']['sha256'],check['check']['sha256'])


class Integrity(unittest.TestCase):
    def test_grid_and_ledger(self):
        grid,_=configure('supervision','selection','processing','replay','posture','audit')
        a=grid.cell()
        self.assertEqual(grid.cell_id(a),grid.cell_id(dict(reversed(a.items()))))
        ledger=GridLedger(grid)
        key=ledger.register(a,'motion review')
        with self.assertRaises(ValueError):
            ledger.advance(key,'promoted')
        with self.assertRaises(ValueError):
            ledger.register(a,'unrelated purpose')
        with self.assertRaises(ValueError):
            grid.bounds.validate_constraints({})
        self.assertFalse(grid.can_transition_behavior('idle','jump_land'))

    def test_preserve_source_and_reject_changed_archive(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            registry=Registry(root)
            with self.assertRaises(ValueError):
                registry.current()
            with self.assertRaises(ValueError):
                checked_path(root,'../reviews')
            base=root/'study'
            original=base/'source.json'
            source=(CFG/'posture.json').read_bytes()
            create(original,source)
            with self.assertRaises(FileExistsError):
                create(original,(CFG/'audit.json').read_bytes())
            self.assertEqual(original.read_bytes(),source)
            identity=registry.keep(base,{'passed':False})
            folder,_=registry.fetch(identity)
            with self.assertRaises(ValueError):
                registry.activate(identity,'accept')
            with self.assertRaises(ValueError):
                registry.fetch(identity[:-1])
            (folder/'source.json').write_bytes(source+b'\n')
            with self.assertRaises(ValueError):
                registry.fetch(identity)

    def test_verify_real_checkpoint_if_configured(self):
        import os
        if not os.environ.get('FIELDWORK_DATA'):
            self.skipTest('Optional real checkpoint requires FIELDWORK_DATA')
        root=Path(os.environ['FIELDWORK_DATA'])
        folder=configure('supervision')[1]['supervision']['registry']['history']
        if not (root/folder).is_dir() or not list((root/folder).glob('*.json')):
            self.skipTest('No prior decision')
        registry=Registry(root)
        active,record=registry.current()
        self.assertTrue(record['passed'])
        self.assertEqual(registry.history()[-1]['checkpoint'],active.name)
        self.assertEqual(record['ledger']['state'],'verified')

"""Ensure no late coordinates are needed to rebuild any image replay."""
import math
import unittest
from unittest.mock import patch
from tools.settings import ROOT, read, configure
from tools.marks import load
from studies import outline, patches
from studies.cadence import clocks, parameters


class TimingTests(unittest.TestCase):
    def test_source_split(self):
        spec,p,_,travel=parameters()
        fixed=clocks()
        self.assertEqual(len(fixed),spec['last']-spec['first']+1)
        for i,(a,b) in enumerate(fixed,start=spec['first']):
            self.assertAlmostEqual(a,1+(i-p['swingCenter'])/travel['cycle'])
            self.assertTrue(math.isfinite(b))
        front=load(spec['profile']+'.csv')
        early=[r for r in front if r['frame']<=spec['trainingThrough']]
        # Remove even the existing development observations from memory.
        # Replaying both estimates should give the same answer.
        for fn in (patches.controls,outline.controls):
            original=fn()
            with patch.object(patches,'load',return_value=early) as source:
                self.assertEqual(original,fn())
            self.assertTrue(all(k.args==(spec['profile']+'.csv',) for k in source.call_args_list))
            rows,driver=original[-2:]
            self.assertGreater(min(rows),spec['trainingThrough'])
            self.assertLessEqual(max(rows),spec['last'])
            self.assertTrue(all(0<q['weight']<=1 and all(math.isfinite(a) for a in q.values())
                                for q in rows.values()))
            self.assertEqual(driver['leg'],p['leg'])

    def test_local_consensus(self):
        spec,p,_,cycle,_,_,cfg,hand,_=outline.settings()
        result=read(ROOT/'studies'/cfg['result'])
        source={r['frame'] for r in hand}
        self.assertTrue(all(k['template'] in source for k in result['matches']))
        self.assertTrue(all(0<=k['gain']<=cfg['ray']['gain'] for k in result['matches']))
        phases,_,driver=outline.controls()
        # New timing is a correction to the original fixed pace. When all
        # image matches are rejected it must reduce to that pace.
        gate=1+(spec['trainingThrough']-p['swingCenter'])/cycle
        for q,(a,_) in zip(phases,clocks(),strict=True):
            self.assertEqual(a,outline.clock(a,cycle,{},cfg['vote'],gate))
            if a<=gate:
                self.assertEqual(q,a)
        clips={k['id']:k for k in read(ROOT/'assets/studies.json')['clips']}
        prior=clips[spec['review']['baseline']]
        rendered=clips[driver['clip']]
        n=spec['trainingThrough']-spec['first']+1
        self.assertEqual(prior['frames'][:n],rendered['frames'][:n])
        self.assertTrue(any('paw' in k for k in rendered['frames'][n:]))
        self.assertEqual([round(q,configure('replay')[1]['replay']['digits']) for q in phases],
                         [x['phase'] for x in rendered['frames']])

    def test_clock_rejects_discontinuity(self):
        _,cfg=configure('outline')
        v=cfg['outline']['vote']
        phases=[p for p,_ in clocks()]
        with self.assertRaises(ValueError):
            outline.clock(phases[-1],1,{},dict(v,stop=v['start']),phases[0])

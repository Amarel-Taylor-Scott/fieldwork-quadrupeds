"""Check the measured input, timing transfer and the frame schedule without a video."""
import copy
from fractions import Fraction
import unittest

from studies import attention,blinks,lids,lid_seal,orientation
from tools.closeups import arrange
from tools.settings import CFG,ROOT,read


class PortraitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recipe=read(CFG/'closeups.json')
        cls.data=read(CFG/'blinks.json')
        cls.cases=read(CFG/'audit.json')['browser']['portrait']

    def test_rebuild(self):
        self.assertEqual(lids.fit(),read(CFG/'lids.json'))
        self.assertEqual(lid_seal.expected(),read(ROOT/'studies/lid-seal.json'))
        self.assertEqual(blinks.learn(),self.data)
        self.assertEqual(sum(len(r['samples']) for r in self.data['events'].values()),
                         self.cases['rows']-self.cases['missing'])
        flow=read(ROOT/'studies/lid-flow.json')
        self.assertIsNone(flow['upper'])
        self.assertEqual(flow['samples'],0)
        self.assertTrue(self.data['corners']['measurements'])

    def test_nose(self):
        model,path=orientation.learn()
        self.assertEqual(model,read(path))
        for session in model['sessions'].values():
            keys={q[0] for q in session['keys']}
            check=session['check']
            self.assertFalse(keys.intersection(check['frames']))
            self.assertEqual(len(keys),session['fit']['count'])
            self.assertLess(check['motion']['mean'],check['endpoints']['mean'])

    def test_opposite_eye(self):
        cfg=attention.settings()[0]
        marks=attention.table(ROOT/'studies/marks'/cfg['marks'])
        result=attention.fit(marks)
        self.assertEqual(result,read(CFG/'attention.json'))
        self.assertFalse(result['windows']['shift']['independent'])
        longer=result['windows']['rest']
        self.assertTrue(longer['independent'])
        self.assertIn(self.cases['one'],longer['otherReflection'])
        self.assertEqual(longer['closed'],longer['otherReflection'])
        self.assertLess(result['check']['linear'],result['check']['constant'])
        self.assertTrue(set(result['check']['frames']).isdisjoint(q[0] for q in result['keys']))
        self.assertRaises(ValueError,attention.fit,marks[1:])

    def test_cadence(self):
        rows,rate=arrange(self.data,self.recipe)
        self.assertEqual(rate,Fraction(*self.data['rate']))
        expected=[]
        for shot in self.recipe['shots']:
            selected=[r for r in rows if r['id']==shot['id']]
            start=self.data['events'][shot['takes'][0]]['first']
            end=self.data['events'][shot['takes'][-1]]['last']
            self.assertEqual(len(selected),(end-start)*shot['scale']+1)
            self.assertEqual([r['f'] for r in selected],
                             [start+i/shot['scale'] for i in range(len(selected))])
            if shot['scale']==1:
                expected.extend((r['take'],r['f']) for r in selected)
        pairs,slow_rate=arrange(self.data,self.recipe,paired=True)
        self.assertEqual(slow_rate,rate)
        self.assertEqual(len(pairs),self.cases['rows'])
        self.assertEqual(expected,[(r['take'],r['f']) for r in pairs])
        proof,_=arrange(self.data,self.recipe,proof=True)
        self.assertEqual(len(proof),sum(len(s['proof']) for s in self.recipe['shots']))
        invalid=copy.deepcopy(self.recipe)
        invalid['shots'][0]['takes']=['turn','shift']
        self.assertRaises(ValueError,arrange,self.data,invalid)

    def test_public_and_private_outputs_are_separate(self):
        from tools.closeups import render
        from types import SimpleNamespace
        local=SimpleNamespace(proof=False,reference=ROOT/'missing.mp4',clean=False,output='../export.mp4')
        self.assertRaises(ValueError,render,local)
        local.proof=True
        self.assertRaises(ValueError,render,local)

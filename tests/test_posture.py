"""Check the evidence boundary for each camera correction without video files."""
import math
import unittest
from unittest.mock import patch
from studies import axis, coupling, lever
from tools.marks import load, build
from tools.settings import read, ROOT
from studies.cadence import parameters


class PostureTests(unittest.TestCase):
    def test_early_reconstruction(self):
        spec,_,_,_=parameters()
        records={row['id']:row for row in read(ROOT/'assets/studies.json')['clips']}
        base=records[axis.setup()[4]['baseline']]
        def strip(name):
            self.assertIn(name,(spec['profile']+'.csv','posterior.csv'))
            return [r for r in load(name) if r['frame']<=spec['trainingThrough']]
        def derived():
            first=axis.replay(base)
            second=coupling.replay(base)
            return [first,second,lever.replay(second)]
        reference=derived()
        with patch.object(axis,'load',side_effect=strip),patch('studies.patches.load',side_effect=strip):
            self.assertEqual(derived(),reference)
        for recording in reference:
            saved=records[recording['id']]
            self.assertEqual(len(saved['frames']),len(recording['frames']))
            self.assertEqual(saved['take'],base['take'])
            for f,row in enumerate(recording['frames'],spec['first']):
                if f<=spec['trainingThrough']:
                    self.assertNotIn('hind',row)
                elif 'hind' in row:
                    self.assertTrue(all(map(math.isfinite,row['hind'].values())))
        with self.assertRaises(ValueError):
            lever.replay(base)
        with self.assertRaises(ValueError):
            coupling.replay({**base,'start':base['start']+1})

    def test_study_edition_and_visible_points(self):
        spec,c,_,_=parameters()
        observed=build()
        entry=observed['sets'][spec['review']['baseline']]
        self.assertEqual(entry['sha256'],c['sha256'])
        edition,=entry['editions']
        self.assertNotEqual(edition['sha256'],entry['sha256'])
        numerator,denominator=edition['rate']
        self.assertAlmostEqual(numerator/denominator/edition['frames'],c['fps'],places=3)
        self.assertEqual(edition['size'],[edition['scale']*c[k] for k in ('width','height')])
        rows=entry['marks']
        for r in rows:
            self.assertEqual(r['toe_x'] is None,r['carpus_x'] is None)
            if r['end_x'] is not None:
                self.assertIsNotNone(r['hock_x'])
        self.assertTrue(any(r['end_x'] is None and r['hock_x'] is not None for r in rows))

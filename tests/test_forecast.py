"""Causal and numerical checks on the actual visible toe observations."""
import ast
from copy import deepcopy
from decimal import Decimal
from math import dist
from pathlib import Path
from statistics import mean
from unittest import TestCase
from unittest.mock import patch

from tools import forecast as study
from tools.settings import ROOT, digest, encode, read


class ForecastTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan, cls.take, _ = study.protocol()
        cls.path = ROOT / cls.plan['output']
        cls.report = read(cls.path)
        cls.early = study.load('early')
        cls.later = study.load('later')

    def test_early_only_selection_and_complete_replay(self):
        original = study.load
        def early_only(part):
            self.assertEqual(part, 'early')
            return original(part)
        with patch.object(study, 'load', side_effect=early_only):
            selection = study.select()
        self.assertEqual(selection, self.report['selection'])
        self.assertEqual(digest(selection), self.report['selectionSha256'])
        self.assertEqual(encode(study.review(selection)), self.path.read_bytes())

    def test_partition_is_disjoint_and_preserves_bursts(self):
        blocks = study.partition(self.early, self.plan, self.take)
        train, validation, _ = blocks
        self.assertLess(max(r['frame'] for r in train), min(r['frame'] for r in validation))
        self.assertLess(max(r['frame'] for r in self.early), min(r['frame'] for r in self.later))
        self.assertCountEqual(self.early, [r for part in blocks for r in part])
        for group in study.bursts(self.early, self.plan['maxSeparation']):
            self.assertEqual(sum(all(r in block for r in group) for block in blocks), 1)
        with self.assertRaises(ValueError):
            study.partition(self.early + self.later, self.plan, self.take)

    def test_prefix_alone_recovers_every_prediction(self):
        # Remove everything after the origin, including the target. Keep the
        # exact measurement history and require identical predictions.
        for h, choice in zip(self.report['horizons'], self.report['selection']['chosen'], strict=True):
            horizon = h['frames']
            xs = study.windows(self.early, self.plan, horizon)
            model = study.fit(xs, self.plan['features'][choice['packet']], choice['penalty'])
            for row in h['rows']:
                prefix = [r for r in self.later if r['frame'] <= row['origin']]
                last = next(o for o in study.origins(prefix, self.plan)
                            if o['origin'] == row['origin'] and o['leg'] == row['leg'])
                self.assertEqual([study.rounded(x,self.plan) for x in study.predict(model,last)], row['learned'])
                self.assertEqual(row['frame'] - row['origin'], horizon)
                self.assertEqual(row['age'], last['age'])

    def test_no_missing_points_are_filled_or_skipped(self):
        points = {(r['leg'],r['frame']):[r['x'],r['y']] for r in self.later}
        for h in self.report['horizons']:
            rows = h['rows']
            expected = {(j,t+h['frames']) for j,t in points
                        if (j,t-1) in points and (j,t+h['frames']) in points}
            self.assertEqual({(r['leg'],r['frame']) for r in rows}, expected)
            self.assertEqual(h['count'],len(expected))
            self.assertEqual(len(rows),len(expected))
            for r in rows:
                j,t = r['leg'],r['origin']
                for frame,field in [(t-1,'previous'),(t,'start'),(t,'hold'),(t+h['frames'],'actual')]:
                    self.assertEqual(r[field],points[j,frame])
                velocity = [v+h['frames']*(v-u) for u,v in zip(r['previous'],r['start'],strict=True)]
                self.assertEqual(velocity,r['velocity'])

    def test_controls_and_failures_remain_visible(self):
        for h in self.report['horizons']:
            self.assertEqual(set(h['maePx']),{'learned','hold','velocity','drift'})
            for name, recorded in h['maePx'].items():
                error = mean(dist(r[name],r['actual']) for r in h['rows'])
                self.assertAlmostEqual(error, recorded, delta=float(Decimal(len('xy')).scaleb(-self.plan['digits'])))
            for name, count in h['worseThan'].items():
                observed = sum(dist(r['learned'],r['actual']) > dist(r[name],r['actual']) for r in h['rows'])
                self.assertEqual(observed, count)
            self.assertEqual(sum(leg['count'] for leg in h['byLeg'] if leg),h['count'])

    def test_changed_choice_fails_before_review(self):
        altered = deepcopy(self.report['selection'])
        altered['chosen'].reverse()
        original = study.load
        with patch.object(study,'load',side_effect=original) as loader, self.assertRaises(ValueError):
            study.review(altered)
        self.assertTrue(all(call.args == ('early',) for call in loader.call_args_list))

    def test_validation_drives_choices(self):
        selection = self.report['selection']
        for choice in selection['chosen']:
            trials = [r for r in selection['ledger'] if r['cell']['frames'] == choice['frames']]
            self.assertEqual(choice['validationPx'],min(r['metrics']['validationPx'] for r in trials))
            self.assertEqual([r['cell_id'] for r in trials if r['state']=='verified'],[choice['cellId']])
            self.assertTrue(all(r['state'] in {'evaluated','verified'} for r in trials))

    def test_no_unlabelled_operational_thresholds(self):
        for node in ast.walk(ast.parse(Path(study.__file__).read_text())):
            if isinstance(node,ast.Constant) and type(node.value) in (int,float):
                self.assertIn(node.value,(0,1))

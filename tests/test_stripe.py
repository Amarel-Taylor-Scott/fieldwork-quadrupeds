import unittest
from tools.settings import ROOT, configure, read
from studies.stripe import combine, detect


class StripeTests(unittest.TestCase):
    def test_observations(self):
        cfg=configure('stripe')[1]['stripe']
        take=cfg['take']
        points=combine(cfg)
        self.assertEqual(len(points),len({p['frame'] for p in points}))
        self.assertTrue(all(take['first']<=p['frame']<=take['last'] for p in points))
        select=read(ROOT/'studies'/cfg['model']['result'])
        early=[p for p in points if p['frame']<=take['fitThrough']]
        self.assertEqual(len(early),select['fit']['count'])
        self.assertTrue(len(early)<len(points))
        self.assertTrue({p['event'] for p in early}.isdisjoint(p['event'] for p in points[len(early):]))

    def test_gaps(self):
        cfg=configure('stripe')[1]['stripe']
        take=cfg['take']
        obs=read(ROOT/'studies'/take['detected'])
        script={f:dict(gaps=[]) for f in range(take['first'],take['last']+1)}
        for r in obs['observations']:
            frame=r['frame']
            center=obs['camera'][frame-take['first']][0]
            script[frame]['gaps'].append(dict(dx=r['fore_x']-center))
        groups=detect(script,cfg['event'],take['heading'])
        self.assertEqual([r['frame'] for g in groups for r in g],[r['frame'] for r in obs['observations']])
        # Omitting one observation must not silently bridge the missing frame.
        g=min(groups,key=len)
        script[g[len(g)//2]['frame']]['gaps']=[]
        self.assertLess(len(detect(script,cfg['event'],take['heading'])),len(groups))

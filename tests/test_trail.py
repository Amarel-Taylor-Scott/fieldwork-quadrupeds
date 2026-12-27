"""Evidence boundaries for the snow study. No footage or model weights needed."""
import unittest
from unittest.mock import patch

from studies import bearing,flight,footsteps,pawtrack,trail
from tools.marks import load,build
from tools.settings import ROOT,configure,read


class TrailTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.take,cls.cfg,_=trail.settings()
        cls.end=cls.take['fitEnd']
        cls.replays=read(ROOT/'assets/studies.json')['clips']
        cls.output=footsteps.clips()

    def test_timeline(self):
        t=self.take
        comparison=build()
        c=comparison['sets'][self.cfg['drive']['original']]
        self.assertEqual(len(c['marks']),t['last']-t['first']+1)
        self.assertEqual(c['marks'][0]['frame'],t['first'])
        self.assertEqual(c['marks'][-1]['frame'],t['last'])
        self.assertEqual(c['pairs'][0]['pair'],1)
        self.assertEqual(len([q for q in c['pairs'] if q['interval']=='early']),self.cfg['paws']['fitPairs'])
        for pair in c['pairs']:
            self.assertGreaterEqual(min(pair['samples']),self.cfg['paws']['trackSamples'])
            self.assertLess(pair['windows'][0][1],pair['windows'][1][0])
        self.assertEqual(comparison,read(ROOT/'assets/landmarks.json'))
        digits=configure('replay')[1]['replay']['digits']
        saved={q['id']:q for q in self.replays}
        for clip in self.output:
            self.assertEqual(trail.rounded(clip,digits),saved[clip['id']])

    def test_later_marks_do_not_enter_earlier_fit(self):
        events=trail.events(self.take)
        for r in events:
            if r['probe']>self.end:
                del r['x'],r['y']
        # Timing, the camera path, image detections, scale and the tail
        # base remain inputs. Withhold the later foot, ear, muzzle height
        # and brush marks used to score the replay.
        regular=flight.marks
        def early(name,start,end):
            self.assertEqual(name,self.cfg['swing']['inputs'])
            self.assertLessEqual(end,self.end)
            return regular(name,start,end)
        config=self.cfg['profileFit']
        def reviewed(name):
            rows=load(name)
            if name in (config['brush'],config['controls']['ear']):
                return [r for r in rows if r['frame']<=self.end]
            if name==self.cfg['drive']['scaleLabels']:
                for r in rows:
                    r.pop('nose_y')
            return rows
        with patch.object(trail,'events',return_value=events),patch.object(flight,'marks',side_effect=early), \
             patch.object(bearing,'load',side_effect=reviewed),patch.object(footsteps,'load',side_effect=reviewed):
            self.assertEqual(flight.fit(),read(ROOT/'studies'/self.cfg['swing']['model']))
            self.assertEqual(bearing.solve(),read(ROOT/'studies'/config['result']))
            self.assertEqual(footsteps.clips(),self.output)

    def test_feeding_later_points_to_fit_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'Later observations'):
            footsteps.fit(trail.tracks(),footsteps.timing(self.take),trail.positions())
        c=self.cfg['profileFit']['controls']
        with self.assertRaisesRegex(ValueError,'earlier'):
            bearing.skull_fit(self.take,c,{},load(c['ear']))

    def test_leave_swing_out(self):
        t,c,_,samples,templates,_=pawtrack.source()
        self.assertLessEqual(max(r['next'] for r in templates),t['fitEnd'])
        for g in samples:
            votes=[r for r in templates if pawtrack.eligible(r,g,c)]
            distinct={(r['leg'],r['next']) for r in votes}
            self.assertNotIn((g['leg'],g['landing']),distinct)
            self.assertGreaterEqual(len(distinct),c['votes'])
            self.assertTrue(all(not r['previous']<g['frame']<r['next'] for r in votes))
        # No template pixels are serialized.
        sightings=read(ROOT/'studies'/c['output'])
        self.assertEqual(len(samples),len(sightings['rows']))
        self.assertTrue(all(set(r)=={'frame','leg','x','y','score','votes'} for r in sightings['rows']))

    def test_constrained_changes_preserve_contact_and_lift(self):
        c=self.cfg['pawTrack']['motion']
        a,b=self.output[-2:]
        t,_,groups=pawtrack.observations()
        for p,q in zip(a['frames'],b['frames'],strict=True):
            self.assertEqual(p['distance'],q['distance'])
            for r,s in zip(p['limbs'],q['limbs'],strict=True):
                self.assertEqual({**r,'offset':s['offset']},s)
                if r['down']:
                    self.assertEqual(r,s)
        for (j,start,end),rows in groups.items():
            def path(clip):
                return [r['distance']-r['limbs'][j]['offset'] for r in clip['frames'][start-t['first']:end-t['first']+1]]
            def peak(s):
                ext=[s[0],*s,s[-1]]
                return max(abs(z-2*y+x) for x,y,z in zip(ext,ext[1:],ext[2:]))
            src,dst=path(a),path(b)
            self.assertEqual(len(rows),len(dst)-2)
            self.assertLessEqual(peak(dst),peak(src)*c['acceleration']+c['error'])
            self.assertLessEqual(max(dst)-dst[-1],c['overshoot']+c['error'])
            self.assertTrue(all(y>=x-c['error'] for x,y in zip(dst,dst[1:-1])))
            hidden=[{**r,'score':0.} for r in rows]
            self.assertTrue(all(v==0 for v in pawtrack.curve(hidden,c)))

    def test_hidden_turn_is_left_unmarked(self):
        a,b=self.take['pause']
        matches=bearing.records()
        self.assertTrue(all(not m['muzzle'] for m in matches if a<=m['frame']<=b))
        markers=build()['sets']['bearing']['marks']
        self.assertTrue(all(m.get('ear_x') is None and m.get('nose_x') is None
                            for m in markers if a<=m['frame']<=b))

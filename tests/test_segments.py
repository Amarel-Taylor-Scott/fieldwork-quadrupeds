"""Frame partitioning and checkpoint boundaries need no browser or movie files."""
import gzip
import tempfile
import unittest
from pathlib import Path
from tools.segments import frames, partition, restore
from tools.render import interval
from tools.settings import ROOT, read


class SegmentTests(unittest.TestCase):
    def test_fractional_cut(self):
        title=read(ROOT/'stories/a-small-return.json')
        length=sum(s['duration'] for s in title['shots'])
        count=frames(length,30)
        self.assertEqual(count,1458)
        parts=partition(count,90)
        self.assertEqual(parts[-1],(1440,1458))
        self.assertEqual([k for start,end in parts for k in range(start,end)],list(range(count)))
        self.assertEqual(frames(.1+.2,30),9)
        self.assertEqual(frames(.301,30),10)
        self.assertEqual(frames(.01,30),1)
        for total,size in [(0,1),(1,0)]:
            with self.assertRaises(ValueError):
                partition(total,size)

    def test_seek(self):
        edit={'duration':2.7,'shots':[{'shot':{'id':'entrance'},'start':1.5,'end':2.7}]}
        self.assertEqual(interval(edit,'entrance',.5,3),(2,2.7))
        with self.assertRaises(ValueError):
            interval(edit,'entrance',3,None)

    def test_restore_limit(self):
        with tempfile.TemporaryDirectory() as folder:
            state=Path(folder)/'state.gz'
            sample=b'{"clock": 1}'
            state.write_bytes(gzip.compress(sample))
            self.assertEqual(restore(state,{'maxStateBytes':len(sample)}),{'clock':1})
            with self.assertRaises(ValueError):
                restore(state,{'maxStateBytes':len(sample)-1})

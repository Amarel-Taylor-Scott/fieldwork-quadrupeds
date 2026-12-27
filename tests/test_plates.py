"""Comparison caches store a checked frame number and an exact render identity."""
from pathlib import Path
from tempfile import TemporaryDirectory
import struct
import unittest
from tools.plates import checkpoint, saved, plan_key, render
from tools.screen import PNG_SIGNATURE
from tools.settings import read, ROOT


class PlateTests(unittest.TestCase):
    def test_frame_identity(self):
        cfg=read(ROOT/'config/plates.json')
        w,h=cfg['width'],cfg['height']
        # Only exercise the header and receipt checks here. Video decoding
        # is tested separately on a render, without checking in any footage.
        header=PNG_SIGNATURE+struct.pack('>I4sII',13,b'IHDR',w,h)
        job=plan_key('compare.html',None,'snow',cfg['repeats'])
        other=plan_key('compare.html',None,'snow',cfg['repeats']+1)
        self.assertNotEqual(job,other)
        f=cfg['snow']['chapters'][0]['frame']
        with TemporaryDirectory() as folder:
            cache=Path(folder)/str(f)
            image=checkpoint(cache,job,f,w,h,lambda path:path.write_bytes(header))
            self.assertEqual(checkpoint(cache,job,f,w,h,self.fail),image)
            for inputs in [(other,f,w,h),(job,f+1,w,h),(job,f,w,h+1),(job,f,w+1,h)]:
                with self.assertRaises(ValueError):
                    saved(cache,*inputs)
            image.write_bytes(header+b'changed')
            with self.assertRaises(ValueError):
                checkpoint(cache,job,f,w,h,self.fail)

    def test_interruption(self):
        def stop(_):
            raise OSError('Stopped before writing')
        with TemporaryDirectory() as folder:
            cache=Path(folder)/'frame'
            with self.assertRaisesRegex(OSError,'Stopped before'):
                checkpoint(cache,'job',0,1,1,stop)
            self.assertFalse(cache.exists())

    def test_recording_cannot_escape_through_work_directory(self):
        with TemporaryDirectory() as folder:
            p=Path(folder)
            with self.assertRaisesRegex(ValueError,'private study'):
                render(p/'local.mp4','walk',None,0,recording=p/'source.mp4',reel='snow',work=p)

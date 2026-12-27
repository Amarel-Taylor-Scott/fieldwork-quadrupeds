"""Offline checks. The integration test uses the actual neighboring movie files."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import rank

HERE = Path(__file__).resolve().parent


def reviews():
    return json.loads((HERE/"example-reviews.json").read_text())


def custom():
    row = reviews()["reviews"][0]
    row.update(id="custom-cam", left="Camera A.mp4", right="Camera B.webm")
    return {"version": 1, "reviews": [row]}


class ReviewTests(unittest.TestCase):
    def test_export_and_reverse(self):
        data = custom()
        self.assertEqual(rank.parse(data)[0][0]["toward"], "Camera A.mp4")
        data["reviews"][0].update(pull="right", push="left")
        self.assertEqual(rank.parse(data)[0][0]["toward"], "Camera B.webm")

    def test_neutral_and_absent(self):
        data = reviews()
        data["reviews"].pop(0)
        pairs, neutral = rank.parse(data)
        self.assertEqual([p["id"] for p in pairs], ["flat"])
        self.assertEqual(neutral, ["simple"])
        for rows in ([], [data["reviews"][1]]):
            with self.assertRaisesRegex(ValueError, "No directional"):
                rank.parse(dict(version=1, reviews=rows))

    def test_malformed_reviews(self):
        for edit in (dict(time=-1), dict(time=float("nan")), dict(time=True), dict(id="other"),
                     dict(reasons=["focus","focus"]), dict(reasons=["missing"]),
                     dict(push=None), dict(push="left"), dict(left="Camera B.webm")):
            data = custom()
            data["reviews"][0].update(edit)
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                rank.parse(data)
        missing = custom()
        del missing["reviews"][0]["pull"]
        duplicate = custom()
        duplicate["reviews"] *= 2
        swapped = reviews()
        swapped["reviews"][0]["right"] = "simple.mp4"
        for data in (missing, duplicate, swapped, dict(custom(), version=True)):
            with self.assertRaises(ValueError):
                rank.parse(data)

    def test_no_escape(self):
        for name in ("..", "", "../river.mp4", "/tmp/clip.mp4", r"..\clip.mp4",
                     "https://example.com/i.mp4", "file:clip.mp4", "a\x00.mp4",
                     "a\n.mp4", "directory／clip.mp4", "clip\u200b.mp4"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                rank.basename(name)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            (root/"escape.mp4").symlink_to(HERE.parent/"river.mp4")
            for name in ("escape.mp4", "foo.m3u8", "missing.mp4"):
                with self.assertRaises(ValueError):
                    rank.local(root, name)

    def test_zero_distance_and_scale(self):
        zero = {k:0. for group in rank.CFG["groups"].values() for k in group}
        single = dict(zero, step=1.)
        self.assertEqual(rank.distance(zero, zero), 0.)
        self.assertEqual(rank.distance(zero, single), rank.distance(single, zero))
        self.assertAlmostEqual(rank.distance(zero, single),
                               1/len(rank.CFG["groups"])/len(rank.CFG["groups"]["timing"]))

    def test_decoded_clips_and_reversal(self):
        data = reviews()
        candidates = ["flat.mp4", "river.mp4", "simple.mp4", "rigid.mp4"]
        run = rank.rank(data, HERE.parent, candidates)
        self.assertTrue(run["example"])
        self.assertEqual(set(run["clips"]), set(candidates))
        self.assertTrue(all(row["samples"] >= 3 for row in run["clips"].values()))
        self.assertEqual(run["ranking"][0]["clip"], "river.mp4")
        self.assertEqual(run["neutral"], ["simple"])
        # Reuse these real decoded frames to isolate the voting rules.
        def cached(path):
            return run["clips"][path.name]
        with patch.object(rank, "extract", side_effect=cached):
            for r in data["reviews"]:
                r["pull"], r["push"] = r["push"], r["pull"]
            rerank = rank.rank(data, HERE.parent, list(reversed(candidates)))
            self.assertEqual({r["clip"]:-r["margin"] for r in run["ranking"]},
                             {r["clip"]:r["margin"] for r in rerank["ranking"]})
            # A different loaded pair and a candidate with no directional review.
            r = data["reviews"][0]
            r.update(id="custom-two", left="flat.mp4", right="simple.mp4")
            data["reviews"] = [r]
            trial = rank.rank(data, HERE.parent, candidates)
            self.assertEqual(trial["pairs"][0]["toward"], "simple.mp4")
            self.assertGreater(next(v["margin"] for v in trial["ranking"] if v["clip"]=="simple.mp4"), 0)


if __name__ == "__main__":
    unittest.main()

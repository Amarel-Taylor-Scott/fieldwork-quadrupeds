# Compare a pose with a recording

Open [Compare](../compare.html) through the local server or use Compare in the single-file viewer. Pause, drag the time ruler and switch variants at the same frame. Choose a bone view to see why two similar-looking feet can have different wrist angles. The dots are marks from the recording. Blank readings mean the landmark was obscured or omitted. The CSV export keeps each frame, including missing measurements.

The comparison works without any videos. To add video to the page, select the exact file locally. The browser checks the SHA-256 in the study before using the file. Another encode of the same scene may have a different time origin or crop. The five-swing study accepts a second verified HD encode with a known mapping to the original frames. To use new footage follow [the footage guide](../.agents/skills/fieldwork-footage/SKILL.md) and define a new study.

See [Five swings](five-swings.md) for the extended trot, local image tracking, close-up cameras and a second fox recording on a road. The original shorter study is preserved below.

## A trotting fox

[Fox Trot, Dave Taylor Wildlife](https://www.youtube.com/watch?v=1kmIyU5S9kw&t=21s) provided the 640 × 360 side view. Frames are numbered from zero. This is a diagnostic case from one recording. The final interval has been viewed during development.

| Frames | Observations and use |
| --- | --- |
| 646–677 | Near wrist and toe when visible, head and withers. Fit the first curves. |
| 678–709 | Estimate timing, validate and revise travel, hind-leg motion, back pitch and tail carriage together with the first interval. |
| 710–740 | Compare the resulting movement with a later stride in the same take. Keep visible observations separate from inferred motion. |

**What changed on the later stride**  
Errors are means of absolute differences. Angular values describe projected segments and lines in the image. Distances are percentages of projected nose-to-tail-base length. A smaller number means closer agreement with a visible mark.

| Measurement | Earlier setting | Full stride | Visible pairs | Earlier setting used |
| --- | ---: | ---: | ---: | --- |
| Front wrist to toe, angle | 49.35° | 7.79° | 8 | Original |
| Front toe reach from withers | 4.40% | 7.26% | 8 | Original |
| Hind lever from hock, angle | 33.65° | 11.17° | 9 | Front only |
| Hock position along body | 5.56% | 3.21% | 16 | Front only |
| Back line, angle | 8.25° | 4.29° | 16 | Front only |
| Tail centerline height | 11.95% | 2.68% | 105 station readings | Earlier tail |

The front paw folds more convincingly, but its reach error grew. The old setting is useful for checking reach. A single side view hides depth and foreshortening. The tail estimate comes from a color mask and an authored root. Multiple stations in one frame are correlated. Five of the 105 readings are farther along the tail than the fitted region and use the extension of its curve.

- **Original** uses the authored cycle. **First stride** adds the early wrist and head curves on a 32-frame clock.
- **Timed trot** uses repeated appearance of the near limb to estimate a 30.70-frame interval. **Front only** adds an estimate of camera translation from the ground and a fitted 31.56-frame gait.
- **Full stride** uses a fitted hind lever, revised foot placement, axial pitch, swing and tail carriage. Turn off the film fit to examine its contribution. Timing, limb constraints and skin response also influence the result.

## Walking cats

[The first walk by mendy9000](https://www.youtube.com/watch?v=qHexBb35ens) has a repeated 49-frame cycle. Only one cycle counts. [A different cat by jeremie laflamme](https://www.youtube.com/watch?v=EOOBsHST0S4) takes a different step. [Kimi by Francis wyffels](https://www.youtube.com/watch?v=DHHwVsRH0Ss) provides a third timing example in slow motion.

The table uses mean 2D Euclidean toe error divided by projected nose-to-tail-base length. The viewer also reports the horizontal and vertical components separately. All rows compare the same near-side toes within a given clip.

| Clip and adjustment | Toe observations | Error |
| --- | ---: | ---: |
| First walk, authored | 49 | 10.10% |
| First walk, fitted | 49 | 3.33% |
| Second walk, authored | 20 | 9.02% |
| Second walk, first walk’s timing and shape transferred after hind alignment | 20 | 7.68% |
| Second walk, front contact timed by hand in this take | 20 | 3.83% |
| Second walk, timed from local patches in this take | 20 | 3.18% |

On transfer the hind error fell from 8.63% to 4.11%, while the front error grew from 9.49% to 12.05%. The front landing lag from the first walk was about 0.16 cycles. The second walk was closer to 0.30 by hand, or 0.35 from sustained changes in three selected image patches. The latter two rows use information from the second clip. Neither is an independent prediction. The third clip provides timing only. Do not infer the animal’s natural speed from slowed footage.

## Repeat the measurements

These first checks use the published measurements and generated meshes. The Node scripts evaluate the pose solver, so changing a joint affects the reported errors.

```sh
python3 -m tools.marks --verify
python3 -m studies.transfer --verify
python3 -m studies.contour --verify
python3 -m studies.sweep --verify
python3 -m studies.coordinate --verify
node tools/measure.mjs --detail
node tools/measure-pair.mjs --guide --detail
node tools/measure-sweep.mjs
node tools/measure-walk.mjs --detail
```

The optional source checks require matching files from the original contributors and the numerical dependencies. Use environment variables for your local paths. The scripts use image frames only.

```sh
python3 -m studies.align "$FOX_TROT" --verify
python3 -m studies.travel "$FOX_TROT" --verify
python3 -m studies.appendage "$FOX_TROT" --verify
python3 -m studies.period "$CAT_PROFILE" --check "$CAT_CROSSING"
python3 -m studies.landings "$CAT_CROSSING" "$CAT_SLOW" --verify
```

See `config/tracking.json`, `config/footfalls.json` and `config/landings.json` for identities, windows and camera settings. The marks in `studies/marks` are coordinates. `src/score.mjs` describes projection and missing values. The numerical searches live in `tools/fit-*.mjs`. Keep the fitting windows separate from the review window. Save results from a failed change alongside the accepted settings.

## What remains open

The other species use hand-shaped bodies and authored animation. The [dog forecast and fox activity experiments](training.md) use separate datasets and have different targets. A correct activity label cannot validate an individual joint. For an independent change to the rig, freeze a candidate, then check it on a new recording of a different animal. Report camera angle, visibility, scale, lead side and clip-level results, including regressions.

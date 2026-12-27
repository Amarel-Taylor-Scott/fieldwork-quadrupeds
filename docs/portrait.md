# Between Glances

[Try the eye at frame 511](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/portrait.html?take=turn&frame=511&view=eye) · [Watch both eyes at 2237](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/portrait.html?take=rest&frame=2237&view=match) · [Play the HD film](https://github.com/Amarel-Taylor-Scott/fieldwork-quadrupeds/releases/download/v4.3.0/Between-Glances.mp4)

During a fast turn the fox shuts both eyes. A moment later it folds one ear down. When the nearer eye closes again a bright point remains in the other eye. This small difference changed the rig. Each eye and each ear can now move separately.

In **One eye**, open **Lighting & detail** and switch **Independent lids and ears** off and on. Keep **Match** for both eyes. Then choose **Eye**, step through the closure with the arrow keys and change **Eye model** to inspect the earlier outline. Try **Hold head direction** to isolate the lids from the neck. The chart plots opening in source pixels. Select a point to stop there. **Copy link** saves the viewing choices and **Data CSV** exports the measurements and estimates.

## How long does the blink last?

The observations come from [Mr Fox Close Up by Fox Watching](https://www.youtube.com/watch?v=wSMb3VP65WA&t=17s). The [observation settings](../config/portrait.json) name the exact 1920 × 1080 edition and its SHA-256 digest. Frames start at zero and advance at 30000/1001 per second. The source video stays separate from the original renders. If you have that precise edition, **Source video** compares it locally in your browser.

The marks record both lid boundaries by hand at one column near the center of the pupil. The distance between them is the opening. Clear observations carry full weight during the fit. Soft marks carry 0.53. The reported mean absolute errors count each visible mark equally. Eight near repeats and one obscured frame contribute no error. A closed eye has a measured gap of zero. A missing observation has no gap value.

| Event | Frames | Marks including soft | Soft marks | Original | Head turn fit | Fit to this event |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [Turn](../studies/marks/lid-turn.csv) | 509–535 | 24 | 7 | 6.95 px | 1.79 px | 1.79 px |
| [Glance](../studies/marks/lid-shift.csv) | 2185–2220 | 33 | 8 | 1.72 px | 6.63 px | 1.30 px |
| [One eye](../studies/marks/lid-rest.csv) | 2221–2260 | 37 | 24 | 9.72 px | 5.47 px | 2.18 px |

The clock has three durations. The eye closes, stays shut and reopens. The curve uses smooth easing in both directions. The input includes a hand-chosen starting frame and the scale of the open eye. The scale interpolates between the median opening on clear frames before and after the action to accommodate changes in camera angle. The [timing study](../studies/blinks.py) also moves the starting frame one step each way. See `sensitivity` in [the results](../config/blinks.json).

The response from the turn was [saved](../studies/lid-seal.json) before measuring the other events in detail. A rough survey had already shown every twelfth frame of the later footage. The first fit is much too slow for the glance. It even loses to the original preset there. The last column uses each event’s own measurements. It describes reconstruction on one recording. The chart evaluates a scalar timing curve, so pixel errors in that table do not measure the final rendered silhouette.

## Which parts moved?

- **Lid shape.** Nine columns across the open eye at frame 511 set the contour. On the 14 interior heights at frame 535, the mean absolute vertical error dropped from 4.78 to 3.98 source pixels. The opening is sampled with respect to the line between the corners. The [earlier outline](../src/palpebral.mjs) remains selectable.
- **Closure line.** Tracking the surrounding fur with optical flow produced [zero usable travel estimates](../studies/lid-flow.json) under the consistency checks. Only four frames of a partial closure, 517–520, supported a corner-relative estimate. The upper edge accounts for about 41% of the travel in those marks. That fraction guides the artistic seam. It is a weak estimate for other angles and animals.
- **Other eye.** During frames 2202–2203 the measured gap is zero and no matching highlight survives on the far side. During frames 2235–2240 the gap is also zero, yet a highlight survives in all six frames. The [other-eye test](../studies/attention.py) motivates a separate closure. A missing glint alone cannot prove that an eye shut.
- **Ear.** A color mask follows how much of the right ear is visible in a fixed crop across 76 consecutive frames. On 35 intervening checks the mean absolute error in normalized exposure was 0.357 for a constant and 0.013 for interpolation. The crop and thresholds were tuned to this shot. The 1.28 radian fold limit is an animation choice. The footage does not directly measure rotation.
- **Head.** The [camera fit](../studies/orientation.py) uses the screen displacement from one eye to the nose. It assumes a pinhole camera, fixed eye distance and no added roll. The later nose landmark estimates the center from a tracked reflection with an offset of −21 px horizontally and +4 px vertically. The [camera settings](../config/orientation-study.json) record both lenses. Several 3D motions could produce a similar view.

| Head sequence | Positions used for fitting | Intervening positions | Interpolate the endpoints | Follow the fitted motion |
| --- | ---: | ---: | ---: | ---: |
| Turn | 10 | 9 | 25.00 px | 6.68 px |
| Glance and one eye | 36 | 34 | 62.16 px | 2.43 px |

The head table reports mean Euclidean distance between projected and observed nose offsets. The [projection check](../tools/audit-angles.mjs) uses the posed rig. These are interpolation checks within the same recording. They do not establish absolute depth, eye direction or performance in a new scene.

## Build the shot

[The socket](../src/socket.mjs) carries both margins from the globe to points on the moving face. [Short fibers](../src/fringe.mjs) grow from the margins and both corners. The [eye material](../src/cornea.mjs) uses a filtered view of the scene and an authored highlight. The [lip surface](../src/labial.mjs) now follows the jaw in a continuous path around the muzzle. Earlier code shadowed the edge buffer with a scalar, leaving the visible lip without its intended positions. Fixing that also exposed folds on smaller animals. Inspect a side view and the underside with and without fur.

[The shot list](../config/closeups.json) specifies six shots. The first four run at quarter speed. The split view shows two eyes at the same instant. The last two run at recorded speed. Gaze lead, illumination, lens moves, coat and environment are authored. The optional local face rays estimate nearby occlusion. This is a rasterized Three.js scene.

From a clean checkout, check the measurements using only Python’s standard library.

```sh
python3 -S -m studies.lids --verify
python3 -S -m studies.blinks --verify
python3 -S -m studies.attention
python3 -S -m studies.orientation verify
```

For renders use the [optional environment](../CONTRIBUTING.md). Choose unused output names. The first command writes 19 proof images. The second renders a silent 1920 × 1080 MP4 with 771 frames over 25.726 seconds. Add `--clean` to omit titles and fades. Set `FIELDWORK_GL=software` for CPU graphics.

```sh
python3 -m tools.closeups dist/glance-stills --proof
python3 -m tools.closeups dist/Between-Glances.mp4
```

To revisit the image masks, set `film` to the path of the exact marked video. These commands verify the source and the measurements before making a private side-by-side comparison. The comparison repeats each of 103 source frames four times with the corresponding render. It includes all nine frames excluded from scoring.

```sh
python3 -m studies.lid_flow "$film" studies/lid-flow.json
python3 -m studies.attention --video "$film"
python3 -m studies.nasal_motion "$film"
python3 -m tools.closeups Glance-reference.mp4 --reference "$film"
```

The comparison belongs in the `comparisons` folder under `FIELDWORK_DATA`. Keep it outside the public package. See [checks and limits](checks.md) for the geometry and browser tests.

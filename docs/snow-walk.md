# Following prints

[Watch the walk](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/?clip=sighted&camera=side&stage=snow) · [Compare the returning head](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/compare.html?take=walk&variant=sighted&axis=headSlope&lens=follow&frame=83) · [Study the forepaw](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/compare.html?take=flight&variant=sighted&axis=trailOtherFore&frame=115&lens=follow&view=skin) · [Inspect the prints](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/compare.html?take=trail&variant=trace&frame=109&axis=trailHind)

A fox walks across snow, stops and turns its head. Which foot did the dark shape by the belly belong to? When the next hind foot comes down, how close does it get to the spot the forefoot just left? The answers change where a paw belongs during the swing and how far the shoulder has to lift.

This study uses [Direct Register · Fox Walking by Suan's Wildlife Videos](https://www.youtube.com/watch?v=59fRhY0DneQ). The local recording is 1280 × 720 at 30 frames per second. All frame numbers start at zero. We used the first uninterrupted walk from frame 2 through 148, a total of 147 samples. The repeated opening and the later replay are excluded. No video, still, image patch or soundtrack from the recording is distributed here.

**This is a reconstruction of one view.** All seven motion variants use information from this shot. The camera and body paths, interval boundaries and body-scale readings include later frames. Some points are hidden by the other legs or lost in blur. A and B distinguish alternating feet. The depth ordering, left and right assignment and turns in depth are estimates. Errors below are mean absolute differences in the original image, stated separately in pixels or degrees. Adjacent samples are related.

## Where the paws land

The camera moves several body lengths. [The tracker](../studies/trail.py) uses background features outside the coat, measures the pan and also estimates it from points nearer the ground. A [hand-checked table](../studies/marks/snow-events.csv) gives 31 visible contact windows and a dark-toe seed for each. The point detector retained 283 readings. Twelve pairs had four or more usable readings on both feet. The comparison includes the same samples on both sides.

Four early pairs end by frame 56. Three more cover the approach to the stop, the turn and departure. Five later pairs begin at or after frame 93. The early median forward displacement of a hind print from the previous foreprint on that side was 5.40 pixels after pan correction. On the five later pairs the median absolute separation was 3.97 pixels, or 4.28 with the lower camera estimate. A single camera cannot establish the distance between prints across the trail.

| Later interval | Readings | Timed steps | Paired steps | Front print |
| --- | ---: | ---: | ---: | ---: |
| Forepaw position | 46 | 8.35 px | 7.39 px | 2.30 px |
| Hind paw position | 36 | 9.49 px | 6.11 px | 3.24 px |
| Both sets of horizontal readings | 82 | 8.85 px | 6.82 px | 2.71 px |
| Error in the gap between prints | 5 pairs | 11.12 px | 2.72 px | 2.72 px |

*Timed steps* places each foot independently from the body path and contact times. *Paired steps* uses the early spacing to relate each rear step to a forestep. *Front print* also looks for a forepaw in the first part of its stance to estimate the site of the later hind landing. Its forepaw score uses closely related image evidence on both sides. The timing and the labels share a recording. The print-spacing rule alone made the stop and restart worse, rising from 6.16 to 7.89 pixels over 83 readings. Adding the forepaw observation reduced that error to 3.29 pixels.

In **Fox · Snow tracks**, select a print to move the cursor, compare the timing and download the CSV. The chart can show contacts excluded from the five-pair summary. A missing mark is a gap.

## When the toes leave

A paw can disappear behind another leg before it leaves the ground. Treating the last visible dot as the instant of release moved the model too early.

1. We marked 59 positions in five early fore and five early hind swings. [Swing fit](../studies/flight.py) fits a monotone horizontal trajectory and an asymmetric lift separately for fore and hind paws. Each swing has equal influence. We saved the [fingerprints of four variants](../studies/snow-freeze.json) before making 77 additional readings across twelve later swings.
2. After examining the later errors, [Toe release](../studies/footsteps.py) works backward from a landing using the earlier median swing speed, duration and reach. In five long gaps it delays departure by one to four frames. A further support check keeps a hind foot loaded through one handover.
3. [Moving paws](../studies/pawtrack.py) uses grayscale patches from the early examples. One swing can contribute only one vote at each candidate point. The query swing is left out. The strongest two example votes, timing and distance from the proposed trajectory give 158 candidate sightings across 23 short swings. A robust curve adjusts horizontal travel between endpoints. It keeps the original lift and planted sites. The slow stop and incomplete swings retain their earlier paths.

| Later swing interval | Readings | Plain swing | Swing fit | Toe release | Moving paws |
| --- | ---: | ---: | ---: | ---: | ---: |
| Front, horizontal | 36 | 13.58 px | 11.78 px | 8.52 px | 5.07 px |
| Hind, horizontal | 41 | 32.01 px | 21.97 px | 8.45 px | 3.76 px |
| Front, height | 36 | 3.21 px | 3.16 px | 2.54 px | 2.54 px |
| Hind, height | 41 | 4.24 px | 2.68 px | 1.78 px | 1.78 px |

The later points are retained at their original times, including readings that now lie in an extended stance. Of 77 horizontal readings, 67 moved closer to the marks and 10 moved farther compared with *Plain swing*. Three individual front swings had higher mean height error. The later marks were used to judge revisions after the first four variants were saved. A rerun with those coordinates withheld tests the inputs, while a new recording is needed to test transfer.

## What changes above the feet

The head disappears as the fox turns. The [head tracker](../studies/bearing.py) leaves the missing muzzle readings blank. It uses shorter projected reach after the muzzle reappears to guide a return from the turn. Early readings set the ear-base to nose angle, and two brush sections follow the visible tail base. The eyelids, gaze and ears are animated. This view cannot resolve the eye itself.

| Later body measurement | Samples | Timed steps | Moving paws |
| --- | ---: | ---: | ---: |
| Ear base to nose angle | 11 | 19.28° | 4.69° |
| Slope of the coat along the back | 54 | 3.40° | 1.81° |
| Trunk height above the estimated ground | 19 | 5.70 px | 1.68 px |
| Nose height relative to tail base | 19 | 6.50 px | 3.52 px |
| Brush center 36 pixels behind the root | 19 | 7.69 px | 3.40 px |
| Brush center 60 pixels behind the root | 19 | 16.14 px | 4.68 px |

The upper coat helps drive the back, so its slope is a fit check. The nose and tail-base readings help establish the camera scale. The 22 ear labels and 50 brush samples are approximate. On the four visible ear-to-nose readings during the return, the mean error went from 32.05° to 9.27°. The tracker deliberately skips a run of missing nose observations during the turn.

## Where the geometry failed

Keeping a toe planted can still put the heel through the front leg. An intermediate take had no loaded foot at 41.25, 41.5 and 41.75. Across 585 samples at 120 Hz the earlier release model had a leg crossing at 70 sample times. The corrected walk separates the paths in depth and rotates the plane of flexion about the line between the shoulder and wrist, or hip and hock.

A second test exposed a folded forelimb crossing itself even when skin normals faced outward. The revised wrist folds as the digits point back, then opens as the paw reaches forward. The shoulder can rise and the inner elbow yields to the forearm. The fat and superficial muscle surfaces use the deformation of each triangle to reduce depth locally. The [pressure test](../tests/trail.test.mjs) reproduces the inner fold with that last constraint disabled.

In the [120 Hz replay](limbs-4.2.json), the refined leg check covered 31,119 selected triangles per surface at 585 sample times. It found zero crossings on the envelope, skin, outer fat or superficial muscle, and a loaded foot at every sample. The separate orientation test examined 289,224,000 triangle observations across both mesh resolutions, four surfaces and the same 585 poses. It recorded zero reversed faces. The [per-swing results](snow-4.2.json) include all three phases of the walk and the failures of earlier variants.

[Triangle tests](../tools/crossings.mjs) compare nonadjacent faces within and between legs. All three corners must have their strongest attachment on that leg. Tests stop at the first witness per limb pair and surface at each time. Mixed torso boundaries, contact between different tissue surfaces and times between samples remain outside this test. [Layer checks](../tools/audit-layers.mjs) separately test orientation and the order of matching points along the transported normal. All thickness, stiffness and load parameters are animation controls.

## Repeat a comparison

The public measurements are sufficient for these commands. Run them at the project root.

```sh
python3 -m studies.trail
python3 -m studies.flight --verify
python3 -m studies.bearing --verify
node tools/freeze-trail.mjs
node tools/audit-trail.mjs
node tools/audit-passage.mjs sighted '{"steps":2,"detail":true,"proximal":true,"within":true,"sections":true}'
node tools/audit-passage.mjs sighted '{"staticPose":true,"proximal":true,"within":true,"sections":true}'
node tools/audit-layers.mjs sighted '{"steps":2}'
```

For the denser geometric report, change both occurrences of `"steps":2` to `"steps":4`. Each subdivision rule still runs once per posed mesh.

The optional capture needs the browser and encoder described in [the film guide](film.md). The comparison holds each source frame for four output frames. At 30 fps, 588 output frames last 19.6 seconds. Use a fresh destination. The work directory can be reused after interruption. Each cached image is matched to its settings, inputs, number, dimensions and hash.

```sh
python3 -m tools.plates dist/Following-Prints.mp4 --snow --work dist/frames
```

For a local reference, use the exact recording identified by [the shot settings](../config/trail.json). A differently encoded file will fail the identity check. Keep it outside the shared tree. The measurement commands need the numerical dependencies in [requirements.txt](../requirements.txt). Set `FIELDWORK_DATA` to a private location and `VIDEO` to the local file before running the following.

```sh
python3 -m studies.trail "$VIDEO" --verify
python3 -m studies.bearing --video "$VIDEO" --verify
python3 -m studies.pawtrack "$VIDEO" --verify
python3 -m tools.plates "$FIELDWORK_DATA/comparisons/Following-Prints.mp4" --snow --recording "$VIDEO" --work "$FIELDWORK_DATA/frames"
```

To extend the experiment, pick an unseen walk, save its identity, write down the calibration and scoring intervals, and freeze the model before inspecting the later marks. Retain the misses and report how many feet are actually visible.

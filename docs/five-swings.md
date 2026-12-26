# Five swings of a fox's forepaw

[Open frame 776](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/compare.html?take=posture&axis=rearAngle&lens=follow&frame=776). The lower hind leg makes a 52.13° angle from vertical in the side view. The first pose gives 35.76°. In the second, the foot folds up under the body and the angle reaches 50.82°. A white ring shows a mark from the recording placed at the body scale of that model.

[![Two views of a swinging hind leg with corresponding marks, a graph and errors](../media/stride-detail.webp)](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/compare.html?take=posture&axis=rearAngle&lens=follow&frame=776)

Try **Earlier mark**, then **Later mark**. Frames between marks still animate. The observed value is blank when a landmark is missing. **Frame link** opens an exact view including the model, frame, layer, lens, metric, overlay and playback speed. **Save measurements** exports rows from both models and the available marks. No video is required. The link contains no attached recording.

## What improved

The question was whether a rear paw could turn under the hock without dragging a planted foot. Tracking just the position of the hock made the angle worse. A separate measurement of the dark lower leg helped.

1. A line along the back and a measurement from the shoulder to the muzzle drive bounded rotations of the spine, neck and head. All three axes contribute to the same two image measurements. The solution penalizes large corrections and smooths changes between frames.
2. Follow the tail base and the hock with local image patches. Limit the muzzle search to the upper silhouette so a raised foot cannot become the nose. Allow a small vertical change of the torso. Use a planted pad as a pivot. Release translation during the swing.
3. Measure contrast between the lower leg and the image on either side. Search directions around the existing bend. An angular filter transfers a limited rotation to the rig and reduces the correction where the contrast is weak.

These are comparisons on the last two swings of [Fox Trot by Dave Taylor Wildlife](https://www.youtube.com/watch?v=1kmIyU5S9kw&t=21s). Lower mean absolute error is better. Distances are percentages of the projected nose-to-tail-base span. For example, a muzzle error of 1% means one hundredth of that span. All angles are side projections.

| Quantity | Visible frames | Paw only | Head and spine | Hock position | Whole stride |
| --- | ---: | ---: | ---: | ---: | ---: |
| Muzzle drop | 32 | 9.64% | 1.69% | 1.00% | 1.00% |
| Back tilt | 32 | 9.04° | 1.14° | 1.16° | 1.16° |
| Hock travel | 24 | 4.67% | 4.58% | 3.74% | 4.13% |
| Hock drop | 24 | 2.48% | 2.73% | 1.39% | 1.49% |
| Hock to foot | 16 | 9.32° | 9.32° | 13.59° | 3.94° |
| Wrist to toe | 13 | 7.37° | 7.37° | 7.37° | 7.37° |
| Forward reach | 13 | 3.16% | 2.89% | 2.76% | 2.76% |
| Wrist drop | 13 | 2.13% | 3.11% | 2.01% | 2.01% |

The final hind angle was closer on 13 of the 16 visible frames and farther on three. Both hock position errors got slightly worse compared with the position-only variant. The wrist angle barely changed. The first torso correction also made wrist drop worse. Keep all four versions for comparison.

## Which observations informed the design

Frame zero is the first frame of the 640 × 360 copy at 30000/1001 frames per second. Its 1920 × 1080 companion has double that rate. A search across seven offsets for each of 159 paired frames found 119 closest at twice the frame index and 40 one HD frame earlier. The neighboring HD frames are often near duplicates. The viewer samples the even HD indices. The two encodes count as one recording.

- Frames 646–709 supplied calibration, including 32 paired body marks. The visible wrist and toe gave eight template pairs.
- Frames 710–740 supplied the next eight visible wrist and toe pairs for selecting a tracker from 144 settings. The experiment used the HD image during reconstruction.
- Frames 742–804 were marked every other frame. A [stored signature](../studies/clock-freeze.json) fixes the earlier pace, image timing and tracked-paw estimates on the full sequence before these new forepaw labels. A [separate signature](../studies/axis-freeze.json) fixes the first torso experiment before the new rear labels. The video and earlier comparisons were already familiar.
- The toe outline, muzzle restriction, hock location and directional fits were developed after reviewing later results. The location search evaluated 108 settings on 16 earlier examples. The direction search evaluated 216 settings on nine earlier bends that also helped form the original periodic curve. These comparisons measure reconstruction on this shot. They cannot establish how accurately the method predicts a fresh animal.

### Why timing alone was insufficient

[Inspect the wrist](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/compare.html?take=cadence&axis=frontAngle&lens=follow&frame=754). A repeated silhouette search located the next four cycles about 29.93, 59.58, 92.16 and 125.27 frames after the first. A timing correction based on the silhouette improved some readings early and lost accuracy later. The exploratory toe method uses nearby patch matches to vote on timing, then tests 85 directions to find a continuous dark edge toward the toes.

| Last 13 visible wrist and toe pairs | Angle | Reach | Wrist drop |
| --- | ---: | ---: | ---: |
| Fixed pace | 17.76° | 4.83% | 3.48% |
| Image timing | 23.87° | 6.38% | 4.17% |
| Tracked paw | 15.57° | 5.43% | 2.60% |
| Toe edge | 7.37° | 3.16% | 2.13% |

The best-looking row benefited from inspecting these swings. The earlier tracked paw already improved the angle while making reach worse. Comparing those two measures separately prevented a partial improvement from being mistaken for a better pose everywhere.

## A different recording

[Open the road study](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/compare.html?take=stripe&lens=follow&frame=94) from [Fox trotting along the side of our road by MrZedblade](https://www.youtube.com/watch?v=Tu62m7c-sjE&t=1s). A dark paw interrupts a painted stripe. The moving camera rolls. Projecting the body and paw onto the stripe changes the later readings by an average of 5.96% of body length relative to using the horizontal axis of the image.

In frames 40–121 the detector produced 36 observations across seven crossings. Its horizontal gap center differed from a manual reading by 0.94 pixels on average and at most 2.5 pixels. The gap is a proxy for the paw center. The stripe reveals little about pressure or touchdown.

We used the first three crossings through frame 75, with 17 visible readings, to estimate a 12.5-frame cycle and compare 45 stride and placement choices. Both models have that local pace of 2.4 cycles per second. The transfer keeps the previous stride length. The local fit changes its length and placement. Across 19 readings in the later four crossings, error fell from 7.02% to 4.62% of body length. Using the hand-picked horizontal positions gave 7.11% and 4.92%. Three later crossings improved. The last went from 6.86% to 6.91%. Only the along-stripe distance is measured. This tests local adaptation on a separate take, with calibration on that take.

## Reproduce the measurements

Use Node.js 22 and Python 3.11 or newer at the repository root. The [saved results](stride-4.1.json) keep the full precision and denominators. Append `--detail` to the measurement commands for frame data.

```sh
python3 -m tools.marks --verify
python3 -m studies.replay --verify --output assets/studies.json
node tools/freeze-cadence.mjs
node tools/freeze-cadence.mjs --axis
node tools/fit-stripe.mjs --verify
node tools/fit-axis.mjs --verify
node tools/fit-axis.mjs --coupled --verify
node tools/measure-stripe.mjs
node tools/measure-cadence.mjs
node tools/measure-axis.mjs --clip posture
node tools/measure-axis.mjs --clip coupled
node tools/measure-axis.mjs --clip lever
npm run audit:projection
```

### Optional local images

For the following checks, set `FOX_SMALL`, `FOX_HD` and `ROAD` to exact local copies. The scripts compare their hashes with the configuration. Use the numerical and browser dependencies in [Contributing](../CONTRIBUTING.md). For the private export set `FIELDWORK_DATA` to a private data directory. Each output needs a new filename.

```sh
python3 -m studies.cadence "$FOX_SMALL" "$FOX_HD" --verify
python3 -m studies.patches "$FOX_SMALL" "$FOX_HD" --verify
python3 -m studies.outline "$FOX_SMALL" "$FOX_HD" --verify
python3 -m studies.axis "$FOX_SMALL" --verify
python3 -m studies.coupling "$FOX_SMALL" --verify
python3 -m studies.lever "$FOX_SMALL" --verify
python3 -m studies.stripe "$ROAD" --verify
python3 -m tools.plates dist/Five-swings.mp4 --reel
python3 -m tools.plates dist/hock.png --take posture --lens follow --quantity rearAngle --still 776
python3 -m tools.plates "$FIELDWORK_DATA/local-review.mp4" --reel --recording "$FOX_HD"
```

The public reel uses only rendered poses, charts and visible measurements. Each of its 159 source times occupies four frames at 30 fps. The [shot list](../config/plates.json) sets the metric, camera, layer and overlay for every cut. The optional local view adds a third panel. The two rig panels share one fixed magnification for each detail. The source uses its own scale. Between sparse marks the camera path interpolates while measurements stay blank.

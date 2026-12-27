# What the checks can show

A useful regression includes a saved time, a quantity and its units. The checks below exercise the public examples. Use the [motion comparisons](motion.md) and [training results](training.md) for measurements against real recordings.

## Run them locally

```sh
npm test
python3 -m tools.review --out dist/reviews
```

The second command runs the eighteen numerical reviews in [the review list](../config/review.json). Each writes a checked result in a directory keyed to the source. An unchanged run reuses completed results. Choose a new output folder to repeat everything from scratch. Assets, code or configuration changes produce a new key. The review has no timer, network service or background worker. Unit tests, optional browser tests and studies with recordings are separate commands.

| Question | Command for one review | What to inspect |
| --- | --- | --- |
| Do segments stay connected through a cycle? | `npm run audit:motion` | Joint distance, reachable contacts, pitch range, support slip, skin orientation and stretch |
| Does an inner surface turn inside out? | `npm run audit:tissue` | Signed areas of skin, fat and superficial muscle, and the order of corresponding points along the transported normal |
| Do samples agree across implementations? | `npm run audit:runtime` | Numerical buffers in JavaScript and WebAssembly, plus memory growth after warm-up |
| Does frame spacing change the skin? | `npm run audit:clock` | Difference from the same model at 120 Hz on one fox trot |
| Do the eyes and lips stay attached? | `npm run audit:face` | Open and closed lids, jaw hinge, whisker roots, lip and nasal chart |
| Does the muzzle stay attached at base resolution? | `node tools/audit-face.mjs` | The front seam, painted vertices, orientation and displacement of the lip edges at both resolutions when paired with the refined check |
| Does either lid slip? | `node tools/audit-eyes.mjs '{"steps":4}'` | Full closure, asymmetric closure, lid heights, corner attachments and hair roots on the fox |
| Does the moving nose agree with the camera fit? | `npm run audit:angles` | Screen displacement relative to the eye on intervening frames and agreement with the numerical model |
| Do facial cues invert other surfaces? | `node tools/audit-portrait.mjs '{"steps":4}'` | Winding and layer separation for the envelope, skin, fat and muscle at base and fine resolution |
| Is a foot sliding during a replay? | `npm run audit:replay` | Changes in position of the supporting surface point relative to ground travel |
| Can a measurement leave the close-up? | `npm run audit:projection` | Matched camera paths, fixed magnification, mark coverage, near and far planes, and room for the largest ring |
| Is the subject in frame? | `npm run audit:framing` | Projected bounds, edit alignment, planted world anchors |
| Does the nose enter the acorn? | `node tools/audit-object.mjs stories/a-small-return.json '{"fps":120}'` | Approach, minimum gap and speed at the transfer |
| Does the cut hold together? | `node tools/audit-story.mjs stories/a-small-return.json '{"fps":30,"detail":1}'` | Every output time, both actors, grasp distance and camera motion |
| Can the model follow the recorded paw, coat edge and muzzle? | `npm run audit:snow` | Raw pixel and angle errors, including each swing where the new take performs worse |
| Does a limb pass through itself or another leg? | `node tools/audit-passage.mjs sighted '{"steps":2,"proximal":true,"within":true,"sections":true,"detail":true}'` | First triangle witness per pair, support count, any emergency correction |
| Does a direct seek change that result? | `node tools/audit-passage.mjs sighted '{"staticPose":true,"proximal":true,"within":true,"sections":true}'` | A fresh skin solve at each of the 147 recording times |
| Does a fold survive subdivision? | `node tools/audit-layers.mjs sighted '{"steps":2}'` | Signed area of each surface and separation in the transported normal direction |

See [Following prints](snow-walk.md) for the camera, observation boundaries, failed attempts and exact source checks. The leg test covers faces whose three corners belong to one limb. Adjacent faces and mixed attachments are outside that test.

## Close-up checks in 4.3

[Between Glances](portrait.md) separates the video measurements, the first prediction and the individual fits. The [numerical report](numeric-4.3.json) contains the 18 checks above. The [desktop report](offline-4.3.json) covers all six views of the combined offline file. The [software rendering report](software-4.3.json) covers the portrait in the same file using SwiftShader. The browser reports include the hash of the file that was tested.

- The portrait test sampled 403 distinct instants at about 119.88 Hz across the three windows. The four surfaces at two resolutions gave 199,243,200 triangle observations. No reversal or crossing at paired samples was detected. A comparison of corresponding vertices cannot rule out all intersections elsewhere on the animal.
- At those instants the eye checks covered 10,316,800 lid triangles, 1,760,304 corner triangles and 2,553,408 short hair root samples across two levels of detail. The measured separation between the margins at full closure was zero. This checks geometry, including the one-eye closure. It cannot judge how natural a glint looks.
- The lip check covered 17 poses on each of seven profiles at each resolution. Of 1,005,312 triangle observations, zero were reversed. The test also checks that the artist’s edge positions reached the actual display buffer. This caught an earlier case where the buffer was never filled.

## Snow walk checks in 4.2

Start with the [foot and head measurements](snow-4.2.json) and the [leg and layer checks](limbs-4.2.json). See [Following prints](snow-walk.md) for the failed attempts, camera assumptions and limits of the comparison. The [numerical report](numeric-4.2.json) covers all fourteen commands. The [offline browser check](offline-4.2.json) names the exact HTML tested.

The public animation and the local comparison each have 147 distinct times, with four frames per time for quarter speed. After decoding all 588 frames in each movie, I compared each frame to the corresponding saved render at 240 × 135. The largest frame mean absolute difference across color channels and pixels was 1.19 or less on a 0–255 scale. This detects some ordering and encoding problems. It cannot catch a small error confined to a few pixels.

For the local comparison I also compared the camera crop with separately decoded source frames. At 146 of 147 times, the intended frame was closer than either neighbor. At the first time the preceding frame tied. Only the original animation and marks are in the public movie.

## Stride comparison checks in 4.1

Across seven comparisons, 39 camera paths covered 4,500 paired frames including repeated instants for different variants and parts. The checks projected 17,388 model points and 6,714 registered rings. The nearest center was 20.60 pixels from an edge in the full view and 46.00 pixels away in the detail view. The margin required by the overlay is 12.8 pixels on the 800 × 460 canvas. This measures framing of the selected points. A close-up intentionally crops other parts of the animal.

In the local HD reel check, each of the 159 rendered reference crops lay closer in grayscale to its intended sample than to either neighboring 30 fps sample. At the recording's higher rate, 140 were closest to the intended frame and 19 to the preceding one. The largest difference in mean absolute distance between the intended crop and the closest crop was under 0.007 of one 8-bit luma level. Timing at a single HD frame is uncertain. No reference images are bundled.

The [angle and position data](stride-4.1.json), [numerical report](numeric-4.1.json) and [offline browser check](offline-4.1.json) cover version 4.1. See [Five swings](five-swings.md) for observation boundaries and failures.

## Observed in the first release

- Seven species, eight actions and 480 kinematic samples per action gave 26,880 evaluated poses. Separate support tests used walking, trotting, running and an incline. The largest ratio of accumulated support slip to the corresponding ground travel was about 0.43% on a running dog. This is an aggregate, so an individual step can slip farther.
- A diagnostic on the earlier surfaces found 8,640 reversed muscle faces and 598 reversed fat faces across four poses of each of seven species. There were zero such faces on the outside. Rechecking after the depth and taper corrections gave zero in all three layers. The expanded set covered 96 poses per species and 49,835,520 triangle observations with zero reversed faces. Corresponding layers remained in order at sampled vertices. This local test can miss collisions between distant regions. It evaluates the control mesh.
- The two deformation implementations agreed on 462 paired samples. The rate comparison at 30 Hz against 120 Hz was about 0.00105 root mean square difference in local rig units. This measures consistency of the animation under changing timestep. It cannot establish real tissue stiffness.
- The refined facial test used 119 poses across seven profiles. Each eye has a separate chart. The sampled attachment checks cannot judge a distracted gaze or an expression that feels wrong.
- The acorn approach test sampled the nose against the shell and stem. During the 60 sampled push instants the gap was about 0.006 to 0.012 acorn radii. The planned anchor moves less than 0.5% of frame width across the push-to-roll edit. The placement test checks an intended support target. A foot can have a good target and still slide at the surface.
- Four frame images after resuming across a browser restart matched the corresponding uninterrupted PNGs exactly in a 1088 × 612 cinema test with three shutter samples and near occlusion. A separate short encoded test joined a 12-frame segment and a 5-frame segment with a regular 4 fps clock. These are small continuity checks.

## Browser verification

With the optional browser dependencies installed, generate a new file and use the exact same output for the test.

```sh
python3 -m tools.bundle --story --output dist/Fieldwork.html
python3 -m tools.verify_release dist/Fieldwork.html --images dist/offline
python3 -m tools.check_embed --images dist/embed
python3 -m tools.check_editor --out dist/editor
```

The release check copies just the HTML to an empty directory. Each view gets a fresh offline browser context, service workers blocked, network cache disabled and external requests blocked. The check reads the rendered canvas before and after interactions. It verifies an independent blink, a cutaway during the swim, a change of forecast weights, scene advance, shot change, camera movement, muscle and cat views, a same-frame timing change, measurement export, reloading an exact comparison via Frame link and a phone-width layout. It fails on a blank image, no measurable movement, an unexpected request or an error reported by the page. The phone test uses desktop browser emulation.

The first release HTML was tested locally in Chrome 158 on Linux. A separate CPU graphics test rendered a 1920 × 1080 cinema still with two shutter samples, face occlusion and SwiftShader. It took about 48 seconds including browser startup in one run, with approximately 1.69 GB peak sampled proportional memory across processes. Time depends on the machine and workload. This result is for a still. The film uses WebGL graphics and CPU video encoding.

Inspect the pictures as well as the counters. Slow the camera down, compare the beginning and end of the action and look for a shadow, blink, loose foot or texture seam that the chosen tests did not measure.

The first release includes [the numerical summary](numeric-4.0.json) and [the offline browser report](offline-4.0.json).

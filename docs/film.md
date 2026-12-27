# Direct an animal short

The bundled film is **A Small Return**. Bramble races after a falling acorn, stops at the sight of Fern, and waits. The fox nudges it back. The squirrel leaves with its prize. Another acorn falls.

[Open the story](../story.html) through the local server or use the downloadable viewer's Story studio. Select a shot to see its framing. Save a copy of the story JSON before editing. Browser edits stay in that session until you export them.

## Make a new cut

1. Begin wide enough to establish the cast, the object and the direction of travel. In [the supplied JSON](../stories/a-small-return.json), an actor's `start` is X, Z and heading in degrees. A move supplies `at`, `end`, `to` and `gait`. The three travel gaits are walk, trot and run. Scale is relative to the local rig.
2. Place cues on the actor's world clock. Use `x` and `y` for attention, `tilt` for the head, `blink` and `ears` for reaction, `lower` to investigate the ground, `nudge` to lean, `rise` for a seated reach, and `jaw` for mouth movement. Separate cue fields interpolate independently. A delay offsets the actor's internal animation clock.
3. An acorn has an origin, release, stop, radius and initial spin. A `pass` transfers it from a rest point to a nose-guided path, then to a rolling path. A `take` connects the end of that path to a mouth and a two-paw grasp. The shell, cup and stem supply ground clearance. Interactions use analytic tracks and a sampled surface constraint. The engine currently supports the acorn as its authored prop type.
4. A shot maps screen seconds to world seconds. `from` and `to` can revisit an earlier event. `duration` changes the speed of the shot. `eye` is the camera location, `target` is the look point, and `lens` is vertical field of view in degrees. `focus` sets a separate focus distance through a world target. An anchor may follow a joint such as `fern.eyes` or a prop such as `gold`. Use the corresponding `end` fields for a move. A split stores the original interpolation interval in `trim`.
5. Track the object through the edit. In this film the final push and first roll images share a similar screen position. The coverage file specifies the required subjects and edit pair. Judge other cuts by their intended storytelling. A tight paw shot can exclude the head.

## Direct one side of the face

An actor can close either eye or fold either ear independently. Add `closeLeft`, `closeRight`, `foldLeft` and `foldRight` to cue objects. Each field ranges from 0 to 1. Left and right belong to the animal. For a front-facing fox, its right eye appears on the viewer’s left. The greater of the automatic blink and an individual closure wins on each side. Keep the other side clear of a scheduled blink if it needs to remain open.

Give each field an explicit starting and ending value. Lead the lid with the ear and let the ear recover later to make the reaction easier to read. [Between Glances](portrait.md) shows the filmed observation behind this choice and how to render a separate portrait.

## Render

Use the optional Python environment, Chromium, FFmpeg with a PNG decoder and libx264, and ffprobe. See [setup](../CONTRIBUTING.md). Give each export a new filename. The CLI refuses to replace an existing output.

```sh
python3 -m tools.render first-contact.png --shot push --at 1.74 --samples 3 --rays near
python3 -m tools.render scene.mp4 --shot take --width 1280 --height 720 --detail studio
python3 -m tools.render feature.mp4 --width 3840 --height 2160 --fps 30 --samples 3 --rays near --work-dir dist/feature-parts
```

Use `--story path/to/copy.json` to render your edit. `--at` is relative to the selected shot or to the start of the film if there is no shot. `--duration` limits the interval. `--no-titles`, `--captions` and `--no-depth` are independent. Use even movie dimensions. The default project runs for 48.58 seconds. At 30 fps it needs 1,458 whole frames, or 48.60 seconds encoded. Output is silent.

The renderer integrates multiple real poses around each sample time, clips the shutter at cuts and draws type once. Binary PNGs pass through temporary browser downloads into the encoder. The final file is published locally only after a stream check. Browser recording in the editor uses a separate WebM path and depends on WebCodecs and VP8 support. Export JSON and render from the CLI for the highest quality.

For CPU-only testing set `FIELDWORK_GL=software`. With a compatible Linux X11 desktop `FIELDWORK_GL=desktop` selects ANGLE over OpenGL. Set `FIELDWORK_CHROME` to an explicit executable if needed. Try a representative full-quality still and measure time and memory before choosing a long render.

## Restart a long render

Give `--work-dir` a new directory for the first render. If the process stops, run the same command again. The program verifies completed segments, restores the actor states in a fresh browser and continues at the first unfinished frame. It retains three seconds at a time by default. Each segment has a silent H.264 clip, a compressed state file and a receipt. Final assembly copies the streams without a second lossy encode. The output name must be unused. A changed story, renderer setting or source fingerprint requires a separate directory.

The state includes the previous position and velocity estimates, the damped response of both surfaces, the last joint correction and the solver clock. The segment starts by rendering the previous shutter instant, then restoring these values. Only use work directories you control. For extended work, keep a clean copy of the same source so changes elsewhere cannot invalidate a render in progress. Keep enough disk space for the segments and the assembled master together.

## Verify an edit

```sh
node tools/audit-framing.mjs stories/a-small-return.json
node tools/audit-object.mjs stories/a-small-return.json '{"fps":120}'
node tools/audit-story.mjs stories/a-small-return.json '{"fps":30,"detail":1}'
python3 -m tools.check_editor --out dist/editor-check
```

Use the same stem with `.coverage.json` for the framing rules, or pass a separate coverage path as the second argument. The framing test projects points through the actual lens, checks the whole acorn mesh including each cup scale, and checks world support anchors. It cannot decide whether a pose reads emotionally or whether foliage obscures an eye. Review contact sheets and play through the cut.

The object test measures every vertex on the moving nose against an analytic shell profile and the approach to the stem. It also checks velocity at release. The story test counts reversed triangles on the base skin, checks limb lengths, motion jumps, grasp distance, ground support and camera turns. Its `detail` setting is the sampling interval, with 1 checking every output frame.

Use `python3 -m tools.storyboard` after changing the default film, then rebuild the HTML. The offline builder checks the story hash and all thumbnail hashes.

## Direct one side of the face

An actor can close either eye or fold either ear independently. Add `closeLeft`, `closeRight`, `foldLeft` and `foldRight` to cue objects. Each field ranges from 0 to 1. Left and right belong to the animal. For a front-facing fox, its right eye appears on the viewer’s left. The greater of the automatic blink and an individual closure wins on each side. Keep the other side clear of a scheduled blink if it needs to remain open.

Give each field an explicit starting and ending value. Lead the lid with the ear and let the ear recover later to make the reaction easier to read. [Between Glances](portrait.md) shows the filmed observation behind this choice and how to render a separate portrait.

## Rendering ideas worth studying

These public notes led to project descriptions and source repositories. They informed the design choices below. The demo sites were not performance-tested for this project. The animal, woods, animation and film contain original implementation and procedural art.

| In this film | Public lead | Source |
| --- | --- | --- |
| Warm forest light and a local environment reflection in the eye | [KOMOREBI](https://intel.teleionlabs.com/i/github-leonxlnx-komorebi-0a3f5e2115) | [Leonxlnx / komorebi](https://github.com/Leonxlnx/komorebi) |
| Small airborne lights and a sense of depth in the clearing | [Firefly Jar](https://intel.teleionlabs.com/i/github-starknightt-firefly-jar-2a0dd2f8c5) | [StarKnightt / firefly-jar](https://github.com/StarKnightt/firefly-jar) |
| Wind varying across anchored foliage and backlit leaves | [Hanami Pass](https://intel.teleionlabs.com/i/github-mrigankad-hanami-pass-d291b901dc) | [mrigankad / hanami-pass](https://github.com/mrigankad/hanami-pass) |
| One simulation clock for interactive and rendered views | [Rings of Cronus](https://intel.teleionlabs.com/i/github-jasonmichalas-rings-of-cronus-853133b2dd) | [JasonMichalas / rings-of-cronus](https://github.com/JasonMichalas/rings-of-cronus) |

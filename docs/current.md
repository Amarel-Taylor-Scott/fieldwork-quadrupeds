# Below the current

[Play the river scene](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/current.html) or [open the cutaway at 6.44 seconds](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/current.html?mode=Paddle&layer=cut&at=6.44). The [release](https://github.com/Amarel-Taylor-Scott/fieldwork-quadrupeds/releases/tag/current-v1) contains the offline viewer and both silent films.

## Follow a stroke

1. Choose **Paddle**, **Side** and **Stroke**. Orange indicates a push and aqua shows the returning paw. The bars show animated phase and effort. They cannot measure force.
2. Choose **Dive**. Watch the forepaws tuck and the two hind feet start pushing together. **Rise** starts underwater. Each of these modes cycles back to its starting depth. **Glide** leaves a small tail wave and a little paw movement.
3. Pause and switch between **Bone**, **Muscle**, **Cutaway** and **Coat**. Drag to orbit, scroll to zoom and double-click to restore the camera. Step the clock with the arrows. The camera button saves a PNG without the controls.
4. Choose **Film** in the camera list to see the seven edits. Scrub to zero for the first shot. **Journey** follows the same choreography with the camera of your choice.

A link can set `mode`, `view`, `layer` and `at` in seconds. A time in the URL opens a paused pose. Seeking restarts the elastic tissue calculation. Continuous playback carries that motion between frames. Changing layers while paused leaves the tissue state alone.

## What drives the motion

The [stroke](paddling.md) runs on an articulated otter. Feet steer and fold freely in water. On land the same rig uses a ground pivot. [The scene settings](../config/current.json) give the duration, travel, dive and glide cues, lights, camera paths and export settings. [The scene clock](../src/stream.mjs) supplies world travel, depth, pitch and roll separately from the [local stroke](../src/paddling.mjs). A cut through the animal uses rig coordinates so the exposed tissues travel with the body.

| Shot | Start in seconds | What to check |
|---|---:|---|
| Paddle | 0.00 | Muzzle above water and alternating forepaws |
| Dive | 2.22 | Nose leads, tail follows |
| Drive | 4.65 | Back feet take over as the forepaws fold |
| Glide | 6.35 | The feet trail and the spine quiets |
| Kick | 8.84 | Check the hocks and both hind paws against the open water |
| Rise | 10.10 | The body pitches upward |
| Breathe | 12.75 | A close view of the muzzle crossing the waterline |

The [river](../src/river.mjs) uses a seeded bed, moving reeds, a wave surface, scattered light and bubbles. This is an authored animation with visual water effects. The water does not calculate thrust, drag, air supply or buoyancy. The anatomy is a simplified illustration. Extreme angles can expose gaps at a joint. The path restarts at the end of the film, so the scenery changes at the loop boundary. The separate [fox predictor](forecast.md) learns from recorded positions. It does not animate the otter.

## Render and check a revision

Use the [optional environment](../CONTRIBUTING.md#optional-environment) for Playwright, Chrome, FFmpeg and ffprobe. The capture command uses software graphics by default. Add `--backend vulkan` on a supported graphics system. Choose fresh filenames for each capture.

~~~sh
python3 -m tools.site
~~~

Open [the local scene](http://127.0.0.1:8404/current.html). In another shell run the checks below.

~~~sh
node --test tests/paddling.test.mjs tests/stream.test.mjs tests/coefficients.test.mjs
python3 -m tools.current dist/kick.jpg --at 9.55
python3 -m tools.current dist/Below-the-Current.mp4 --width 1920 --height 1080
python3 -m tools.current dist/Otter-Layers.mp4 --kind anatomy
python3 -m tools.bundle --current --output dist/Fieldwork-Current.html
python3 -m tools.verify_release dist/Fieldwork-Current.html --images dist/check
~~~

The two repository previews come from the rendered films.

~~~sh
ffmpeg -i dist/Below-the-Current.mp4 -vf 'fps=10,scale=720:-2' -c:v libwebp_anim -q:v 63 -compression_level 3 -loop 0 media/current.webp
ffmpeg -i dist/Otter-Layers.mp4 -vf 'fps=8,scale=560:-2' -c:v libwebp_anim -q:v 66 -compression_level 3 -loop 0 media/otter-layers.webp
~~~

## Review record

In the first pass a rock filled the frame near 9.55 seconds. The kick shot now approaches from a higher angle. A floor limit protects manual orbits as well. At 6.44 seconds the original world-space cut had lost the coat and skin. The cut now follows the local surfaces. Compare the same time and camera before changing timing or detail.

On 27 December 2026 UTC the 1080p film encoded 336 frames in 283.72 seconds. The 720p layer study encoded 240 frames in 73.19 seconds. Both ran at 24 frames per second with studio geometry, Chrome using Vulkan and CPU H.264 encoding. Sampled process-tree resident memory peaked at 2.53 GB and 2.11 GB respectively, including shared mappings. These describe the local runs under load. They are not playback speed requirements.

The [offline report](offline-current.json) records the HTML hash, the browser, the canvas changes and the results of changing, exporting and restoring the forecast. The phone checks use a narrow desktop browser viewport. The release includes SHA-256 hashes for both movies and the HTML.

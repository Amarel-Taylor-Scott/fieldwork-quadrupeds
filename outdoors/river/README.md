# In the current

[Live scene](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/outdoors/river/) · [Four matched cuts](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/outdoors/river/compare/) · [Studio handbook](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/outdoors/handbook/)

[![Rainbow trout moving through a procedural river](cover.jpg)](river.mp4)

Use **Watch** to follow the trout. **Inspect** pauses the shot against paper. Drag to orbit and try the close-up, lighting and frame export. **Swim the course** gives you 16 seconds to pass 12 rings. Move the pointer up or down, drag on a phone or use the arrow keys. The score measures the vertical distance of the fish's center from each marked height on crossing. The ring thickness and tail do not affect the score.

Download [the animated GLB](download.html) for an in-place stroke, [the film](river.mp4) for camera motion and audio, or [the individual sound layers](audio/README.md). See [export notes](export/README.md) for playback and tests. The web scene has more movement than the baked model.

## Use an example to direct a revision

1. Open the comparison. Choose either version to pull toward. Push away from the other, leave both neutral or skip the pair.
2. Mark the cue, capture the time and save the pair. Export the JSON for a portable record. Keep your media files separately.
3. Choose **Apply to swim**. The public link carries only the built-in pair IDs and choices. **Load reviews** accepts the full JSON on the live page.
4. Compare the regenerated setting to your original. Export a still and the motion settings. A still captures the current frame and the weight export saves the route coefficients, tail strength and setting.

| File | Body | Setting |
| --- | --- | --- |
| [River](river.mp4) | Traveling wave | River |
| [Rigid](rigid.mp4) | Fixed pose | River |
| [Flat](flat.mp4) | Traveling wave | Paper |
| [Simple](simple.mp4) | Fixed pose | Paper |

A fixed pose still rotates and follows the same route. The comparison player keeps both videos muted. For each known pair, [the controller](src/preference.mjs) adds the preferred switch values and subtracts the other values. A negative weight turns that feature off. Ties retain the original. Custom clips have no known switch values. Use the [local ranking program](ranking/README.md) to compare their visual features instead. It needs Python, NumPy and FFmpeg. The example votes are a demonstration only.

## The route experiment

The body uses a traveling joint angle wave integrated along the spine. Mesh sections, markings and fins share the pose clock. A separate periodic height curve follows a course of twelve authored points. The center trajectory uses a small linear model of sine and cosine terms. The candidate with order k fits all terms through k to 192 samples. For each proposal, compare the RMS and peak errors on the fitting grid and on a grid shifted by half a sample. Require a lower RMS, no peak regression and heights inside the course. Preserve every proposal and the last accepted order.

[Results](checks.json) include three retained proposals and three declined ones. The final interpolated RMS is about 0.0225 scene units. The level baseline is about 0.3497. Both grids sample the same authored route and influence selection. These are numerical checks of the animation. There is no animal recording, physical fluid solve or evidence of generalization to new routes. Try order three and observe how the display clips commanded heights outside the course. The saved research scores refer to the candidates before display clipping.

## Rebuild

From this folder use Node 22, npm, Python 3 with Playwright, Chromium, FFmpeg and ffprobe. For a browser installed outside Playwright set CHROME to its executable path. Use a fresh output directory.

```sh
npm install --ignore-scripts --no-audit --no-fund
npm test
node build.mjs
node build.mjs download download.html
python3 -m pip install playwright numpy
python3 -m playwright install chromium
work="$(mktemp -d)"
python3 render.py "$work" river rigid flat simple
ffmpeg -i "$work/river.mp4" -i audio/mix.m4a -map 0:v:0 -map 1:a:0 -c copy -movflags +faststart "$work/scored.mp4"
python3 -B export/bake.py "$work/animated.glb"
python3 -B ranking/test_rank.py
```

The film renderer uses a software WebGL backend and a fixed simulation time per frame. The public river MP4 is the scored output. The other three are silent. Browser rendering and codec versions can change the encoded bytes. The static viewer bundles [Three.js](https://github.com/mrdoob/three.js) with [its license](THREE-LICENSE.txt). The fish, scene geometry, pigment textures, route and shaders are original procedural work. See [the sound credits](audio/README.md) for the Antigravity sessions and the reused water design.

## Web edition

[Build the model](download.html) runs the same export and playback checks locally in a browser. Save the resulting GLB from that page. The site does not upload a recording or an edited mesh. The checked Chrome export matched the original 5,101,268 byte file.

The four public copies keep the master frame count, dimensions and 24 fps cadence. They use smaller H.264 encodes for web transfer. Fine textures may soften in motion. Use the live WebGL scene for a closer look. The supplied feature report was recomputed on the web copies. The example votes illustrate how to run the tool and are independent of any audience response.

To repeat the web encoding after rendering, run `python3 web.py "$work" "$work/web"`. This expects the full scored film as scored.mp4 and the three other masters as rigid.mp4, flat.mp4 and simple.mp4.

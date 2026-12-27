# Animated trout

[Download the GLB](../download.html) · [Recorded checks](checks.json)

Load the file with a glTF 2.0 viewer that supports animated morph targets. Play **Swim** on repeat. The trout swims in place. Its nose points along positive X with Y up. The two-unit model length is an artistic scale. Set the path, lighting, size and playback speed in the receiving scene. The texture images are embedded.

The model uses the original Fieldwork mesh and procedural pigments. Each of the 29 parts has eight position and normal targets. The base pose and eight additional poses sample one tail beat evenly. The last key repeats the base. Its period comes from the nominal 21 beats per 16 seconds of the interactive study. It omits steering, burst speed and movement through the course.

## Rebuild and test

From the parent study folder, install its npm dependencies and Python Playwright. Supply a Chromium browser through CHROME or use Playwright’s Chromium. The script also detects google-chrome-stable. Choose a fresh output path.

```sh
npm install --ignore-scripts --no-audit --no-fund
python3 -m pip install playwright
python3 -m playwright install chromium
out="$(mktemp -d)"
python3 -B export/bake.py "$out/trout.glb" > "$out/checks.json"
```

The builder bundles the local source and Three.js, then uses Chromium without GPU acceleration. It calls GLTFExporter and loads the binary back with GLTFLoader. Before writing, it compares all 13,163 animated vertices against the source at each key and each midpoint. It also checks the tail tip’s lateral range, body texture RGB values, opacity, vertex colors and track count. The measured worst distance at a midpoint was 0.01438 model units, about 0.72% of nominal length. The last pose matched the first exactly. These are internal playback checks, with no claim of biological accuracy. Different browser PNG encoders can change the output hash.

For Three.js, create an AnimationMixer for the loaded scene and call mixer.clipAction(gltf.animations[0]).play(). Advance the mixer by elapsed seconds each frame. Some older importers limit active morph targets or omit animation.

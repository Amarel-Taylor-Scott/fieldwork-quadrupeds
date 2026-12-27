# Contributing to Fieldwork

Make a branch and keep a reproducible starting point. Describe the movement or image you want to change, the animal and the view that exposes the problem. Include a comparison at the same frame and identify anything that got worse.

## Basic setup

Python 3.11+ serves and bundles the viewer with the standard library. The JS tests use Node.js 22 and built-in modules. Run these commands at the project root. No installation is needed for the basic checks.

```sh
python3 -m tools.site
```

In a second terminal run the checks that apply to the change.

```sh
node --test --test-concurrency=1 tests/*.test.mjs
python3 -m unittest discover tests
node tools/audit.mjs fox
node tools/audit-tissue.mjs fox
node tools/audit-face.mjs --refined fox
```

`npm test` runs both unit suites. For all seven profiles omit the species from the audit commands. [The check guide](docs/checks.md) explains how to interpret the results. A slow machine can run subsets one at a time.

## Where to work

| Goal | Start here | Check |
| --- | --- | --- |
| Animal shape or anatomy | [Rig skill](.agents/skills/fieldwork-rig/SKILL.md) | Compare front, side, belly and crouch. Check all three continuous surfaces. |
| Fur, eyes, material or camera | [Coat skill](.agents/skills/fieldwork-coat/SKILL.md) | Keep camera settings fixed across the before and after. Also test a moving view. |
| Blink, gaze, lip or ear | [Portrait skill](.agents/skills/fieldwork-portrait/SKILL.md) | Check the fitted and earlier responses, freeze the camera and reopen the same frame from both directions. |
| New observations | [Footage skill](.agents/skills/fieldwork-footage/SKILL.md) | Record frame numbers, source identity and missing points. |
| Compare two versions | [Comparison skill](.agents/skills/fieldwork-comparison/SKILL.md) | Preserve the model signatures. Test the same instant with both cameras, export the raw readings and report regressions. |
| Training or model selection | [Model review skill](.agents/skills/fieldwork-model-review/SKILL.md) | Keep the prior and verify the evaluation split before inspecting results. |
| Actor, prop or edit | [Film skill](.agents/skills/fieldwork-film/SKILL.md) | Review the shot on both sides of each cut. |
| Use the rig elsewhere | [Embed skill](.agents/skills/fieldwork-embed/SKILL.md) | Test resize, teardown, remount and independent players. |

The skill folders follow the `SKILL.md` convention. They can be read directly or copied individually to a compatible skills directory. Keep existing local skills intact. They do not grant permissions to publish or schedule anything.

## Optional environment

For model training, asset generation or scripted browser checks use an isolated Python environment. The numerical pins reflect the reference build with Python 3.14 on Linux. Some versions require a newer Python than the basic viewer. For renders use an installed Chromium-family browser and FFmpeg with libx264 and ffprobe on the search path. For the C++ kernel use a Zig distribution with `zig c++`. The compiled WebAssembly shipped in `assets` works without a compiler.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m tools.compile
npm run audit:runtime
```

If you already have a supported browser, the tools use Google Chrome or Chromium from the system path, or the executable in `FIELDWORK_CHROME`. Otherwise `python3 -m playwright install chromium` installs the browser used by the Python package. For software graphics set `FIELDWORK_GL=software`. The choice of renderer, driver, dimensions, quality and frame sampling all matter for visual comparisons.

## Submission

1. Use descriptive file names and units. Put tunable controls, limits, measurements and choices in the appropriate `config` or story file. Use the existing configuration grid and ledger for numerical experiments. Keep old receipts so results remain attributable.
2. Include the smallest test that would expose the original defect. For timing, compare the same world instant with a different sample rate. For anatomy, check the moving inner sheets as well as the coat. For a new clip, compare a simple baseline at the same frame and mark anything inferred.
3. Use assets you can share with the project and include attribution. Link to external recordings and keep downloaded media, model weights, private annotations, access keys, logs and browser profiles outside the contribution. Generated runtime assets should have corresponding editable input and a rebuild command.
4. Report the commands actually run and attach an original render when the appearance changes. Document known limitations or failed checks.

The repository includes editable Three.js modules, the original procedural art and its test data. The optional study manifests point to external sources. The [training guide](docs/training.md) explains which files a public demonstration may contain.

# Fieldwork outdoors

[Open the collection](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/outdoors/) · [Trail atlas](trails/README.md) · [Raised beds](garden/README.md) · [Audio and films](sound/README.md)
[Studio handbook](handbook/index.html) · [Live trout study](river/index.html) · [Paired reviews](river/compare/index.html) · [Build a brief](handbook/brief.html)


Explore an interactive river, compare four cuts, trace a route or plan a raised bed. The [motion studio](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/outdoors/motion.html) also lets you inspect a swimming animal, change the timing of each paw and compare motion search strategies.

- Follow a historical line at Grand Canyon National Park. The four examples come from a [2015 National Park Service archive](https://catalog.data.gov/dataset/grand-canyon-national-park-trail-gis-dataset) with estimated heights from [USGS elevation data](https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer). These are geometry studies. They do not reflect current access or conditions.
- Plan a rectangular bed with a clear strip, a reach constraint and spacing between planting centers. The leaf lettuce example uses [Colorado State University Extension guidance](https://extension.colostate.edu/resource/block-style-layout-in-raised-bed-vegetable-gardens/). The drawing illustrates growth without predicting a harvest.
- Listen to original music or effects separately. Gemini in Antigravity wrote the audio synthesis code. The prepared films use short excerpts. Each separate track lasts 24 seconds.
- Explore the [experiment kit](https://github.com/Amarel-Taylor-Scott/awesome-motion-learning-animation-rigging-skills-and-frameworks/tree/main/fieldwork-lab) for code references and local comparisons on 65 projects. Three have tested runtime additions.

## Replay the measurements

Run from this directory with Node 22 or newer. Keep the checked results alongside any new runs.

```sh
work="$(mktemp -d)"
node --test trails/check.test.cjs
node trails/measure.mjs > "$work/trails.json"
cmp "$work/trails.json" trails/results.json
node garden/check.js > "$work/garden.json"
cmp "$work/garden.json" garden/checks.json
```

The atlas and planting tool work without a server. Imported tracks stay on your device. The standalone motion studio includes the point cloud, fitted coefficients and charts. It uses the authored Fieldwork rig at [21d2fc2](https://github.com/Amarel-Taylor-Scott/fieldwork-quadrupeds/tree/21d2fc29dd48bf46c7794b6ff7dadf7cc79de835). Interpret the modeled forces as a comparison under simplified conditions. Each paw acts on its own, with no tail, body or wake. The guide links to third parties. Their data, code and model terms apply separately.

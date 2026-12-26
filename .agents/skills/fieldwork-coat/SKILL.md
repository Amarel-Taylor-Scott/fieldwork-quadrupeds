---
name: fieldwork-coat
description: Improve Fieldwork fur, skin, eye, nose and whisker rendering. Use for species markings, material scales, selective camera visibility, exposure, and occlusion rays.
---

# Fieldwork Coat

Use the Fieldwork checkout and `docs/rig.md`. Record the asset ID, finish, lens, light, exposure, phase and resolution for both sides of each comparison.

## Steps

1. Match a still to a real side or three-quarter view. Inspect `src/optics.mjs`, `src/expression.mjs`, `src/labial.mjs` and `config/display.json` for lid fit, light response, nose projection and whisker roots.

   Eye direction works at the selected angle and at the opposite angle. Look for a second eyelid outline, detached roots, exposed mouth seams or a nose floating in front of the lip.

2. Check coat boundaries in `src/pigment.mjs` at rest. Change one of the micro, meso or macro controls in `config/finish.json`. Test a moving view with the undercoat, short fibers and guard hairs isolated using `animal.passes.set(camera, flags)`.

   Markings stay anchored when the neck turns. A nearby and a distant view retain the intended silhouette without crawling grain.

3. Use `animal.passes.shade` on a still with the face or joints mask. Compare against off with the same lighting. Inspect ray counts, frame cost and the return to unshaded playback.

   Only the selected camera changes visibility. At least one ray is evaluated where advertised and the neutral reset clears previous occlusion.

4. Run `npm run audit:face` and `npm test`. When the default film changes rebuild its previews using `python3 -m tools.storyboard`, then rebuild the standalone viewer.

   The open and closed lid, live lip, jaw and whisker checks pass and newly generated pictures match the selected settings.

## Check

Provide same-frame evidence for each claimed difference. Distinguish the static environment probe, material shader, geometric occlusion rays and post effects.

## What it does not do

It does not model every light path, apply a painted fix to one frame or prove anatomical precision.

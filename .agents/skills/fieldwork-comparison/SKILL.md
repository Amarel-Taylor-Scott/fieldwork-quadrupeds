---
name: fieldwork-comparison
description: Compare a pair of Fieldwork motion variants on the same frames. Use for an articulated close-up, transfer test, projected landmark audit, review link or synchronized MP4 with optional local reference.
---

# Fieldwork Comparison

Start from the Fieldwork root. [Five swings](../../../docs/five-swings.md) contains the example, score definitions and commands. Use [Fieldwork Footage](../fieldwork-footage/SKILL.md) for a new recording.

## Establish the comparison

1. Identify a baseline, one change, a visible feature and its error measure. Declare calibration frames, frames inspected during development and any untouched sequence. When the algorithm uses a target image, call the result a reconstruction.
2. Pair the source identifier, direction, scale, rate, start and stop for both models. Keep the same chart, lens and body-size convention. Prepare the visible marks as sparse observations. Preserve gaps.
3. Before labeling a fresh interval, save the code, inputs and digest of the rendered coordinates. Keep existing signatures. Use `tools/freeze-cadence.mjs` as a pattern. Check earlier readings again after the new labels arrive. An old hash can verify that a prediction was preserved. It cannot make a familiar clip independent.
4. Use `src/score.mjs` for model space and `src/registration.mjs` for the inverse mapping. Exercise both directions on the same row. Minimize the number of degrees of freedom inferred from a mark. A strike behind grass may reveal a direction while hiding the toe.
5. Recompute both sides in the viewer. Choose **Follow detail**, a layer and **Fit + marks**. Try a fully occluded frame, an extreme and a planted contact. Use **Frame link** to reopen the exact view and **Save measurements** to retain the raw comparison.
6. Run `npm test`, `npm run audit:projection` and `npm run audit:replay`. Check the lens for cropping and scale changes. Inspect the supporting toe through a stance and compare neighboring frames. Keep the lost measures and worse variants in the report.
7. Render a public example with `python3 -m tools.plates dist/my-comparison.mp4 --reel`. For an optional local video, keep the export inside `FIELDWORK_DATA`. Use a fresh output name. Inspect the decoded movie at each cut and verify the sample times against the matching local file.

## Check a fold

Use [Following prints](../../../docs/snow-walk.md) for a walk with partial occlusions. `tools/freeze-trail.mjs` checks a preserved same-shot fit. Compare the print gap separately from the location of each foot and compare horizontal travel separately from height. Report which inputs came from the target footage. Test a return from a pause as well as a steady stride.

For an elbow or wrist change, run `npm run audit:passage`, repeat with `staticPose` and with subdivision, then run `npm run audit:layers`. A positive area on one face does not rule out a distant face passing through it. Record the attachment mask, mesh resolution, clock and first failing frame. Keep the images and geometry from the failed model locally. For a long capture use `python3 -m tools.plates dist/prints.mp4 --snow --work dist/frames`. Keep both output and cache in the private data directory when a recording is present.

## Report

Return the study link, sample count by quantity, errors in degrees or fractions of body length, paired changes, any timing uncertainty and the training boundary. Distinguish position from angle, contact from visibility, and frame count from number of animals. Share only the permitted original rendering, measurements and source links.

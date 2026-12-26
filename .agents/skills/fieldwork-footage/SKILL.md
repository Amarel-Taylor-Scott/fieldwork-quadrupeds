---
name: fieldwork-footage
description: Measure and transfer a filmed walk or trot in Fieldwork. Use for visible paw, spine or tail markers, reference alignment, timing corrections and replay comparisons.
---

# Fieldwork Footage

Run from the Fieldwork repository. Use `docs/motion.md` for footage, frame conventions and score definitions.

## Steps

1. Register the recording identity, frame geometry, playback time base, visible side and a content hash. Put source bytes in the private data folder. For repeated footage determine the number of distinct cycles before splitting.

   Frame zero and the first matching toe contact refer to the same instant for the video decoder and the landmark reader. No copy or overlapping event appears in a new independent test.

2. Record only visible points. Leave a missing coordinate blank. Define training, review and comparison edges before fitting. Use `studies/marks/fox.csv` and `studies/marks/posterior.csv` for paired forelimb and hindlimb observations, or the walk sheets for isolated paws.

   Both sheets contain increasing frame numbers and agree on identity. Presence counts are reported per feature.

3. Reproduce the starting error with `node tools/measure.mjs --detail`, `node tools/measure-pair.mjs --guide --detail`, `node tools/measure-sweep.mjs` or `node tools/measure-walk.mjs --detail` as applicable. Keep the clock estimated from training separate from timing measured on the comparison clip.

   The report retains the baseline and all worse metrics. A measurement using landmarks from the target clip is labeled as a correction.

4. Fit only the intended split. Verify the installed transfer with `python3 -m studies.transfer --verify`, `python3 -m studies.coordinate --verify` and `python3 -m tools.marks --verify` where applicable. Use the Compare view on matching files and inspect the CSV.

   The same source frames reproduce the chart. The named motion passes the replay audit with contact drift and reversed-face counts.

## Check

Save paired reference and render views privately. Include frame range, camera, measured body span, sample count, error units and the identity of any inspected holdout.

## What it does not do

It does not infer unseen 3D pose from one camera, count blank frames as measurements or grant distribution rights for a recording.

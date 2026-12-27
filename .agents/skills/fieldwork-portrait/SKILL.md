---
name: fieldwork-portrait
description: Measure and direct a Fieldwork animal close-up. Use for asymmetric eyelids, head turns, ear motion, the lip line, filmed references, shot matching, or a repeatable silent portrait film.
---

# Fieldwork Portrait

Work from the project root. Read `docs/portrait.md` and inspect `config/portrait.json` and `config/closeups.json`. Record the revision, animal, frame, quality, view, light and coat passes. Use a new output directory for every comparison.

1. Open `portrait.html` through `python3 -m tools.site`. Step through frames 511, 522 and 535 of **Head turn**, 2202 of **Glance** and 2237 of **One eye**. Compare **Match**, **Eye**, **Muzzle** and **Profile**. Toggle independent lids and ears. A front view reverses the apparent left and right. The animal’s right side is local +X.
2. Use `Data CSV` and the corresponding rows of `studies/marks`. Preserve the source hash, exact frame rate, visible, soft, obscured and repeated marks. Keep a first prediction before fitting a new take. Distinguish interpolation and per-event fitting from a test on a fresh recording. A change in glint or visible ear area can suggest a movement. A joint angle still needs separate evidence.
3. Change timing in the study settings, eye appearance in `config/gaze.json`, the lip chart in `src/labial.mjs` or individual shot choices in `config/closeups.json`. Do not hand-edit generated measurements to fit the new render. Keep earlier predictions and failed flow estimates available. Test a static frame and a moving sequence.
4. Run `python3 -S -m studies.blinks --verify`, `python3 -S -m studies.attention` and `python3 -S -m studies.orientation verify`. Run `node --test tests/portrait.test.mjs` and the `eyes`, `angles`, `portrait` and `face` audits in `docs/checks.md`. Check the lip on all seven profiles at both resolutions. Repeat the same seek after a different preceding frame.
5. With the optional browser tools installed, run `python3 -m tools.closeups dist/proof-new --proof` and inspect the frames at full size. Check corners, eyelid seal, jaw thickness, glints, hair roots, nostril silhouette and clipping as the head turns. Verify a final render with a full decode. Keep reference comparisons outside the contribution.

Report what was measured, the earlier result, revised result, exceptions and what remains authored. Include one link to an exact frame and one moving original preview. Keep private footage and any comparison containing it local.

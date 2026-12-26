---
name: fieldwork-model-review
description: Prepare, train, audit or roll back the Fieldwork BVH forecast or tracked activity classifier. Use for group splits, repeatable training, prediction checks and explicit checkpoint decisions.
---

# Fieldwork Model Review

Run from Fieldwork with a matching numerical environment and the intended `FIELDWORK_DATA`. Consult `docs/training.md` and keep the active identifier available for recovery.

## Steps

1. Run `python3 -m studies.cycle history` and `python3 -m studies.cycle prepare`. To acquire the listed public sources on an authorized machine use `prepare --fetch`. Keep new recordings in new groups and deduplicate them before feature extraction.

   Every required input matches its identity. Training, validation and test recordings are distinguished. Activity events do not cross folds.

2. Run `python3 -m studies.cycle select` with training choices recorded before opening the test results. Reserve newly acquired groups when previous results influenced the design.

   The selection report lists its candidates, validation scores and chosen configuration. No test result determined that choice.

3. Run `python3 -m studies.cycle review`. Read the score changes, replay failures, worst recording and count of labeled examples. A repeated evaluation on the same data checks reproducibility only.

   The saved identifier has a verified manifest, all gates are reported, and failures remain visible. Raw video, model files and research-only tracks stay in the private folder.

4. For an approved promotion run `python3 -m studies.cycle accept ID`, `python3 -m studies.cycle verify` and `python3 -m studies.audit_predictions`. To restore an earlier approved checkpoint use `python3 -m studies.cycle rollback PREVIOUS_ID` and verify again.

   The decision log references the intended ID. The portable prediction path agrees with the frozen evaluation for every scored sample.

## Check

Use a new export filename with `python3 -m studies.cycle export --output FILE`. Compare its hash with the motion set used by the viewer and run `npm run audit:replay` on the right revision.

## What it does not do

It does not activate models by elapsed time, schedule ongoing jobs or interpret a box classifier as joint tracking.

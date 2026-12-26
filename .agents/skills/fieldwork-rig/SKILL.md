---
name: fieldwork-rig
description: Create or revise Fieldwork quadruped profiles and their connected layers when the user wants a new species, joint correction, muscle attachment or gait-ready animal.
---

# Fieldwork Rig

Work in the Fieldwork checkout that contains `config/profiles.json` and `src/index.mjs`. Keep the starting profile and a reference render available for comparison.

## Steps

1. Find a side view and a second angle of the intended animal. Record each URL, landmark, visible side and any foreshortening. Compare shoulder-to-hip span, elbow, carpus, knee, hock, toe and muzzle. Use the closest limb layout to start a new profile with a distinct key.

   The key distinguishes the species or variant. Reference measurements and artistic choices have separate notes.

2. Edit the profile and matching entries under `mechanics.paw.styles`, `mechanics.compliance.species` and `mechanics.equilibrium.profiles`. Add a face variant in `config/display.json`. Examine the anchors in `src/insertions.mjs` and `src/wall.mjs`. Use the seven weights in the order declared by `equilibrium.tissues`.

   All required lookups resolve. The bind pose points down negative Z and its soles sit near Y zero. Optional measured gait curves remain specific to the species that supplied them.

3. In a clean branch rebuild `python3 -m tools.envelope` and `python3 -m tools.structure`. A single-ID envelope bake is useful while sculpting. The full bake updates the index used by the standalone builder.

   `assets/index.json` contains the key. The mesh and structural receipts pass `python3 -m unittest discover tests`.

4. Exercise the changed animal with `node tools/audit.mjs KEY`, `node tools/audit-tissue.mjs KEY` and `node tools/audit-face.mjs --refined KEY`, replacing KEY with its actual identifier. In the studio compare both sides of the body, the hips in a crouch, paw release and a closed jaw. Inspect muscle groups, ligaments and bones separately.

   The kinematic, contact, attachment and surface checks pass. Fixed-angle images show how the change affects the silhouette and its transition into motion.

## Check

Run `npm test` and review both the compact and refined surface at joint extremes. Identify a difference from the reference that remains. See `docs/rig.md` for the solve order.

## What it does not do

This workflow does not recover hidden anatomy from a photo or establish physiological force or tissue values.

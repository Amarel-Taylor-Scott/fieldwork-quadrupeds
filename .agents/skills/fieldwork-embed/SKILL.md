---
name: fieldwork-embed
description: Embed a Fieldwork quadruped in a web page, add a layer wipe, or package and test the standalone motion, comparison and story viewers. Use for Three.js integration and offline verification.
---

# Fieldwork Embed

Work from the Fieldwork checkout. Use the web component for small examples or the ESM interface for an existing Three.js scene.

## Steps

1. Run `npm start` and inspect `examples/starter.html` and `examples/sections.html` on loopback. Use `examples/animal-stage.mjs` from the same root as `src`, `config`, `vendor` and `assets`.

   The camera shows a moving rendered animal with no remote script, font or model requests.

2. Assign species and layer in the host page. Use `.currentTime` for an explicit seek. For two layers keep one pose, one camera and two scissor regions. Respect pause and reduced-motion preferences.

   Dragging across a paused frame changes the visible layer without advancing time. Switching species and reconnecting mounts exactly one active canvas.

3. Run `python3 -m tools.check_embed` for the examples. Build a single file with `python3 -m tools.bundle --story --output NEW.html`, then `python3 -m tools.verify_release NEW.html`.

   The exact bytes respond offline with cache disabled. Motion, camera changes, comparison controls, CSV output and a narrow screen all pass.

4. Before sharing, inspect tracked paths and the final archive. Keep the code notices with the viewer. Use a clean working directory, then record the artifact hash and compare it to an independent download if publishing was requested.

   The package contains only intended source, original media, approved numerical observations and dependency notices. No private research export or browser data is present.

## Check

Return the smallest working integration, the tested browser and any limitations. A clock moving beside an empty canvas is a failed preview.

## What it does not do

It does not make a public repository, alter a profile or deploy a site by itself.

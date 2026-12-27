# One pose, seven tissue groups

A positive Y axis points up. In the local bind pose the animal faces negative Z. A cast member owns a Three.js group for world placement. Keep its motion separate from the body frame. In the studio the animal stays near the origin while the ground scrolls.

## Trace a step

1. `src/rhythm.mjs` evaluates the clock, phase, contact state, breath, blink, gaze and head targets. The guide for a measured stride is conditional on both the species and action. A signal can take over the clock.
2. `src/acting.mjs` evaluates gestures and travel in story time. It calculates the next support anchor from the center of stance in the world frame. A stop interpolates toward a quiet footprint while the leg is airborne. The weight shifts over that footprint.
3. `src/articulation.mjs` solves the axial chain, supporting shoulder or hip, elbow or knee, carpus or hock, distal lever and paw. If the foot is too far away, it first lowers the torso to stay within reach. The neck has eight driver stations. One head transform carries the eye charts, ear bases and jaw pivot. Limb indices are left fore, right fore, left hind and right hind.
4. `src/contact.mjs` bends the loaded segment and changes the effective length at the joint. The paw rolls around a moving pivot, folds during swing, spreads the digits under load and compresses the pads. The contact solver samples vertices on the underside. The claws and pads follow the same pose. A straight toe line frozen to the ankle will fail visually at release.
5. `src/tissue.mjs` blends six nearby drivers per vertex with dual quaternions. A pin field, strain, soft tissue response and tangential glide determine how much a region follows the skeleton. Elastic motion uses elapsed time. Edge and orientation corrections constrain the surface. The optional C++ kernels in `native/` run the same deformation in WebAssembly.
6. `src/balance.mjs` combines the mass and location of the moving groups. The studio shows the support polygon and projected center of mass. Changes to tissue or digestive load also feed a bounded front-to-rear bias into the next solve. This is an illustrative mass model with authored weights. The solver is kinematic and cannot predict loss of balance, impact forces or injury.

The muscle, fat and skin surfaces share connectivity. Fat can slide and compress under tightly or loosely attached skin. The tail has a structural taper inside the coat. The fur envelope and guard hairs preserve the broader silhouette. The two sets of material points share the same pose. `src/lamina.mjs` estimates the space available for flesh from the divergence of nearby normals. It reduces local offsets when an inner face would fold over. `src/sections.mjs` uses coordinates from the rest pose to place fascicles around the eyes and jaw, divide the abdominal wall and add fine texture to the fat and skin. The muscle tint responds to local surface stretch. The inner structures, muscles and organs use separate rigid or deformable shapes and can intersect one another. The joint model is not a volumetric finite element solve.

| In the studio | Code to inspect | Look for |
| --- | --- | --- |
| Bone | `src/anatomy.mjs`, `src/forms.mjs` | Skull, moving mandible, pelvis, vertebrae, ribs and digits |
| Ligament | `src/contact.mjs`, `src/anatomy.mjs` | Changing spans and color with joint strain |
| Muscle | `src/fascia.mjs`, `src/insertions.mjs`, `src/wall.mjs` | Surface sheet, separate bundles, deeper attachments and abdominal wall |
| Fat and skin | `src/tissue.mjs`, `src/projection.mjs` | Compliant regions, contact, the hip fold, neck and shoulder |
| Fur | `src/pigment.mjs`, `src/fibers.mjs` | Rest-space markings and hair roots on moving triangles |
| Organs | `src/viscera.mjs`, `src/balance.mjs` | Breathing, heartbeat, digestive fill and mass shifts |
| Eyes and muzzle | `src/optics.mjs`, `src/jaw.mjs`, `src/labial.mjs`, `src/expression.mjs` | Closing lids, iris parallax, nasal patch, lips and whisker roots |

## Use the rig in Three.js

Import from an HTTP origin serving the project. Use the exported `T` if your page has no Three.js instance. The embedded examples also take care of resize, pause, renderer lifetime and visibility.

```js
import {T, openLibrary} from './src/index.mjs';
import {cameraRig} from './src/camera.mjs';
import {habitat} from './src/habitat.mjs';

const lib = await openLibrary();
const animal = await lib.create('fox', {quality: 'compact'});
const renderer = new T.WebGLRenderer({antialias: true});
renderer.setSize(960, 540);
document.body.append(renderer.domElement);
const scene = new T.Scene();
scene.add(animal.root);
const rig = cameraRig(lib.settings);
rig.camera.aspect = 960 / 540;
rig.camera.updateProjectionMatrix();
rig.set('side', true);
const stage = habitat(scene, lib.settings.display, lib.settings.stage);
stage.change('studio');
const start = performance.now();
renderer.setAnimationLoop(now => {
  animal.step((now - start) / 1000, 'trot');
  rig.update(animal);
  stage.update(animal, rig.camera, rig.elevation);
  renderer.render(scene, rig.camera);
});
```

To stop, call `renderer.setAnimationLoop(null)`, then `animal.dispose()`, `stage.destroy()` and `renderer.dispose()`. Remove the canvas if you own it.

- `animal.poseAt(seconds, action, options)` clears motion history before a seek. `step` integrates sequential samples. Both return mutable pose objects. Clone coordinates before storing a frame for comparison.
- Set `animal.show('muscle')`, then pass `{dissection:'surface'}`, `{dissection:'bundles'}` or `{dissection:'deep'}` to the next sample. Pass `true` as the second argument to `show` to isolate a group. Additional views include `cut` and `pins`.
- For an ablation use `{flex:0}` to suppress the compliance gain, `{roll:0}` to suppress the paw roll gain, `{stance:0}` for the original quiet pose, or `{transfer:0}` to turn off the species gait fit. Some kinematic contact adjustments still operate at zero gain. Use identical control inputs and timestamps for paired renders.
- `animal.coat(1)` changes the pigmentation. `animal.fur.texture('rain', [1,1,1])` sets the finish and the micro, meso and macro texture gains. The six finishes are field, winter, summer, rain, dust and frost.
- `animal.passes.set(camera,{guards:false})` leaves shorter hair visible in that camera. Set passes for every camera used with the rig. The full set of names is in `config/visibility.json`.
- For selective occlusion on a paused frame use `animal.passes.shade(camera,'face','portrait',true,animal.revision,localEye)`. Obtain `localEye` via `animal.root.worldToLocal(camera.getWorldPosition(new T.Vector3()))`. Call again with `still=false` before live playback. Shade immediately before each view since the lighting buffer belongs to the rig. Inspect `animal.passes.stats` for real rays, vertices and hits.

`compact` uses the base mesh. `studio` and `cinema` refine the same surface to four times the triangle count. Hair density, strand shape and shadow sampling also depend on the quality. The studio uses real-time shading. The optional visibility pass shoots short occlusion rays against the deformed base coat envelope and transfers the result to the displayed geometry. Corneal highlights use a local environment probe and an approximate refracted view of the iris. Neither effect computes global path tracing.

## Follow a facial attachment

The [fox socket](../src/socket.mjs) carries the eye with the skull. Its outer rim follows live skin triangles. At closure the two lid margins share one line. The short hairs at each corner have their own moving roots. Turn off guard hair and inspect the inner corner under moving light to tell a floating strand from a highlight. Other profiles retain their established eye model until a corresponding entry is added to [the gaze settings](../config/gaze.json).

The [lip surface](../src/labial.mjs) uses one angular coordinate around the front and sides of the muzzle. Each vertex samples the deformed face. This keeps the whisker pads and the front of the mouth on one continuous path as the jaw opens. Check both resolutions. A small muzzle can fold the corners even when the fox looks clean. [The portrait study](portrait.md) separates the parts inferred from footage from the artistic choices.

## Add or adjust a species

Branch first. See [the rig skill](../.agents/skills/fieldwork-rig/SKILL.md). Change a profile together with its indexed parameters. Each profile supplies dimensions, spine and neck, limbs, tail, skull, eyes, pads, coat variants and gait timing. Review the per-species entries in `config/mechanics.json` and `config/display.json`. Retain the same driver ordering. A species with a different number or arrangement of limbs would require changes to the solver and tests.

```sh
python3 -m tools.envelope
python3 -m tools.structure
npm test
node tools/audit.mjs fox
node tools/audit-tissue.mjs fox
node tools/audit-face.mjs --refined fox
```

The builders regenerate project assets in place. A full envelope bake updates the mesh manifest. A named bake is only a preview. Profile changes require rebuilding both the envelope and structural shapes. Material geometry changes require the envelope. Changes confined to `config/forms.json` require structural shapes. For common coat or light changes no mesh rebuild is needed. Refresh the storyboard if the film's look changed.

The bake samples smooth unions of body volumes, constructs a closed surface and records attachments in bind space. The topology test checks one connected component with oppositely oriented edge pairs. A frame test for triangle orientation does not rule out every possible self-intersection. Inspect oblique and underside views, especially on a crouch and a sharp turn.

## Reference points

- [Canine thoracic limb coordinates](https://pubmed.ncbi.nlm.nih.gov/36584696/) motivated checking joint frames and limb angles separately. [Bone strain and gait](https://pubmed.ncbi.nlm.nih.gov/3746195/) and [canine segmental inertia](https://www.sciencedirect.com/science/article/abs/pii/S109002330800213X) provide context for load and mass controls. The implementation uses artistic parameters.
- [Animal Diversity Web’s fox skull](https://www.animaldiversity.org/collections/contributors/phil_myers/ADW_mammals/specimens/Carnivora/Canidae/vulpes_vulpes/lateral/) and [Minnesota’s veterinary anatomy notes](https://vanat.ahc.umn.edu/vanatpdf/GrossAnatLectNotes.pdf#page=30) are useful for silhouette and internal relationships.
- The University of Minnesota’s [forelimb study](https://vanat.ahc.umn.edu/carnLabs/DissectSteps/Lab02DissSteps.pdf) and [abdominal wall](https://vanat.ahc.umn.edu/carnLabs/Lab08/Img8-5.html) informed the shoulder and abdominal groupings. Colors and surface patterns are illustrations. The same pattern layout across species is an approximation.
- For facial proportions compare the [red fox portrait from Will County](https://www.reconnectwithnature.org/news-events/the-buzz/creature-feature-cunning-clever-red-fox). For the shoulder, planted foreleg and dark brush, see [the University of California’s fox photograph](https://www.universityofcalifornia.edu/news/genetic-rescue-rare-california-red-fox). These photographs are outside references. No photo is embedded in the rig.

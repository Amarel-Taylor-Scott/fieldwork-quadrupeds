# River otter swimming

The swimmer uses the same skeleton, skin, digits, pads and fur as the walking otter. It has an independent local stroke clock. The surrounding scene moves and turns the animal as a whole.

[Frank Fish’s 1994 study of river otters](https://doi.org/10.2307/1382481) describes several paddling modes and a transition through simultaneous hind strokes into a vertical body and tail wave. The surface study here uses one of those modes, a four-limb paddle. The transition draws on that observation. The joint paths, timing, wave amplitudes and waterline are artistic choices. They have no fitted motion capture or hydrodynamic force model behind them.

## Use the motion

Load [the stroke settings](../config/paddling.json) once. Use the normal library and otter instance from [the rig guide](rig.md).

```js
const swim = await (await fetch('./config/paddling.json')).json();
const animal = await lib.create(swim.profile);
animal.coat(1);
animal.poseAt(0, 'walk', {swim});
function advance(seconds, paddle, dive) {
  return animal.step(seconds, 'walk', {swim, paddle, dive});
}
```

Omit `swim` to use ordinary motion. A seek with `poseAt` clears tissue history. Continue forward with `step` for elastic movement. The returned pose changes in place. Copy any coordinates you need for later comparison.

| Input | Effect |
| --- | --- |
| `paddle` | At 1 the limbs perform the full stroke. At 0 the paws trail and the tail drifts. |
| `dive` | At 0 the head stays up and the paws alternate. At 1 the neck straightens, the forelimbs tuck in, both hind feet push together and the spine and tail flex vertically. |
| `swimPhase` | Optional phase in cycles. By default the stroke count is seconds multiplied by `rateHz`. Supply the integrated phase when the scene changes tempo. |

The local Y axis points up. Travel points down negative Z. For still water at world Y zero and unit scale, a level otter has `animal.root.position.y = -swim.waterline`. Apply dive depth and trajectory pitch to the root in the scene. Scale the local waterline offset along with the animal. The default waterline is 0.57 rig units.

## Inspect the stroke

The sequence for each limb lists outward reach, downward reach, backward reach, distal lever angle and paw pitch. The first three values are offsets from the moving shoulder or hip in rig units. Both angles use radians. The periodic cubic curve closes across the catch. The common elbow and knee solve preserves the link lengths. A free paw placement bypasses the rolling ground pivot. The toe pads follow the complete paw rotation. Submerged skin and claws can cross the old floor at local Y zero.

The left fore, right fore, left hind and right hind limbs appear in that order in `pose.links`. Each `chain` contains the proximal joint, elbow or knee, wrist or hock, and paw. The normalized `phase.drive` and `phase.fold` values indicate the push and recovery portions of the stroke. They are visual cues. Ground pressure stays zero. Each `pose.tail` point advances one link along a direction that changes later at stations nearer the tip.

## Local checks

Run `node --test tests/paddling.test.mjs` from the repository root. The following are internal measurements from the compact otter on 27 December 2026 UTC.

- At 480 positions over one authored surface cycle the nose centre ranged from Y 0.675 to 0.704. Tail-tip travel along Y was 0.154 rig units for the surface stroke, 0.251 for the dive and 0.028 for the glide.
- Across 16 instants each for surface, glide, dive and a blend, the skin, fat and muscle sheets had zero reversed triangles relative to the transported normals. This local orientation test does not detect every possible self-intersection.
- At 0.59 seconds the fox and otter each matched revision `5729fb2` for walk, run, slope, jump, rest, trot, sniff and look. The comparison used the binding matrices and the bytes of the four surface arrays and toe pad and claw geometry. It checks one instant per clip.

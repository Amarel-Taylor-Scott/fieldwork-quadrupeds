# Deliver an animated 3D asset someone else can use

Start with the destination. A film editor needs a shot that holds up as the camera moves. A game developer needs a model that can follow a new path. The [river study](../river/index.html) gives us both jobs in one example. The fish travels through a scene in the film. The [downloadable trout ](../river/download.html) swims in place so a developer can decide where it goes.

This chapter follows one asset from a short brief to a checked handoff. Use the same sequence to make a fox turn, a seedling unfold or a character pick up a tool. Change the motion checks to match the subject.

## Write the acceptance test before drawing

Imagine the receiver opening the file in an empty scene. What will they try first? Write one sentence describing success. For this example, the developer can load one GLB, play the Swim clip on repeat and steer the model along a new path without its motion jumping at the join.

Agree on the following choices with the person who owns the receiving scene. If you are both people, write the answers down anyway.

| Choice | Trout example | Why it matters |
| --- | --- | --- |
| Orientation | Positive X faces forward and Y points up | A path follower can point the nose down the line |
| Scale | Two model units from tail to nose at rest | The receiver can choose a real size |
| Translation | The receiving scene owns travel | Playing a clip and advancing a path together can double the speed |
| Appearance | Embedded skin and fin textures, plus vertex colors | A missing texture folder cannot break the transfer |
| Motion | One repeating stroke with changing body shape | The editor can adjust speed without changing the route |
| Compatibility | A player that animates morph target weights | Some importers display only the first pose |

A small brief helps a coding agent too. Give it the source revision, the outputs it may write and a measurable failure to look for. Give it a separate output directory for every attempt. Keep a known working export available while reviewing its replacement.

## Make the silhouette readable

Block out the largest masses before adding small details. Check the side, top and front views with a plain background. For a swimming body the side view reveals the taper into the tail. The top view shows width, the connection between head and trunk, and where a turn begins. A front view exposes misplaced paired fins.

In the trout model, each body section has a position along the spine, a center height and two radii. Interpolating these sections produces the skin. A separate set of curves defines the roots and edges of fins. Adjust one section, then check both neighboring sections. A smooth side profile can still hide a pinched top view.

Give separate moving or shaded parts useful names. The exporter gives mirrored parts distinct suffixes so each animation track can bind to one object. Track names matter when the receiving application looks up a mesh by name.

## Build movement from a repeatable pose

Keep a copy of the resting vertices. For any requested time, start from those coordinates and apply the motion for that time. This lets a reviewer scrub from the tail’s left extreme to its right extreme and back to exactly the same shape.

The river model integrates the direction of the spine along short sections. Each section keeps its length while the changing direction carries a bend toward the tail. The head moves less than the tail. The fin roots, mouth, eyes and gill lines follow the same moving body. Check the attachments at the largest bend because a small gap can disappear in a straight pose.

Try these checks on a new subject.

1. Set motion strength to zero. Measure the rest bounds and look for holes on both sides.
2. Sample a full cycle. Track one identifiable point on the most mobile part, such as the end of a tail.
3. Return to an earlier time after trying several different poses. Compare the coordinates with the first visit.
4. Pause at maximum bend. Check that the surface still shades smoothly and that small details stay attached.
5. Play two cycles in a row. Watch the direction and speed at the join. Identical end positions alone can hide a sudden change in speed.

## Separate the effects of motion and lighting

Use the [paired films](../river/compare/index.html) to see how an edit changes the result. Hold the camera path, frame times and subject placement steady. First compare the complete scene with the same setting and a rigid fish. Watch where the tail passes the nearest stone. Then compare the moving subject in the river with the moving subject on a plain background. Look at the outline of the far fin and the surface highlights.

Ask a reviewer about one decision at a time. A useful note says that the near fin disappears against a bright patch halfway through the turn. That gives the artist a frame to inspect and a reason to change the light. Record which film the reviewer saw, the timestamp and the observation. Keep internal opinions separate from feedback by outside users.

Add sound after agreeing on the timing. Keep a silent cut and separate effects and music tracks when available. A reviewer can then check the motion without audio cues. For a short loop, listen across the join as well as watching it.

## Bake the motion into a portable file

The browser model computes its shape continuously. To deliver a file, sample the shape at a set of times. Each morph target stores a change in vertex position and surface normal. During playback, weights blend those changes into the base mesh. The number and order of the vertices must stay fixed.

The trout uses one base pose and eight additional poses. A final key returns the weights to zero. Its cycle lasts about 0.762 seconds, using the study’s nominal 21 strokes in 16 seconds. The interactive shot also varies the stroke and follows a course. The exported clip gives the receiving scene control of those choices.

To reproduce the file, work in a fresh copy of the river study. The [export instructions](https://github.com/Amarel-Taylor-Scott/fieldwork-quadrupeds/tree/main/outdoors/river/export) describe the browser and dependency setup. From the river folder, with those dependencies installed, run the following in a terminal.

```sh
out="$(mktemp -d)"
python3 -B export/bake.py "$out/trout.glb" > "$out/checks.json"
cat "$out/checks.json"
```

Keep the output and its report together. The export script refuses to replace an existing model. If you change the number of targets or the amplitude, give the next run a fresh directory. Compare its file size, largest motion error and performance in the intended player.

## Open the delivered bytes

Test the saved format through a loader. A preview of the authoring scene cannot show what the export process lost. The trout builder loads its generated binary through Three.js before saving. It plays the animation, checks the embedded body colors and fin opacity, and compares all 13,163 vertices against the procedural source at every key and halfway between keys.

In the recorded export, the largest midpoint difference was about 0.01438 model units, roughly 0.72% of the rest length. The sampled tail tip traveled about 0.444 model units from side to side. The final pose matched the first. The file occupied 5,101,268 bytes. These checks describe the tested file and playback path. They leave open what a different engine will draw and how quickly a particular phone will play it.

Before delivery, import the file into the intended application. If the shape appears motionless, check that the clip is playing, that the program updates its animation clock, and that the importer supports animated morph weights. If the body moves but the face stays behind, inspect track names. If the fins turn opaque, inspect material transparency and the receiving renderer’s sorting.

## Leave a handoff that fits in one message

A useful handoff for this version reads as follows.

> Open the [trout GLB](../river/download.html) and repeat Swim. The fish faces positive X with Y up. The rest length is two model units. Move the parent along your route. The clip supplies the body movement. We checked the exported animation and colors in Three.js. Please check fin transparency in your target player before approving the shot.

Use the [asset handoff sheet](templates/asset-handoff.txt) for each release. Save the exact source revision, license information, commands, output digest, measurements and remaining questions beside the model. When a replacement fails, restore the previous file and pair its report with it. Keep the unsuccessful example for the next [experiment](experiments.md). Its failing frame often makes the best new test.

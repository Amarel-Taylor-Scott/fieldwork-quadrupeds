# Fieldwork

**[Follow a river otter underwater](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/current.html)**. Watch the front paws fold as the hind feet take over. Pause the dive, turn the camera and peel back the coat.

[![A river otter paddles, dives beneath the surface, glides over stones and rises to breathe](media/current.webp)](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/current.html)

[Watch the 1080p film](https://github.com/Amarel-Taylor-Scott/fieldwork-quadrupeds/releases/download/current-v1/Below-the-Current.mp4) · [Watch the layers change](https://github.com/Amarel-Taylor-Scott/fieldwork-quadrupeds/releases/download/current-v1/Otter-Layers.mp4) · [Open a cutaway](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/current.html?mode=Paddle&layer=cut&at=6.44) · [Download the offline viewer](https://github.com/Amarel-Taylor-Scott/fieldwork-quadrupeds/releases/download/current-v1/Fieldwork-Current.html)

[Studio handbook](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/outdoors/handbook/) · [Swim the course](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/outdoors/river/) · [Compare four films](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/outdoors/river/compare/) · [Six motion experiments](https://github.com/Amarel-Taylor-Scott/awesome-motion-learning-animation-rigging-skills-and-frameworks/tree/main/fieldwork-lab/)

[Trail map and garden planner](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/outdoors/) · [Experiment kit](https://github.com/Amarel-Taylor-Scott/awesome-motion-learning-animation-rigging-skills-and-frameworks/tree/main/fieldwork-lab) · [Compare motion models](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/outdoors/motion.html)

**[Where will the fox put its paw?](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/forecast.html)** Compare a prediction with hand-marked toe positions in snow. At 100 ms, try **Biggest miss**. Then open **Edit the model weights** and set all three inputs to zero. The prediction becomes the average displacement observed during training.

**[Motion lab](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/)** · **[Stride comparison](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/compare.html)** · **[Anatomy slider](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/examples/sections.html)** · **[Downloads](https://github.com/Amarel-Taylor-Scott/fieldwork-quadrupeds/releases)**

**[Watch the fox close just one eye](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/portrait.html?take=rest&view=match&frame=2237)**. In **Lighting & detail**, turn off **Independent lids and ears**. Look at the other eye and the ear above the closing one. Turn the setting back on, switch to **Eye** and step through the blink with the arrow keys.

[![A fox turns toward the camera, tucks one ear back and closes one eye](media/glance.webp)](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/portrait.html?take=rest&view=face&play=1)

[Watch Between Glances in HD](https://github.com/Amarel-Taylor-Scott/fieldwork-quadrupeds/releases/download/v4.3.0/Between-Glances.mp4) · [Open the blink study](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/portrait.html) · [How the measurements changed the rig](docs/portrait.md) · [Get the offline viewer](https://github.com/Amarel-Taylor-Scott/fieldwork-quadrupeds/releases/download/v4.3.0/Fieldwork-4.3.html)

Fieldwork is a Three.js animation project with seven editable animal profiles. The films, the motion lab and the examples share a rig. Pick a fox, dog, cat, bear, squirrel, otter or capybara. Watch a foot leave the ground, isolate a tissue, inspect an eye in close-up, then use that actor in a scene of your own.

A fox, a squirrel and one very small prop. **[Watch A Small Return](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/story.html)**, then stop the shot, move the camera or change what the fox does next.

[![A fox bends to nudge an acorn back across a woodland clearing](media/return.webp)](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/story.html)

Play the rendered film in [HD](https://github.com/Amarel-Taylor-Scott/fieldwork-quadrupeds/releases/download/v4.0.0/A-Small-Return-HD.mp4) or [4K](https://github.com/Amarel-Taylor-Scott/fieldwork-quadrupeds/releases/download/v4.0.0/A-Small-Return-UHD.mp4). Both are silent MP4 files. The [interactive story](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/story.html) lets you change the shot.

**[Follow the fox in snow](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/?clip=sighted&camera=side&stage=snow)**. Watch the pause, then [stop on the head turn](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/compare.html?take=walk&variant=sighted&axis=headSlope&lens=follow&frame=83). The [new study](docs/snow-walk.md) follows where each paw lands and why a change to the wrist also changed the skin around the elbow.

## Run it

Use a recent browser with WebGL 2. The [portrait edition](https://github.com/Amarel-Taylor-Scott/fieldwork-quadrupeds/releases/download/v4.3.0/Fieldwork-4.3.html) includes the blink study, river swim, paw forecast, motion lab, stride comparison and story studio in one HTML file, together with geometry, measurements and Three.js. Download it and open it locally. No internet connection is required. If live playback is slow, choose compact detail or play the rendered film.

To change the source, use Python 3.11 or newer in a local checkout.

```sh
git clone https://github.com/Amarel-Taylor-Scott/fieldwork-quadrupeds.git
cd fieldwork-quadrupeds
python3 -m tools.site
```

Open [localhost on port 8404](http://127.0.0.1:8404/). The supplied server serves the studio and its assets on loopback. The viewer uses no package manager, API key or external asset service. To build an offline copy run `python3 -m tools.bundle --story --output dist/MyStudio.html`.

## Swimming and motion learning

[![The same movement seen through skin, muscle, bones and a cutaway](media/otter-layers.webp)](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/current.html?mode=Paddle&layer=bone)

The swimmer follows a hand-authored path. The [stroke guide](docs/paddling.md) shows how to direct it, and [Below the current](docs/current.md) explains the camera, renderer and repeatable checks. Try [rebuilding missing paw positions](https://github.com/Amarel-Taylor-Scott/awesome-motion-learning-animation-rigging-skills-and-frameworks#rebuild-a-swimming-stroke) on a second hand-drawn path.

The [fox experiment](docs/forecast.md) learns from the earlier part of a single recording. On 27 overlapping windows in the later part of that shot, its 100 ms predictions missed by 24.18 pixels on average. The strongest simple comparison missed by 28.32 pixels. The learned rule did worse on 10 of those 27 windows. Performance on a new recording is unknown.

## Three more ways to explore

### 1. Look beneath the coat

[![A single running fox with muscle on one side of a movable divider and fur on the other](media/layers.webp)](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/examples/sections.html)

Use the slider to reveal the moving muscle surface. In the lab, switch between bone, ligament, muscle, fat, skin, fur and organs. Inspect the abdominal wall and facial attachments, compare paw roll with a rigid control or move the estimated mass center by changing digestive load. The tissue model is an animation approximation. It has no veterinary or diagnostic use.

The base mesh has 24,720 triangles per animal. The finer surface has 98,880. Layer thickness decreases at tight bends. A separate coat volume lets the living tail taper inside the brush. Short hair, guard hair, whiskers and eyes have independent camera masks. Optional short rays estimate nearby occlusion while paused or rendering.

[How the rig works](docs/rig.md) · [First embedded animal](examples/starter.html) · [Profile settings](config/profiles.json)

### 2. Check the stride against observations

[Follow a forepaw through the swing](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/compare.html?take=flight&variant=sighted&axis=trailOtherFore&frame=115&lens=follow&view=skin) or [select a pair of prints](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/compare.html?take=trail&variant=trace&frame=109&axis=trailHind). Across twelve later swings in the snow recording, the updated paw path was closer to 67 horizontal measurements and farther from 10. [Following prints](docs/snow-walk.md) shows the intermediate models and the evidence used to revise them. This comparison measures a reconstruction of the same shot.

[![A hind leg folds up under the fox. The second pose is closer to the filmed marks.](media/stride-detail.webp)](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/compare.html?take=posture&axis=rearAngle&lens=follow&frame=776)

**[Follow the hock at frame 776](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/compare.html?take=posture&axis=rearAngle&lens=follow&frame=776)**. A fox can keep a foot still while the joint above it turns. In the last two swings of one recording, the average angle error fell from 9.32° to 3.94° on the 16 frames with a visible lower leg. The design used those swings during development. [Five swings](docs/five-swings.md) also covers a second recording, the changes that made things worse and how to repeat the comparison.

Switch to **Muscle** or **Bone**, change the measurement, or use **Frame link** to send the same pose to a collaborator.

The comparison reads the actual rig at each study time. Select *Fox · Front reach* to see why matching the angle of a folding paw can still put it in the wrong place. On *Cat · Second walk*, switch from *Transfer* to *Timed step* to see the difference a measured landing can make. Export a CSV to repeat the calculation.

The fox trot and cat walk use recorded landmarks. A separate dog experiment forecasts eight paw coordinates 100 ms ahead. A fox classifier estimates activity from existing tracks. The bear, squirrel, otter and capybara use hand-authored motion. The public viewer works without original footage or training files.

[Measurements and regressions](docs/motion.md) · [Training and rollback](docs/training.md) · [Checks and limits](docs/checks.md)

### 3. Direct a short film

*A Small Return* runs for just under 49 seconds across 15 shots. Scrub to the nudge, adjust Fern’s gaze and follow the acorn from her nose to Bramble’s paws. Export a new timeline as JSON. A separate renderer can make a still, a single shot or a complete silent MP4. Long renders can resume from verified segments.

[Directing guide](docs/film.md) · [Editable story](stories/a-small-return.json) · [Camera and performance code](src/sequence.mjs)

## Build on it

Place this example in a page at the root of the checkout. For a complete HTML example see [starter.html](examples/starter.html).

```html
<script type="module" src="./examples/animal-stage.mjs"></script>
<fieldwork-animal species="fox" view="side" action="trot"
                  stage="grove" rate="0.5"></fieldwork-animal>
```

Start with [CONTRIBUTING.md](CONTRIBUTING.md). It includes tests and eight focused [agent skills](.agents/skills). A useful contribution can be one measured paw landing, a material that reads better in motion or a small story with a visible cause and effect.

## Credits

Original implementation and procedural animation under the [MIT License](LICENSE). Three.js r187 is included under its [MIT license](vendor/THREE-LICENSE.txt). The dog demonstration uses transformed coordinates from [Lifelike](https://github.com/Tencent-RoboticsX/lifelike-agility-and-play#motion-capture-data) with the [upstream notice](vendor/LIFELIKE-NOTICE.txt). External references and optional research datasets have their own terms. [Motion](docs/motion.md), [training](docs/training.md), [anatomy](docs/rig.md), [blink study](docs/portrait.md) and [film](docs/film.md) list sources and how each was used.

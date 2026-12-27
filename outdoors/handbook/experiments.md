# Find out whether a motion edit helped

A wolf is supposed to trot for four seconds. In one render it makes 30 footfalls. In a slower preview it makes 14. Both clips look like a trot. Which part changed?

Start with the clock. In this example the motion engine accepts at most 50 milliseconds per update. A preview that draws ten frames per second has 100 milliseconds to account for on each frame. A single update discards part of that time. The [Fieldwork clock experiment](https://github.com/Amarel-Taylor-Scott/awesome-motion-learning-animation-rigging-skills-and-frameworks/tree/main/fieldwork-lab/extras/animal) kept the preview at ten frames per second and ran the simulation at 60 updates per second. At the end of the test the footfall order, final pose and distance matched the reference.

That is a useful result because it tells an animator where to work. Redrawing the paws would have left the timing problem in place.

## Choose the right level of evidence

The [experiment kit](https://github.com/Amarel-Taylor-Scott/awesome-motion-learning-animation-rigging-skills-and-frameworks/tree/main/fieldwork-lab) records 65 projects. Each has a reference to a particular source revision, a file and a code name. A source check can tell you whether you have the file the study describes. It cannot tell you how well that code performs.

Six projects have executable comparisons. Their results come from local programming tests on 27 December 2026 UTC. Read the units and the scope of each row before using a number in a brief.

| Question | Observed change | Cost or limit |
| --- | --- | --- |
| Does a wolf keep pace at a low drawing rate? | Travel rose from 4.378 to 9.250 meters in four seconds. Footfalls rose from 14 to 30. | The clock ran 240 updates in place of 40. One simulated wolf supplied the reference. |
| Does a line follow a generated hill? | Root mean square vertical error fell from 8.565 mesh units to below 0.00001 across 1,428 ray checks. | The method uses the regular grid and its known diagonals. |
| Does a route cross a ridge without cutting through it? | The largest miss fell from 0.75 mesh units to zero. Route length rose from 1.5 to about 2.12132. | The scene has one height at each horizontal position. |
| Can a three-link chain reach a fixed point more accurately? | The largest tip miss across four targets fell from 15.764 mm to under 0.065 mm. | The solver used two to six calls for each target. |
| What happens if two unequal links fold too far? | The largest case of root mean square joint error fell from 532.945 mm to below 0.000008 mm. | The test deliberately requested positions inside the closest reach. |
| Can a soft mesh hold its volume when pressed? | The largest case of root mean square volume error fell from 7.5923% to under 0.0138%. | Eight volume passes ran during one substep on two tetrahedra. |

The last three studies use different test inputs from the first three. The numbers cannot be added into a single percentage improvement. Choose the row that describes the problem you see.

## Replay a recorded decision first

Start from a copy of the [motion guide repository](https://github.com/Amarel-Taylor-Scott/awesome-motion-learning-animation-rigging-skills-and-frameworks). Open a terminal in its main folder. The first exercise needs Python 3.11 or later. It reads saved measurements and applies the selection rule again.

```sh
cd fieldwork-lab
work="$(mktemp -d)"
python3 -B test_lab.py
python3 -B rounds/replay.py > "$work/history.jsonl"
cmp "$work/history.jsonl" rounds/history.jsonl
```

A successful comparison means the same observations led to the same decisions. The saved history also names the previous method, the candidate and the method to restore. If the comparison differs, keep both files and inspect the earliest differing decision. Check the revision and settings before blaming the algorithm.

The recorded terrain run began with heights at the route endpoints. It tried a midpoint, then 16 uniform intervals, then every triangle crossing. Each change reduced error under the selection rule. A final attempt used eight uniform intervals to reduce sampling work. Accuracy suffered, so the triangle crossings stayed active.

The two sets of three seeds in that run were used repeatedly to choose changes. A claim about a new landscape would need new examples. The [trail atlas](../trails/index.html) illustrates a related drawing problem using a different dataset and different units. Its historical lines do not serve as ground truth for the generated hills.

## Generate new measurements from the pinned code

Stay in the experiment kit folder. This example copies the [three additional studies](https://github.com/Amarel-Taylor-Scott/awesome-motion-learning-animation-rigging-skills-and-frameworks/tree/main/fieldwork-lab/additions) into a separate directory. The tested setup used Node 22.22.1, Three.js 0.187.0 and esbuild 0.28.2. Review the pinned sources, their terms and the code you are about to run. The loader executes third-party code in the Node process.

```sh
trial="$(mktemp -d)"
cp -R additions "$trial/run"
cd "$trial/run"
npm install --ignore-scripts --no-audit --no-fund
python3 -B fetch.py inputs
node --test checks.test.mjs
node measure.mjs inputs replay
diff -r measurements replay
```

The downloader fetches five small source files. It checks each file against its recorded digest. The loader checks again before importing. A digest confirms which bytes you received. Read the code to decide whether you want to run it. Once the files and dependencies are available, the measurement step can run offline.

The tests check stored evidence, input handling and rollback. The measurement command actually calls the solvers. An empty diff means the measurements matched the saved files byte for byte. If your machine produces different last digits, inspect the largest difference and check whether any decision changed. Keep the raw runs from both environments.

## Read a single case before reading an average

Open `replay/converge.json`. For each target, `before` is the distance from the tip after one solve. The field `after` is the distance after the accepted calls. Those fields use millimeters. The individual scores under `trace` use meters. Multiply a trace score by 1,000 before comparing it with the table.

One check target began about 15.764 mm away and ended about 0.031 mm away. Six calls were enough to get below the trial tolerance of 0.1 mm. If the target moves each frame, a useful follow-up is to measure the change in elbow angle from frame to frame. A small endpoint miss can coexist with a distracting jump in the elbow.

In `project.json`, the reference is the middle joint at the closest physically reachable endpoint. With unequal links, the difference between their lengths sets the closest reach. The upstream helper accepts a minimum radius. The adapter calculates both bounds and supplies a direction when the requested displacement is zero. The remaining distance between the foot and an impossible request is a separate quantity.

In `relax.json`, each sample records the effect of another volume correction. The trial stopped after eight passes in every case. The largest individual cell error is checked alongside the average. Before using the same choice for a whole character, measure how much the edges stretch, how long the frame takes and what happens after many steps.

## Add a seventh comparison

Start a [paired study sheet](templates/paired-study.txt) for the next proposal. Choose an entry from the [source list](https://github.com/Amarel-Taylor-Scott/awesome-motion-learning-animation-rigging-skills-and-frameworks/blob/main/fieldwork-lab/SOURCES.md). Pick one for which you can run a small part of the real program and check the output independently. Read the project’s terms for code, data and weights separately.

1. Write the visible failure as a question. For example, how far does a planted paw slide while the body turns?
2. Define the reference. For that example, save the world position at the first planted frame. Define the contact interval from a separate annotation or a known event.
3. Declare a primary error and a second quantity that must stay within bounds. Measure horizontal slide in millimeters and check vertical penetration separately. Save the frame rate and the unit conversion.
4. Run the current version and one change with the same starting pose, inputs and clock. Include ordinary turns, a reversal and a short stop. Give each case a unique name and record why it belongs in its group.
5. Save both raw traces, the number of solver calls and the worst frame. Include the source revision, dependency versions, settings and exact command. Keep each failed case beside the successful ones.
6. Apply the decision rule. The kit requires a lower average error in each group and no worse primary or secondary error in any case. If performance cost matters to the decision, define its limit before comparing candidates.
7. After a change survives those checks, try a fresh motion sequence. Record what was still unmeasured before you update the [delivery handoff](process.md).

If a result surprises you, give the next person the smallest example that reproduces it. One short clip, one failing frame and a command that reaches that frame can save the next round of work.

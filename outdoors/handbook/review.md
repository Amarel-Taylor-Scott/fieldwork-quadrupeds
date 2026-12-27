# Teach the next cut what to keep

A trout moves across a shot. Its tail never bends. The background is convincing enough that some viewers might miss the problem. Put the same shot beside one with a traveling body wave and the question becomes easier to answer.

[Open the synchronized clips](../river/compare/index.html) and choose **Body motion**. Start muted. Watch the line from the gill to the fork in the tail. Scrub slowly through several strokes. Pick the version that better serves your shot and record one reason. Export the review before closing the browser.

## Give the comparison a purpose

For a river exhibit, the goal might be to show how the body bends during a stroke. For an identification plate, the goal might be to keep markings easy to count. A full environment can help the first job and interfere with the second. Give each review file a purpose and keep incompatible goals in separate files.

The four source films each contain 384 frames at 24 frames per second. The camera and the center of the fish follow the same path. The full cut has a soundtrack, and the comparison player mutes both sides. Each of the three pairs has a specific use.

| Pair | What changes | What to look for |
| --- | --- | --- |
| The whole scene | Body movement and setting | Does the simplest cut still explain the action? |
| Body motion | Undulation of the moving body and fins | Does the tail follow the trunk, or does the entire fish slide? |
| Depth and light | River, illumination, suspended flecks and background fish | Do nearby plants, distant fish and the main subject separate clearly? |

The third pair changes several things at once. A preference for the river cannot establish which of those changes mattered. Make another pair that changes only the lighting before spending a day refining the water.

## Make a useful mark

Pause where the difference is easiest to see. The **pull** side is the example you want the next version to approach. The **push** side shows the quality to move away from. Choose either direction. Use a neutral response if neither serves the brief. Skip a comparison when there is too little information to judge it.

Record the reason, the visible cue and a condition for the next cut. Here is a proposed note for the comparison with a rigid body.

> At the close pass, the eye advances and the tail holds the same angle. Keep the path of the eye. Bring back the delay between the middle of the back and the tip of the tail. Check the result with the background hidden.

The note names a part and a test. A direction like “add realism” gives a new animator little to check. When the flaw occurs in a single frame, record the time and describe the neighboring frames too. A still image cannot establish a timing problem.

## Send the choices back into the scene

Save the review, then follow **Apply to swim**. The link transfers the choices for the supplied pairs. It excludes your notes and local filenames. In the [live scene](../river/index.html), **Load reviews** also accepts the exported JSON.

The player knows which of two switches produced each supplied film. The first controls body movement. The second selects the river or the blank studio. For each pair the player adds the preferred settings and subtracts the rejected settings. When both sides share a setting it receives zero weight from that pair. A negative total turns the feature off. A tie uses the original setting.

For example, prefer the undulating fish over the rigid one, and the plain background over the river. Apply those two choices together. You should get a moving fish against paper. Turn the fish to see the tail from above. You can change the tail strength directly after applying the choices.

This is a small, reversible edit. The original films stay intact. The system does not fine-tune a generative video model or interpret the free text. Your reasons belong in the brief for the next pass.

## Bring a pair from your own edit

Use files you can review on your device. Match the start of the action before importing. The clocks share elapsed seconds. A lead-in on just one side can make a slower movement look better or worse through timing alone.

1. Replace either side, then the other if needed. Check that the opening poses refer to the same event.
2. Watch at normal speed, then slow down. Check the middle and the end. Only the overlapping duration can be judged together.
3. Save the choice, time and notes. Export JSON and keep the media beside it. Use distinct file names. A browser export does not contain the video bytes.
4. When returning to the job, import the JSON and reconnect the local files. Browser storage may disappear or be unavailable for a local page.
5. Review the exported file before sharing it. It can include file names and private notes. Use only the approved portions in a public issue.

The live switches apply only to the controlled examples. For a new pair the software cannot know what an editor changed. Keep that distinction when adding footage from another production.

## Rank a new render against the examples

The [offline comparison program](https://github.com/Amarel-Taylor-Scott/fieldwork-quadrupeds/tree/main/outdoors/river/ranking) can measure how closely a new cut resembles the two sides of saved preferences. Run this example from the river folder with Python, NumPy and FFmpeg.

```sh
python3 -B ranking/rank.py ranking/example-reviews.json --clips . --candidates river.mp4 rigid.mp4 flat.mp4 simple.mp4
```

The supplied review file demonstrates a preference. Nobody voted in a user study. Scoring source clips against themselves checks the direction of the calculation. For an independent trial, replace the candidates with new renders held out of the reference set. Before looking at scores, write down the feature you expect to improve. Have a reviewer compare the new renders without seeing the ordering.

A background change can dominate a subtle change in one moving fin. Inspect both the side-by-side playback and the individual measurements before selecting a winner. If the rank favors the wrong shot, preserve the failure. Create a closer pair, mask the distracting region in both source edits if appropriate, or change the test. Reusing the same footage makes the next run a replay.

## Close the loop

Record the selected cut, the previous cut and the evidence for replacing it. Keep the reference set, scoring version and review notes together. Save a rendered output and the settings that produced it. A reviewer should be able to recover the previous choice without guessing.

Use the [review worksheet](templates/review.txt) to plan another comparison or continue to the [experiment guide](experiments.md) for an example with numerical guardrails.

# Publish a version you can recover

An animated page can load while its model, audio or controls are broken. Treat each linked file as part of the release. Start with a record of the version that works today.

## Map the delivery

Write down the entry page, the assets it loads and the path a reader takes to the download. Test three routes. A visitor arrives from a search result in the middle of the guide. Another person opens the home page on a phone. An animator downloads only the GLB. Each person needs a recognizable title, a clear next action and enough context to interpret the result.

The [river study](../river/index.html) has separate deliverables. The browser scene includes the renderer and controls. The MP4 includes the camera and the sound mix. The GLB contains an in-place swim cycle. Loading the model in another tool will not reproduce the background, camera path or soundtrack. State that difference next to the download.

## Start from a known revision

In a shared repository, inspect the current branch, uncommitted work and remote history first. The example assumes an existing Git repository with a remote called origin and a branch called main. Commands in this section inspect the project and create a separate local working copy. Choose an unused directory and branch name.

```sh
git status --short --branch
git fetch origin main
git rev-parse origin/main
git worktree add -b study/review-pass ../study-review origin/main
cd ../study-review
```

Put the printed revision in the [release worksheet](templates/release.txt). Keep the previous files and measurements. If another author publishes while your job renders, compare again before integrating. In the Fieldwork release the fox portrait changed on the public branch while the river set was in production. Starting from the updated revision kept both changes.

## Review what is actually shipping

Check the list of staged paths, including ignored movie files. Verify the intended model and video sizes. Read the generated text as a visitor would. Search the staged files for personal paths, account details, private review notes, local tracks and drafts. Leave out caches, credentials, private footage and dependency directories. Keep the license and credit notices for anything you distribute.

For a static handbook, edit the Markdown and run the builder from its own directory. The output links to adjacent folders in the outdoor collection. Keep that directory structure for a full local preview.

```sh
python3 build.py
python3 -m http.server 8090 --bind 127.0.0.1 --directory ..
```

Open the handbook under the local server and repeat a deep link in a fresh window. Disable the network and try the extracted offline files separately. A local server can conceal file restrictions. Verify those two modes individually.

## Test what changed and what could break beside it

An animation change needs several views. In the first river render, the bottom of the scene met the distant water in a sharp horizontal edge. A fade softened that line, but the first adjustment also made some stones look suspended. The next pass kept the floor visible farther behind the stones. Check the affected shots together so both sides of a camera-matched comparison use the same setting.

Check these cases before approving a release.

- Start and stop playback. Scrub to the seam and verify the first frame after the loop. Confirm that a reduced-motion preference does not trigger playback on entry.
- Compare the first, middle and last frames. Inspect a side view and a close-up. A seam hidden in one camera can appear in another.
- Import a valid review and an invalid one. Verify that the invalid input leaves the earlier notes available. Confirm that a public link never contains private comments.
- Save and reopen the files. A download button can return an HTML error page with a perfectly plausible filename.
- Check a narrow phone layout, keyboard navigation and a machine without live 3D support. Record which devices were emulated.

## Verify the outside copy

Use the repository's approved publishing route. Wait for the hosting service to report the intended revision. Compare the actual downloaded bytes with the release copy. For example, run this from the handbook directory after the river film is published.

```sh
work="$(mktemp -d)"
base=https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/outdoors
curl -fLsS "$base/river/river.mp4" -o "$work/river.mp4"
cmp ../river/river.mp4 "$work/river.mp4"
ffprobe -v error -show_entries stream=codec_name,duration,nb_frames "$work/river.mp4"
```

A byte match establishes which file arrived. Watch the public copy too. A browser can receive the right bytes and still have trouble playing them. If a remote page returns an older file, check the build revision and cache before changing the source again.

## Recover without losing another person's work

If the new version breaks an agreed function, preserve the failure with the affected URL, device, revision and time. Return to the last working version through the normal review route. On a shared branch a targeted revert can preserve later work. Check for dependent changes before applying it. Repeat the same public checks after recovery.

Record release health separately from audience evidence. A successful automated request is a test. A visitor completing a task is an observation. A payment and a repeat purchase need their own records. Carry those distinctions into the [company review](company.md).

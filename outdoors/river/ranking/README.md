# Compare a new cut with a pair you reviewed

Choose which of two clips to move toward and which to move away from on the [review page](../compare/index.html). Save and export the JSON. This tool ranks local candidates by how closely their visible features follow those choices. A positive margin favors the chosen side on average. Zero means a tie. A negative margin favors the other side.

## Replay the example

Use Python 3.10 or newer, NumPy and an FFmpeg executable on your path. The example ran on Python 3.14.4, NumPy 2.4.6 and FFmpeg 7.0.2. From the parent `river` folder run the following commands.

```sh
python3 -B ranking/rank.py ranking/example-reviews.json --clips . --candidates river.mp4 rigid.mp4 flat.mp4 simple.mp4
python3 -B ranking/test_rank.py
```

[Example reviews](example-reviews.json) are demonstration choices only. They contain **no user votes**. The example favors the river clip twice and leaves the simple pair neutral. [Example results](example-result.json) include every margin and the sampled frame fingerprints. Three candidates also occur as directional references. Their scores show how the rule works on its own examples. Only the simple candidate is outside those references. The tests also reverse the choices and check that every margin changes sign.

## Use your own files

Put the reviewed files and any new cuts directly in one directory. Review exports contain names only. Ensure each name still identifies the same footage. Two files with the same name need distinct names before review. A custom pair gets a new ID automatically on the review page. The candidate list can contain one or more names.

```sh
python3 -B ranking/rank.py my-reviews.json --clips ./cuts --candidates "First pass.mp4" "Second pass.webm"
```

Only plain local filenames work here. The reader accepts MP4, MOV, M4V, WebM and MKV. It rejects paths, URLs, symlinks and playlists. It selects the first video stream and disables external MOV tracks. Keep FFmpeg updated and use trusted media. No network access or inference service is required.

## What the score uses

- Only explicit opposite pull and push sides count. A neutral pair has two nulls. The browser omits skipped pairs. Neither supplies a direction. Missing choices produce an error. A file with no directional choices cannot rank clips. Each directional review contributes once. Notes, reasons and the playback bookmark add no hidden weight.
- The [profile](profile.json) specifies six samples per second at 128 by 72 pixels. This covers the entire clip. At least three samples are needed. The tool saves a SHA-256 fingerprint of the actual sampled RGB bytes, so adding audio without changing the video or its timing should leave the result unchanged.
- Timing uses average absolute brightness changes between frames and changes in those differences. Detail uses average gradient magnitude and brightness contrast. Composition measures the share of edge energy within the central half of each axis, the right half and the bottom half. Palette uses mean brightness and the mean range between the brightest and darkest RGB channels.
- For each feature the gap is the absolute difference divided by the sum. Two zeros have zero gap. Average the gaps within each group, then average the four groups. For each review subtract distance to the preferred cut from distance to the other cut. Average those margins. The range is −1 to 1. Ties sort by filename.
- Inspect each pair separately. The background and lighting can dominate a small change in body motion. A camera shake can look like movement in these measurements. A crop can change composition. The tool stretches sources into a common frame. Keep aspect ratio, duration and camera similar. Short details can disappear between samples. Scores cannot establish beauty, swimming accuracy, or what someone would choose in a blind test.

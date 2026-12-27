# Raised bed planner

[Open the planner](index.html) · [Watch the silent planting study](plan.mp4) · [See the geometry checks](checks.json)

![Staggered rows of illustrated lettuce on either side of a clear strip](poster.jpg)

Open `index.html` in a browser with the neighbouring scripts in place. The planner works offline. Select **Starting grid** or **Best found**, change the dimensions and save the displayed centres as CSV. Measure from the top and left inside edges in inches. Switch between woodcut and blue ink or scrub the growth drawing from seeds to leaves.

## An example with a path

[Colorado State University Extension](https://extension.colostate.edu/resource/block-style-layout-in-raised-bed-vegetable-gardens/) suggests 7 to 9 inches each way for leaf lettuce grown in blocks. This example uses 8 inches between centres. The dimensions, reach and path are editable planning assumptions. The staggered layout is an experiment in geometry.

For the 112 by 44 inch example, the starting square grid fits 50 spots. A search of 80 candidate layouts finds 60 with staggered rows. Both preserve the same 24 inch clear strip and allow a 24 inch reach from either long edge. These are calculated positions. The drawing illustrates growth without predicting harvest size or dates.

## What the score measures

Each valid centre scores one point. Each spacing circle must fit inside the bed and stay outside the clear strip. Centres must be reachable from the selected top or bottom edges. The strip reserves space without adding a new reach point. Its position is a percentage of the remaining length after subtracting the strip width.

The first attempt places a square grid half a spacing from the top left. The search tries offsets at edges, reach limits, strip boundaries and fractions of each pattern's repeat distance. Staggering shifts alternating rows or columns by half a spacing. For spacing `s`, the distance between adjacent rows becomes `sqrt(s² - (s/2)²)`, rounded up to the next hundredth of an inch. All placement coordinates use integer hundredths, including the CSV output after conversion to inches. Ties keep the earlier candidate. Other arrangements may fit more.

The search uses the same shape and spacing for every plant. Check cultivar needs and access in the real bed before planting. The tool does not model sunlight, irrigation, root competition or walking safety.

## Repeat the checks

Run in this directory with Node.js 18 or newer.

```sh
node check.js
node check.js | cmp - checks.json
```

The verifier reads exported coordinates and independently checks every pair of centres, each edge, the reserved strip and access. It also tests invalid inputs and repeatability. The six example beds below account for 549 candidate layouts.

| Example | Starting square | Best found |
|---|---:|---:|
| Central strip | 50 | 60 |
| Open rectangle | 72 | 72 |
| Side access | 20 | 30 |
| Limited reach | 8 | 14 |
| Exact fit | 9 | 9 |
| Fully reserved | 0 | 0 |

For a new comparison, change the input bounds, examples or phase divisions in `settings.js`. Review the per-pattern counts and improvement history in the check output. Keep the previous results for comparison when changing the expected counts in `check.js`.

## Rebuild the film

Optional capture uses Python 3, Playwright for Python, Chrome or Chromium and FFmpeg with libx264. The script checks the interface, including the CSV download, then replaces `poster.jpg` and `plan.mp4` in this directory. It streams canvas frames directly to a CPU encoder.

```sh
python3 -B capture.py
ffprobe -v error -show_entries stream=codec_name,width,height,nb_frames,duration,r_frame_rate plan.mp4
```

The film uses the same selected coordinates and procedural leaf drawing as the example. Its 216 frames cover 9 seconds at 24 frames per second, with no audio. The input values and shot timing live in `settings.js`.

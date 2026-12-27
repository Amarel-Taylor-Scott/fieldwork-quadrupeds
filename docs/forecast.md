# Can we predict the next paw position?

Follow the same forepaw twice in [the snow walk](snow-walk.md). Predict where it will be three frames later, about a tenth of a second. At frame 104 the forecast moves the paw too soon. At frame 106 it anticipates the swing while a straight line barely moves. The difference is striking even though these predictions start only two frames apart.

| Fore A | Observed position at target | Learned prediction | Learned error | Constant velocity error |
|---|---|---|---:|---:|
| 104 → 107 | (615, 430) | (690.5, 423.7) | 75.78 px | 25.02 px |
| 106 → 109 | (690, 424) | (692.9, 426.5) | 3.84 px | 80.22 px |

These are the largest learned error and the largest improvement over velocity at this horizon. The first prediction starts just before the pause in the toe marks. The second starts with almost no measured horizontal movement. The same tendency to predict a large forward step hurts one and helps the other.

## All eligible later targets

Recorded 27 December 2026 UTC. Each value is the mean straight-line distance from the predicted endpoint to the hand mark in the original image. Smaller is closer. Every method in a row uses the same targets.

| Frames ahead | Windows | Hold last point | Constant velocity | Mean displacement | Learned |
|---|---:|---:|---:|---:|---:|
| 1, about 33 ms | 33 | 19.64 px | 10.52 px | 14.53 px | **9.00 px** |
| 2, about 67 ms | 27 | 49.36 px | 27.99 px | 26.30 px | **21.58 px** |
| 3, 100 ms | 27 | 85.98 px | 58.98 px | 28.32 px | **24.18 px** |

Holding a point assumes no motion. Constant velocity continues the most recent one-frame displacement. Mean displacement adds the average movement seen in early examples for that horizon. At 100 ms that simple average was the closest control.

The learned predictor lost to constant velocity on 13 of 33 one-frame forecasts, 9 of 27 two-frame forecasts and 2 of 27 three-frame forecasts. Fore A averaged 9.90 px at one frame against 9.81 px with velocity. Hind A averaged 20.61 px at three frames against 19.24 px with mean displacement. The [full results](../studies/forecast.json) preserve individual failures, scores for each foot and worst frames.

Only **51 distinct combinations of leg and target frame** appear across the three rows. The windows overlap, and different horizons have different eligible targets. All come from one previously studied shot. The experiment checks prediction from an earlier part of that shot. It cannot establish accuracy on a fresh recording, another animal or unseen poses in depth.

## Source and split

[Suan's Wildlife Videos, Direct Register · Fox Walking](https://www.youtube.com/watch?v=59fRhY0DneQ) is the source of the [earlier](../studies/marks/snow-flight.csv) and [later](../studies/marks/snow-later.csv) observations already in Fieldwork. The source register is in [trail.json](../config/trail.json). Its frame clock starts at zero, at 30 frames per second and 1280 × 720 pixels. Positive x points right. Positive y points down. A and B identify alternating paws. The underlying video was neither needed nor fetched for this check. The source video fingerprint comes from the register. The code verifies both CSV fingerprints locally.

The camera pans, so the error includes camera motion. These are manually localized visible toes with approximate identities. The marks cover selected swings and miss some obscured points. The predictor assumes the paw has been identified. It cannot detect a paw in a new video. No contact schedule, fitted gait, future camera path, generated animation or tracked patch enters the fit.

1. The [protocol](../config/forecast.json) uses the earlier 59 marks from frames 6–47. Two adjacent observations of a paw supply the last displacement. A gap longer than two frames starts a new burst. A one-frame hole may interrupt an otherwise visible burst. Its position is never filled in.
2. Five bursts with 28 marks end by frame 26. Four with 25 marks begin at or after frame 28. The burst straddling this split contributes six marks to neither block during selection. The two blocks share no frame or burst.
3. Each horizon gets a separate least-squares prediction of horizontal and vertical displacement, with an intercept. The alternatives use mean movement alone or the last displacement together with optional fore versus hind identity and time since the first mark of this burst. Each ridge penalty scales with the training variation in each input. Validation minimizes mean endpoint distance. An initial search selected the smallest penalty throughout. Before scoring the later interval we extended the search to zero. The report retains all 63 candidate scores from the expanded search, including every earlier candidate.
4. The chosen one-frame fit uses velocity and fore versus hind identity with penalty 1/16. The two-frame fit adds elapsed time. The three-frame fit uses velocity and fore versus hind identity. Both longer fits use zero penalty. Refit on all early marks produced 27, 22 and 22 training windows respectively.
5. Only after freezing these choices does the review load the 77 later marks from frames 96–145. Every pair of adjacent marks for the same paw can start a prediction. The score also requires a mark of that paw exactly at the target frame. Intermediate observations are unnecessary. A later mark can become input to a subsequent forecast once its frame arrives. The model never refits on these later observations.

The later table has been used in earlier Fieldwork work. This split withholds it from fitting and selection in the new procedure. It is not a blind collection. Repeated replay supplies no further independent observations.

## Edit a fitted model

Open [the fox experiment](https://amarel-taylor-scott.github.io/fieldwork-quadrupeds/forecast.html) and expand **Edit the model weights** under the plot. The browser fits the selected rules in memory from the [early examples](../src/windows.mjs). Each slider scales both output coefficients for one centered input. Zero removes that contribution. A negative value reverses its direction. The intercept stays fixed.

The lilac square shows the edited endpoint. Compare the edited mean with the original forecast in the table. Set every slider to zero to reproduce **Mean shift**, then choose **Restore fit**. Changing the time interval loads that interval’s fit. **Save JSON** exports the feature order, centers, coefficients, scale factors and selection identifier. Use the exported model with `endpoint(model,row)` in [coefficients.mjs](../src/coefficients.mjs).

Edits made while viewing these targets are exploratory. They cannot establish an improvement on new observations. They never replace the saved report. The Node check reconstructs every endpoint and score with both the fitted and zeroed inputs.

~~~sh
python3 -B -m tools.coefficients
node --test tests/coefficients.test.mjs
~~~

Use `python3 -B -m tools.coefficients --write` to regenerate the browser training examples. Each row contains the inputs in feature order followed by the observed x and y displacement from earlier frames.

## Repeat the check

Run from the repository root with Python 3.11 or newer. The study uses the standard library and the project grid. No weights are installed, and the existing animation and training checkpoints remain unchanged.

```sh
python3 -B -m tools.forecast
python3 -B -m unittest discover -s tests -p test_forecast.py
```

The first command retrains, verifies the earlier selection and checks the entire saved result byte for byte. One test removes all observations after each forecast origin and reproduces its learned endpoint. Other tests check the split, missing marks, prior methods, losses and ledger.

To save an independent replay under fresh names, run these commands in order. The second verifies that the selection and code match the earlier-only run before it reads the later table. Files are created without replacing existing work.

```sh
python3 -B -m tools.forecast --select .run-cache/early.json
python3 -B -m tools.forecast --review .run-cache/early.json --out .run-cache/review.json
```

The recorded selection SHA-256 is `c8801db975afecb77a7a66bddd704dbce49655f9d8aa729c247e15f91662f276`. The report SHA-256 is `e4219853284b3ed1a04d099e4fe8606dd53633f266560a216e1e2f67ea67e6e7`. The CPU review ran in 0.79 seconds with 23,544 KiB peak resident memory on the reference machine.

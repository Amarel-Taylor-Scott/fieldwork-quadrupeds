# Repeat the training and inspect a checkpoint

Two numerical experiments use recordings. One predicts future paw coordinates given a short history of a dog’s motion. The other labels activity in an existing fox track. The fox trot and cat walk in [Compare](motion.md) have their own, much smaller, landmark studies.

## Results for this version

### Dog motion

The [Lifelike motion capture collection](https://github.com/Tencent-RoboticsX/lifelike-agility-and-play#motion-capture-data) supplies the Labrador recordings. Each input contains six observations at 30 Hz. Given data ending at frame t, the target is frame t + 3. For each paw, predict distance along the horizontal hip-to-chest direction relative to the corresponding girdle, and height in the source coordinate system. Divide each of these eight values by 42 source units. Results are root mean square error per coordinate. Smaller is better.

The training partition contains 17 takes and 14,394 windows. The previous fit uses a 13-take subset. The search tested 135 configurations. Validation chose a left-right symmetric model with body context, random Fourier features, 576 projections, bandwidth 0.253 and ridge penalty 5. A change to the data and a change to the model both contribute.

| Partition | Takes | Windows | Previous fit | Selected fit |
| --- | ---: | ---: | ---: | ---: |
| Validation | 4 | 2,872 | 0.16889 | 0.13424 |
| Held out for this experiment | 6 | 4,245 | 0.16194 | 0.12730 |
| Previously reviewed | 6 | 7,657 | 0.10977 | 0.08514 |

The held-out score is about 21.4% lower than the previous fit. All six held-out recordings improved against that fit. Holding the last pose gave 0.30819 and linear extrapolation gave 0.34001. The backward validation take got worse. Windows overlap and recordings of the same subject are related. These tests measure new takes within a collection. Generalization to other dogs and species is open.

In the viewer, choose Dog and switch between the two demonstrations at the same instant. Both have 193 target samples from `dog_quad_walkrun_007.bvh`. They use the same root derived from the available history. Contact, body size and joint reach change how the predicted coordinates look on the rig. The errors above are measured before retargeting. The batch predictor also returns three forecasts beyond the end of each file. Those outputs have no target and are omitted from scores.

### Fox activity

The [Prompting-MammAlps dataset](https://huggingface.co/datasets/amathislab/Prompting-MammAlps) provides annotated tracks. The dataset card lists CC BY-NC 4.0. This experiment uses the supplied bounding boxes, a fixed camera and labels for standing, walking and trotting or running. It requires an input track. It does not find a fox in arbitrary video or infer a skeleton. The temporal filters can see adjacent frames on both sides.

There were 16 training clips from 11 events, with 4,422 labeled examples. Candidate selection kept all views of an event together and held out each training event in turn. Among 37 candidates the selected classifier used an ensemble of extremely randomized trees with maximum depth 14. Only box dynamics were needed. The two official test clips contained 1,074 scored frames and 142 frames with unknown labels.

| Measure | Speed rule | Selected classifier |
| --- | ---: | ---: |
| Grouped validation macro F1 | 0.7864 | 0.7973 |
| Test accuracy | 66.39% | 76.63% |
| Test macro F1 | 0.6560 | 0.7423 |

Test accuracy with optical flow alone was about 59.3%. With boxes and flow together it was about 73.0%. Those results provide a reason to keep the simpler input in this experiment. Only two test events are available. Replaying those events again provides a regression check.

### Unlabeled footage

The separate [Zenodo archive](https://zenodo.org/records/14755155) supplied 53 distinct 30-second clips. The optional `studies.stream` pass sampled 12,720 frames at 8 Hz and proposed 8,136 moving regions. Background changes also trigger it. These proposals do not count as labels, tracks or training examples. Supply a matching local copy of the archive to examine them.

```sh
python3 -m studies.stream "$FOX_ZIP" --review "$FIELDWORK_DATA/contact-sheets"
```

## Run a study

Use the [optional environment](../CONTRIBUTING.md). This workflow is manual and restartable. Nothing fetches training media when you open a viewer or run the unit tests. Keep all research material outside the web root. These examples use a sibling directory.

```sh
export FIELDWORK_DATA="$(pwd)/../fieldwork-data"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m studies.cycle prepare --fetch
python3 -m studies.cycle select
python3 -m studies.cycle review
python3 -m studies.cycle history
```

1. **Prepare.** Review the source terms and use the datasets within those terms. Omit `--fetch` when you have the local inputs. The manifests list 33 BVH files and 18 video and annotation pairs. The initial fetch is about 638 MB. The verifier checks file sizes where known, hashes, split boundaries and finite decoded arrays. It preserves a mismatched local file. For one source use `python3 -m studies.sources trajectory --fetch` or `python3 -m studies.sources observation --fetch`.
2. **Select.** Training and validation write settings, trials, selected model and results to content-addressed directories in `runs`. Selection uses grouped events for activity and separate takes for forecasting. Record which independent takes will be used for a new experiment before the fit.
3. **Review.** Review checks the frozen selection, scores held-out recordings, verifies the portable arrays against the fitted classifier and runs a dense playback audit. The command checks implementation fingerprints before and after. It keeps failed candidates for investigation. The report shows why a checkpoint can or cannot be activated. A different model or a new dataset requires a new review. Repeated reviews of the same split provide no additional independent evidence.
4. **Inspect.** Look at the per-take results, the scope of the new data, the film and the outliers. The summary gates can miss a worse motion in a particular take. Open the relevant `checkpoints/<id>/manifest.json` and `playback.json`. Keep track of which clips have already guided decisions.
5. **Accept.** Replace the variable values below with the full identifiers printed by review and history. The commands require a consistent decision history. The active choice can move only to a verified candidate. A normal update also checks for the same evaluation cohort and no reduction in the two validation metrics. Use a separate data root for a new evaluation cohort.

```sh
python3 -m studies.cycle accept "$REVIEWED_ID"
python3 -m studies.cycle verify
python3 -m studies.audit_predictions
python3 -m studies.cycle export --output "$FIELDWORK_DATA/previews/accepted.json"
```

`studies.audit_predictions` compares the stored numerical models with predictions from the test files. No pickled model is loaded. The decision ledger uses checksums and append-only filenames. To restore a previously accepted checkpoint while retaining the intervening decisions use the following commands.

```sh
python3 -m studies.cycle rollback "$PREVIOUS_ID"
python3 -m studies.cycle history
```

The normal export contains public demonstration signals. For local activity playback add `--research` to the export command and choose a new file inside `FIELDWORK_DATA`. Then use `python3 -m tools.bundle --research "$FIELDWORK_DATA/previews/private.json" --output "$FIELDWORK_DATA/previews/research.html"` with the matching private filename. Keep the research viewer and its files private.

## Apply a stored model

```sh
python3 -m studies.predict trajectory "$FIELDWORK_DATA/capture/dog_quad_walkrun_007.bvh"
python3 -m studies.predict activity "$BOXES_CSV" --fps 30
```

The first command expects the same BVH hierarchy, units, floor, axes and sample timing described by `config/processing.json`. The second expects the CSV columns `frame,track,cx,cy,width,height`, one contiguous track, center and sizes in pixels, positive sizes and the actual frame rate. Split at lost tracks. Output goes under `predictions` in the private directory. Predictions from novel inputs have no known error until independently annotated.

## Extend responsibly

Keep the old manifest and its failures. Register file hashes, camera and event identities and separate repeated views before sampling any windows. Choose a prior, units, clip-level summaries, thresholds and a held-out set in advance. When the camera moves, test camera compensation explicitly. When timing changes, inspect the toe, wrist, hock, torso and head separately. A quieter planted foot can be a result of the animation solver. Always retain raw forecast errors for comparison.

The viewer includes a short transformed dog demonstration with the [upstream notice](../vendor/LIFELIKE-NOTICE.txt). The public tree contains no original recordings, BVH files, activity tracks, model checkpoints or audio. Research sources keep their own terms.

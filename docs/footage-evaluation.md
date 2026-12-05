# Footage evaluation

`src/evaluate_footage.py` compares labeled observations with observations produced from a clip. It does not run a model, tune thresholds, or infer annotations. This keeps evaluation repeatable while leaving annotation and observation extraction in the existing footage workflow.

## Prepare evaluation sessions

Put each recording session in exactly one split. Use `tuning` sessions to choose settings and reserve separate `held_out` sessions for the final report. Do not move clips between splits after looking at held-out results. Keep IDs local to a session; never use a held-out session to tune a threshold. To compare systems on the same clip, include one session entry per system with the same `session_id` and split, and set `system` (for example, `baseline` or `candidate`). A `(session_id, system)` pair must be unique and stay in one split.

Save annotations and observed values in one JSON document. The runnable synthetic example is [tests/fixtures/footage_evaluation.json](../tests/fixtures/footage_evaluation.json).

## Run the evaluator

Run the synthetic example with:

```sh
python3 src/evaluate_footage.py tests/fixtures/footage_evaluation.json
```

For an evaluation file, write the report to a path:

```sh
python3 src/evaluate_footage.py data/footage-evaluation.json --output data/footage-report.json
```

To measure the full frame-analysis pipeline on a recorded clip, run:

```sh
python3 src/benchmark_video.py data/clips/<clip>.mp4
```

This reports startup and first-frame time, wall throughput, and warmup-excluded per-stage processing time on the current hardware. Run it with the deployed models and configuration. It measures runtime only; it does not create annotations or establish detection, identity, attention, contact, handoff, or incident accuracy.

## Observation format

Each session has a unique `session_id`, `split` (`tuning` or `held_out`), and these arrays:

- `inference_ms` (optional): per-frame inference duration samples in milliseconds for this system and session. Samples must be finite, nonnegative numbers; omit when timings were not collected.
- `frames`: ordered frame numbers with visible annotated `people` and `drinks`, each item using `{"truth_id": "object-1", "track_id": 7}`. Set `track_id` to `null` when a visible annotated object was not detected. Include an entry for every visible annotated object in each sampled frame.
- `relinks`: each proposed re-link with `kind` (`people` or `drinks`) and a manually checked `correct` boolean. Omitted `kind` means `people` for older files.
- `attention`: paired labels with `truth` and `observed` values from `attentive`, `looking_away`, or `unknown`.
- `contacts` and `handoffs`: reviewed candidate pairs with boolean `truth` and `observed` labels. Include positive and negative pairs to measure both misses and false positives.
- `incidents`: reviewed event outcomes with boolean `truth` and `observed` values.

## Reported metrics

The output reports inference-cost sample count, total milliseconds, and mean milliseconds separately for each split and system when multiple systems are present. Collect timings on the deployment hardware with the deployed model and configuration; timings from other hardware are not representative. The output reports each split separately and, when a split contains multiple systems, reports its metrics under `systems` keyed by system name. Drink recall is detected visible drink instances / annotated visible drink instances. Person and drink identity switches count changes in observed track ID for one annotated identity; fragmentations count a detected identity returning after a visible annotated instance was missed. Their rates use adjacent annotated observations as the denominator. False re-link rates count wrong proposed links / all proposed links, reported separately for people and drinks in `false_relinks_by_kind`; the legacy `false_relinks` total remains available. Attention is a truth-by-observed confusion matrix, including unknown. Contact and handoff precision and recall use the reviewed positive/negative pairs. Incident false alarm rate uses annotated non-incidents; miss rate uses annotated incidents. Empty denominators report `null` rates.

## Limits and evidence requirements

This tool reports only the supplied labels and observations. A synthetic fixture checks the calculations and split handling; it is not evidence of model accuracy. Results depend on annotation quality, sampling choices, and complete negative examples. Record the clip/session IDs, sampling interval, model and configuration, and annotation protocol alongside any real evaluation file. The evaluator does not establish that a drink is safe.

### Throughput smoke measurements

On 2026-12-05, `src/benchmark_video.py` processed two existing 76-frame incident clips with the full frame-analysis path and PyTorch 2.15.0. Three warmup frames are excluded from `analysis_fps`. The MPS run used `cv2.setNumThreads(1)`; no model, threshold, or input-size settings changed.

| Clip | CPU/auto analysis FPS | MPS analysis FPS | MPS wall FPS including decode |
| --- | ---: | ---: | ---: |
| `event_123_022ce988966d4c668ae659dafc909e9c.mp4` | 13.4 | 19.5 | 13.68 |
| `event_124_beb28d4971cf4af2a96367cfa71ebb00.mp4` | 15.7 | 20.6 | 14.42 |

A same-process MPS A/B before retaining the OpenCV thread setting measured 18.6→19.2 analysis FPS on the first clip and 19.9→20.9 on the second (OpenCV default→one thread, with PyTorch fixed at four threads). These are throughput smoke measurements, not accuracy evidence. Both clips are 5 FPS; live camera throughput still requires validation in the deployment environment. Re-run with `.venv/bin/python src/benchmark_video.py data/clips/<clip>.mp4` after changing the frame-analysis path or model configuration.

### Face-attention evidence prerequisite

There are currently no representative sessions with annotated faces and attentive, looking-away, and unknown labels. The existing incident-clip smoke sample detected no faces. The synthetic fixture reports one attentive→looking-away and one unknown→unknown tuning observation; its held-out split has zero attention observations. These counts only check confusion-count arithmetic and cannot support an attention accuracy claim or threshold calibration. Before reporting either, collect representative sessions with visible face-to-person assignments and manually labeled attention relative to the drink, including genuinely indeterminate cases. Keep separate sessions in tuning and held-out splits, then report each split's full truth-by-observed confusion counts, sample counts, camera/model settings, and annotation limits. Face orientation is only a proxy for attention, so even those results do not establish gaze or awareness.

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

### Use GROUND from an external drive

The current external copy is at `/Volumes/USB DISK/GROUND`. Keep it there and pass a `Train` video path directly to the benchmark; no dataset copy is needed:

```sh
python3 src/benchmark_video.py "/Volumes/USB DISK/GROUND/Train/videos/C1/P212003_T1_V1_C1.mp4"
```

The benchmark reads the video in place. It measures runtime only; it does not read GROUND annotations or produce accuracy metrics. The benchmark takes one video path, so the `Eval` split's timestamped image sequences are not directly supported by this command.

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

On 2026-12-05, `src/benchmark_video.py` processed two existing 76-frame clip paths with the full frame-analysis path and PyTorch 2.15.0. The files `event_123_022ce988966d4c668ae659dafc909e9c.mp4` and `event_124_beb28d4971cf4af2a96367cfa71ebb00.mp4` are byte-identical, so they are one unique 5 FPS clip, not two independent samples. Three warmup frames are excluded from `analysis_fps`. The MPS run used `cv2.setNumThreads(1)`; no model, threshold, or input-size settings changed.

| Clip path | CPU/auto analysis FPS | MPS analysis FPS | MPS wall FPS including decode |
| --- | ---: | ---: | ---: |
| `event_123_022ce988966d4c668ae659dafc909e9c.mp4` | 13.4 | 19.5 | 13.68 |
| `event_124_beb28d4971cf4af2a96367cfa71ebb00.mp4` | 15.7 | 20.6 | 14.42 |

A same-process MPS A/B before retaining the OpenCV thread setting measured 18.6→19.2 analysis FPS on the first path and 19.9→20.9 on the second (OpenCV default→one thread, with PyTorch fixed at four threads). These are throughput smoke measurements, not accuracy evidence. Re-run with `.venv/bin/python src/benchmark_video.py data/clips/<clip>.mp4` after changing the frame-analysis path or model configuration.

### Core ML FP16 detector experiment

On 2026-12-05, the same `yolo26n-seg.pt` checkpoint was exported with Ultralytics 8.4.215 and Core ML Tools 9.0 using `format='coreml'`, `imgsz=640`, `quantize=16`, and `nms=False`. The temporary `.mlpackage` was 5.5 MB. Core ML Tools warned that PyTorch 2.15.0 was newer than its tested version. The full analysis benchmark ran both PyTorch MPS and the exported model on the two clip paths above in one process. Ultralytics selected its Core ML CPU-plus-Neural-Engine compute path. The results are one-clip smoke measurements:

| Clip path | PyTorch MPS analysis FPS | Core ML FP16 analysis FPS | PyTorch mean frame time | Core ML mean frame time |
| --- | ---: | ---: | ---: | ---: |
| `event_123_022ce988966d4c668ae659dafc909e9c.mp4` | 20.4 | 21.5 | 49.1 ms | 46.4 ms |
| `event_124_beb28d4971cf4af2a96367cfa71ebb00.mp4` | 21.5 | 21.2 | 46.6 ms | 47.2 ms |

The average measured difference is about 2% in Core ML's favor, with opposite results for the two repeated runs. Core ML CPU-only measured 15.9 analysis FPS on the same clip path. A frame-wise, class-matched greedy box comparison found 183 PyTorch detections and 186 Core ML detections, with 181 pairs at IoU ≥ 0.5 and mean IoU 0.946. Track IDs were mostly consistent after ID renumbering, but this is an unlabeled comparison on one unique clip and does not establish accuracy parity. Do not switch the production backend based on this result; representative tuning and held-out labels are still needed.

### ReID CPU thread-count smoke comparison

The ONNX ReID encoder was benchmarked through the full analysis path with `intra_op_num_threads` set to 8, 4, 2, and 1. Measured analysis throughput was 20.4, 20.9, 20.8, and 20.4 FPS; mean identity-stage time was 12.4, 11.3, 11.9, and 12.7 ms. Four threads was fastest in this single run by about 2.5% over eight threads, which is too small and unreplicated to retain as a project setting. The default thread count remains unchanged.

### Reduced detector input-size smoke comparison

The same unique clip was processed with the PyTorch MPS detector at the current 640-pixel input and experimental 512-, 448-, 384-, and 320-pixel inputs. Repeated full-path runs varied: 640 measured 20.0–21.0 FPS (four runs), 512 measured 22.4–23.3 (two), 448 measured 23.5 (one), 384 measured 24.6–24.9 (two), and 320 measured 22.8–25.9 (two). The median of the 640 runs was 20.55 FPS; the 512 median was 22.85 (+11%), and the 384 median was 24.75 (+20%).

These are behavior-changing settings and the clip has no annotations. A frame-wise greedy class-and-box comparison against 640 matched 181 detections at 512 (mean mask IoU 0.948), 176 at 448 (0.935), 171 at 384 (0.932), and 156 at 320 (0.915), out of 183 detections at 640. At 512, all 67 cup-class detections (class 41) matched, with mean cup-mask IoU 0.924; 114 of 116 people matched, with mean person-mask IoU 0.962. At 384, 62 of 67 cup detections and 109 of 116 people matched; mean mask IoU was 0.895 for cups and 0.953 for people. At 320, 52 cups and 104 people matched. The 512 run produced 119 people and 67 cups; 448 produced 115 people and 64 cups; 384 produced 117 people and 62 cups; 320 produced 111 people and 52 cups. Detection counts and overlap do not reveal false positives or missed annotated objects. The 512 setting is the strongest candidate for labeled evaluation because it gave a repeatable speed gain while matching all cup detections on this clip, but the configured input remains 640 until representative labeled tuning and held-out sessions establish acceptable people, drink, and event outcomes.

### Face-attention evidence prerequisite

There are currently no representative sessions with annotated faces and attentive, looking-away, and unknown labels. The existing incident-clip smoke sample detected no faces. The synthetic fixture reports one attentive→looking-away and one unknown→unknown tuning observation; its held-out split has zero attention observations. These counts only check confusion-count arithmetic and cannot support an attention accuracy claim or threshold calibration. Before reporting either, collect representative sessions with visible face-to-person assignments and manually labeled attention relative to the drink, including genuinely indeterminate cases. Keep separate sessions in tuning and held-out splits, then report each split's full truth-by-observed confusion counts, sample counts, camera/model settings, and annotation limits. Face orientation is only a proxy for attention, so even those results do not establish gaze or awareness.

### GROUND person detection and tracking sample

On 2026-12-05, the installed `models/yolo26n-seg.pt` model and default ByteTrack settings were checked against GROUND Train `Person` box annotations. Eight sessions spaced across the 198-session Train index were sampled in all four synchronized views. Frame indices 0, 30, …, 900 were sampled (one frame per second at 30 FPS; 992 frames total). The JSON `Person` tracks and their four corner points were mapped to axis-aligned boxes using coordinate minima/maxima. Person boxes were matched greedily one-to-one at IoU ≥ 0.5; class filter was person only, and no detector thresholds were changed.

| Camera | Sampled frames | TP | FP | FN | Precision | Recall | Track switches | Fragments |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| C1 | 248 | 606 | 114 | 86 | 84.2% | 87.6% | 1 | 39 |
| C2 | 248 | 621 | 79 | 71 | 88.7% | 89.7% | 4 | 37 |
| C3 | 248 | 538 | 175 | 154 | 75.5% | 77.7% | 0 | 31 |
| C4 | 248 | 573 | 231 | 119 | 71.3% | 82.8% | 1 | 23 |
| **Combined** | **992** | **2,338** | **599** | **430** | **79.6%** | **84.5%** | **6** | **130** |

The eight session stems were `P000103_T1_V1`, `P032021_T1_V1`, `P092113_T1_V1`, `P153008_T1_V2`, `P232426_T1_V1`, `P282905_T1_V1`, `P383940_T1_V1`, and `P471406_T1_V1`. Tracking counts cover 2,676 adjacent sampled observations: 6 track-ID switches and 130 missed-then-detected fragments. Because samples are one second apart, these are sparse continuity results, not frame-by-frame tracking metrics. The four views within a session are correlated; the independent sample count is eight sessions, not 32 views. This is Train tuning evidence, not held-out validation.

### GROUND Eval interaction-frame smoke check

On 2026-12-05, the full `FrameAnalyzer` path was run once on each timestamped Eval image exactly matching two `pour` events and one `handover` event. The existing detector, identity, hand/face landmark, rules, drawing, and recording stages completed. A missing zone file was used because the project's saved zones are not calibrated for GROUND. No files were saved. Results were:

| Scene / labeled action | People | Drink objects | Hands | Faces | Rule events emitted |
| --- | ---: | ---: | ---: | ---: | ---: |
| `scene_009_po2P` / pour | 2 | 0 | 0 | 0 | 0 |
| `scene_010_po2P` / pour | 2 | 0 | 1 | 0 | 0 |
| `scene_014_ha2P` / handover | 2 | 1 cup | 1 | 0 | 0 |

This is an execution smoke check, not an action-detection score. A single image cannot establish the temporal contacts and ownership state needed for handoff rules; the blurred faces cannot validate attention. These Eval scenes have been used for this one-off check and must not be treated as untouched for later tuning.

### GROUND cross-view person-embedding exploration

The installed ONNX person ReID encoder was compared with annotated person boxes at synchronized frame 0 across C1–C4 for the same eight Train sessions. Of 276 directed cross-view queries, the nearest embedding matched the annotated person in 259 (93.8%). Mean cosine distance was 0.554 for same-person pairs and 0.853 for different-person pairs. None of the queries met the current relink rule (distance < 0.18 and margin > 0.15), so the implementation would abstain on all of these cross-view comparisons.

This same-session cross-camera probe is correlated and does not reproduce a person leaving and returning to a deployment camera. It is not held-out evidence for person reidentification. The thresholds and behavior remain unchanged; use this result only to motivate representative, camera-matched tuning and held-out checks.

### VAT gaze-target component diagnostic

On 2026-12-05, the installed MediaPipe face landmarker and current `attention_for_drink` logic were sampled against VideoAttentionTarget (VAT). Forty Train sequences (200 labeled frames) and twenty official Test sequences (100 labeled frames) were selected at even intervals from their respective annotation lists; five frames were sampled evenly within each sequence. The annotation head box was matched to a detected face when its nose landmark fell inside that box. For in-frame gaze targets, the current attention function was called with the annotated gaze point. Out-of-frame targets were counted but not treated as `looking_away`. No thresholds were tuned.

| VAT split | Sequences / frames | Gaze target in frame | Face matched to head box | Current output for in-frame targets: attentive / looking away / unknown |
| --- | ---: | ---: | ---: | ---: |
| Train | 40 / 200 | 142 | 34 | 4 / 0 / 138 |
| Test | 20 / 100 | 65 | 20 | 0 / 1 / 64 |

The fixed Test sample was used only for this component diagnostic; it was not used for threshold tuning or sample reselection. These are output counts, not accuracy or confusion counts: VAT provides gaze targets, not drink locations or labels for attentive, looking-away, and unknown relative to a drink. Face matches were sparse, and all ten sampled small head boxes in Test (<64 px tall) produced unknown. Do not calibrate the production attention threshold from this result or claim issue #4's drink-relative attention evaluation is complete.

### SALSA cocktail-party detector and landmark smoke check

On 2026-12-05, the existing object detector, hand landmarker, and face landmarker were run on six frames from `SALSA/Part2-CocktailParty/videos/CAM1.avi` at 60, 300, 600, 900, 1,200, and 1,450 seconds. The model detected 15, 8, 6, 6, 6, and 7 people respectively; it detected no drink-class objects, hands, faces, or face assignments in these samples. SALSA has no frame-level drink labels, and this is one long session, so the run checks execution only and cannot provide drink or attention accuracy or an independent held-out session.

### BARISTA cup-detection component check

On 2026-12-05, the installed `models/yolo26n-seg.pt` detector was checked against BARISTA `coffee cup` box annotations, mapped to the model's COCO `cup` class (41). One video was selected from each official split by the first sorted UUID: Train `0021bf6b-3bbe-45e3-b1e7-f2246c748b1b` and Test `019cf691-b312-7446-997a-79e8aa8e2178`. Thirty evenly spaced frames from each video were sampled. Predicted and annotated boxes were greedily matched one-to-one at IoU ≥ 0.5. Default model settings were used; no threshold was tuned, and the Test split was only measured.

| Official split | Videos / frames | Annotated cup instances | Predictions | TP | FP | FN | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Train | 1 / 30 | 25 | 40 | 16 | 24 | 9 | 0.400 | 0.640 |
| Test | 1 / 30 | 20 | 5 | 1 | 4 | 19 | 0.200 | 0.050 |

This is a sparse cup-box detector check, not tracking or re-identification evidence. It covers one video per split. After viewing BARISTA footage, the user determined that it does not portray the scenario being tested. Treat these numbers as an out-of-domain detector smoke result only; exclude them from product tuning and spec-validation evidence. No production code, model, or thresholds changed.

### EPFL Smart Kitchen gaze-data plumbing check

On 2026-12-05, the selected local EPFL sessions were checked for timestamp, gaze-row, video-frame, and calibration-transform consistency: Train `YH2018/2023_05_22_15_29_49` and Test `YH2004/2023_07_06_08_59_27`. Video frame counts matched both timestamp and gaze CSV row counts exactly. Timestamps were sampled at one-second intervals; a transform was considered valid when its required fields parsed and formed a usable matrix.

| Session | Video / timestamp / gaze rows | Median timestamp interval | Valid one-second transform samples | Missing sampled transforms |
| --- | ---: | ---: | ---: | ---: |
| Train | 36,510 / 36,510 / 36,510 | 33,333 µs | 1,217 / 1,217 | 0 |
| Test | 105,600 / 105,600 / 105,600 | 33,333 µs | 2,271 / 3,520 | 1,249 |

The Test session has a contiguous late span with empty `world2holo` values. A one-meter point projection was used only to exercise transform parsing and projection code; the project currently has no calibrated gaze-projection component, and these files provide no annotated gaze target pixels or drink-relative attention labels. Matching row counts show data alignment, not independent sensor synchronization accuracy. This check cannot validate attention accuracy or close issue #4. The results are also insufficient to close the drink re-identification or end-to-end monitoring requirements in issues #3 and #8.

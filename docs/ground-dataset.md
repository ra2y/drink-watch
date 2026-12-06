# GROUND dataset guide

Use this guide when selecting GROUND footage, reading its annotations, or reporting results from it. The dataset owner's README at `/Volumes/USB DISK/GROUND/README.md` is the detailed source for the supplied schema.

## Location and handling

The dataset is on the external drive at:

```text
/Volumes/USB DISK/GROUND/
```

Read videos, images, and annotations from that mount in place. Keep GROUND outside the repository and do not copy it into `data/`, a worktree, or another local project folder. If the volume is not mounted, ask the user to reconnect it; use the path that is actually mounted if its name changes.

The dataset is available for non-commercial research. Honda Research Institute's [access and license page](https://usa.honda-ri.com/job-position-detail/-/asset_publisher/SgMsVAEFxU9G/content/dataset-ground-body?_com_liferay_asset_publisher_web_portlet_AssetPublisherPortlet_INSTANCE_SgMsVAEFxU9G_assetEntryId=1605206) says requesters must be university-affiliated and use an institutional email. Keep raw files on the external drive and check the accepted dataset agreement before sharing clips, annotations, or derived artifacts.

## Choose the split for the question

| Split | Contents | Suitable use | Limits |
| --- | --- | --- | --- |
| `Train/` | 198 drink-preparation sessions, four synchronized third-person MP4 views per session, per-view bounding-box JSON, and per-session action workbooks. | Tune or prototype detection, tracking, and interaction evaluation using video and annotations. | Views C1–C4 of one session are correlated; count the session once when splitting or reporting independent sessions. |
| `Eval/` | 16 separate scenes stored as timestamped RGB frames, object/person reference crops, and `ground_truth.json` event timelines. Includes sorting, pouring, and handover scenes. | Reserve as a held-out GROUND-domain check after choices are fixed on Train. | It is an image sequence, not an MP4; the current video benchmark cannot read it directly. Repeated tuning against Eval consumes its held-out status. |

Use Train sessions for tuning and keep Eval untouched until the held-out check. Preserve the supplied split; do not move scenes or views between splits. Report session/scene IDs, camera view, model/configuration, annotation mapping, sample counts, and which split produced each result.

GROUND was recorded in tabletop drink-preparation and human-robot collaboration setups. It can measure performance on those scenes, but it is not representative bar-surveillance footage and cannot by itself validate deployment performance in a crowded bar.

## Read the annotations

Train video files are under `Train/videos/C1/` through `C4/`. A name such as `P000103_T1_V1_C1.mp4` pairs with `Train/box_annotations/P000103_T1_V1_C1.json` and the session workbook `Train/action_annotations/P000103_T1_V1.xlsm`. The four camera files with the same `P..._T..._V...` stem are synchronized views of one session.

Per-view box JSON uses `AnnotationData` tracks with a category (`tagType`), track ID (`_id`), and frame-indexed corner coordinates. Action workbooks contain per-person action timelines. Read the supplied dataset README before writing an annotation parser; verify category names, coordinate conventions, timing, and identity semantics against the actual files. In particular, do not assume every annotated object track is a durable drink identity suitable for this project's reidentification metric.

Eval scene names encode scenario and participants, for example `scene_013_ha2P` is a handover scene. Each scene's `ground_truth.json` maps participant IDs to timestamped events with an object ID, action, robot-interaction flag, and optional `on` object. `object_images/` and `person_images/` are reference galleries, not frame-level boxes.

An audit of the supplied Eval timelines found whitespace-padded action strings, an empty action value, and `pick_up`, which is not in the dataset README's listed action vocabulary. Trim and review these values before building an action mapping; do not silently treat them as equivalent labels.

All released human faces are blurred, including face crops. GROUND therefore cannot provide usable face appearance or attention labels for the project's face-orientation attention evaluation.

## Use with this project

### Coverage audit (2026-12-05)

The supplied `Train/box_annotations/` JSON files were checked across all 792 views: the 2,260 annotated tracks are all `Person`. A person-box and ByteTrack check was run on eight Train sessions across all four views; its sampled metrics and limits are recorded in [footage evaluation](footage-evaluation.md#ground-person-detection-and-tracking-sample). The annotations do not label drink boxes or durable drink identities. The per-session action workbooks were not parsed in this pass. Eval event timelines describe interactions, but do not provide frame-level drink boxes needed to score drink detection or reidentification.

This leaves the drink-reidentification, face-attention, and full-workflow accuracy prerequisites open. Eval's event timelines may inform a separately reviewed action mapping, but its image sequence and object/person reference galleries are not frame-level boxes; faces are blurred. GROUND therefore cannot supply the requested face-attention labels or end-to-end held-out metrics for those issues. Do not report the runtime benchmark as accuracy evidence.

The existing video benchmark reads one MP4 and reports runtime; it does not read GROUND annotations or calculate accuracy. For a smoke benchmark, pass one Train video directly from the USB:

```sh
python3 src/benchmark_video.py "/Volumes/USB DISK/GROUND/Train/videos/C1/P000103_T1_V1_C1.mp4"
```

Replace the example with the session/view being measured. This command reads the clip in place and does not create project data artifacts.

The footage evaluator consumes this project's JSON observation format, not GROUND JSON, XLSM, or image directories. Before claiming detection, tracking, handoff, calibration, or system-comparison results, build or perform a documented annotation mapping and produce reviewed observations in the project format. Keep all tuning decisions on Train and report Eval once as held out. See [footage evaluation](footage-evaluation.md) for the required metrics and evidence limits.

GROUND can support interaction experiments within its domain, but the supplied annotations cannot measure individual drink identity. It cannot establish bar-camera calibration or held-out deployment accuracy, and its blurred faces cannot support face-attention accuracy. Report these as coverage gaps rather than treating runtime smoke checks or dataset labels as evidence for those claims.

# Downloaded dataset inventory

Last checked: 2026-12-05. This is an inventory of the files currently stored on the mounted external drives, not a claim that every dataset is suitable for model evaluation. Volume names and paths are specific to this computer and can change if a drive is renamed. Follow each dataset's current license and access agreement before using or sharing its files.

## GROUND

**Location:** `/Volumes/USB DISK/GROUND/`  
**Contents:** Train and Eval splits. Train has 198 sessions recorded in four synchronized camera views, per-view person boxes, and per-session action workbooks. Eval has 16 scenes of timestamped frames, event timelines, and person/object reference crops. Faces are blurred. The copy occupies about 50 GB.

GROUND is the strongest local source for annotated drink preparation and handovers. Its tabletop and human-robot scenes do not represent a bar camera. The supplied Train boxes label people, not drink objects; Eval event timelines are not frame-level drink boxes. Blurred faces cannot support face or attention evaluation. See the [GROUND usage and evaluation guide](ground-dataset.md) before selecting clips or making claims.

Source: [Honda Research Institute GROUND page](https://usa.honda-ri.com/job-position-detail/-/asset_publisher/SgMsVAEFxU9G/content/dataset-ground-body?_com_liferay_asset_publisher_web_portlet_AssetPublisherPortlet_INSTANCE_SgMsVAEFxU9G_assetEntryId=1605206) and the README bundled with the external copy.

## SALSA

**Location:** `/Volumes/USB DISK/ResearchDatasets/SALSA/`  
**Contents:** `Part1-PosterSession/` and `Part2-CocktailParty/`, each with four synchronized 1024×768, 15 fps camera videos and annotations. Part 1 also has tracking data. `common/` contains camera calibration and projection tools. The annotation and tracking archives are also retained beside their extracted files. Optional badge and Bluetooth sensor logs are not included. The SALSA folder occupies about 1.3 GB.

Part 2 is SALSA's cocktail-party recording; it is **not** the standalone FBK CocktailParty dataset. SALSA can support multi-person tracking, occlusion, position, and head-orientation experiments. It does not provide drink boxes, drink identity, gaze-target, or handoff labels. The project describes the visual data and ground truth in the [SALSA source README](https://tev.fbk.eu/resources/salsa); its stated license is CC BY-NC-SA 3.0.

## AVA annotations

**Location:** `/Volumes/USB DISK/ResearchDatasets/AVA/annotations/`  
**Contents:** Extracted AVA Actions train/validation CSVs and action taxonomy, test video-ID list, and extracted ActiveSpeaker train and test CSV trees. The ActiveSpeaker validation-named archive expands to a directory named `ava_activespeaker_test_v1.0`; the original archives are retained. The AVA source movies are **not** included; the annotations refer to third-party video IDs.

AVA can supply person/action labels such as drinking and face-track speaking labels, but speaking is not gaze or attention. Video availability and terms must be checked for each referenced source. See [Google Research's AVA download page](https://research.google.com/ava/).

## VideoAttentionTarget (VAT)

**Location:** `/Volumes/USB DISK/ResearchDatasets/VideoAttentionTarget/`  
**Contents:** Extracted image sequences, gaze-target annotations, and README. Extraction produced all **71,666** JPEG images listed in the archive and **1,331** annotation text files. The original archive was deleted after extraction completed, as requested. The extracted dataset occupies about 29 GB on the drive (filesystem allocation can exceed the archive's reported uncompressed size because it contains many small files).

VAT is useful for face/head-to-target gaze behavior, including targets outside the frame. It is not a drink-specific or bar dataset. The official project and data access links are on the [VAT project repository](https://github.com/ejcgt/attention-target-detection). Check the source-media terms before redistribution.

## BARISTA

**Location:** `/Volumes/Flash Drive/ResearchDatasets/BARISTA/`  
**Contents:** 185 coffee-preparation videos, each with its `coco_annotation.json`; videos are organized in per-video UUID directories. The dataset is about 19.9 GB. The source repository lists a CC BY-NC 4.0 license.

BARISTA includes persistent object IDs, cup labels, and hand-object relations. The user reviewed the videos and determined that they do not portray the scenario being tested, so this copy is not being used as spec-validation footage. Sources: [BARISTA dataset](https://huggingface.co/datasets/ramblr/BARISTA) and [owner repository](https://github.com/Ramblr-GmbH/BARISTA).

## EPFL Smart Kitchen 30 (selected subset)

**Location:** `/Volumes/Flash Drive/ResearchDatasets/EPFL-Smart-Kitchen-30/`  
**Contents:** A selective subset, not a full dataset copy. It contains one training session (`YH2018/2023_05_22_15_29_49`) and one test session (`YH2004/2023_07_06_08_59_27`), with one exocentric RGB camera video, gaze vectors, camera calibration, timestamps, and activity/action annotations for each. Both selected videos decode at 1280×720 and 30 fps.

Other sessions, camera views, depth, HoloLens video, and 3D pose files were omitted to fit available storage. The release metadata has conflicting license statements; treat the files conservatively as CC BY-NC 4.0 unless the maintainers clarify. Gaze vectors and synchronized views can support gaze-projection checks, but the data lacks drink-relative attention labels. See [additional dataset candidates](additional-dataset-candidates.md). Sources: [EPFL video release](https://zenodo.org/records/15535461) and [annotations release](https://zenodo.org/records/15551913).

## Not present in these downloads

Gaze360, NTU RGB+D, and Ego-Exo4D are not downloaded. Their folders or prior research notes do not count as local copies. The standalone FBK CocktailParty dataset was also unavailable at the checked source links; SALSA Part 2 is a different recording. See [face and interaction dataset research](face-and-interaction-datasets.md) for candidate coverage and [footage sources](footage-sources.md) for project-specific validation limits.

## Storage layout

```text
/Volumes/USB DISK/
├── GROUND/
└── ResearchDatasets/
    ├── AVA/
    ├── SALSA/
    └── VideoAttentionTarget/       # extracted image sequences and annotations

/Volumes/Flash Drive/ResearchDatasets/
├── BARISTA/                         # 185 videos and annotations
├── EPFL-Smart-Kitchen-30/           # selected two-session subset
└── Gaze360/                         # empty; access request pending
```

Gaze360's directory is an empty placeholder, not a downloaded dataset; its access request was pending at the last check. The standalone CocktailParty placeholder was removed; SALSA's separate Cocktail Party session remains under `SALSA/Part2-CocktailParty/`. Recheck mounted drives and access status before relying on this inventory.

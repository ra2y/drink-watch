# Camera tracking research

Research date: 2026-12-04. Scope: a single local bar camera using the project's pinned Ultralytics and MediaPipe packages. This is a design investigation, not measured performance on this camera.

## Existing baseline

`src/detection.py` uses YOLO segmentation and ByteTrack with persistent tracks for people, bottles, wine glasses and cups. COCO defines those drink classes, but a detection is a class and location, not a durable identity or proof of drink contents ([Ultralytics COCO classes](https://docs.ultralytics.com/datasets/detect/coco)). `src/drink_rules.py` already represents owner, contacts, handoffs and unknown attention; its rules depend on the accuracy and continuity of their inputs. `GLOSSARY.md` defines ownership and suspicious contact.

## Person identity after leaving view

Ultralytics documents ByteTrack as motion-based without appearance ReID. Its track buffer retains lost tracks for a limited number of frames. BoT-SORT provides optional appearance matching, but its documented proximity threshold gates appearance matching by spatial overlap, and the buffer still bounds lost tracks ([tracking documentation](https://docs.ultralytics.com/modes/track/)). Therefore enabling BoT-SORT ReID can help short interruptions but is not a general guarantee that a person re-entering after a long absence recovers their prior ID.

For longer gaps, a separate short-lived gallery of person appearance embeddings could propose links between a new track and an expired person, with confidence and ambiguity thresholds, elapsed time and plausible entry/exit locations. Person ReID is an image retrieval problem using appearance embeddings; it is susceptible to viewpoint, lighting and occlusion ([ReidTrack paper](https://openaccess.thecvf.com/content/CVPR2023W/AICity/papers/Specker_ReidTrack_Reid-Only_Multi-Target_Multi-Camera_Tracking_CVPRW_2023_paper.pdf), [occluded ReID research](https://openaccess.thecvf.com/content/ICCV2021/papers/Chen_Occlude_Them_All_Occlusion-Aware_Attention_Network_for_Occluded_Person_Re-ID_ICCV_2021_paper.pdf)). Similar clothing, changed appearance and poor crops make false matches plausible. Treat uncertain or competing matches as unknown rather than automatically inheriting ownership. Test any separate encoder and tracker configuration against the pinned package and actual hardware; no particular encoder or threshold is validated here.

## Individual drinks

Track each detection as an individual object, retaining a separate owner state for each track, and associate it over time using location, motion, class and segmentation where available. Keep a short lost state for occlusion and stationary glasses, but do not join visually identical adjacent drinks on proximity alone. Hands often occlude manipulated objects; research on hand-object tracking explicitly addresses this difficulty ([InterTracker](https://arxiv.org/abs/2308.03061)). If a drink disappears and multiple candidate glasses are plausible on return, mark its identity and ownership unknown. Benchmark detection recall and track fragmentation for transparent glasses, dim light, clustered cups, hands covering glasses and drinks moved off camera. A custom labeled dataset and fine-tuning are options only if baseline recall is inadequate.

## Attention

MediaPipe Face Landmarker outputs face landmarks and optional facial transformation matrices and expression blendshapes; these are not a direct measurement of whether a person notices a drink ([Google Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker?tab=Python)). A calibrated head-orientation estimate can be compared with the drink's image location as a coarse proxy; OpenCV's pose estimation requires 3D–2D correspondences and camera calibration ([OpenCV pose documentation](https://docs.opencv.org/4.x/dc/d2c/tutorial_real_time_pose.html)). Head orientation is not eye gaze or awareness, and a single camera cannot reliably recover a drink's depth from 2D overlap alone. If the face is too small, turned away, occluded or cannot be associated confidently with a person, report attention unknown. Validate this proxy against annotated attentive/looked-away/unknown clips before applying it to the existing rule.

## Contact and handoffs

MediaPipe Hand Landmarker provides image and hand-relative world landmarks and handedness for detected hands, but not the identity of their owner or physical contact with a glass ([Google Hand Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Python)). Associate hands to person tracks conservatively, then use hand proximity to the drink mask or box and consistent movement over multiple frames as contact evidence. Image overlap is not proof of contact because of depth and occlusion.

A candidate handoff should require an identifiable giver and recipient, temporally overlapping evidence of both contacting the same drink, then giver release while the recipient remains in contact. The existing rule already expresses this sequence and requires a bartender or attentive owner as giver. Reject ambiguous hand-to-person associations and incomplete visibility as unknown. The HOH research dataset demonstrates that human-object-human handovers are a distinct temporal interaction, not simply a single-frame overlap ([HOH dataset paper](https://proceedings.neurips.cc/paper_files/paper/2023/hash/d8c6a37c4c94e9a63e53d296f1f668ae-Abstract-Datasets_and_Benchmarks.html)).

## Practical evaluation order

1. Record and manually annotate representative clips with person and drink identities, visible hand contacts, handoffs, and attention including unknown; separate clips by session for tuning and evaluation.
2. Measure drink detection recall, track identity switches and fragmentation, false person re-links, contact and handoff precision/recall, attention confusion including unknown, and end-to-end suspicious-contact false alarms and misses. Include crowds, similar clothing, long exits, stationary drinks, camera movement, glare and poor lighting.
3. Compare the existing ByteTrack baseline with BoT-SORT plus ReID and, only if needed, a separate long-gap gallery. Measure end-to-end latency and dropped frames on the deployment machine. Select thresholds from the tuning clips and report held-out results; leave ambiguous identity and attention unknown.

These are recommendations, not evidence that any method will meet a particular reliability target. A camera-only system cannot establish tampering or guarantee that a drink is safe; events need human review.

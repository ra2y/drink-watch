# Face and interaction video datasets

Research date: 2026-12-05. This survey looks for footage and labels that could complement GROUND, especially visible faces, head orientation, gaze targets, and drink or hand interaction. Dataset access does not imply that the footage is representative of a bar camera or that its media can be redistributed. Check each current license and access agreement before downloading or sharing.

## Best candidates

| Dataset | Useful coverage | Face and annotation notes | Limits and access |
| --- | --- | --- | --- |
| [SALSA](https://tev.fbk.eu/resources/salsa) | About an hour of multi-view indoor social interaction, including a cocktail party with food and beverages. | Four synchronized RGB cameras; person position and head/body orientation annotations every three seconds. The source does not state whether faces are blurred; inspect a sample before relying on face visibility. | Closest social-drink scene match found. No drink boxes, contact labels, or gaze targets. CC BY-NC-SA 3.0. |
| [CocktailParty](https://tev.fbk.eu/resources/cocktailparty) | About 30 minutes of six-person cocktail-party footage with clutter and occlusion. | Four camera views; position and horizontal head orientation from a body tracker, plus sparse manually annotated group formations. Face blur status is not specified. | Useful for people tracking and head-orientation plumbing, but head pose is not gaze and there are no drink or handoff labels. Research or academic use only. |
| [AVA Actions and ActiveSpeaker](https://research.google.com/ava/) | Movie scenes with person-localized actions, including `drink`, giving/serving, and taking an object. | AVA Actions has person boxes and action labels at one-second intervals. AVA ActiveSpeaker labels speaking state for visible faces and face tracks; this supplies explicit face regions, but speaking is not attention or gaze. | Not bar-camera footage. The dataset supplies YouTube video IDs and annotations; check the source video's availability and terms individually before use. |
| [VideoAttentionTarget (VAT)](https://github.com/ejcgt/attention-target-detection) | 1,331 video sequences with per-frame gaze targets, including targets outside the frame. | Directly useful for evaluating whether a face/head crop points toward a visual target over time. The project links the paper, code, and dataset access. | No drink-specific targets or bar domain. Many clips originate from online media; verify media terms and current download availability. |
| [Gaze360](https://gaze360.csail.mit.edu/iccv2019_gaze360.pdf) | 3D gaze labels across varied head poses and distances. | 197,588 labeled frames from 238 people; released data is primarily person/head crops with face and eye detections where available. Useful for face/gaze estimation, not scene-level interaction. | Non-commercial research terms; the repository points to a large download and the release may require access steps. Does not provide full bar scenes, drink context, or ownership labels. |
| [NTU RGB+D / NTU RGB+D 120](https://rose1.ntu.edu.sg/dataset/actionRecognition/) | Scripted action clips with classes such as drinking water and giving an object. | RGB, depth, infrared and skeleton streams from synchronized cameras; participants consented to the collection. | Controlled isolated actions rather than social bar scenes. Face visibility and gaze labels are not promised. Requires account/request approval and acceptance of the release agreement. |
| [Ego-Exo4D](https://docs.ego-exo4d-data.org/) | Large synchronized egocentric and exocentric collection with procedural activities, hands, objects and gaze-related annotations. | Useful for hand/object interaction and multi-view context; access documentation does not guarantee face visibility in every take. | Broad cooking and activity coverage, not a beverage/bar dataset. Current access uses Lab22 and a separate agreement. |

## How they complement GROUND

GROUND remains the closest match for annotated drink preparation and handovers, but its supplied faces are blurred and its current annotations do not provide face-attention labels. SALSA is the closest social food-and-drink setting; CocktailParty is a smaller, occlusion-heavy social scene. Neither source claims face visibility, so sample inspection is needed before treating either as face data.

For explicit face crops and temporal action labels, AVA ActiveSpeaker and AVA Actions offer the most direct complementary signal. AVA's drink and serve labels can help exercise person/action paths, while ActiveSpeaker can exercise face localization and track association. They do not establish gaze or attention. VAT is the strongest candidate for gaze-target behavior over video. Gaze360 is better suited to testing a gaze estimator on face/head crops than evaluating scene-level behavior.

NTU can provide controlled drinking-action examples. Ego-Exo4D may help with hand/object interaction experiments, but both have substantial domain and annotation gaps for bar monitoring.

## Suggested evaluation use

- Use SALSA and CocktailParty for social-scene person tracking, occlusion, and head-orientation smoke checks after inspecting face visibility.
- Use AVA for person-localized drink/serve action and visible-face track experiments, keeping speaking, head pose, and attention as distinct labels.
- Use VAT for temporal gaze-target evaluation and Gaze360 for face/head gaze-estimation checks.
- Use NTU or Ego-Exo4D only for the specific controlled action or hand/object components their labels support.
- Do not infer drink identity, physical contact, ownership, handoff correctness, or bar-domain accuracy from these datasets unless those labels exist and a documented mapping has been reviewed. For deployment validation, collect consented footage from the intended camera setup and annotate the required behaviors.

This is a source survey, not measured project performance. Footage, annotation completeness, face visibility, and download access can change; confirm them against the linked dataset owner's current terms before use.

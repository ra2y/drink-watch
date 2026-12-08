# Drink monitoring requirements

This document records the behavior agreed for the camera monitoring system. It describes the intended behavior; the implementation notes at the end identify current limits.

## Detection and identity

- Use instance segmentation to distinguish individual people and drink containers. Associate detected hands with the segmented person they belong to.
- Track each person and drink separately. When either leaves the camera view and later returns, attempt to recognize it and restore the same identity.
- Flag uncertain identities for review. Do not treat an uncertain match as confirmed or automatically attach a previous drink's ownership to it.
- Drinks may be anywhere in the camera view. There is no drink zone.

## Bartenders and zones

- Provide a bartender zone and retain the till zone. A person is a bartender while their feet and lower body are in the bartender zone; a hand or arm reaching into it is not enough.
- Bartenders are safe people. They may hold any drink and access any zone without being flagged as suspicious.
- A bartender can create and serve a drink. Drinks can move outside the bartender zone.

## Drink ownership and handoffs

- Each drink has an owner, or its ownership is unknown. A drink served by a bartender belongs to the recipient after a visible handoff.
- For a bartender handoff, both bartender and recipient must visibly contact the same drink, followed by the bartender releasing it while the recipient retains contact. If the handoff is obscured or ambiguous, flag ownership as unknown for review.
- Ownership can transfer between customers. Transfer it only when the current owner is attentive and visibly passes the drink to the recipient. If someone takes it while the owner is looking away, keep the existing owner and flag the interaction as suspicious.
- Bartender access alone does not make a drink suspicious or automatically make the bartender its owner.

## Attention and suspicious activity

- An owner is considered to be monitoring a drink when their visible face is oriented toward it. Face orientation is an approximation of attention; if attention cannot be determined, mark it unknown and flag the interaction for review.
- When someone other than the owner or a bartender contacts or acts on a drink while the owner is looking away, mark the interaction suspicious. Also mark such contact suspicious when the owner is absent from the camera view.
- Do not treat another person's contact as suspicious solely because they are not the owner if the owner is monitoring the drink. An attentive owner may hand it to them.
- Uncertain ownership, identity, attention, or contact requires review; uncertainty alone is not a confirmed suspicious action.

## Live preview and review

- Show the processed camera frame with the segmentation and observations actually used by the rules, rather than bounding boxes or detections from a different frame.
- Color bartender masks green, other people blue, and a non-bartender with an active suspicious alert red. Uncertain cases alone do not turn a person red.
- Display useful identifiers and rule state, including unknown values, and make suspicious and uncertain events available for review.
- Selecting an event row opens its details and video. Background updates preserve the selected event, including when its row moves off the current page; changing filters or pages selects the first event in the new view.

## Validation and implementation limits

### Current implementation limits

- Person appearance matching uses a pretrained person reidentification encoder. Drink matching uses embeddings from the pretrained object segmentation model, which recognizes drink-container classes but was not trained to distinguish individual containers. Both use unvalidated thresholds. Returning candidates are marked uncertain and uncertain drinks do not automatically regain their previous owner.
- Attention is an uncalibrated estimate from facial landmarks, not a direct measurement of gaze or awareness. The current hand-to-drink rule uses image-space proximity, which cannot prove physical contact.
- The live preview displays processed frames at the processing rate after model initialization. During initialization it displays the camera feed before detections are available.
- Saved incident clips retain every frame made available by processing and encode at the measured capture cadence, without a fixed FPS cap; actual frame availability depends on capture and processing cadence.
- The person, drink, attention, contact, and handoff behavior has not been validated against representative live bar footage. Alerts require human review; the system cannot guarantee that a drink is safe.

For tracking options and an evaluation plan, see [camera tracking research](camera-tracking-research.md). For the observation format, command, session split rules, and metric definitions, see [footage evaluation](footage-evaluation.md).

### Existing footage smoke test

On 2026-12-04, three frames each from the nine existing incident clips (27 frames total, 0.6–1.5 seconds per clip) were run through the installed person/drink segmentation and face/hand landmark models. The samples produced 56 person detections and 46 hand detections, but no drink detections and no face detections. This checks that the models run on those clips; it does not measure tracking identity switches or attention accuracy. The clips have no annotations, and these samples do not establish whether representative handoffs are present. A one-second gap in suspicious contact evidence is treated as detector flicker for event counting; distinct contacts separated by a shorter gap may be counted as one.

### Drink identity evidence still needed

Drink reidentification has not been compared with the ByteTrack baseline. The existing incident clips contain no detected drinks in the sampled frames and have no identity annotations, so there is no tuning or held-out evidence for matching individual containers. Drink embeddings from the generic segmentation model are not used to relink tracks; similar containers and disappearance make those links unsupported. A new track after a drink disappears receives a distinct uncertain identity, and the prior owner is cleared when its track is absent. Ownership therefore stays unknown instead of transferring to a visually similar candidate.

Before selecting or integrating a drink reidentification candidate, collect representative, manually annotated drink sessions and split by session into tuning and held-out sets. Include similar containers, disappearance and return, occlusion, motion, and multiple plausible candidates. Compare the baseline and candidate on identity switches, fragmentations, proposed-link precision and false links, unknown/abstention rate, and end-to-end ownership errors. Record per-frame inference cost and dropped frames on the deployment hardware. Report each split separately; the current synthetic evaluator fixture and existing clips do not establish drink identity accuracy or candidate performance.

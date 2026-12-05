# Footage sources

Research date: 2026-12-05. These sources can help exercise video decoding, person/drink detection, tracking, and interaction code. Public availability does not make a source representative of a fixed bar camera or suitable evidence for accuracy claims. Follow each source's terms and retain its URL, download date, and license with any local copy.

## Best fit for interaction smoke tests: GROUND

[GROUND from Honda Research Institute](https://usa.honda-ri.com/job-position-detail/-/asset_publisher/SgMsVAEFxU9G/content/dataset-ground-body?_com_liferay_asset_publisher_web_portlet_AssetPublisherPortlet_INSTANCE_SgMsVAEFxU9G_assetEntryId=1605206) contains drink-preparation scenarios from four synchronized 1080p, 30 fps viewpoints, person and object boxes, persistent participant identities, and labels including handover and collaborative pour. Its separate evaluation subset includes bottle-to-cup pouring and person-to-person handovers. This makes it the strongest located source for checking whether interaction and object-tracking code runs on real video, but its tabletop and human-robot setup differs from a bar surveillance camera. Access is limited to non-commercial research; requesters must be university-affiliated and use institutional email. See the dataset owner's [access and license terms](https://usa.honda-ri.com/job-position-detail/-/asset_publisher/SgMsVAEFxU9G/content/dataset-ground-body?_com_liferay_asset_publisher_web_portlet_AssetPublisherPortlet_INSTANCE_SgMsVAEFxU9G_assetEntryId=1605206).

## Tracking and occlusion: CocktailParty

The [FBK CocktailParty dataset](https://tev.fbk.eu/resources/cocktailparty) offers about 30 minutes of multi-view footage of six people in a cluttered cocktail-party scene, with frequent occlusion, head orientation, position tracking, and sparse group annotations. It can smoke-test multi-person tracking and head-orientation plumbing. The page permits research or academic use only, and the lab scene does not provide bar-service handoff or drink annotations.

## Quick pipeline checks: Pexels

The [Pexels bartender pouring clip](https://www.pexels.com/video/a-bartender-is-pouring-a-drink-into-a-glass-4667117/) is a short, high-resolution example for checking video loading and basic person/container detections. It is staged close-up portrait footage, so it does not test a fixed wide-angle camera, crowded customers, or representative handoffs. Pexels says its videos are free to use and modify, with no attribution required, while prohibiting standalone redistribution and certain uses involving identifiable people or implied endorsement; review the current [Pexels license](https://www.pexels.com/license) before sharing or redistributing a copy.

[Pixabay's bartender video search](https://pixabay.com/videos/search/bartender/) is another place to find quick clips. Inspect and record the individual asset and its terms before use: Pixabay allows free use and modification without attribution but prohibits standalone redistribution, and third-party privacy, property, and other rights may still apply ([license summary](https://pixabay.com/service/license-summary/)).

## What these sources can support

- Use stock clips for decoder and inference smoke checks only.
- Use GROUND to exercise labeled object/action and handover pathways where its viewpoint fits.
- Use CocktailParty to exercise tracking under occlusion and head-orientation inputs.
- Do not treat any of these sources as representative held-out bar footage, deployment calibration data, or a basis for empirical accuracy claims or system comparisons. Their camera geometry, participants, task, and annotations differ from the intended deployment setting. The project's evaluation evidence requirements remain in [footage evaluation](footage-evaluation.md).

## GitHub issue context

The task points to GitHub issues for additional scope details. I could not retrieve the repository's issue list in this session (`gh` is not authenticated here, and the web lookup did not expose the repository issues), so this note does not infer issue numbers or quote their contents. The documented project limits remain the source of truth until those issue links are available.

# Agent Routing Guide

Use this guide to make operation and model selection deterministic.

## Intent -> command -> route

| User intent | Preferred command | Relay route | Sync? |
|---|---|---|---|
| Discover models/capabilities | `models [--type image|video]` | `GET /models` | yes |
| Text -> image | `image-generate` | `POST /images/generations` | yes |
| Existing Relay image assets -> image | `image-generate --reference-asset-id` | `POST /images/generations` | yes |
| Upload reusable local image | `upload-reference` | `POST /api/upload/reference` | yes |
| Edit local image | `image-edit` | `POST /images/edits` | yes |
| Multiple local edit/style refs | `image-edit --reference-image ...` | `POST /images/edits` | yes |
| Text -> video | `video-text` | `POST /videos` | no |
| One local image -> video | `video-image` | image upload -> `/videos` | no |
| First/last frame transition | `video-transition` | 2 image uploads -> `/videos` | no |
| Existing Relay image assets -> video | `video-assets` | `POST /videos` | no |
| Reference video/audio URLs -> video | `video-multimodal` | `POST /videos` | no |
| Inspect task | `task` | `GET /tasks/{id}` | yes |

## Capability-first model selection

1. Exact user-supplied deployed Relay model code wins, provided it supports the requested operation.
2. Otherwise call `models`.
3. For API-key auth, current `/models` returns an OpenAI-style object extended with:
   - `type`
   - image flags/sizes
   - `supports_text_to_video`
   - `supports_image_to_video`
   - `supports_reference_video`
   - `supports_reference_audio`
   - `supported_resolutions`
   - `supported_ratios`
   - `supported_durations`
   - video defaults
   - Note: it does **not** currently include `supports_multiple_references`, the DB flag used by first+last-frame route validation.
4. Prefer `type=video` filtering for video tasks.
5. Check requested reference modalities and controls against the selected model; route-level acceptance does not imply provider/model support. For first+last-frame mode, API-key discovery alone cannot verify the `supports_multiple_references` DB flag; session-authenticated full model rows can expose it.
6. Never silently substitute one model for another.

Current repository seed defaults are useful hints only:

- `image-pro`: Seedream 5.0-family external ID
- `image-standard`: Seedream 4.5-family external ID
- `video-seedance-1.5-pro`: Seedance 1.5 Pro; audio generation; no reference video/audio
- `video-seedance-2.0`: Seedance 2.0; reference video/audio enabled

A deployed database may differ.

## Image routing

Prefer `/images/generations` for plain text-to-image or when reference media already exists as Relay asset IDs. It returns final image data synchronously.

Prefer `/images/edits` when the primary source is a local image. It accepts multipart source/reference files directly and avoids a separate upload step.

## Video routing

All Relay video generation is asynchronous.

### Image reference count controls mode

Current route behavior ignores `task_type` for mode selection:

- 0 `reference_asset_ids` -> `text_to_video`
- 1 -> `image_to_video`, assigned `first_frame`
- 2 -> `first_last_frame`, assigned `[first_frame,last_frame]`

Preserve first/last image order. The wrapper uploads first and last frames sequentially before submission.

### Multimodal references

`reference_videos` and `reference_audios` are independent of the image-reference count. They do not alter the route's task type; they are passed as additional provider content.

Use provider-reachable HTTP(S) URLs. Do **not** pass local file paths or `blob:` browser URLs. Relay currently has no public video/audio upload route that produces these URL fields reliably.

### Audio control

If the model supports audio generation, use `--generate-audio true|false` when the user's intent is explicit. If omitted, Relay's executor/model defaults apply.

## Control-plane validation

The route accepts:

- resolutions: 480p, 720p, 1080p
- ratios: 16:9, 9:16, 1:1, 4:3, 3:4, 21:9, adaptive
- duration: -1 or 4..12 seconds

But each model publishes a narrower capability list. Always prefer model metadata over the route's superset enum. For example, current seed metadata advertises `adaptive` for Seedance 1.5 Pro but not Seedance 2.0.

## Prompt compilation

Keep two layers separate:

- prompt: subject/content, appearance, action, environment, camera, continuity, reference mapping, sound intent;
- API: model, size/resolution, ratio, duration, count, `generate_audio`, reference URLs/asset IDs.

For Seedance 2.0 multimodal tasks, explicitly map reference function in prose, e.g. “参考视频用于运镜节奏；参考音频用于动作节拍；首帧图片锁定角色外观”。

## Idempotency

For paid calls, reuse a stable `idempotency_key` across retries of the same intended operation. A new key means a new independent generation.

## Result handling

Video workflow:

1. submit `/videos`;
2. obtain `task_id`;
3. poll `/tasks/{task_id}` with a bounded timeout;
4. on `succeeded`, fetch `/videos?task_id={task_id}`;
5. return/download signed asset URL.

Treat a queued/running task as incomplete.

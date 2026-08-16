# Known Gaps, Mismatches, and Agent Hazards

Audited at `techdou/relay-studio` commit `e5d51eeb99b7000b63f8993f561d7c6192795837`.

These are current source-level hazards that matter for autonomous callers.

## Resolved since skill v1.0.0

The following previous gaps are now fixed upstream:

- API-key `/models` now exposes video `type`, capability flags, resolutions, ratios, durations, defaults, and reference-video/audio support.
- Public video schema now accepts `3:4`.
- Public video schema now accepts `generate_audio`.
- `supabase/seed.sql` now includes explicit Seedance 1.5 Pro and Seedance 2.0 model rows.
- Seed image sizes were aligned toward current provider conventions.

Do not keep old defensive assumptions from skill v1.0.0.

## P0: README video request example is still stale

README still demonstrates fields such as:

```json
{"model":"seedance","type":"text_to_video","aspect_ratio":"16:9"}
```

and says image/video modes accept `image_url`, `first_frame_url`, and `last_frame_url`.

Current `/api/v1/videos` route actually reads:

```text
model, prompt, resolution, ratio, duration,
generate_audio, reference_videos, reference_audios,
reference_asset_ids, idempotency_key
```

Do not copy README video payload fields into Agent calls.

## P0: `task_type`, `image_url`, and `image_role` exist in schema but are not consumed

`createVideoTaskSchema` currently contains:

- `task_type`
- `image_url`
- `image_role`

But the route destructuring and task creation do not use those fields.

Consequences:

- `task_type` does not choose mode.
- `image_url` does not create an image reference.
- `image_role` does not change first/last-frame behavior.

Mode remains reference-count driven.

## P0: Video mode is still image-reference-count driven

- 0 `reference_asset_ids` -> text-to-video
- 1 -> image-to-video as `first_frame`
- 2 -> first/last frame in array order

An Agent must not expect `task_type` to override this.

## P0: Studio local reference video/audio upload path is not aligned with the API

The Studio UI added local reference video/audio upload handlers, but they currently reuse:

```text
POST /api/upload/reference
```

That upload route accepts only PNG/JPEG/WebP image MIME types.

The UI code also submits fields named:

```text
reference_video_asset_ids
reference_audio_asset_ids
```

while the `/videos` route currently reads:

```text
reference_videos
reference_audios
```

and expects those values to be URL arrays.

Therefore Agent callers should **not** emulate the current UI upload path for video/audio references. Use provider-reachable HTTP(S) URLs in `reference_videos` / `reference_audios`.

## P1: API-key `/models` still omits the first/last-frame capability flag

The enriched API-key model response now exposes most video capabilities, but it does not return `supports_multiple_references`.

`/videos` uses the DB `supports_multiple_references` field to permit two-image first+last-frame mode. Therefore an API-key Agent cannot fully preflight first+last support from `/models` alone.

If session auth is available, the full model row can expose this field. Otherwise, treat a server rejection as a model-config capability result; do not silently remove the last frame.

## P1: Seedance 2.0 advertises more reference images than the public route accepts

Current seed metadata says Seedance 2.0 can use up to 9 reference images, but public `createVideoTaskSchema` limits:

```text
reference_asset_ids: max 2
```

The route also interprets two image IDs specifically as first+last frames.

Therefore the full “up to 9 reference images” multimodal provider capability is not currently expressible through this public Relay field.

## P1: Public API still exposes only part of video provider options

Provider/executor handles:

- `watermark`
- `camerafixed`
- `generateAudio`
- `maxWaitTime`

Public route now exposes `generate_audio`, but not caller controls for `watermark` or `camerafixed`.

A prompt may request fixed-camera behavior semantically, but that is not an API hard control.

## P1: Edit mask is not a dedicated downstream mask

`/images/edits` validates the mask file and dimensions, then appends the mask as another generic image data URI. The image provider maps all references through its generic `image` field.

Treat mask as compatibility/reference guidance, not guaranteed alpha-region inpainting.

## P1: Model metadata and DB capability columns can diverge

`/models` API-key response intentionally falls back from DB video capability columns to `capability_metadata`.

However `/videos` mode checks use DB fields such as:

```text
supports_text_to_video
supports_image_to_video
supports_multiple_references
```

The current `model_configs` schema defaults video support columns to false, while the seed INSERT does not explicitly include the two video support columns in its column list and places video capabilities in `capability_metadata`.

This creates a deployment risk: `/models` may report a capability from metadata while `/videos` rejects the same mode if the deployed DB columns were not separately populated by DB sync/admin logic.

Agents cannot repair this client-side. If a model is listed as capable but `/videos` returns “此模型不支持文生视频/图生视频”, report a server model-config inconsistency rather than changing the request arbitrarily.

## P1: Repository migration directory does not show a new migration for recent video schema changes

At the audited commit, `supabase/migrations/` still contains only `0001`-`0003`, even though application schema now includes additional video capability/quota columns.

This is primarily a deployment concern, but it can explain production/dev behavior differences. The skill should trust the live `/models` response and actual route errors over repository seed assumptions.

## P2: Relay route duration is narrower than broader upstream Seedance 2.0 product capability

Current Relay public schema accepts at most 12 seconds, while current official Seedance 2.0 materials may advertise broader duration support in other product/API contexts.

The skill must follow **Relay's validated route**, not the broader upstream product limit.

## P2: Reference-upload scope coupling remains

`POST /api/upload/reference` requires `images:write`.

A video-only key with `videos:write` but no `images:write` cannot upload local first/last image frames through the public Relay workflow.

## P2: Video watermark defaults remain server-controlled

Executor defaults video watermark to true when not otherwise set internally. Public `/videos` does not expose a watermark field.

Do not promise that a caller can disable visible video watermark through this public route.

## Recommended upstream fixes

1. Rewrite README video examples to use the actual route contract and real seeded model codes.
2. Either consume or remove `task_type`, `image_url`, and `image_role` from public schema.
3. Add a proper media upload/reference endpoint for video/audio, or document URL-only reference inputs.
4. Align Studio reference-video/audio request fields with backend (`reference_videos`, `reference_audios`).
5. Decide how Seedance 2.0 multi-image reference mode (>2 images) should be represented without colliding with first/last-frame semantics.
6. Expose watermark/camera controls intentionally or document server defaults.
7. Align seed INSERTs, DB capability columns, and migrations so `/models` and `/videos` cannot disagree.
8. Add explicit migrations for new schema/quota/model capability fields.
9. Consider a shared media-reference upload scope instead of requiring `images:write` for video frame uploads.

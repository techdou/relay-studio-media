# Relay Studio API Contract

Audited repository: `techdou/relay-studio`, `main` at `e5d51eeb99b7000b63f8993f561d7c6192795837` (2026-08-17).

Source routes are authoritative when README examples disagree.

## 1. Base URL and authentication

If the service is hosted at `https://relay.example.com`:

- API v1 base: `https://relay.example.com/api/v1`
- reference image upload: `https://relay.example.com/api/upload/reference`

Supported auth:

```http
Authorization: Bearer irs_live_...
```

or:

```http
x-session: <Supabase access token>
```

API-key scopes relevant to this skill:

- `models:read`
- `images:read`, `images:write`
- `videos:read`, `videos:write`
- `tasks:read`, `tasks:write`
- `usage:read`

Reference image upload currently requires `images:write` even when the uploaded image is used for video.

## 2. Model discovery

```http
GET /api/v1/models
```

With `irs_live_*` API-key auth, current route returns:

```json
{
  "object": "list",
  "data": [
    {
      "id": "video-seedance-2.0",
      "object": "model",
      "owned_by": "relay-studio",
      "display_name": "Seedance 2.0",
      "provider_type": "coze_coding_video",
      "type": "video",
      "supports_text_to_video": true,
      "supports_image_to_video": true,
      "supports_reference_video": true,
      "supports_reference_audio": true,
      "supported_resolutions": ["480p", "720p", "1080p"],
      "supported_ratios": ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"],
      "supported_durations": [-1, 4, 5, 6, 7, 8, 9, 10, 11, 12],
      "max_videos_per_request": 1,
      "default_resolution": "720p",
      "default_ratio": "16:9",
      "default_duration": 5
    }
  ]
}
```

The exact list is deployment-controlled by `model_configs`, user model allowlists, and enable flags. Do not hard-code seed rows as the only possible models.

The API-key shape still omits `supports_multiple_references`, even though `/videos` uses that DB field to gate two-image first+last-frame mode. So API-key discovery can preflight most video features but cannot conclusively prove first+last support.

Session auth returns the normal Relay envelope with full model rows:

```json
{"data":[...],"request_id":"..."}
```

## 3. Current repository seed model mappings

Current `supabase/seed.sql` defines:

| Relay code | External model ID | Media | Key seed capability |
|---|---|---|---|
| `image-pro` | `doubao-seedream-5-0-260128` | image | text/image generation, 2K/4K-style sizes |
| `image-standard` | `doubao-seedream-4-5-251128` | image | text-to-image |
| `video-seedance-1.5-pro` | `doubao-seedance-1-5-pro-251215` | video | T2V/I2V metadata, `adaptive`, audio default true |
| `video-seedance-2.0` | `doubao-seedance-2-0-260128` | video | multimodal reference video/audio metadata |

These are source seed defaults, not a promise about any deployed instance.

## 4. Text-to-image / existing-asset image-to-image

```http
POST /api/v1/images/generations
Content-Type: application/json
```

Request:

```json
{
  "model": "image-pro",
  "prompt": "...",
  "size": "2K",
  "n": 1,
  "response_format": "url",
  "reference_asset_ids": [],
  "visible_watermark": false,
  "idempotency_key": "optional-stable-key"
}
```

Schema:

- `model`: default `image-pro`
- `prompt`: 1-4000 chars
- `size`: optional string
- `n`: integer 1-4
- `response_format`: `url | b64_json`
- `reference_asset_ids`: 0-4 UUIDs
- `visible_watermark`: boolean
- `idempotency_key`: max 128 chars

Non-empty `reference_asset_ids` switches this route to `image_to_image` automatically.

OpenAI model aliases:

- `dall-e-2` -> `image-standard`
- `dall-e-3` -> `image-pro`
- `stable-diffusion` -> `image-standard`

Selected size aliases include:

- `1024x1024`, `1024x1792`, `1792x1024` -> `2K`
- `512x512` -> `512x512`
- `2048x2048`, `2560x1440`, `3840x2160`, `4096x4096` pass through

Success:

```json
{
  "created": 1710000000,
  "data": [{"url":"https://...","revised_prompt":"..."}]
}
```

## 5. Local image edit

```http
POST /api/v1/images/edits
Content-Type: multipart/form-data
```

Fields:

- `image`: required primary source (`image[]` also accepted)
- `prompt`: required
- `model`: default `dall-e-2`
- `size`: default `1024x1024`
- `n`: 1-4
- `response_format`: `url | b64_json`
- repeated `reference_image`: max 4
- optional `mask`

Route constraints:

- source/reference/mask actual content: PNG/JPEG/WebP
- each <= 4 MB
- mask dimensions must equal source dimensions

Downstream caveat: Relay turns source + extra refs + mask into generic image data-URI references. The Coze image provider has no dedicated mask field in this route, so strict pixel-region inpainting is not guaranteed.

## 6. Upload a reference image

```http
POST /api/upload/reference
Content-Type: multipart/form-data
```

Field: `file`.

Actual route allows only PNG/JPEG/WebP and <=10 MB. It returns:

```json
{
  "data": {
    "asset_id": "uuid",
    "object_key": "users/..."
  },
  "request_id": "..."
}
```

Use `asset_id` in `/api/v1/videos.reference_asset_ids`.

## 7. Video generation request

```http
POST /api/v1/videos
Content-Type: application/json
```

Current validated fields:

```json
{
  "model": "video-seedance-2.0",
  "prompt": "...",
  "resolution": "720p",
  "ratio": "16:9",
  "duration": 5,
  "reference_asset_ids": [],
  "generate_audio": true,
  "reference_videos": ["https://cdn.example.com/ref.mp4"],
  "reference_audios": ["https://cdn.example.com/ref.mp3"],
  "idempotency_key": "optional-stable-key"
}
```

Public schema:

- `model`: required
- `prompt`: 1-4000 chars
- `resolution`: `480p | 720p | 1080p`; default `720p`
- `ratio`: `16:9 | 9:16 | 1:1 | 4:3 | 3:4 | 21:9 | adaptive`; default `16:9`
- `duration`: integer `-1..12`, but meaningful accepted convention is `-1` or positive durations supported by the selected model; current seed metadata uses `-1,4..12`
- `reference_asset_ids`: max 2 UUIDs
- `generate_audio`: optional boolean
- `reference_videos`: optional URL array, max 3
- `reference_audios`: optional URL array, max 3
- `idempotency_key`: max 128 chars
- schema also contains `task_type`, `image_url`, and `image_role`; current route does not use them for submission logic

The wrapper restricts reference video/audio values to HTTP(S) URLs because provider-side fetching cannot use local paths or browser `blob:` URLs.

### Model-specific validation

Before task creation, Relay validates resolution and ratio against model config/capability metadata. Therefore a route-valid enum can still be rejected for the selected model.

Current seed examples:

- Seedance 1.5 Pro metadata: resolutions 480/720/1080p; ratios include `adaptive`; durations `-1,4..12`; reference video/audio false; audio default true.
- Seedance 2.0 metadata: resolutions 480/720/1080p; ratios do **not** include `adaptive`; durations `-1,4..12`; reference video/audio true; max 3 each.

## 8. Video mode selection

Current route derives task type from `reference_asset_ids` count, not `task_type`:

- 0 image IDs -> `text_to_video`
- 1 -> `image_to_video`, role `first_frame`
- 2 -> `first_last_frame`, roles `[first_frame,last_frame]`

`reference_videos` and `reference_audios` are additional provider inputs and do not change this count-based task type.

## 9. Provider mapping

Executor passes video fields roughly as:

```text
prompt -> text content item
reference image URLs/data URIs -> image_url content items with roles
reference_videos -> video_url content items
reference_audios -> audio_url content items
external_model_id -> model
resolution -> resolution
ratio -> ratio
duration -> duration
generate_audio -> generateAudio
```

Provider also supports internal `watermark`, `camerafixed`, and `maxWaitTime`, but the public `/videos` schema does not expose caller controls for watermark/camera-fixed.

## 10. Video submission and polling

Submission response:

```json
{
  "data": {
    "task_id": "uuid",
    "status": "queued",
    "created_at": "...",
    "status_url": "/api/v1/tasks/uuid"
  },
  "request_id": "..."
}
```

Poll:

```http
GET /api/v1/tasks/{task_id}
```

On `succeeded`, fetch:

```http
GET /api/v1/videos?task_id={task_id}
```

The returned video asset has a short-lived signed `url`.

## 11. Important contract boundary

Relay's route schema is a **superset** of each model's capabilities. Agents should:

1. query `/models`;
2. select the exact model;
3. validate requested ratio/resolution/duration/reference types against that model;
4. then submit.

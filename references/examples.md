# API Examples

These examples follow the audited source contract at commit `e5d51ee`, not the stale README video payload.

Assume:

```bash
BASE="https://relay.example.com/api/v1"
KEY="irs_live_..."
```

## Query video models and capabilities

```bash
curl "$BASE/models" \
  -H "Authorization: Bearer $KEY"
```

Look for `type: "video"`, supported ratios/durations, and reference-video/audio flags.

## Text to image

```bash
curl "$BASE/images/generations" \
  -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "image-pro",
    "prompt": "商业产品摄影，一只磨砂银色便携咖啡机放在浅灰石材台面上，柔和窗光，极简现代厨房背景",
    "size": "2K",
    "n": 1,
    "response_format": "url"
  }'
```

## Direct local image edit

```bash
curl "$BASE/images/edits" \
  -H "Authorization: Bearer $KEY" \
  -F "model=image-pro" \
  -F "prompt=保留人物身份和背景，只把白色T恤改为深蓝色羊毛大衣" \
  -F "size=2K" \
  -F "n=1" \
  -F "response_format=url" \
  -F "image=@source.png"
```

Additional refs:

```bash
-F "reference_image=@style.png" \
-F "reference_image=@clothes.png"
```

## Upload a local image reference for video

This endpoint is outside `/api/v1` and accepts image files only:

```bash
curl "https://relay.example.com/api/upload/reference" \
  -H "Authorization: Bearer $KEY" \
  -F "file=@first-frame.png"
```

Use `data.asset_id` below.

## Seedance 1.5 Pro text-to-video with audio

```bash
curl "$BASE/videos" \
  -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "video-seedance-1.5-pro",
    "prompt": "中景跟拍，一只金毛犬沿海边木栈道向前小跑，夕阳逆光，动作自然连续；环境声是海浪与海风",
    "resolution": "720p",
    "ratio": "16:9",
    "duration": 5,
    "generate_audio": true,
    "reference_asset_ids": []
  }'
```

## Model-selected duration / adaptive ratio

Use only when `/models` says the selected model supports them:

```json
{
  "model": "video-seedance-1.5-pro",
  "prompt": "...",
  "resolution": "720p",
  "ratio": "adaptive",
  "duration": -1,
  "reference_asset_ids": []
}
```

## Image to video

```bash
curl "$BASE/videos" \
  -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "video-seedance-1.5-pro",
    "prompt": "保持首帧人物和场景一致，人物缓慢抬头看向镜头并微笑，镜头轻微推进",
    "resolution": "720p",
    "ratio": "16:9",
    "duration": 5,
    "reference_asset_ids": ["FIRST_FRAME_ASSET_ID"]
  }'
```

## First + last frame

```bash
curl "$BASE/videos" \
  -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "video-seedance-2.0",
    "prompt": "从首帧自然连续过渡到尾帧，人物向后一步后缓慢坐下，镜头固定，不切镜",
    "resolution": "720p",
    "ratio": "16:9",
    "duration": 5,
    "reference_asset_ids": ["FIRST_FRAME_ASSET_ID", "LAST_FRAME_ASSET_ID"]
  }'
```

## Seedance 2.0 reference video + reference audio

The URLs must be externally/provider reachable:

```bash
curl "$BASE/videos" \
  -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "video-seedance-2.0",
    "prompt": "参考视频用于镜头节奏和运动方式，参考音频用于动作节拍，生成同一产品的写实广告镜头",
    "resolution": "720p",
    "ratio": "16:9",
    "duration": 8,
    "reference_asset_ids": [],
    "reference_videos": ["https://cdn.example.com/ref.mp4"],
    "reference_audios": ["https://cdn.example.com/ref.mp3"]
  }'
```

The public route accepts up to 3 reference video URLs and 3 reference audio URLs, but the selected model must advertise those capabilities.

## Combined first frame + reference video/audio

```json
{
  "model": "video-seedance-2.0",
  "prompt": "首帧锁定人物身份和场景；参考视频仅用于运镜节奏；参考音频用于动作节拍",
  "resolution": "720p",
  "ratio": "9:16",
  "duration": 8,
  "reference_asset_ids": ["FIRST_FRAME_ASSET_ID"],
  "reference_videos": ["https://cdn.example.com/camera-reference.mp4"],
  "reference_audios": ["https://cdn.example.com/beat.mp3"]
}
```

## Poll task

```bash
curl "$BASE/tasks/TASK_ID" \
  -H "Authorization: Bearer $KEY"
```

## Fetch video asset after success

```bash
curl "$BASE/videos?task_id=TASK_ID" \
  -H "Authorization: Bearer $KEY"
```

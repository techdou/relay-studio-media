# relay-studio-media

<!-- techdou-show:begin -->

[简体中文](README.md)

![Relay Studio Media Skill project illustration](.github/readme/techdou-show.webp)

<!-- techdou-show:end -->

Discover the models available on your [Relay Studio](https://github.com/techdou/relay-studio) deployment, then generate or edit images with Seedream or submit Seedance video jobs and retrieve the finished assets.

## Install

Use Python 3.9 or later. The wrapper uses the Python standard library and connects to Relay Studio over the network. Copy the entire skill, including [SKILL.md](SKILL.md), [scripts/](scripts/), and [references/](references/). Use `~/.claude/skills/relay-studio-media/` for Claude Code or `~/.agents/skills/relay-studio-media/` for clients that support the shared skill directory.

~~~bash
git clone https://github.com/techdou/relay-studio-media.git ~/.agents/skills/relay-studio-media
~~~

## Configure

Copy [assets/.env.example](assets/.env.example) to `.env` in the skill root. Set the API base URL and either an API key or a Web/Supabase session. The wrapper loads this file at startup. Environment variables in the current process take precedence. The examples contain placeholders. Keep actual credentials local.

~~~powershell
$env:RELAY_STUDIO_BASE_URL="https://your-relay-host/api/v1"
$env:RELAY_STUDIO_API_KEY="YOUR_RELAY_API_KEY"
# $env:RELAY_STUDIO_SESSION_TOKEN="YOUR_SESSION_TOKEN"
~~~

~~~bash
export RELAY_STUDIO_BASE_URL="https://your-relay-host/api/v1"
export RELAY_STUDIO_API_KEY="YOUR_RELAY_API_KEY"
# export RELAY_STUDIO_SESSION_TOKEN="YOUR_SESSION_TOKEN"
~~~

Grant scopes for the operations you use. Model discovery uses `models:read`. Image and video operations use `images:read`, `images:write`, `videos:read`, or `videos:write` as applicable. Task inspection uses `tasks:read`. Uploading local first or last frames requires `images:write` even for video generation. See the [API contract](references/api-contract.md#1-base-url-and-authentication).

## Quick start

Check the deployed model type, resolutions, ratios, durations, and reference inputs before selecting a model. The codes below are examples from the seeded configuration. API-key model discovery omits the first/last-frame capability flag. Verify support against the server configuration or response.

Live commands connect to Relay Studio. Generation, editing, or uploads can send your prompt or media to the service, and generation may incur a charge.

~~~bash
# List video models and their supported settings
python scripts/relay_media.py models --type video

# Text to image (Seedream 5.0)
python scripts/relay_media.py image-generate \
  --model image-pro \
  --prompt "An orange cat by a cafe window on a rainy night, warm indoor light against blue rain, cinematic photography" \
  --size 2K

# Edit a local image
python scripts/relay_media.py image-edit \
  --model image-pro \
  --image ./source.png \
  --prompt "Keep the same person, pose, and composition. Change only the clothing to a dark blue wool coat and preserve the photographic look"

# Text to video with ambient audio (Seedance 1.5 Pro)
python scripts/relay_media.py video-text \
  --model video-seedance-1.5-pro \
  --prompt "A medium tracking shot of a golden retriever trotting along a seaside boardwalk, with ruffled fur and sunset backlighting. Include waves and wind" \
  --resolution 720p --ratio 16:9 --duration 5 --generate-audio true

# First-to-last-frame transition (Seedance 2.0)
python scripts/relay_media.py video-transition \
  --model video-seedance-2.0 \
  --first-frame ./start.png --last-frame ./end.png \
  --prompt "Transition continuously between the frames as the person takes two steps and sits down. Keep the person, clothing, and setting consistent in one shot" \
  --duration 5

# Inspect an asynchronous task
python scripts/relay_media.py task <task-id>
~~~

See [SKILL.md](SKILL.md#quick-commands) for the complete set, including `upload-reference`, `video-image`, `video-assets`, and `video-multimodal`.

## Request limits and delivery

- Image edit masks serve as reference guidance. The selected model may accept a narrower range of formats and controls than the public API allows.
- Video mode depends on the number of image references. Zero means text-to-video, one sets the first frame, and two set the first and last frames in order. Reference video and audio must be reachable by the provider over HTTP(S). The local upload route accepts images.
- Video jobs are asynchronous. `--output` requires a successful download and is mutually exclusive with `--no-wait`. If a job succeeds but the download fails, keep the `task_id` and look up the asset again to avoid paying for duplicate generation.
- Actual route validation can differ from model metadata. Confirm against the deployment before retrying. See [known gaps](references/known-gaps.md) for request fields and limitations.

## Validate offline

~~~bash
python -m unittest discover -s tests -v          # Offline unit tests
python scripts/relay_media.py --dry-run models --type video
python scripts/relay_media.py --dry-run video-text \
  --model video-seedance-1.5-pro --prompt "Test video" --generate-audio false
~~~

## Upstream and documentation

- [Relay Studio](https://github.com/techdou/relay-studio) provides the underlying routes and model configuration. The [source audit map](references/source-map.md) records the audit. Use deployment capabilities and the route contract when sending requests.
- [Agent routing](references/agent-routing.md) · [Image prompts](references/prompt-image.md) · [Video prompts](references/prompt-video.md) · [API examples](references/examples.md)
- [Quality review](references/quality-review.md) · [Package manifest](manifest.txt) · [Changelog](CHANGELOG.md)

## License

[MIT](LICENSE).

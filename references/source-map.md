# Source Audit Map

Audited repository: `techdou/relay-studio`, branch `main`, commit `e5d51eeb99b7000b63f8993f561d7c6192795837`, 2026-08-17.

Use this map for future re-audits.

| Concern | Source file | What it establishes |
|---|---|---|
| Public overview | `README.md` | Intended surface; video request example remains stale |
| Model list | `src/app/api/v1/models/route.ts` | API-key/session shapes; media type and video capability metadata |
| Sync image generation | `src/app/api/v1/images/generations/route.ts` | aliases, size normalization, sync result contract |
| Async image generation | `src/app/api/v1/images/route.ts` | task image workflow and asset listing |
| Direct image edits | `src/app/api/v1/images/edits/route.ts` | multipart source/refs/mask semantics |
| Video route | `src/app/api/v1/videos/route.ts` | request fields, model checks, count-driven task type, multimodal URL fields |
| Input schemas | `src/server/validation/schemas.ts` | exact public enums/defaults/limits and API scopes |
| Reference image upload | `src/app/api/upload/reference/route.ts` | image-only local upload -> asset ID |
| Task query | `src/app/api/v1/tasks/[task_id]/route.ts` | polling contract |
| Auth/scopes | `src/server/api-helpers.ts` | API key/session behavior and scope enforcement |
| Task execution | `src/server/tasks/executor.ts` | provider request mapping, audio default, reference video/audio transfer |
| Image provider | `src/server/providers/images/coze-coding-provider.ts` | `ImageGenerationClient` field mapping |
| Video provider | `src/server/providers/videos/coze-coding-provider.ts` | image/video/audio content items and provider options |
| Video provider types | `src/server/providers/videos/types.ts` | reference video/audio request fields |
| Model DB schema | `src/storage/database/shared/schema.ts` | video capability columns/defaults |
| Default models | `supabase/seed.sql` | Seedream/Seedance model codes, external IDs, metadata |
| Studio advanced video UI | `src/app/(app)/studio/page.tsx` | current local reference video/audio UI mismatch |
| Migrations | `supabase/migrations/` | audited repo currently exposes only 0001-0003 |
| SDK version | `package.json` | `coze-coding-dev-sdk` dependency |

## Upstream delta since skill v1.0 baseline

Baseline commit used by v1.0 audit: `f222e8b1bc08e902a7c61ee65918ebbbb04742f9`.

Current audited head is 13 commits ahead. Relevant changes include:

- video model configs for Seedance 1.5 Pro / Seedance 2.0;
- richer `/models` capability response;
- `generate_audio`;
- `reference_videos` / `reference_audios` URL arrays;
- `3:4` and `adaptive` route ratio enum;
- duration `-1` / wider range;
- updated Seedream/Seedance external model IDs;
- video quota/model metadata work.

## External primary references

- Agent Skills specification: https://agentskills.io/specification
- Agent Skill description optimization: https://agentskills.io/skill-creation/optimizing-descriptions
- Volcengine Seedream 4.0-5.0 Prompt Guide: https://www.volcengine.com/docs/82379/1829186
- Volcengine Seedance 1.5 Pro Prompt Guide: https://www.volcengine.com/docs/82379/2168087
- Volcengine Doubao Seedance 2.0 Prompt Guide: https://www.volcengine.com/docs/82379/2222480
- Volcengine Seedance 2.0 Tutorials: https://www.volcengine.com/docs/82379/2291680
- Volcengine Video Generation API: https://www.volcengine.com/docs/82379/1520757

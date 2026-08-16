# Agent-Matching Quality Review

Version reviewed: `relay-studio-media` 1.1.0 against Relay Studio `e5d51ee`.

| Dimension | Score | Reason |
|---|---:|---|
| Trigger precision | 9.7/10 | Description names Relay Studio, Seedream/Seedance, image/edit/video/multimodal references and task workflows. |
| Operation routing | 9.7/10 | Explicit intent->command rules for sync image, async video, first/last frame, and multimodal refs. |
| Parameter determinism | 9.6/10 | Wrapper mirrors current route enums and payload names; dry-run available. |
| Model discovery | 9.2/10 | Upstream `/models` now exposes most video capability metadata for API keys; `supports_multiple_references` is still omitted, so first/last support remains partially opaque. |
| Capability awareness | 9.5/10 | Skill distinguishes route-level superset enums from model-specific capability lists. |
| Prompt guidance | 9.4/10 | Separate Seedream and Seedance guides; Seedance 2.0 multimodal reference-role mapping added. |
| Error recovery | 9.2/10 | Bounded polling, structured JSON errors, idempotency guidance, no blind model switching. |
| Secret hygiene | 9.5/10 | Environment-first auth, redacted plans/errors, no bundled credentials. |
| Portability | 9.2/10 | Standard Agent Skills layout; Python standard library only. |
| Semantic honesty | 9.7/10 | Documents stale README, unused schema fields, UI video/audio upload mismatch, mask semantics and DB/config risks. |

Overall practical quality: **~9.5/10**.

## Why the Agent match is stronger than v1.0

Upstream model discovery is now rich enough to drive capability-first routing. The skill therefore no longer needs a vague “video model may be undiscoverable” exception. It can instruct an Agent to:

1. query `/models`;
2. filter `type=video`;
3. inspect resolutions/ratios/durations and reference modality flags;
4. choose an exact model;
5. submit a route-valid request.

This reduces hallucinated model IDs and model/parameter mismatches.

## Progressive disclosure

`SKILL.md` carries activation, routing, invariants and executable examples. Detailed contracts and prompt rules live one level deep in `references/`, while deterministic mechanics live in `scripts/`.

This keeps the high-frequency Agent context compact while retaining auditability.

## False-positive controls

Activate for:

- Relay Studio / relay-studio API usage;
- its OpenAI-compatible image endpoints;
- querying Relay model capabilities;
- Seedance calls routed through Relay;
- Relay-specific image/video prompt preparation;
- debugging Relay task/parameter/reference behavior.

Do not activate merely because a user generically asks to generate an image/video when Relay Studio is not the selected backend.

## Remaining upstream constraints limiting a perfect score

- README video example remains inconsistent with source.
- API-key `/models` still omits `supports_multiple_references`, which gates first+last-frame mode.
- `task_type`/`image_url`/`image_role` are validated but not consumed by route logic.
- local reference video/audio UI upload flow is currently incompatible with the backend URL contract.
- Seedance 2.0 seed metadata advertises more image references than public route can express.
- video support metadata/DB columns/migration state can diverge on deployments.
- public route does not expose all provider controls (e.g. camera-fixed/watermark).
- image edit mask is not a dedicated downstream inpainting mask.

## Next upgrades when Relay Studio changes

1. Re-audit `/models`, `schemas.ts`, `/videos`, executor, providers, seed and migrations.
2. If explicit video mode becomes authoritative, remove reference-count-only routing rules.
3. If a proper video/audio upload endpoint appears, add local-file support to `video-multimodal`.
4. If >2 image references become public, add a separate reference-image mode instead of overloading first/last frame.
5. If OpenAPI/JSON Schema is published, generate/validate wrapper contract tests from it.

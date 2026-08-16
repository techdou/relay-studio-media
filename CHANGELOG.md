# Changelog

## 1.1.1 - 2026-08-17

- Added optional stdlib `.env` loading: copy `assets/.env.example` to the skill root as `.env` and `relay_media.py` auto-loads `RELAY_STUDIO_*` entries at startup. Exported environment variables take precedence; only `RELAY_STUDIO_*`-prefixed keys are read; a missing file is silently ignored.
- Added 3 unit tests for `.env` parsing, environment precedence, and missing-file handling (9 -> 12 tests).
- Updated SKILL.md / README.md configuration sections and `.env.example` usage notes.

## 1.1.0 - 2026-08-17

- Synchronized from Relay Studio baseline `f222e8b` to audited head `e5d51ee` (13 upstream commits).
- Updated Agent model selection to use enriched API-key `/models` media/capability metadata.
- Added current seed model guidance for Seedream 5.0/4.5 and Seedance 1.5 Pro/2.0.
- Added wrapper `models --type image|video` filtering.
- Added video `--generate-audio true|false`.
- Added up to three `--reference-video-url` and `--reference-audio-url` values.
- Added `video-multimodal` command for Seedance 2.0-style multimodal calls.
- Added public route support for `3:4`, `adaptive`, and duration `-1|4..12`.
- Updated video Prompt guide for Seedance 2.0 reference-role mapping and audio-aware prompting.
- Removed resolved gaps about incomplete API-key video discovery, missing video seed rows, old ratio mismatch, and missing audio control.
- Added current gaps around stale README fields, unused video schema fields, broken UI video/audio upload path, >2 reference-image limitation, and DB metadata/migration divergence.
- Expanded unit tests from 5 to 9.

## 1.0.0 - 2026-08-11

- Source-audited `techdou/relay-studio` API routes and provider mappings.
- Added deterministic Python wrapper for model discovery, image generation/editing, reference uploads, video generation, task polling, and asset download.
- Added image and video prompt reference guides.
- Added explicit documentation of README/source mismatches and public/provider capability gaps.
- Added Agent routing guide, API/curl examples, source map, quality review, and offline tests.

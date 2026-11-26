#!/usr/bin/env python3
"""Agent-friendly Relay Studio media API wrapper.

Python stdlib only. Emits JSON to stdout. On errors, emits JSON to stderr and
returns a non-zero exit status. Secrets are read from environment variables
(or an optional `.env` file beside the skill root) and never included in output.
"""

from __future__ import annotations

import argparse
import base64
import http.client
import json
import mimetypes
import os
import pathlib
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from typing import Any, Iterable


def _parse_env_lines(lines: Iterable[str]) -> dict[str, str]:
    """Parse dotenv-style lines, keeping only RELAY_STUDIO_* keys.

    Supports blank lines, full-line `#` comments, and surrounding single or
    double quotes around values. Inline trailing comments are not stripped.
    """
    parsed: dict[str, str] = {}
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip("'\"")
        if key.startswith("RELAY_STUDIO_") and value:
            parsed[key] = value
    return parsed


def _load_env_file(path: pathlib.Path | None = None) -> int:
    """Populate unset RELAY_STUDIO_* env vars from a .env file.

    Real environment variables win: an exported variable is never overridden.
    A missing or unreadable file is not an error. Returns how many variables
    were applied.
    """
    env_path = path if path is not None else pathlib.Path(__file__).resolve().parents[1] / ".env"
    try:
        text = env_path.read_text(encoding="utf-8")
    except OSError:
        return 0
    applied = 0
    for key, value in _parse_env_lines(text.splitlines()).items():
        if not os.environ.get(key):
            os.environ[key] = value
            applied += 1
    return applied


_load_env_file()


class RelayError(RuntimeError):
    def __init__(self, message: str, *, status: int | None = None, body: Any = None,
                 task_id: str | None = None):
        super().__init__(message)
        self.status = status
        self.body = body
        self.task_id = task_id


@dataclass(frozen=True)
class Endpoints:
    root: str
    v1: str


def normalize_base_url(raw: str) -> Endpoints:
    raw = raw.strip().rstrip("/")
    if not raw:
        raise RelayError("RELAY_STUDIO_BASE_URL is required")
    if raw.endswith("/api/v1"):
        return Endpoints(root=raw[:-7], v1=raw)
    if raw.endswith("/api"):
        return Endpoints(root=raw[:-4], v1=raw + "/v1")
    return Endpoints(root=raw, v1=raw + "/api/v1")


def auth_headers() -> dict[str, str]:
    api_key = os.getenv("RELAY_STUDIO_API_KEY", "").strip()
    session = os.getenv("RELAY_STUDIO_SESSION_TOKEN", "").strip()
    if api_key:
        return {"Authorization": f"Bearer {api_key}"}
    if session:
        return {"x-session": session}
    raise RelayError(
        "Set RELAY_STUDIO_API_KEY or RELAY_STUDIO_SESSION_TOKEN before calling Relay Studio"
    )


def safe_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def parse_response(data: bytes, content_type: str | None = None) -> Any:
    text = data.decode("utf-8", errors="replace")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"raw": text, "content_type": content_type or ""}


def request(
    method: str,
    url: str,
    *,
    json_body: Any | None = None,
    body: bytes | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 180.0,
) -> Any:
    req_headers = {"Accept": "application/json", **auth_headers(), **(headers or {})}
    if json_body is not None:
        body = safe_json_bytes(json_body)
        req_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = resp.read()
            return parse_response(payload, resp.headers.get("content-type"))
    except urllib.error.HTTPError as exc:
        payload = exc.read()
        parsed = parse_response(payload, exc.headers.get("content-type") if exc.headers else None)
        message = None
        if isinstance(parsed, dict):
            err = parsed.get("error")
            if isinstance(err, dict):
                message = err.get("message")
        raise RelayError(message or f"HTTP {exc.code}", status=exc.code, body=parsed) from None
    except urllib.error.URLError as exc:
        raise RelayError(f"Network error: {exc.reason}") from None


def multipart_body(fields: dict[str, str], files: list[tuple[str, pathlib.Path]]) -> tuple[bytes, str]:
    boundary = "----relaystudio-" + uuid.uuid4().hex
    chunks: list[bytes] = []

    def add(line: str | bytes = b"") -> None:
        if isinstance(line, str):
            line = line.encode("utf-8")
        chunks.append(line + b"\r\n")

    for key, value in fields.items():
        add(f"--{boundary}")
        add(f'Content-Disposition: form-data; name="{key}"')
        add()
        add(value)

    for field_name, path in files:
        if not path.is_file():
            raise RelayError(f"File not found: {path}")
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        add(f"--{boundary}")
        add(
            f'Content-Disposition: form-data; name="{field_name}"; filename="{path.name}"'
        )
        add(f"Content-Type: {mime}")
        add()
        chunks.append(path.read_bytes())
        chunks.append(b"\r\n")

    add(f"--{boundary}--")
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def get_prompt(args: argparse.Namespace) -> str:
    prompt = getattr(args, "prompt", None)
    prompt_file = getattr(args, "prompt_file", None)
    if prompt_file:
        prompt = pathlib.Path(prompt_file).read_text(encoding="utf-8")
    if not prompt or not prompt.strip():
        raise RelayError("A non-empty --prompt or --prompt-file is required")
    return prompt.strip()


def unwrap_data(payload: Any) -> Any:
    if isinstance(payload, dict) and "data" in payload and "request_id" in payload:
        return payload["data"]
    return payload


def redact_for_plan(obj: Any) -> Any:
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for k, v in obj.items():
            if k.lower() in {"authorization", "x-session", "api_key", "token"}:
                out[k] = "<redacted>"
            elif isinstance(v, str) and v.startswith("data:"):
                out[k] = "<data-uri omitted>"
            else:
                out[k] = redact_for_plan(v)
        return out
    if isinstance(obj, list):
        return [redact_for_plan(v) for v in obj]
    return obj


def emit(payload: Any) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def dry_plan(operation: str, steps: list[dict[str, Any]]) -> None:
    emit({"ok": True, "dry_run": True, "operation": operation, "steps": redact_for_plan(steps)})


def ensure_file(path: str, *, max_bytes: int | None = None) -> pathlib.Path:
    p = pathlib.Path(path).expanduser().resolve()
    if not p.is_file():
        raise RelayError(f"File not found: {p}")
    if max_bytes is not None and p.stat().st_size > max_bytes:
        raise RelayError(f"File too large: {p} ({p.stat().st_size} bytes > {max_bytes})")
    return p


def parse_bool(value: str) -> bool:
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise argparse.ArgumentTypeError("expected true/false")


def validate_remote_urls(values: list[str] | None, *, label: str, max_items: int = 3) -> list[str]:
    urls = list(values or [])
    if len(urls) > max_items:
        raise RelayError(f"Relay /videos allows at most {max_items} {label} URLs")
    for value in urls:
        parsed = urllib.parse.urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise RelayError(
                f"{label} must be a provider-reachable http(s) URL; local paths/blob URLs are not supported: {value}"
            )
    return urls


def upload_reference(endpoints: Endpoints, path: pathlib.Path, *, timeout: float) -> dict[str, Any]:
    body, ctype = multipart_body({}, [("file", path)])
    payload = request(
        "POST",
        endpoints.root + "/api/upload/reference",
        body=body,
        headers={"Content-Type": ctype},
        timeout=timeout,
    )
    data = unwrap_data(payload)
    if not isinstance(data, dict) or not data.get("asset_id"):
        raise RelayError("Reference upload succeeded but no asset_id was returned", body=payload)
    return data


def wait_task(
    endpoints: Endpoints,
    task_id: str,
    *,
    poll_interval: float,
    wait_timeout: float,
    http_timeout: float,
) -> dict[str, Any]:
    deadline = time.monotonic() + wait_timeout
    last: dict[str, Any] | None = None
    while time.monotonic() < deadline:
        payload = request(
            "GET", endpoints.v1 + f"/tasks/{urllib.parse.quote(task_id)}", timeout=http_timeout
        )
        data = unwrap_data(payload)
        if not isinstance(data, dict):
            raise RelayError("Unexpected task response", body=payload)
        last = data
        status = str(data.get("status") or "")
        if status in {"succeeded", "failed", "cancelled", "canceled"}:
            return data
        time.sleep(max(0.2, poll_interval))
    raise RelayError(
        f"Timed out waiting for task {task_id} after {wait_timeout:.0f}s",
        body={"last_task": last},
    )


def asset_items(payload: Any) -> Iterable[dict[str, Any]]:
    data = unwrap_data(payload)
    if isinstance(data, dict):
        # Defensive support for nested pagination shapes.
        for key in ("items", "data", "assets"):
            if isinstance(data.get(key), list) and data[key]:
                data = data[key]
                break
    if isinstance(data, list):
        yield from (item for item in data if isinstance(item, dict))


def has_download_url(asset: dict[str, Any]) -> bool:
    url = asset.get("url")
    if not isinstance(url, str) or not url or any(c.isspace() or ord(c) < 32 for c in url):
        return False
    try:
        parsed = urllib.parse.urlsplit(url)
        return (parsed.scheme in {"http", "https"} and bool(parsed.hostname)
                and parsed.username is None and parsed.port != 0)
    except ValueError:
        return False


def download_url(url: str, output: pathlib.Path, *, timeout: float = 180.0) -> pathlib.Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "relay-studio-media-skill/1.1"})
    partial = None
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, tempfile.NamedTemporaryFile(
            mode="wb", dir=output.parent, prefix=".relay-", suffix=".part", delete=False
        ) as f:
            partial = pathlib.Path(f.name)
            length = resp.headers.get("Content-Length")
            try:
                expected = int(length) if length is not None else None
                if expected is not None and expected < 0:
                    raise ValueError
            except ValueError:
                raise RelayError("Failed to download result: invalid Content-Length") from None

            written = 0
            while chunk := resp.read(1024 * 1024):
                written += f.write(chunk)
        if expected is not None and written < expected:
            raise RelayError(f"Incomplete download: expected {expected} bytes, got {written}")
        if written == 0:
            raise RelayError("Failed to download result: empty response body")
        partial.replace(output)
        partial = None
    except urllib.error.URLError as exc:
        raise RelayError(f"Failed to download result: {exc.reason}") from None
    except http.client.IncompleteRead:
        raise RelayError("Incomplete download: connection ended before the body was complete") from None
    finally:
        if partial is not None:
            partial.unlink(missing_ok=True)
    return output


def maybe_download_assets(data_items: Iterable[dict[str, Any]], output_dir: str | None, prefix: str) -> list[str]:
    if not output_dir:
        return []
    out = pathlib.Path(output_dir).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    paths: list[str] = []
    for idx, item in enumerate(data_items, 1):
        url = item.get("url")
        b64 = item.get("b64_json")
        if isinstance(url, str) and url.startswith(("http://", "https://")):
            suffix = pathlib.Path(urllib.parse.urlparse(url).path).suffix or ".bin"
            path = out / f"{prefix}-{idx}{suffix}"
            download_url(url, path)
            paths.append(str(path))
        elif isinstance(b64, str):
            path = out / f"{prefix}-{idx}.png"
            path.write_bytes(base64.b64decode(b64))
            paths.append(str(path))
    return paths


def _classify_model(model: dict[str, Any]) -> str | None:
    direct = model.get("type")
    if direct in {"image", "video"}:
        return str(direct)
    meta = model.get("capability_metadata")
    if isinstance(meta, dict) and meta.get("media_type") in {"image", "video"}:
        return str(meta["media_type"])
    provider = str(model.get("provider_type") or "")
    if "video" in provider:
        return "video"
    if model.get("supports_text_to_image") or model.get("supports_image_to_image"):
        return "image"
    if model.get("supports_text_to_video") or model.get("supports_image_to_video"):
        return "video"
    return None


def _model_items(payload: Any) -> list[dict[str, Any]]:
    if not isinstance(payload, dict):
        return []
    raw = payload.get("data")
    if isinstance(raw, list):
        return [x for x in raw if isinstance(x, dict)]
    return []


def cmd_models(args: argparse.Namespace, ep: Endpoints) -> None:
    url = ep.v1 + "/models"
    if args.dry_run:
        dry_plan("models", [{"method": "GET", "url": url, "local_filter": args.type or "all"}])
        return
    payload = request("GET", url, timeout=args.http_timeout)
    if args.type:
        items = [m for m in _model_items(payload) if _classify_model(m) == args.type]
        emit({"ok": True, "operation": "models", "filter": args.type, "models": items, "response": payload})
        return
    emit({"ok": True, "operation": "models", "response": payload})


def cmd_upload_reference(args: argparse.Namespace, ep: Endpoints) -> None:
    path = ensure_file(args.file, max_bytes=10 * 1024 * 1024)
    url = ep.root + "/api/upload/reference"
    if args.dry_run:
        dry_plan("upload-reference", [{"method": "POST", "url": url, "multipart": {"file": str(path)}}])
        return
    data = upload_reference(ep, path, timeout=args.http_timeout)
    emit({"ok": True, "operation": "upload-reference", "asset": data})


def cmd_image_generate(args: argparse.Namespace, ep: Endpoints) -> None:
    prompt = get_prompt(args)
    body: dict[str, Any] = {
        "model": args.model,
        "prompt": prompt,
        "size": args.size,
        "n": args.n,
        "response_format": args.response_format,
        "visible_watermark": args.visible_watermark,
    }
    if args.reference_asset_id:
        body["reference_asset_ids"] = args.reference_asset_id
    if args.idempotency_key:
        body["idempotency_key"] = args.idempotency_key
    url = ep.v1 + "/images/generations"
    if args.dry_run:
        dry_plan("image-generate", [{"method": "POST", "url": url, "json": body}])
        return
    payload = request("POST", url, json_body=body, timeout=args.http_timeout)
    items = payload.get("data", []) if isinstance(payload, dict) else []
    downloaded = maybe_download_assets(
        [x for x in items if isinstance(x, dict)], args.output_dir, "image"
    )
    emit({"ok": True, "operation": "image-generate", "response": payload, "downloaded": downloaded})


def cmd_image_edit(args: argparse.Namespace, ep: Endpoints) -> None:
    prompt = get_prompt(args)
    image = ensure_file(args.image, max_bytes=4 * 1024 * 1024)
    refs = [ensure_file(p, max_bytes=4 * 1024 * 1024) for p in (args.reference_image or [])]
    if len(refs) > 4:
        raise RelayError("Relay image edits allow at most 4 additional --reference-image files")
    mask = ensure_file(args.mask, max_bytes=4 * 1024 * 1024) if args.mask else None
    fields = {
        "model": args.model,
        "prompt": prompt,
        "size": args.size,
        "n": str(args.n),
        "response_format": args.response_format,
    }
    files: list[tuple[str, pathlib.Path]] = [("image", image)]
    files += [("reference_image", p) for p in refs]
    if mask:
        files.append(("mask", mask))
    url = ep.v1 + "/images/edits"
    if args.dry_run:
        dry_plan(
            "image-edit",
            [{"method": "POST", "url": url, "multipart_fields": fields, "files": [(k, str(p)) for k, p in files]}],
        )
        return
    body, ctype = multipart_body(fields, files)
    payload = request(
        "POST", url, body=body, headers={"Content-Type": ctype}, timeout=args.http_timeout
    )
    items = payload.get("data", []) if isinstance(payload, dict) else []
    downloaded = maybe_download_assets(
        [x for x in items if isinstance(x, dict)], args.output_dir, "edited-image"
    )
    emit({"ok": True, "operation": "image-edit", "response": payload, "downloaded": downloaded})


def submit_video(
    args: argparse.Namespace,
    ep: Endpoints,
    *,
    local_frames: list[pathlib.Path],
    operation: str,
    existing_asset_ids: list[str] | None = None,
) -> None:
    if args.output is not None and not args.output.strip():
        raise RelayError("--output requires a non-empty file path")
    prompt = get_prompt(args)
    steps: list[dict[str, Any]] = []
    for frame in local_frames:
        steps.append(
            {
                "method": "POST",
                "url": ep.root + "/api/upload/reference",
                "multipart": {"file": str(frame)},
            }
        )
    planned_asset_ids = list(existing_asset_ids or []) or ["<asset-id-from-upload>" for _ in local_frames]
    reference_video_urls = validate_remote_urls(
        getattr(args, "reference_video_url", None), label="reference video"
    )
    reference_audio_urls = validate_remote_urls(
        getattr(args, "reference_audio_url", None), label="reference audio"
    )
    body_template: dict[str, Any] = {
        "model": args.model,
        "prompt": prompt,
        "resolution": args.resolution,
        "ratio": args.ratio,
        "duration": args.duration,
        "reference_asset_ids": planned_asset_ids,
    }
    if args.generate_audio is not None:
        body_template["generate_audio"] = args.generate_audio
    if reference_video_urls:
        body_template["reference_videos"] = reference_video_urls
    if reference_audio_urls:
        body_template["reference_audios"] = reference_audio_urls
    if args.idempotency_key:
        body_template["idempotency_key"] = args.idempotency_key
    steps.append({"method": "POST", "url": ep.v1 + "/videos", "json": body_template})
    if not args.no_wait:
        steps.append({"method": "GET", "url": ep.v1 + "/tasks/<task-id>", "repeat": "until terminal"})
        asset_step = {"method": "GET", "url": ep.v1 + "/videos?task_id=<task-id>"}
        if args.output:
            asset_step.update(max_attempts=1 + args.asset_retries, retry_interval_seconds=1)
        steps.append(asset_step)
    if args.dry_run:
        dry_plan(operation, steps)
        return

    # Sequential upload intentionally preserves first/last role order.
    uploaded = [upload_reference(ep, p, timeout=args.http_timeout) for p in local_frames]
    asset_ids = list(existing_asset_ids or []) or [str(x["asset_id"]) for x in uploaded]
    body = {
        "model": args.model,
        "prompt": prompt,
        "resolution": args.resolution,
        "ratio": args.ratio,
        "duration": args.duration,
        "reference_asset_ids": asset_ids,
    }
    if args.generate_audio is not None:
        body["generate_audio"] = args.generate_audio
    if reference_video_urls:
        body["reference_videos"] = reference_video_urls
    if reference_audio_urls:
        body["reference_audios"] = reference_audio_urls
    if args.idempotency_key:
        body["idempotency_key"] = args.idempotency_key

    submitted = request("POST", ep.v1 + "/videos", json_body=body, timeout=args.http_timeout)
    submitted_data = unwrap_data(submitted)
    if not isinstance(submitted_data, dict) or not submitted_data.get("task_id"):
        raise RelayError("Video submission returned no task_id", body=submitted)
    task_id = str(submitted_data["task_id"])

    if args.no_wait:
        emit(
            {
                "ok": True,
                "operation": operation,
                "reference_uploads": uploaded,
                "submission": submitted,
                "task_id": task_id,
            }
        )
        return

    task = wait_task(
        ep,
        task_id,
        poll_interval=args.poll_interval,
        wait_timeout=args.wait_timeout,
        http_timeout=args.http_timeout,
    )
    if task.get("status") != "succeeded":
        raise RelayError(f"Video task ended with status {task.get('status')}", body={"task": task})

    assets_url = ep.v1 + "/videos?" + urllib.parse.urlencode({"task_id": task_id})
    max_attempts = 1 + args.asset_retries if args.output else 1
    downloaded: str | None = None
    try:
        for attempt in range(max_attempts):
            assets_payload = request("GET", assets_url, timeout=args.http_timeout)
            items = asset_items(assets_payload)
            if not args.output:
                asset = next(items, None)
                break
            asset = next((item for item in items if has_download_url(item)), None)
            if asset is not None:
                downloaded = str(download_url(
                    asset["url"], pathlib.Path(args.output).expanduser().resolve(), timeout=args.http_timeout
                ))
                break
            if attempt + 1 < max_attempts:
                time.sleep(1.0)
        else:
            raise RelayError(f"No video asset with a usable HTTP(S) download URL after {max_attempts} checks")
    except (RelayError, OSError) as exc:
        reason = str(exc) if isinstance(exc, RelayError) else type(exc).__name__
        raise RelayError(
            f"Video task succeeded but delivery failed: {reason}. "
            f"Resume by querying /videos?task_id={urllib.parse.quote(task_id, safe='')} (do not resubmit).",
            status=getattr(exc, "status", None), task_id=task_id,
        ) from None

    emit(
        {
            "ok": True,
            "operation": operation,
            "task_id": task_id,
            "task": task,
            "asset": asset,
            "assets_response": assets_payload,
            "downloaded": downloaded,
        }
    )


def cmd_video_text(args: argparse.Namespace, ep: Endpoints) -> None:
    submit_video(args, ep, local_frames=[], operation="video-text")


def cmd_video_image(args: argparse.Namespace, ep: Endpoints) -> None:
    image = ensure_file(args.image, max_bytes=10 * 1024 * 1024)
    submit_video(args, ep, local_frames=[image], operation="video-image")


def cmd_video_transition(args: argparse.Namespace, ep: Endpoints) -> None:
    first = ensure_file(args.first_frame, max_bytes=10 * 1024 * 1024)
    last = ensure_file(args.last_frame, max_bytes=10 * 1024 * 1024)
    submit_video(args, ep, local_frames=[first, last], operation="video-transition")


def cmd_video_assets(args: argparse.Namespace, ep: Endpoints) -> None:
    ids = list(args.asset_id or [])
    if len(ids) > 2:
        raise RelayError("Relay /videos accepts at most 2 reference image asset IDs")
    submit_video(args, ep, local_frames=[], operation="video-assets", existing_asset_ids=ids)


def cmd_video_multimodal(args: argparse.Namespace, ep: Endpoints) -> None:
    ids = list(args.asset_id or [])
    if len(ids) > 2:
        raise RelayError("Relay /videos accepts at most 2 reference image asset IDs")
    if not ids and not args.reference_video_url and not args.reference_audio_url:
        raise RelayError(
            "video-multimodal requires at least one --asset-id, --reference-video-url, or --reference-audio-url"
        )
    submit_video(args, ep, local_frames=[], operation="video-multimodal", existing_asset_ids=ids)


def cmd_task(args: argparse.Namespace, ep: Endpoints) -> None:
    url = ep.v1 + f"/tasks/{urllib.parse.quote(args.task_id)}"
    if args.dry_run:
        dry_plan("task", [{"method": "GET", "url": url}])
        return
    payload = request("GET", url, timeout=args.http_timeout)
    emit({"ok": True, "operation": "task", "response": payload})


def add_prompt_args(p: argparse.ArgumentParser) -> None:
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--prompt", help="Prompt text")
    g.add_argument("--prompt-file", help="UTF-8 file containing the prompt")


def add_video_common(p: argparse.ArgumentParser) -> None:
    add_prompt_args(p)
    p.add_argument("--model", required=True, help="Exact Relay Studio video model code returned by /models")
    p.add_argument("--resolution", choices=["480p", "720p", "1080p"], default="720p")
    p.add_argument(
        "--ratio",
        choices=["16:9", "9:16", "1:1", "4:3", "3:4", "21:9", "adaptive"],
        default="16:9",
        help="Relay route enum; query model capabilities because not every model supports every ratio",
    )
    p.add_argument(
        "--duration",
        type=int,
        choices=[-1, *range(4, 13)],
        default=5,
        metavar="-1|4..12",
        help="-1 asks the model to choose duration; otherwise Relay accepts 4..12 seconds",
    )
    p.add_argument(
        "--generate-audio",
        type=parse_bool,
        default=None,
        metavar="true|false",
        help="Explicitly control provider audio generation when supported; omit to use server/model defaults",
    )
    p.add_argument(
        "--reference-video-url",
        action="append",
        default=[],
        help="Provider-reachable http(s) reference video URL; repeat up to 3 times (model capability dependent)",
    )
    p.add_argument(
        "--reference-audio-url",
        action="append",
        default=[],
        help="Provider-reachable http(s) reference audio URL; repeat up to 3 times (model capability dependent)",
    )
    p.add_argument("--idempotency-key")
    delivery = p.add_mutually_exclusive_group()
    delivery.add_argument("--no-wait", action="store_true", help="Return immediately after task submission")
    delivery.add_argument("--output", help="Download final video to this path after success")
    p.add_argument("--poll-interval", type=float, default=3.0)
    p.add_argument("--wait-timeout", type=float, default=600.0)
    p.add_argument(
        "--asset-retries", type=int, choices=range(11), default=3, metavar="0..10",
        help="With --output, recheck for a usable download URL this many times (default 3, 1s apart)",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Relay Studio image/video reverse-proxy wrapper (JSON output, stdlib only)"
    )
    parser.add_argument(
        "--base-url",
        default=os.getenv("RELAY_STUDIO_BASE_URL", ""),
        help="Relay host or /api/v1 base (default: RELAY_STUDIO_BASE_URL)",
    )
    parser.add_argument("--http-timeout", type=float, default=180.0)
    parser.add_argument("--dry-run", action="store_true", help="Print planned request sequence without network calls")

    subs = parser.add_subparsers(dest="command", required=True)

    p = subs.add_parser("models", help="List available Relay Studio models and capability metadata")
    p.add_argument("--type", choices=["image", "video"], help="Filter returned models locally by media type")
    p.set_defaults(func=cmd_models)

    p = subs.add_parser("upload-reference", help="Upload a local reference image and return its Relay asset_id")
    p.add_argument("file")
    p.set_defaults(func=cmd_upload_reference)

    p = subs.add_parser("image-generate", help="Synchronous text-to-image or asset-ID image-to-image generation")
    add_prompt_args(p)
    p.add_argument("--model", default="image-pro")
    p.add_argument("--size", default="2K")
    p.add_argument("--n", type=int, choices=range(1, 5), default=1, metavar="1..4")
    p.add_argument("--response-format", choices=["url", "b64_json"], default="url")
    p.add_argument("--visible-watermark", action="store_true")
    p.add_argument("--reference-asset-id", action="append", default=[], help="Existing Relay asset UUID; repeat for image-to-image")
    p.add_argument("--idempotency-key")
    p.add_argument("--output-dir", help="Optionally download returned images")
    p.set_defaults(func=cmd_image_generate)

    p = subs.add_parser("image-edit", help="Synchronous local image-to-image/edit request")
    add_prompt_args(p)
    p.add_argument("--image", required=True)
    p.add_argument("--reference-image", action="append", default=[], help="Additional reference; repeat up to 4 times")
    p.add_argument("--mask", help="Compatibility mask input; not guaranteed strict inpainting semantics")
    p.add_argument("--model", default="image-pro")
    p.add_argument("--size", default="2K")
    p.add_argument("--n", type=int, choices=range(1, 5), default=1, metavar="1..4")
    p.add_argument("--response-format", choices=["url", "b64_json"], default="url")
    p.add_argument("--output-dir", help="Optionally download returned images")
    p.set_defaults(func=cmd_image_edit)

    p = subs.add_parser("video-text", help="Text-to-video; zero references")
    add_video_common(p)
    p.set_defaults(func=cmd_video_text)

    p = subs.add_parser("video-image", help="Image-to-video; upload exactly one first frame")
    add_video_common(p)
    p.add_argument("--image", required=True, help="Local PNG/JPEG/WebP first frame <=10MB")
    p.set_defaults(func=cmd_video_image)

    p = subs.add_parser("video-transition", help="First+last frame video; upload exactly two frames in order")
    add_video_common(p)
    p.add_argument("--first-frame", required=True)
    p.add_argument("--last-frame", required=True)
    p.set_defaults(func=cmd_video_transition)

    p = subs.add_parser("video-assets", help="Video generation using 0-2 existing Relay image asset IDs")
    add_video_common(p)
    p.add_argument("--asset-id", action="append", default=[], help="Existing Relay reference image asset UUID; repeat in semantic order")
    p.set_defaults(func=cmd_video_assets)

    p = subs.add_parser(
        "video-multimodal",
        help="Seedance-style multimodal video generation using Relay image asset IDs plus reference video/audio URLs",
    )
    add_video_common(p)
    p.add_argument("--asset-id", action="append", default=[], help="Optional existing Relay reference image asset UUID; repeat up to 2 times")
    p.set_defaults(func=cmd_video_multimodal)

    p = subs.add_parser("task", help="Get a Relay Studio task by ID")
    p.add_argument("task_id")
    p.set_defaults(func=cmd_task)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        ep = normalize_base_url(args.base_url)
        # Dry-run still validates that an auth method exists only when it would
        # actually issue network requests. This lets agents inspect plans safely.
        if not args.dry_run:
            auth_headers()
        args.func(args, ep)
        return 0
    except RelayError as exc:
        payload = {
            "ok": False,
            "error": {
                "message": str(exc),
                "status": exc.status,
                "body": redact_for_plan(exc.body),
            },
        }
        if exc.task_id is not None:
            payload["task_id"] = exc.task_id
        print(json.dumps(payload, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print(json.dumps({"ok": False, "error": {"message": "Interrupted"}}, ensure_ascii=False), file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())

import importlib.util
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import call, patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "relay_media.py"

spec = importlib.util.spec_from_file_location("relay_media", SCRIPT)
relay_media = importlib.util.module_from_spec(spec)
assert spec.loader is not None
sys.modules[spec.name] = relay_media
spec.loader.exec_module(relay_media)


class RelayMediaTests(unittest.TestCase):
    def test_base_root_normalization(self):
        ep = relay_media.normalize_base_url("https://example.com")
        self.assertEqual(ep.root, "https://example.com")
        self.assertEqual(ep.v1, "https://example.com/api/v1")

    def test_base_v1_normalization(self):
        ep = relay_media.normalize_base_url("https://example.com/api/v1/")
        self.assertEqual(ep.root, "https://example.com")
        self.assertEqual(ep.v1, "https://example.com/api/v1")

    def test_image_generation_dry_run_with_asset(self):
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--base-url",
                "https://relay.example.com",
                "--dry-run",
                "image-generate",
                "--model",
                "image-pro",
                "--prompt",
                "test",
                "--reference-asset-id",
                "11111111-1111-1111-1111-111111111111",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        data = json.loads(proc.stdout)
        req = data["steps"][0]["json"]
        self.assertEqual(req["reference_asset_ids"], ["11111111-1111-1111-1111-111111111111"])

    def test_video_text_has_zero_references(self):
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--base-url",
                "https://relay.example.com/api/v1",
                "--dry-run",
                "video-text",
                "--model",
                "seedance",
                "--prompt",
                "test",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        data = json.loads(proc.stdout)
        req = data["steps"][0]["json"]
        self.assertEqual(req["reference_asset_ids"], [])
        self.assertEqual(req["ratio"], "16:9")


    def test_video_text_new_route_controls(self):
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--base-url",
                "https://relay.example.com/api/v1",
                "--dry-run",
                "video-text",
                "--model",
                "video-seedance-1.5-pro",
                "--prompt",
                "test",
                "--ratio",
                "adaptive",
                "--duration",
                "-1",
                "--generate-audio",
                "false",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        data = json.loads(proc.stdout)
        req = data["steps"][0]["json"]
        self.assertEqual(req["ratio"], "adaptive")
        self.assertEqual(req["duration"], -1)
        self.assertIs(req["generate_audio"], False)

    def test_video_multimodal_urls(self):
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--base-url",
                "https://relay.example.com",
                "--dry-run",
                "video-multimodal",
                "--model",
                "video-seedance-2.0",
                "--prompt",
                "test",
                "--reference-video-url",
                "https://cdn.example.com/ref.mp4",
                "--reference-audio-url",
                "https://cdn.example.com/ref.mp3",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        data = json.loads(proc.stdout)
        req = data["steps"][0]["json"]
        self.assertEqual(req["reference_videos"], ["https://cdn.example.com/ref.mp4"])
        self.assertEqual(req["reference_audios"], ["https://cdn.example.com/ref.mp3"])

    def test_video_multimodal_rejects_local_reference_url(self):
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--base-url",
                "https://relay.example.com",
                "--dry-run",
                "video-multimodal",
                "--model",
                "video-seedance-2.0",
                "--prompt",
                "test",
                "--reference-video-url",
                "./local.mp4",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 2)
        data = json.loads(proc.stderr)
        self.assertIn("provider-reachable", data["error"]["message"])

    def test_models_type_filter_is_planned(self):
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--base-url",
                "https://relay.example.com",
                "--dry-run",
                "models",
                "--type",
                "video",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        data = json.loads(proc.stdout)
        self.assertEqual(data["steps"][0]["local_filter"], "video")

    def test_video_transition_preserves_upload_order(self):
        with tempfile.TemporaryDirectory() as td:
            first = pathlib.Path(td) / "first.png"
            last = pathlib.Path(td) / "last.png"
            first.write_bytes(b"first")
            last.write_bytes(b"last")
            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--base-url",
                    "https://relay.example.com",
                    "--dry-run",
                    "video-transition",
                    "--model",
                    "seedance",
                    "--prompt",
                    "transition",
                    "--first-frame",
                    str(first),
                    "--last-frame",
                    str(last),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            data = json.loads(proc.stdout)
            upload_steps = data["steps"][:2]
            self.assertTrue(upload_steps[0]["multipart"]["file"].endswith("first.png"))
            self.assertTrue(upload_steps[1]["multipart"]["file"].endswith("last.png"))


class VideoDeliveryTests(unittest.TestCase):
    def run_video(self, assets, *, retries, use_output=True, body=b"mock video bytes", content_length=None,
                  existing=None):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        output = pathlib.Path(root.name) / "result.mp4"
        if existing is not None:
            output.write_bytes(existing)
        base = "https://relay.example.test"
        asset_url = "https://cdn.example.test/video.mp4"
        assets_url = base + "/api/v1/videos?task_id=task-test"
        responses = iter(assets)
        requests = []

        class MockResponse(io.BytesIO):
            headers = {"content-type": "application/json"}

        def urlopen(req, *, timeout):
            method_url = (req.get_method(), req.full_url)
            requests.append(method_url)
            if method_url == ("POST", base + "/api/v1/videos"):
                data = {"task_id": "task-test"}
            elif method_url == ("GET", base + "/api/v1/tasks/task-test"):
                data = {"status": "succeeded"}
            elif method_url == ("GET", assets_url):
                data = next(responses)
            elif method_url == ("GET", asset_url):
                response = MockResponse(body)
                if content_length is not None:
                    response.headers = {"Content-Length": str(content_length)}
                return response
            else:
                self.fail(f"unexpected mock HTTP request: {method_url}")
            return MockResponse(json.dumps({"data": data, "request_id": "mock"}).encode())

        argv = [str(SCRIPT), "--base-url", base, "video-text", "--model", "mock-model", "--prompt", "test",
                "--asset-retries", str(retries)]
        if use_output:
            argv += ["--output", str(output)]
        stdout, stderr = io.StringIO(), io.StringIO()
        with (patch.object(sys, "argv", argv), patch.dict(os.environ, {"RELAY_STUDIO_API_KEY": "mock"}, clear=True),
              patch.object(relay_media.urllib.request, "urlopen", side_effect=urlopen),
              patch.object(relay_media.time, "sleep") as sleep, redirect_stdout(stdout), redirect_stderr(stderr)):
            code = relay_media.main()
        self.assertEqual(requests[:2], [("POST", base + "/api/v1/videos"), ("GET", base + "/api/v1/tasks/task-test")])
        return code, stdout.getvalue(), stderr.getvalue(), requests[2:], sleep.call_args_list, output

    def test_asset_eventually_appears_and_downloads(self):
        url = "https://cdn.example.test/video.mp4"
        code, stdout, stderr, requests, sleeps, output = self.run_video(
            [[], {"items": [{"url": ""}, {"url": url}]}], retries=3, content_length=len(b"mock video bytes")
        )
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        result = json.loads(stdout)
        self.assertTrue(result["ok"])
        self.assertEqual(result["task_id"], "task-test")
        self.assertEqual(result["downloaded"], str(output.resolve()))
        self.assertEqual(output.read_bytes(), b"mock video bytes")
        self.assertEqual(requests, [("GET", "https://relay.example.test/api/v1/videos?task_id=task-test")] * 2 + [("GET", url)])
        self.assertEqual(sleeps, [call(1.0)])

    def test_empty_or_unusable_asset_never_reports_delivery_success(self):
        for assets in ([], [{}, {"url": "https:///video.mp4"}, {"url": "file:///video.mp4"}, {"url": " "}]):
            with self.subTest(assets=assets):
                code, stdout, stderr, requests, sleeps, output = self.run_video([assets] * 3, retries=2)
                self.assertEqual(code, 2)
                self.assertEqual(stdout, "")
                result = json.loads(stderr)
                self.assertFalse(result["ok"])
                self.assertEqual(result["task_id"], "task-test")
                self.assertIn("usable HTTP(S) download URL after 3 checks", result["error"]["message"])
                self.assertIn("/videos?task_id=task-test", result["error"]["message"])
                self.assertEqual(requests, [("GET", "https://relay.example.test/api/v1/videos?task_id=task-test")] * 3)
                self.assertEqual(sleeps, [call(1.0)] * 2)
                self.assertFalse(output.exists())

    def test_truncated_or_empty_download_never_reports_delivery_success(self):
        assets = [[{"url": "https://cdn.example.test/video.mp4"}]]
        for length, body, existing, message in (
            (10, b"12345", None, "expected 10 bytes, got 5"),
            (0, b"", b"previous result", "empty"),
            (None, b"", None, "empty"),
        ):
            with self.subTest(length=length):
                code, stdout, stderr, _, _, output = self.run_video(
                    assets, retries=0, body=body, content_length=length, existing=existing
                )
                self.assertEqual(code, 2)
                self.assertEqual(stdout, "")
                result = json.loads(stderr)
                self.assertFalse(result["ok"])
                self.assertEqual(result["task_id"], "task-test")
                self.assertIn(message, result["error"]["message"])
                self.assertEqual(list(output.parent.iterdir()), [] if existing is None else [output])
                if existing is not None:
                    self.assertEqual(output.read_bytes(), existing)

    def test_nonempty_download_without_content_length(self):
        assets = [[{"url": "https://cdn.example.test/video.mp4"}]]
        code, stdout, stderr, _, _, output = self.run_video(assets, retries=0)
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        self.assertTrue(json.loads(stdout)["ok"])
        self.assertEqual(output.read_bytes(), b"mock video bytes")

    def test_no_output_retains_single_asset_lookup(self):
        code, stdout, stderr, requests, sleeps, _ = self.run_video([[]], retries=3, use_output=False)
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        self.assertIsNone(json.loads(stdout)["downloaded"])
        self.assertEqual(len(requests), 1)
        self.assertEqual(sleeps, [])


class EnvFileTests(unittest.TestCase):
    def test_parse_strips_quotes_and_skips_comments(self):
        parsed = relay_media._parse_env_lines(
            [
                "# comment",
                "",
                "RELAY_STUDIO_BASE_URL=https://host/api/v1",
                "RELAY_STUDIO_API_KEY=\"irs_live_x\"",
                "RELAY_STUDIO_SESSION_TOKEN='tok'",
                "MALFORMED_LINE",
                "OTHER_KEY=ignored",
            ]
        )
        self.assertEqual(
            parsed,
            {
                "RELAY_STUDIO_BASE_URL": "https://host/api/v1",
                "RELAY_STUDIO_API_KEY": "irs_live_x",
                "RELAY_STUDIO_SESSION_TOKEN": "tok",
            },
        )

    def test_env_file_does_not_override_existing_vars(self):
        with tempfile.TemporaryDirectory() as td:
            env_path = pathlib.Path(td) / ".env"
            env_path.write_text(
                "RELAY_STUDIO_API_KEY=from_file\n"
                "RELAY_STUDIO_SESSION_TOKEN=from_file\n",
                encoding="utf-8",
            )
            old_key = os.environ.get("RELAY_STUDIO_API_KEY")
            old_token = os.environ.get("RELAY_STUDIO_SESSION_TOKEN")
            os.environ["RELAY_STUDIO_API_KEY"] = "from_env"
            os.environ.pop("RELAY_STUDIO_SESSION_TOKEN", None)

            def restore():
                if old_key is None:
                    os.environ.pop("RELAY_STUDIO_API_KEY", None)
                else:
                    os.environ["RELAY_STUDIO_API_KEY"] = old_key
                if old_token is not None:
                    os.environ["RELAY_STUDIO_SESSION_TOKEN"] = old_token

            self.addCleanup(restore)

            applied = relay_media._load_env_file(env_path)

            self.assertEqual(applied, 1)
            self.assertEqual(os.environ["RELAY_STUDIO_API_KEY"], "from_env")
            self.assertEqual(os.environ.pop("RELAY_STUDIO_SESSION_TOKEN"), "from_file")

    def test_missing_env_file_is_silent(self):
        self.assertEqual(relay_media._load_env_file(pathlib.Path("no/such/.env")), 0)


if __name__ == "__main__":
    unittest.main()

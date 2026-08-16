import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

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


if __name__ == "__main__":
    unittest.main()

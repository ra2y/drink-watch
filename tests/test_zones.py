import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from dashboard import app


class ZoneTests(unittest.TestCase):
    def test_camera_names_only_includes_video_devices(self):
        from types import SimpleNamespace
        output = "[av] AVFoundation video devices:\n[av] [0] FaceTime HD Camera\n[av] [1] Capture screen 0\n[av] AVFoundation audio devices:\n[av] [0] Microphone\n"
        app.camera_names.clear()
        with patch.object(app.sys, "platform", "darwin"), patch.object(app.subprocess, "run", return_value=SimpleNamespace(stderr=output)):
            self.assertEqual(app.camera_names(), {0: "FaceTime HD Camera"})
        app.camera_names.clear()

    def test_save_rejects_invalid_zone_without_overwriting(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "zones.json"
            points = [[0, 0], [9, 0], [9, 9], [0, 9]]
            zones = {"till_zone": points, "bartender_zone": points}
            with patch.object(app, "ZONE_FILE", path):
                app.save_zones(zones, 10, 10)
                saved = path.read_text()
                with self.assertRaises(ValueError):
                    app.save_zones({"till_zone": [], "bartender_zone": points}, 10, 10)
                self.assertEqual(path.read_text(), saved)
                with self.assertRaises(ValueError):
                    app.save_zones({"till_zone": [[0, 0], [9, 9], [9, 0], [0, 9]], "bartender_zone": points}, 10, 10)
                self.assertEqual(path.read_text(), saved)


if __name__ == "__main__":
    unittest.main()

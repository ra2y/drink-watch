import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from zones import load_zones, save_zones, ZoneFile


class ZoneConfigurationTests(unittest.TestCase):
    def test_invalid_save_preserves_existing_zones(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'zones.json'
            points = [[0, 0], [9, 0], [9, 9], [0, 9]]
            zones = {'till_zone': points, 'bartender_zone': points}
            save_zones(zones, path)
            with self.assertRaises(ValueError):
                save_zones({'till_zone': [], 'bartender_zone': points}, path)
            self.assertEqual(load_zones(path)['till_zone'].tolist(), points)

    def test_reload_detects_saved_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'zones.json'
            watcher = ZoneFile(path)
            self.assertEqual(watcher.refresh(), {})
            self.assertIsNone(watcher.refresh())
            points = [[0, 0], [9, 0], [9, 9], [0, 9]]
            save_zones({'till_zone': points, 'bartender_zone': points}, path)
            self.assertEqual(watcher.refresh()['till_zone'].tolist(), points)
            self.assertIsNone(watcher.refresh())

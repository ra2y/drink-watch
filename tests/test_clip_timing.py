import sqlite3
import sys
import tempfile
import unittest
from collections import deque
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import event_logger
from database import initialize_database


class ClipTimingTest(unittest.TestCase):
    def test_clip_preserves_frame_timing(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            database = directory / "events.db"
            initialize_database(database)
            frames = deque((timestamp, np.full((32, 32, 3), value, dtype=np.uint8))
                           for timestamp, value in [(0.0, 0), (0.5, 80), (1.0, 160)])
            event = {"event_type": "test", "zone": "bar", "track_id": 1, "duration": 1}
            with patch.object(event_logger, "snapshot_directory", directory), patch.object(event_logger, "clip_directory", directory):
                event_logger.log_event(event, frames[-1][1], frames, database)
            with sqlite3.connect(database) as conn:
                path = conn.execute("SELECT clip_path FROM events").fetchone()[0]
            video = cv2.VideoCapture(path)
            try:
                duration = video.get(cv2.CAP_PROP_FRAME_COUNT) / video.get(cv2.CAP_PROP_FPS)
                self.assertAlmostEqual(duration, 1.5, delta=0.1)
                video.set(cv2.CAP_PROP_POS_MSEC, 750)
                success, image = video.read()
                self.assertTrue(success)
                self.assertAlmostEqual(float(image.mean()), 80, delta=10)
            finally:
                video.release()


if __name__ == "__main__":
    unittest.main()

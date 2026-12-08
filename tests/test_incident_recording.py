from contextlib import closing
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from clip_recorder import ClipRecorder
from database import initialize_database
from event_store import delete_events


class IncidentRecordingTests(unittest.TestCase):
    def test_deleted_event_does_not_leave_late_clip(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = root / 'events.db'
            initialize_database(database)
            with patch('clip_recorder.snapshot_directory', root / 'snapshots'), \
                    patch('clip_recorder.clip_directory', root / 'clips'):
                recorder = ClipRecorder(database_path=database)
                frame = np.zeros((16, 16, 3), dtype=np.uint8)
                recorder.add_frame(frame, 0)
                recorder.record({'event_type': 'suspicious_contact', 'zone': 'drink_3',
                                 'track_id': 4, 'duration': 0}, frame, 0)
                self.assertEqual(delete_events(database, 1), 1)
                recorder.close()
            self.assertEqual(list((root / 'clips').glob('*.mp4')), [])

    def test_recorder_saves_every_stream_frame_without_fps_cap(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = root / 'events.db'
            initialize_database(database)
            with patch('clip_recorder.snapshot_directory', root / 'snapshots'), \
                    patch('clip_recorder.clip_directory', root / 'clips'):
                recorder = ClipRecorder(database_path=database)
                frame = np.zeros((16, 16, 3), dtype=np.uint8)
                recorder.add_frame(frame, 0)
                recorder.reserve(0)
                recorder.record({'event_type': 'suspicious_contact', 'zone': 'drink_3',
                                 'track_id': 4, 'duration': 0}, frame, 0)
                for index in range(1, 301):
                    recorder.add_frame(np.full((16, 16, 3), index % 255, dtype=np.uint8), index / 60)
                recorder.close()

            with closing(sqlite3.connect(database)) as connection, connection:
                snapshot, clip = connection.execute(
                    'SELECT snapshot_path, clip_path FROM events').fetchone()
            self.assertTrue(Path(snapshot).is_file())
            self.assertTrue(Path(clip).is_file())
            video = cv2.VideoCapture(clip)
            self.assertAlmostEqual(video.get(cv2.CAP_PROP_FPS), 60, delta=0.1)
            self.assertEqual(video.get(cv2.CAP_PROP_FRAME_COUNT), 301)
            self.assertTrue(video.read()[0])
            video.release()


if __name__ == '__main__':
    unittest.main()

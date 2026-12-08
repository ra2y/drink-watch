from contextlib import closing
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from database import initialize_database
from event_logger import log_event, attach_clip


class EventRecordingTests(unittest.TestCase):
    def test_overlapping_incidents_keep_capture_time_clips_attached(self):
        from clip_recorder import ClipRecorder
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = root / 'events.db'
            initialize_database(database)

            def start(event, frame):
                return {**event, 'id': log_event(event, frame, [], database)}

            def save(event, frame, frames):
                images = [image for _, image in frames]
                fps = (len(frames) - 1) / (frames[-1][0] - frames[0][0])
                attach_clip(event['id'], images, database, fps=fps)

            recorder = ClipRecorder(save, start)
            for i in range(51):
                recorder.add_frame(np.full((32, 32, 3), i, dtype=np.uint8), i / 5)
            recorder.reserve(10)
            recorder.record({'event_type': 'incident_a', 'zone': 'bar', 'track_id': 1, 'duration': 0},
                            np.full((32, 32, 3), 50, dtype=np.uint8), 10)
            for i in range(51, 81):
                recorder.add_frame(np.full((32, 32, 3), i, dtype=np.uint8), i / 5)
            recorder.reserve(11)
            recorder.record({'event_type': 'incident_b', 'zone': 'bar', 'track_id': 2, 'duration': 0},
                            np.full((32, 32, 3), 55, dtype=np.uint8), 11)
            recorder.close()

            with closing(sqlite3.connect(database)) as conn, conn:
                events = {row[0]: row[1:] for row in conn.execute(
                    'SELECT event_type, snapshot_path, clip_path FROM events')}
            self.assertEqual(set(events), {'incident_a', 'incident_b'})
            for event_type, first, last in [('incident_a', 0, 75), ('incident_b', 5, 80)]:
                snapshot, clip = events[event_type]
                self.assertTrue(Path(snapshot).is_file())
                self.assertTrue(Path(clip).is_file())
                capture = cv2.VideoCapture(clip)
                decoded = []
                while True:
                    ok, frame = capture.read()
                    if not ok:
                        break
                    decoded.append(round(float(frame.mean())))
                capture.release()
                self.assertEqual(len(decoded), 76)
                self.assertAlmostEqual(decoded[0], first, delta=3)
                self.assertAlmostEqual(decoded[-1], last, delta=3)

    def test_same_second_events_keep_distinct_snapshots(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = root / 'events.db'
            initialize_database(database)
            event = {'event_type': 'zone_intrusion', 'zone': 'till_zone', 'track_id': 1, 'duration': 3}
            with patch('clip_recorder.snapshot_directory', root), patch('clip_recorder.clip_directory', root), patch('clip_recorder.datetime') as clock:
                clock.now.return_value = datetime(2026, 1, 1)
                log_event(event, np.zeros((10, 10, 3), dtype=np.uint8), [], database)
                log_event(event, np.full((10, 10, 3), 255, dtype=np.uint8), [], database)
            with closing(sqlite3.connect(database)) as conn, conn:
                paths = [Path(row[0]) for row in conn.execute('SELECT snapshot_path FROM events')]
            self.assertEqual(len(set(paths)), 2)
            self.assertTrue(all(path.is_file() for path in paths))

    def test_recorded_clip_is_h264_and_decodable(self):
        import imageio_ffmpeg
        import subprocess
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = root / 'events.db'
            initialize_database(database)
            event = {'event_type': 'zone_intrusion', 'zone': 'till_zone', 'track_id': 1, 'duration': 3}
            frames = [np.full((16, 16, 3), 100, dtype=np.uint8) for _ in range(3)]
            with patch('clip_recorder.snapshot_directory', root), patch('clip_recorder.clip_directory', root):
                log_event(event, frames[0], frames, database)
            with closing(sqlite3.connect(database)) as conn, conn:
                clip = conn.execute('SELECT clip_path FROM events').fetchone()[0]
            result = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-i', clip, '-f', 'null', '-'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('h264', result.stderr.lower())

    def test_clip_is_attached_to_existing_event(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = root / 'events.db'
            initialize_database(database)
            event = {'event_type': 'zone_intrusion', 'zone': 'till_zone', 'track_id': 1, 'duration': 3}
            frame = np.zeros((16, 16, 3), dtype=np.uint8)
            with patch('clip_recorder.snapshot_directory', root), patch('clip_recorder.clip_directory', root):
                event_id = log_event(event, frame, [], database)
                attach_clip(event_id, [frame] * 3, database)
            with closing(sqlite3.connect(database)) as conn, conn:
                rows = conn.execute('SELECT clip_path FROM events').fetchall()
            self.assertEqual(len(rows), 1)
            self.assertTrue(Path(rows[0][0]).is_file())

    def test_encoder_failure_keeps_snapshot_and_event(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = root / 'events.db'
            initialize_database(database)
            event = {'event_type': 'zone_intrusion', 'zone': 'till_zone', 'track_id': 1, 'duration': 3}
            frame = np.zeros((16, 16, 3), dtype=np.uint8)
            with patch('clip_recorder.snapshot_directory', root), patch('clip_recorder.clip_directory', root), \
                 patch('clip_recorder.subprocess.run', side_effect=OSError('encoder unavailable')):
                log_event(event, frame, [frame], database)
            with closing(sqlite3.connect(database)) as conn, conn:
                snapshot, clip = conn.execute('SELECT snapshot_path, clip_path FROM events').fetchone()
            self.assertTrue(Path(snapshot).is_file())
            self.assertIsNone(clip)

    def test_failed_database_write_removes_new_media(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            event = {'event_type': 'zone_intrusion', 'zone': 'till_zone', 'track_id': 1, 'duration': 3}
            with patch('clip_recorder.snapshot_directory', root), patch('clip_recorder.clip_directory', root), patch('clip_recorder.insert_event', side_effect=sqlite3.OperationalError('unavailable')):
                with self.assertRaises(sqlite3.OperationalError):
                    log_event(event, np.zeros((10, 10, 3), dtype=np.uint8), [], root / 'events.db')
            self.assertEqual(list(root.iterdir()), [])

    def test_media_write_exception_removes_partial_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            event = {'event_type': 'zone_intrusion', 'zone': 'till_zone', 'track_id': 1, 'duration': 3}
            def failed_write(path, frame):
                Path(path).touch()
                raise OSError('write failed')
            with patch('clip_recorder.snapshot_directory', root), patch('clip_recorder.clip_directory', root), patch('clip_recorder.cv2.imwrite', side_effect=failed_write):
                with self.assertRaises(OSError):
                    log_event(event, np.zeros((10, 10, 3), dtype=np.uint8), [], root / 'events.db')
            self.assertEqual(list(root.iterdir()), [])

    def test_review_does_not_create_a_missing_database(self):
        from event_store import read_events, mark_reviewed
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'missing.db'
            for action in (lambda: read_events(path), lambda: mark_reviewed(path, 1, True)):
                with self.assertRaises(sqlite3.OperationalError):
                    action()
                self.assertFalse(path.exists())

    def test_event_queries_filter_and_page_in_database(self):
        from datetime import date
        from event_store import count_events, read_events
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / 'events.db'
            initialize_database(database)
            with closing(sqlite3.connect(database)) as connection, connection:
                connection.executemany(
                    'INSERT INTO events (timestamp, event_type) VALUES (?, ?)',
                    [('20261201_120000', 'drink'), ('20261202_120000', 'drink'),
                     ('20261202_130000', 'intrusion')])
            self.assertEqual(count_events(database, 'drink', date(2026, 12, 2), date(2026, 12, 2)), 1)
            page = read_events(database, 'drink', limit=1, offset=1)
            self.assertEqual(page.event_type.tolist(), ['drink'])
            self.assertEqual(page.timestamp.tolist(), ['20261201_120000'])

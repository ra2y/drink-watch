import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from database import initialize_database
from event_logger import log_event


class EventRecordingTests(unittest.TestCase):
    def test_same_second_events_keep_distinct_snapshots(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = root / 'events.db'
            initialize_database(database)
            event = {'event_type': 'zone_intrusion', 'zone': 'till_zone', 'track_id': 1, 'duration': 3}
            with patch('event_logger.snapshot_directory', root), patch('event_logger.clip_directory', root), patch('event_logger.datetime') as clock:
                clock.now.return_value = datetime(2026, 1, 1)
                log_event(event, np.zeros((10, 10, 3), dtype=np.uint8), [], database)
                log_event(event, np.full((10, 10, 3), 255, dtype=np.uint8), [], database)
            with sqlite3.connect(database) as conn:
                paths = [Path(row[0]) for row in conn.execute('SELECT snapshot_path FROM events')]
            self.assertEqual(len(set(paths)), 2)
            self.assertTrue(all(path.is_file() for path in paths))

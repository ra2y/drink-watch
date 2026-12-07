from contextlib import closing
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from database import initialize_database
from event_store import delete_events


class EventDeletionTests(unittest.TestCase):
    def test_missing_media_does_not_prevent_deletion(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory) / 'data'
            data.mkdir()
            database = data / 'events.db'
            initialize_database(database)
            with closing(sqlite3.connect(database)) as connection, connection:
                connection.execute(
                    "INSERT INTO events (timestamp, event_type, snapshot_path) "
                    "VALUES ('20261201_120000', 'drink', ?)",
                    (str(data / 'missing.jpg'),),
                )
            self.assertEqual(delete_events(database, 1), 1)
            with closing(sqlite3.connect(database)) as connection, connection:
                self.assertEqual(connection.execute('SELECT id FROM events').fetchall(), [])

    def test_failed_row_delete_restores_staged_media(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory) / 'data'
            snapshots = data / 'snapshots'
            clips = data / 'clips'
            snapshots.mkdir(parents=True)
            clips.mkdir()
            database = data / 'events.db'
            snapshot = snapshots / 'event.jpg'
            clip = clips / 'event.mp4'
            snapshot.touch()
            clip.touch()
            initialize_database(database)
            with closing(sqlite3.connect(database)) as connection, connection:
                connection.execute(
                    "INSERT INTO events (timestamp, event_type, snapshot_path, clip_path) "
                    "VALUES ('20261201_120000', 'drink', ?, ?)",
                    (str(snapshot), str(clip)),
                )
                connection.execute("""
                    CREATE TRIGGER reject_event_delete BEFORE DELETE ON events
                    BEGIN SELECT RAISE(ABORT, 'delete rejected'); END
                """)

            with self.assertRaisesRegex(sqlite3.IntegrityError, 'delete rejected'):
                delete_events(database, 1)

            self.assertTrue(snapshot.is_file())
            self.assertTrue(clip.is_file())
            with closing(sqlite3.connect(database)) as connection, connection:
                self.assertEqual(connection.execute('SELECT id FROM events').fetchall(), [(1,)])

    def test_media_cleanup_failure_reports_staged_file_after_row_delete(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory) / 'data'
            snapshots = data / 'snapshots'
            snapshots.mkdir(parents=True)
            database = data / 'events.db'
            snapshot = snapshots / 'event.jpg'
            snapshot.touch()
            other = snapshots / 'other.jpg'
            other.touch()
            initialize_database(database)
            with closing(sqlite3.connect(database)) as connection, connection:
                connection.execute(
                    "INSERT INTO events (timestamp, event_type, snapshot_path) "
                    "VALUES ('20261201_120000', 'drink', ?)", (str(snapshot),),
                )

            unlink = Path.unlink

            def fail_staged_unlink(path, *args, **kwargs):
                if path.name.startswith('.event.jpg.') and path.name.endswith('.deleting'):
                    raise OSError('file is busy')
                return unlink(path, *args, **kwargs)

            with patch.object(Path, 'unlink', fail_staged_unlink):
                with self.assertRaisesRegex(OSError, 'rows were deleted.*staged file'):
                    delete_events(database)

            staged = list(snapshots.glob('.*.deleting'))
            self.assertEqual(len(staged), 1)
            self.assertTrue(staged[0].is_file())
            self.assertFalse(other.exists())
            with closing(sqlite3.connect(database)) as connection, connection:
                self.assertEqual(connection.execute('SELECT id FROM events').fetchall(), [])


if __name__ == '__main__':
    unittest.main()

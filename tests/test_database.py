import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.database import initialize_database


class DatabaseTest(unittest.TestCase):
    def test_new_and_existing_database(self):
        with tempfile.TemporaryDirectory() as directory:
            for legacy in (False, True):
                path = Path(directory) / f"{legacy}.db"
                if legacy:
                    with sqlite3.connect(path) as conn:
                        conn.execute("CREATE TABLE events (id INTEGER PRIMARY KEY, reviewed INTEGER)")
                        conn.execute("INSERT INTO events VALUES (1, 1)")
                initialize_database(path)
                initialize_database(path)
                with sqlite3.connect(path) as conn:
                    if legacy:
                        self.assertEqual(conn.execute("SELECT reviewed, suspicious FROM events").fetchall(), [(1, None)])
                        conn.execute("UPDATE events SET suspicious = 0 WHERE id = 1")
                        self.assertEqual(conn.execute("SELECT suspicious FROM events").fetchone(), (0,))
                    else:
                        conn.execute("INSERT INTO events (timestamp, event_type, suspicious) VALUES ('20261203_010000', 'test', 1)")
                    with self.assertRaises(sqlite3.IntegrityError):
                        conn.execute("UPDATE events SET suspicious = 2")

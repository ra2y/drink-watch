import sqlite3
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


from src.database import initialize_database


class DashboardTest(unittest.TestCase):
    def test_review_filtered_event(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dashboard = root / "dashboard"
            dashboard.mkdir()
            app = dashboard / "app.py"
            app.write_bytes(Path(__file__).with_name("app.py").read_bytes())
            (root / "data").mkdir()
            db = root / "data/events.db"
            ui = AppTest.from_file(str(app), default_timeout=60).run()
            self.assertTrue(ui.info)
            self.assertFalse(db.exists())
            initialize_database(db)
            with sqlite3.connect(db) as conn:
                conn.executemany("INSERT INTO events (id, timestamp, event_type, zone, track_id, duration, snapshot_path, clip_path, reviewed) VALUES (?, '20261203_005532', ?, 'till', 4, 2, NULL, NULL, 0)",
                                 [(1, "drink"), (2, "till")])
                conn.commit()
                ui.run().selectbox[0].select("drink").run()
                ui.button[-1].click().run()
                self.assertFalse(ui.exception)
                self.assertTrue(ui.button[-1].disabled)
                self.assertEqual(conn.execute("SELECT reviewed FROM events ORDER BY id").fetchall(), [(1,), (0,)])

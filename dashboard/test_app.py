import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest
import imageio_ffmpeg


from src.database import initialize_database


class DashboardTest(unittest.TestCase):
    def test_legacy_database_can_be_reviewed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "dashboard").mkdir()
            (root / "data").mkdir()
            (root / "src").mkdir()
            (root / "src/database.py").write_bytes(Path("src/database.py").read_bytes())
            app = root / "dashboard/app.py"
            app.write_bytes(Path(__file__).with_name("app.py").read_bytes())
            db = root / "data/events.db"
            with sqlite3.connect(db) as conn:
                conn.execute("CREATE TABLE events (id INTEGER PRIMARY KEY, timestamp TEXT, event_type TEXT, zone TEXT, track_id INTEGER, duration REAL, snapshot_path TEXT, clip_path TEXT, suspicious INTEGER)")
                conn.execute("INSERT INTO events VALUES (1, '20261203_005532', 'intrusion', 'till', 4, 2, NULL, NULL, NULL)")
                conn.execute("INSERT INTO events VALUES (2, '20261202_005532', 'intrusion', 'till', 4, 2, NULL, NULL, 0)")
            ui = AppTest.from_file(str(app), default_timeout=60).run()
            self.assertFalse(ui.exception)
            self.assertEqual(ui.metric[1].value, "1")
            with sqlite3.connect(db) as conn:
                self.assertEqual(conn.execute("SELECT reviewed, suspicious FROM events WHERE id = 2").fetchone(), (1, 0))
            ui.button[-1].click().run()
            self.assertFalse(ui.exception)
            with sqlite3.connect(db) as conn:
                self.assertEqual(conn.execute("SELECT reviewed FROM events WHERE id = 1").fetchone(), (1,))

    def test_review_filtered_event(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dashboard = root / "dashboard"
            dashboard.mkdir()
            app = dashboard / "app.py"
            app.write_bytes(Path(__file__).with_name("app.py").read_bytes())
            (root / "data").mkdir()
            (root / "src").mkdir()
            (root / "src/database.py").write_bytes(Path("src/database.py").read_bytes())
            db = root / "data/events.db"
            ui = AppTest.from_file(str(app), default_timeout=60).run()
            self.assertTrue(ui.info)
            self.assertFalse(db.exists())
            initialize_database(db)
            subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-f", "lavfi",
                            "-i", "color=size=64x64:rate=1", "-t", "1", "-c:v", "mpeg4",
                            str(root / "data/clip.mp4")], check=True)
            with sqlite3.connect(db) as conn:
                conn.executemany("INSERT INTO events (id, timestamp, event_type, zone, track_id, duration, snapshot_path, clip_path, reviewed) VALUES (?, '20261203_005532', ?, 'till', 4, 2, NULL, NULL, 0)",
                                 [(1, "drink"), (2, "till")])
                conn.commit()
                conn.execute("UPDATE events SET clip_path = ? WHERE id = 1", ("data/clip.mp4",))
                conn.commit()
                ui.run().selectbox[0].select("drink").run()
                self.assertEqual(len(ui.get("video")), 1)
                ui.selectbox[0].select("till").run()
                self.assertEqual(len(ui.get("video")), 0)
                self.assertTrue(any(c.value == "Video unavailable" for c in ui.caption))
                ui.selectbox[0].select("drink").run()
                ui.button[-1].click().run()
                self.assertFalse(ui.exception)
                self.assertTrue(ui.button[-1].disabled)
                self.assertEqual(conn.execute("SELECT reviewed FROM events ORDER BY id").fetchall(), [(1,), (0,)])

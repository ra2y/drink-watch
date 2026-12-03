import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest
import imageio_ffmpeg


class DashboardTest(unittest.TestCase):
    def test_classify_filtered_event(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dashboard = root / "dashboard"
            dashboard.mkdir()
            app = dashboard / "app.py"
            app.write_bytes(Path(__file__).with_name("app.py").read_bytes())
            (root / "src").mkdir()
            (root / "src/database.py").write_bytes(Path("src/database.py").read_bytes())
            (root / "data").mkdir()
            db = root / "data/events.db"
            ui = AppTest.from_file(str(app), default_timeout=60).run()
            self.assertTrue(ui.info)
            self.assertFalse(db.exists())
            with sqlite3.connect(db) as conn:
                conn.execute("""CREATE TABLE events (
                    id INTEGER PRIMARY KEY, timestamp TEXT, event_type TEXT, zone TEXT,
                    track_id INTEGER, duration REAL, snapshot_path TEXT, clip_path TEXT, suspicious INTEGER
                )""")
            subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-f", "lavfi",
                            "-i", "color=size=64x64:rate=1", "-t", "1", "-c:v", "mpeg4",
                            str(root / "data/clip.mp4")], check=True)
            with sqlite3.connect(db) as conn:
                conn.executemany("INSERT INTO events (id, timestamp, event_type, zone, track_id, duration, snapshot_path, clip_path, suspicious) VALUES (?, '20261203_005532', ?, 'till', 4, 2, NULL, NULL, NULL)",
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
                ui.button[-2].click().run()
                self.assertFalse(ui.exception)
                self.assertTrue(ui.button[-2].disabled)
                self.assertEqual(conn.execute("SELECT suspicious FROM events ORDER BY id").fetchall(), [(1,), (None,)])
                ui.button[-1].click().run()
                self.assertEqual(conn.execute("SELECT suspicious FROM events ORDER BY id").fetchall(), [(0,), (None,)])
                ui.selectbox[0].select("till").run()
                ui.selectbox[1].select("Unclassified").run()
                self.assertEqual(len(ui.dataframe[0].value), 1)
                self.assertEqual(ui.dataframe[0].value.iloc[0]["id"], 2)

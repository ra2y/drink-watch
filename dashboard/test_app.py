import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest
import imageio_ffmpeg


from src.database import initialize_database
from dashboard.app import event_category


class DashboardTest(unittest.TestCase):
    def test_event_category_uses_logged_location(self):
        self.assertEqual(event_category("identity_unknown", "till_zone"), "Till")
        self.assertEqual(event_category("contact_unknown", "drink_12"), "Drink")
        self.assertEqual(event_category("zone_intrusion", "bartender_zone"), "Person")
        self.assertEqual(event_category("identity_unknown", "person_7"), "Person")

    def test_live_view_accepts_a_cached_monitor_without_frame_time(self):
        source = """
import threading
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from dashboard import app
monitor = SimpleNamespace(thread=SimpleNamespace(is_alive=lambda: True), frame=np.zeros((4, 4, 3), dtype=np.uint8), error=None, stop_event=threading.Event())
with patch.object(app, 'live_monitor', return_value=monitor), patch.object(app, 'camera_names', return_value={}):
    app.live_view()
"""
        ui = AppTest.from_string(source, default_timeout=60).run()
        self.assertFalse(ui.exception)

    def test_legacy_database_can_be_reviewed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "dashboard").mkdir()
            (root / "data").mkdir()
            (root / "src").mkdir()
            for name in ("database.py", "zones.py", "live_monitor.py", "event_store.py", "webrtc_preview.py"):
                (root / "src" / name).write_bytes((Path("src") / name).read_bytes())
            app = root / "dashboard/app.py"
            app.write_bytes(Path(__file__).with_name("app.py").read_bytes())
            db = root / "data/events.db"
            with sqlite3.connect(db) as conn:
                conn.execute("CREATE TABLE events (id INTEGER PRIMARY KEY, timestamp TEXT, event_type TEXT, zone TEXT, track_id INTEGER, duration REAL, snapshot_path TEXT, clip_path TEXT, suspicious INTEGER)")
                conn.execute("INSERT INTO events VALUES (1, '20261203_005532', 'intrusion', 'till', 4, 2, NULL, NULL, NULL)")
                conn.execute("INSERT INTO events VALUES (2, '20261202_005532', 'intrusion', 'till', 4, 2, NULL, NULL, 0)")
            ui = AppTest.from_file(str(app), default_timeout=60).run()
            self.assertFalse(ui.exception)
            self.assertTrue(any("2 events · 1 awaiting review" in c.value for c in ui.caption))
            with sqlite3.connect(db) as conn:
                self.assertEqual(conn.execute("SELECT reviewed, suspicious FROM events WHERE id = 2").fetchone(), (1, 0))
            next(b for b in ui.button if b.label == "Mark suspicious").click().run()
            self.assertFalse(ui.exception)
            with sqlite3.connect(db) as conn:
                self.assertEqual(conn.execute("SELECT reviewed, suspicious FROM events WHERE id = 1").fetchone(), (1, 1))

    def test_review_filtered_event(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dashboard = root / "dashboard"
            dashboard.mkdir()
            app = dashboard / "app.py"
            app.write_bytes(Path(__file__).with_name("app.py").read_bytes())
            (root / "data").mkdir()
            (root / "src").mkdir()
            for name in ("database.py", "zones.py", "live_monitor.py", "event_store.py", "webrtc_preview.py"):
                (root / "src" / name).write_bytes((Path("src") / name).read_bytes())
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
                ui.run()
                next(x for x in ui.selectbox if x.label == "Event type").select("drink").run()
                self.assertEqual(len(ui.get("video")), 1)
                next(x for x in ui.selectbox if x.label == "Event type").select("till").run()
                self.assertEqual(len(ui.get("video")), 0)
                self.assertTrue(any(c.value == "Video unavailable" for c in ui.caption))
                next(x for x in ui.selectbox if x.label == "Event type").select("drink").run()
                next(b for b in ui.button if b.label == "Mark not suspicious").click().run()
                self.assertFalse(ui.exception)
                self.assertTrue(next(b for b in ui.button if b.label == "Mark not suspicious").disabled)
                self.assertEqual(conn.execute("SELECT reviewed, suspicious FROM events ORDER BY id").fetchall(),
                                 [(1, 0), (0, None)])

    def test_row_selection_stays_pinned_until_view_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dashboard = root / "dashboard"
            dashboard.mkdir()
            (root / "data").mkdir()
            (root / "src").mkdir()
            for name in ("database.py", "zones.py", "live_monitor.py", "event_store.py", "webrtc_preview.py"):
                (root / "src" / name).write_bytes((Path("src") / name).read_bytes())
            app = dashboard / "app.py"
            app.write_bytes(Path(__file__).with_name("app.py").read_bytes())
            db = root / "data/events.db"
            initialize_database(db)
            clip = root / "data/selected.mp4"
            subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-f", "lavfi",
                            "-i", "color=size=64x64:rate=1", "-t", "1", "-c:v", "mpeg4",
                            str(clip)], check=True)
            with sqlite3.connect(db) as conn:
                conn.execute(
                    "INSERT INTO events (id, timestamp, event_type, zone, track_id, duration, clip_path) VALUES (1, '20261203_005532', 'drink', 'drink_1', 1, 2, 'data/selected.mp4')")
                conn.execute(
                    "INSERT INTO events (id, timestamp, event_type, zone, track_id, duration) VALUES (2, '20261204_005532', 'drink', 'drink_1', 1, 2)")
            ui = AppTest.from_file(str(app), default_timeout=60).run()
            self.assertFalse(ui.exception)
            ui.session_state["event_table"] = {"selection": {"rows": [1]}}
            ui.run()
            self.assertEqual(ui.session_state["selected_event_id"], 1)
            self.assertEqual(len(ui.get("video")), 1)

            with sqlite3.connect(db) as conn:
                conn.executemany(
                    "INSERT INTO events (id, timestamp, event_type, zone, track_id, duration) VALUES (?, '20261205_005532', ?, 'drink_1', 1, 2)",
                    [(event_id, "drink") for event_id in range(3, 14)] +
                    [(event_id, "till") for event_id in range(14, 25)])
                conn.commit()
            ui.run()
            self.assertFalse(ui.exception)
            self.assertEqual(ui.session_state["selected_event_id"], 1)
            self.assertTrue(any("Event #1" in item.value for item in ui.caption))
            self.assertEqual(len(ui.get("video")), 1)

            next(item for item in ui.selectbox if item.label == "Event type").select("till").run()
            self.assertEqual(ui.session_state["selected_event_id"], 24)
            next(item for item in ui.button if item.label == "→").click().run()
            self.assertEqual(ui.session_state["selected_event_id"], 14)

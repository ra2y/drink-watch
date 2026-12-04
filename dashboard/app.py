import base64
import io
import json
import os
import sys
import threading
import sqlite3
import subprocess
import tempfile
from contextlib import closing
from pathlib import Path

import cv2
import numpy as np
import streamlit.components.v1 as components
import imageio_ffmpeg
import pandas as pd
import streamlit as st
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data/events.db"


ZONE_FILE = ROOT / "config/zones.json"
sys.path.insert(0, str(ROOT / "src"))
from database import initialize_database


class LiveMonitor:
    def __init__(self):
        self.stop_event = threading.Event()
        self.thread = None
        self.frame = None
        self.error = None

    def start(self, camera_index):
        self.stop_event.clear()
        self.frame = None
        self.error = None
        self.thread = threading.Thread(target=self.run, args=(camera_index,), daemon=True)
        self.thread.start()

    def run(self, camera_index):
        try:
            from main import main as capture
            capture(camera_index, frame_callback=self.set_frame, stop_event=self.stop_event)
        except (Exception, SystemExit) as error:
            self.error = str(error)
        finally:
            self.stop_event.set()

    def set_frame(self, frame):
        self.frame = frame.copy()


@st.cache_resource
def live_monitor():
    return LiveMonitor()


def save_zones(zones, width, height):
    if not isinstance(zones, dict) or set(zones) != {"till_zone", "drink_zone"}:
        raise ValueError("Both zones are required.")
    for points in zones.values():
        if (not isinstance(points, list) or len(points) != 4 or
            any(not isinstance(p, list) or len(p) != 2 or
                any(type(v) is not int for v in p) or
                not (0 <= p[0] < width and 0 <= p[1] < height) for p in points)):
            raise ValueError("Each zone needs four corners inside the camera image.")
        polygon = np.array(points, dtype=np.int32)
        if not cv2.isContourConvex(polygon) or cv2.contourArea(polygon) == 0:
            raise ValueError("Each zone must be a convex shape with corners in order.")
    ZONE_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=ZONE_FILE.parent, delete=False) as file:
            temp = file.name
            json.dump(zones, file, indent=4)
        os.replace(temp, ZONE_FILE)
    finally:
        if temp and os.path.exists(temp):
            os.unlink(temp)


@st.fragment(run_every=0.5)
def live_view():
    monitor = live_monitor()
    running = monitor.thread is not None and monitor.thread.is_alive()
    with st.expander("Live camera and zones", expanded=running):
        camera, action = st.columns([1, 2], vertical_alignment="bottom")
        index = camera.number_input("Camera index", min_value=0, value=1, step=1, disabled=running)
        if running:
            if action.button("Stop camera"):
                monitor.stop_event.set()
        elif action.button("Start camera"):
            monitor.start(index)
            st.rerun(scope="fragment")
        if monitor.error:
            st.error(f"Camera stopped: {monitor.error}")
        elif running and monitor.frame is None:
            st.info("Starting camera and detection models…")
        elif running:
            frame = monitor.frame
            success, encoded = cv2.imencode(".jpg", frame)
            if success:
                try:
                    zones = json.loads(ZONE_FILE.read_text()) if ZONE_FILE.exists() else {}
                    zones = {name: zones.get(name, []) for name in ("till_zone", "drink_zone")}
                except (OSError, ValueError):
                    zones = {"till_zone": [], "drink_zone": []}
                editor = components.declare_component("zone_editor", path=str(Path(__file__).parent / "zone_editor"))
                value = editor(image=base64.b64encode(encoded).decode(), width=frame.shape[1], height=frame.shape[0], zones=zones, key="zone_editor")
                if value and value.get("nonce") != st.session_state.get("zone_save_nonce"):
                    st.session_state.zone_save_nonce = value.get("nonce")
                    try:
                        save_zones(value.get("zones"), frame.shape[1], frame.shape[0])
                        st.success("Zones saved and applied to the monitor.")
                    except (ValueError, OSError) as error:
                        st.error(f"Zones not saved: {error}")


def media_path(value):
    if isinstance(value, str) and value:
        path = (ROOT / value).resolve()
        if path.is_relative_to(ROOT / "data") and path.is_file():
            return path
    return None


@st.cache_data(max_entries=512, show_spinner=False)
def thumbnail(path, modified):
    with Image.open(path) as photo:
        photo.thumbnail((128, 80))
        buffer = io.BytesIO()
        photo.convert("RGB").save(buffer, format="JPEG")
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


@st.cache_data(max_entries=32, show_spinner="Preparing video...")
def playable_video(path, modified):
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "clip.mp4"
        subprocess.run(
            [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", str(path),
             "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", str(output)],
            check=True, capture_output=True,
        )
        return output.read_bytes()


@st.cache_data(max_entries=1, show_spinner=False)
def load_events(modified):
    with closing(sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True)) as conn:
        return pd.read_sql_query("SELECT * FROM events ORDER BY timestamp DESC, id DESC", conn)


def main():
    st.set_page_config(page_title="Drink Watch · Event review", layout="wide")
    st.markdown("""
        <style>
        .block-container { max-width: 1500px; padding-top: 2rem; }
        h1 { letter-spacing: -0.04em; }
        [data-testid="stMetric"] { border: 1px solid rgba(128, 128, 128, .3); border-radius: 12px; padding: 16px; }
        [data-testid="stVerticalBlockBorderWrapper"] { border-radius: 14px; }
        </style>
        """, unsafe_allow_html=True)
    st.caption("DRINK WATCH  /  REVIEW")
    st.title("Event review")
    st.caption("Browse recorded activity and review event footage.")
    if st.button("Refresh events"):
        load_events.clear()
    live_view()
    if not DATABASE.exists():
        st.info("Events will appear here once capture begins logging.")
        return

    initialize_database(DATABASE)
    events = load_events(DATABASE.stat().st_mtime_ns)
    if events.empty:
        st.info("No events have been logged yet.")
        return

    total, pending = st.columns(2)
    total.metric("Total events", len(events))
    pending.metric("Awaiting review", int(events.reviewed.ne(1).sum()))

    events["timestamp"] = pd.to_datetime(events.timestamp, format="%Y%m%d_%H%M%S", errors="coerce")
    left, right = st.columns(2)
    kind = left.selectbox("Event type", sorted(events.event_type.unique()), index=None,
                          placeholder="All event types")
    dates = right.date_input("Date range", value=())
    if kind is not None:
        events = events[events.event_type == kind]
    if dates:
        events = events[events.timestamp.dt.date.between(dates[0], dates[-1])]
    if events.empty:
        st.info("No events match these filters.")
        return

    previews = []
    for value in events.snapshot_path:
        path = media_path(value)
        try:
            previews.append(thumbnail(path, path.stat().st_mtime_ns) if path else None)
        except (OSError, ValueError):
            previews.append(None)
    events = events.assign(snapshot=previews, reviewed=events.reviewed.eq(1))
    listing, detail = st.columns([1.1, 1], gap="large")
    with listing:
        st.subheader("Event log")
        st.caption("Sort the table, then choose an event to inspect.")
        st.dataframe(events, hide_index=True,
                     column_order=["snapshot", "id", "timestamp", "event_type", "zone", "track_id", "duration", "reviewed"],
                     column_config={"snapshot": st.column_config.ImageColumn("Snapshot"), "id": "Event ID",
                                    "timestamp": "Recorded", "event_type": "Event type", "zone": "Zone",
                                    "track_id": "Track ID", "duration": "Duration (s)", "reviewed": "Reviewed",
                                    "snapshot_path": None, "clip_path": None})
    events = events.set_index("id")
    with detail:
        st.subheader("Event details")
        selected = st.selectbox("Inspect event", events.index,
                                format_func=lambda i: f"#{i} · {events.at[i, 'event_type']} · {events.at[i, 'timestamp']}")
        event = events.loc[selected]
        st.caption("Reviewed" if event.reviewed else "Awaiting review")
        clip = media_path(event.clip_path)
        if clip:
            try:
                st.video(playable_video(clip, clip.stat().st_mtime_ns))
            except (OSError, subprocess.CalledProcessError):
                st.warning("This video could not be prepared for playback.")
        else:
            st.caption("Video unavailable")
        if event.snapshot:
            with st.expander("View snapshot"):
                st.image(str(media_path(event.snapshot_path)), caption=f"Snapshot from event #{selected}")
        if st.button("Reviewed" if event.reviewed else "Mark reviewed", disabled=bool(event.reviewed), type="primary"):
            with closing(sqlite3.connect(DATABASE.as_uri() + "?mode=rw", uri=True)) as conn, conn:
                conn.execute("UPDATE events SET reviewed = 1 WHERE id = ?", (int(selected),))
            load_events.clear()
            st.rerun()


if __name__ == "__main__":
    try:
        main()
    except (sqlite3.Error, pd.errors.DatabaseError):
        st.error("Could not access the event log. Check the database and refresh to try again.")

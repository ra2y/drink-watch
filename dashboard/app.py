import base64
import io
import sqlite3
import subprocess
import tempfile
import threading
import sys
from contextlib import closing
from pathlib import Path

import imageio_ffmpeg
import pandas as pd
import streamlit as st
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data/events.db"
sys.path.insert(0, str(ROOT / "src"))
from database import initialize_database
from zones import load_zones, save_zones


def media_path(value):
    if isinstance(value, str) and value:
        path = (ROOT / value).resolve()
        if path.is_relative_to(ROOT / "data") and path.is_file():
            return path
    return None


class LiveMonitor:
    def __init__(self):
        self.stop_event = threading.Event()
        self.thread = None
        self.frame = None
        self.error = None

    def start(self, camera_index):
        if self.thread and self.thread.is_alive():
            return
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


@st.fragment(run_every=0.1)
def live_view():
    monitor = live_monitor()
    running = monitor.thread is not None and monitor.thread.is_alive()
    with st.expander("Live monitoring", expanded=running):
        camera, action = st.columns([1, 2], vertical_alignment="bottom")
        camera_index = camera.number_input("Camera index", min_value=0, value=1, step=1, disabled=running)
        if running:
            if action.button("Stop live monitoring"):
                monitor.stop_event.set()
                st.rerun(scope="fragment")
        elif action.button("Start live monitoring", type="primary"):
            monitor.start(camera_index)
            st.rerun(scope="fragment")
        if monitor.error:
            st.error(f"Live monitoring stopped: {monitor.error}")
        elif running and monitor.frame is None:
            st.info("Starting camera and detection models…")
        elif running:
            st.image(monitor.frame, channels="BGR", caption="Live camera")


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


def database_version():
    return tuple(path.stat().st_mtime_ns if path.exists() else None
                 for path in (DATABASE, DATABASE.with_name(DATABASE.name + "-wal")))


@st.fragment(run_every=3)
def watch_events():
    if database_version() != st.session_state.event_database_version:
        st.rerun()


def main():
    st.set_page_config(page_title="Drink Watch · Event review", layout="wide")
    st.markdown("""
        <style>
        .block-container { max-width: 1440px; padding-top: 4rem; padding-bottom: 4rem; }
        h1 { letter-spacing: -0.045em; font-weight: 700; }
        h3 { letter-spacing: -0.025em; }
        [data-testid="stMetric"] {
            background: rgba(128, 128, 128, .08);
            border: 1px solid rgba(128, 128, 128, .16);
            border-radius: 12px; padding: 18px 20px;
        }
        [data-testid="stMetricValue"] { font-weight: 650; }
        [data-testid="stVerticalBlockBorderWrapper"] { border-radius: 14px; }
        [data-testid="stDataFrame"] { border-radius: 10px; overflow: hidden; }
        </style>
        """, unsafe_allow_html=True)
    heading, refresh = st.columns([5, 1], vertical_alignment="bottom")
    with heading:
        st.caption("DRINK WATCH")
        st.title("Event review")
        st.caption("Review footage and keep track of activity.")
    with refresh:
        if st.button("Refresh events", use_container_width=True):
            load_events.clear()
    live_view()
    with st.expander("Edit zones"):
        st.caption("Enter four corners in order around each area, in camera-image pixels. Changes take effect while monitoring runs.")
        try:
            zones = load_zones()
        except (OSError, ValueError) as error:
            st.error(f"Could not load zones: {error}")
            zones = {}
        with st.form("zones_form"):
            edited = {}
            for name, label in (("till_zone", "Till zone"), ("drink_zone", "Drink zone")):
                st.write(label)
                points = zones[name].tolist() if name in zones else [[0, 0] for _ in range(4)]
                edited[name] = []
                for i, (x, y) in enumerate(points):
                    left, right = st.columns(2)
                    edited[name].append([
                        left.number_input(f"{label} corner {i + 1} X", min_value=0, value=x, step=1),
                        right.number_input(f"{label} corner {i + 1} Y", min_value=0, value=y, step=1),
                    ])
            if st.form_submit_button("Save zones"):
                try:
                    save_zones(edited)
                    st.success("Zones saved.")
                except (OSError, ValueError) as error:
                    st.error(f"Zones not saved: {error}")
    st.session_state.event_database_version = database_version()
    watch_events()
    if not DATABASE.exists():
        st.info("Events will appear here once capture begins logging.")
        return

    initialize_database(DATABASE)
    events = load_events(st.session_state.event_database_version)
    if events.empty:
        st.info("No events have been logged yet.")
        return

    can_classify = "suspicious" in events.columns
    if not can_classify:
        st.warning("This database needs a suspicious column before events can be classified.")
        events["suspicious"] = None

    total, pending = st.columns(2)
    total.metric("Total events", len(events))
    pending.metric("Unclassified", int(events.suspicious.isna().sum()))

    events["timestamp"] = pd.to_datetime(events.timestamp, format="%Y%m%d_%H%M%S", errors="coerce")
    left, middle, right = st.columns([1, 1, 1.2])
    kind = left.selectbox("Event type", sorted(events.event_type.unique()), index=None,
                          placeholder="All event types")
    status = middle.selectbox("Classification", ["All events", "Unclassified", "Suspicious", "Not suspicious"])
    dates = right.date_input("Date range", value=())
    if kind is not None:
        events = events[events.event_type == kind]
    if status == "Unclassified":
        events = events[events.suspicious.isna()]
    elif status == "Suspicious":
        events = events[events.suspicious.eq(1)]
    elif status == "Not suspicious":
        events = events[events.suspicious.eq(0)]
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
    events = events.assign(snapshot=previews, classification=events.suspicious.map({1: "Suspicious", 0: "Not suspicious"}).fillna("Unclassified"))
    listing, detail = st.columns([1.1, 1], gap="large")
    with listing:
        st.subheader("Event log")
        st.caption(f"{len(events)} events · Select a cell to view footage")
        table = events.copy()
        table["event_type"] = table.event_type.str.replace("_", " ", regex=False).str.title()
        table["zone"] = table.zone.map(
            lambda zone: zone.replace("_", " ").title() if isinstance(zone, str) else zone
        )
        colors = {1: "#fbe4e4", 0: "#e1f3e6"}
        styled = table.style.apply(
            lambda row: [f"background-color: {colors.get(row.suspicious, '#ffffff')}; color: #1b1b1b"] * len(row),
            axis=1,
        )
        selection = st.dataframe(styled, hide_index=True, on_select="rerun",
                     selection_mode="single-cell", height=480,
                     key=f"events_{st.session_state.event_database_version}",
                     column_order=["snapshot", "timestamp", "classification"],
                     column_config={"snapshot": st.column_config.ImageColumn("Snapshot"), "id": "Event ID",
                                    "timestamp": st.column_config.DatetimeColumn("Recorded", format="MMM D, YYYY · h:mm:ss A"),
                                    "event_type": "Event", "zone": "Zone", "track_id": "Track ID",
                                    "duration": st.column_config.NumberColumn("Duration", format="%.1f s"),
                                    "classification": "Classification",
                                    "snapshot_path": None, "clip_path": None})
    events = events.set_index("id")
    with detail:
        st.subheader("Event details")
        if selection.selection.cells:
            st.session_state.selected_event = events.index[selection.selection.cells[0][0]]
        selected = st.session_state.get("selected_event", events.index[0])
        if selected not in events.index:
            selected = events.index[0]
        event = events.loc[selected]
        st.markdown(f"**Event #{selected}** · {event.event_type.replace('_', ' ').title()}")
        st.caption(f"{event.timestamp}  ·  {event.classification}")
        zone, track, duration = st.columns(3)
        zone.caption(f"Zone: {event.zone if pd.notna(event.zone) else '—'}")
        track.caption(f"Track: {event.track_id if pd.notna(event.track_id) else '—'}")
        duration.caption(f"Duration: {event.duration:.1f} s" if pd.notna(event.duration) else "Duration: —")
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
        suspicious, not_suspicious = st.columns(2)
        mark_suspicious = suspicious.button("Mark suspicious", disabled=not can_classify or event.suspicious == 1, type="primary")
        mark_not_suspicious = not_suspicious.button("Mark not suspicious", disabled=not can_classify or event.suspicious == 0)
        if mark_suspicious or mark_not_suspicious:
            with closing(sqlite3.connect(DATABASE.as_uri() + "?mode=rw", uri=True)) as conn, conn:
                conn.execute("UPDATE events SET suspicious = ? WHERE id = ?", (int(mark_suspicious), int(selected)))
            load_events.clear()
            st.rerun()


if __name__ == "__main__":
    try:
        main()
    except (sqlite3.Error, pd.errors.DatabaseError):
        st.error("Could not access the event log. Check the database and refresh to try again.")

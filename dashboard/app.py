import base64
import io
import json
import re
import sys
import time
import sqlite3
import subprocess
import tempfile
from pathlib import Path

import cv2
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
from event_store import count_events, event_summary, event_types, read_events, mark_reviewed
from zones import save_zones as write_zones


from live_monitor import LiveMonitor
from webrtc_preview import PreviewPeer

@st.cache_resource
def live_monitor():
    return LiveMonitor()


def save_zones(zones, width, height):
    write_zones(zones, ZONE_FILE, width, height)


@st.cache_data(ttl=10, show_spinner=False)
def camera_names():
    if sys.platform != "darwin":
        return {}
    try:
        result = subprocess.run(
            [imageio_ffmpeg.get_ffmpeg_exe(), "-f", "avfoundation", "-list_devices", "true", "-i", ""],
            capture_output=True, text=True, timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {}
    video = result.stderr.partition("AVFoundation video devices:")[2].partition("AVFoundation audio devices:")[0]
    return {int(index): name for index, name in re.findall(r"\] \[(\d+)\] (.+)", video)
            if not name.startswith("Capture screen")}


@st.fragment(run_every=0.5)
def live_view():
    monitor = live_monitor()
    running = monitor.thread is not None and monitor.thread.is_alive()
    st.subheader("Live camera and zones")
    camera = st.container()
    names = camera_names()
    if names:
        index = camera.selectbox("Camera", list(names), format_func=lambda i: names[i], disabled=running, key="camera")
    else:
        index = camera.number_input("Camera index", min_value=0, value=1, step=1, disabled=running)
    if running:
        if st.button("Stopping camera…" if monitor.stop_event.is_set() else "Stop camera", disabled=monitor.stop_event.is_set()):
            monitor.stop()
            peer = st.session_state.pop("preview_peer", None)
            if peer:
                peer.close()
            st.session_state.pop("preview_answer", None)
            st.session_state.pop("preview_offer", None)
    elif st.button("Start camera", type="primary"):
        monitor.start(index)
        st.rerun(scope="fragment")
    if monitor.error:
        st.error(f"Camera stopped: {monitor.error}")
    elif running and monitor.frame is None:
        st.info("Starting camera and detection models…")
    elif running:
        frame = monitor.frame
        frame_time = getattr(monitor, "frame_time", None)
        if frame_time is not None and time.monotonic() - frame_time > 3:
            st.warning("Camera frames have stopped arriving. Try stopping and restarting the camera.")
        try:
            zones = json.loads(ZONE_FILE.read_text()) if ZONE_FILE.exists() else {}
            zones = {name: zones.get(name, []) for name in ("till_zone", "bartender_zone")}
        except (OSError, ValueError):
            zones = {"till_zone": [], "bartender_zone": []}
        editor = components.declare_component("zone_editor", path=str(Path(__file__).parent / "zone_editor"))
        value = editor(answer=st.session_state.get("preview_answer"), width=frame.shape[1], height=frame.shape[0], zones=zones, key="zone_editor")
        if value and value.get("type") == "offer" and value.get("nonce") != st.session_state.get("preview_offer"):
            try:
                peer = st.session_state.get("preview_peer")
                if peer is None:
                    peer = st.session_state.preview_peer = PreviewPeer(monitor)
                st.session_state.preview_answer = peer.answer(value["sdp"])
                st.session_state.preview_offer = value["nonce"]
                st.rerun(scope="fragment")
            except Exception as error:
                st.error(f"Could not connect live video: {error}")
        elif value and value.get("type") == "zones" and value.get("nonce") != st.session_state.get("zone_save_nonce"):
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
def load_events(modified, kind, start_date, end_date, offset):
    return read_events(DATABASE, kind, start_date, end_date, limit=5, offset=offset)


def database_version():
    return tuple(path.stat().st_mtime_ns if path.exists() else None
                 for path in (DATABASE, DATABASE.with_name(DATABASE.name + "-wal")))


@st.fragment(run_every=3)
def watch_events():
    if database_version() != st.session_state.event_database_version:
        st.rerun()


def main():
    st.set_page_config(page_title="Drink Watch", layout="wide")
    st.markdown("""
        <style>
        .block-container { max-width: none; padding: 3rem clamp(1rem, 2vw, 2rem) 1rem; }
        h1 { font-size: 2rem !important; letter-spacing: -0.035em; padding-bottom: 0.15rem; }
        h3 { letter-spacing: -0.02em; }
        [data-testid="stMetric"] { background: rgba(128,128,128,.05); border: 1px solid rgba(128,128,128,.15); border-radius: 10px; padding: 14px 18px; }
        [data-testid="stVerticalBlockBorderWrapper"] { border-radius: 14px; }
        [data-testid="stDataFrame"] { border-radius: 8px; overflow: hidden; }
        </style>
        """, unsafe_allow_html=True)
    st.title("Drink Watch")
    workspace, details, camera_panel = st.columns([1.5, 1, 0.8], gap="medium")
    with camera_panel:
        with st.container(border=True):
            live_view()

    st.session_state.event_database_version = database_version()
    watch_events()
    with workspace:
        if not DATABASE.exists():
            st.info("Events will appear here once capture begins logging.")
            return

        initialize_database(DATABASE)
        total, awaiting = event_summary(DATABASE)
        if not total:
            st.info("No events have been logged yet.")
            return

        st.caption(f"{total} events · {awaiting} awaiting review")
        with st.container(border=True):
            st.subheader("Event log")
            left, right = st.columns(2)
            kind = left.selectbox("Event type", event_types(DATABASE), index=None,
                                  placeholder="All event types")
            dates = right.date_input("Date range", value=())
            start_date, end_date = (dates[0], dates[-1]) if len(dates) == 2 else (None, None)
            filtered_count = count_events(DATABASE, kind, start_date, end_date)
            if not filtered_count:
                st.info("No events match these filters.")
                return

            page_count = max(1, (filtered_count + 4) // 5)
            page = st.number_input("Page", min_value=1, max_value=page_count, value=1, step=1,
                                   disabled=page_count == 1,
                                   key=f"event_page_{kind}_{start_date}_{end_date}")
            events = load_events(database_version(), kind, start_date, end_date, (page - 1) * 5)
            events["timestamp"] = pd.to_datetime(events.timestamp, format="%Y%m%d_%H%M%S", errors="coerce")
            previews = []
            for value in events.snapshot_path:
                path = media_path(value)
                try:
                    previews.append(thumbnail(path, path.stat().st_mtime_ns) if path else None)
                except (OSError, ValueError):
                    previews.append(None)
            events = events.assign(snapshot=previews, reviewed=events.reviewed.eq(1))
            table = events.copy()
            for column in ("event_type", "zone"):
                table[column] = table[column].map(
                    lambda value: value.replace("_", " ").title() if isinstance(value, str) else value
                )
            table["reviewed"] = table.reviewed.map({True: "Reviewed", False: "Awaiting review"})
            st.dataframe(table, hide_index=True, width="stretch", height=220,
                         column_order=["timestamp", "event_type", "zone", "reviewed"],
                         column_config={"snapshot": st.column_config.ImageColumn("Snapshot"), "id": "Event ID",
                                        "timestamp": st.column_config.DatetimeColumn("Recorded", format="MMM D, YYYY · h:mm a"),
                                        "event_type": "Event type", "zone": "Zone", "track_id": "Person ID",
                                        "duration": st.column_config.NumberColumn("Duration", format="%.1f s"), "reviewed": "Status",
                                        "snapshot_path": None, "clip_path": None})
    events = events.set_index("id")
    with details:
        with st.container(border=True):
            st.subheader("Event details")
            selected = st.selectbox("Inspect event", events.index,
                                    format_func=lambda i: f"#{i} · {events.at[i, 'event_type'].replace('_', ' ').title()} · {events.at[i, 'timestamp']}")
            event = events.loc[selected]
            st.caption(f"{'Reviewed' if event.reviewed else 'Awaiting review'} · Zone: {str(event.zone).replace('_', ' ').title()} · Person: {event.track_id} · {event.duration:.1f} s" if pd.notna(event.duration) else ("Reviewed" if event.reviewed else "Awaiting review"))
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
                mark_reviewed(DATABASE, selected)
                load_events.clear()
                st.rerun()


if __name__ == "__main__":
    try:
        main()
    except (sqlite3.Error, pd.errors.DatabaseError):
        st.error("Could not access the event log. Check the database and refresh to try again.")

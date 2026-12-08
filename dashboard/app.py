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
from event_store import count_events, event_summary, event_types, read_event, read_events, mark_reviewed
from zones import save_zones as write_zones


from live_monitor import LiveMonitor
from webrtc_preview import PreviewPeer

def event_category(event_type, zone):
    if isinstance(zone, str) and zone.startswith("drink_"):
        return "Drink"
    if zone in {"till", "till_zone"}:
        return "Till"
    return "Person"


@st.cache_resource
def live_monitor():
    return LiveMonitor()


def save_zones(zones, width, height):
    write_zones(zones, ZONE_FILE, width, height)


def detection_legend():
    st.markdown('''
        <div style="display:flex;gap:1rem;flex-wrap:wrap;font-size:.85rem">
          <span><span style="color:#00ff00">●</span> Bartender</span>
          <span><span style="color:#ff0000">●</span> Suspicious activity / zone intrusion</span>
          <span><span style="color:#0000ff">●</span> Other person</span>
        </div>
        ''', unsafe_allow_html=True)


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
    st.markdown(
        f'<div class="camera-status {"is-live" if running else "is-idle"}">'
        f'<span class="camera-status-dot"></span>{"Camera active" if running else "Camera stopped"}</div>',
        unsafe_allow_html=True,
    )
    camera = st.container()
    names = camera_names()
    if names:
        index = camera.selectbox("Camera", list(names), format_func=lambda i: names[i], disabled=running, key="camera")
    else:
        index = camera.number_input("Camera index", min_value=0, value=1, step=1, disabled=running)
    detection_legend()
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
    return read_events(DATABASE, kind, start_date, end_date, limit=10, offset=offset)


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
        .block-container { max-width: 1600px; padding: 2rem 1.5rem 1.5rem; }
        h1 { font-size: 2rem !important; letter-spacing: -0.025em; padding-bottom: 0.25rem; }
        h3 { letter-spacing: 0; }
        [data-testid="stVerticalBlockBorderWrapper"] { border-radius: 12px; border-color: rgba(28, 25, 23, .12); }
        [data-testid="stDataFrame"] { border-radius: 8px; overflow: hidden; }
        [data-testid="stRadio"] label { font-size: .9rem; }
        .camera-status { display: flex; align-items: center; gap: .5rem; margin: -.5rem 0 1rem; font-size: .875rem; color: #57534e; }
        .camera-status-dot { width: .5rem; height: .5rem; border-radius: 50%; background: #a8a29e; }
        .camera-status.is-live .camera-status-dot { background: #b45309; }
        @media (max-width: 640px) { .block-container { padding: 1.5rem 1rem 1rem; } }
        </style>
        """, unsafe_allow_html=True)
    st.title("Drink Watch")
    page = st.radio("Page", ["Log and event details", "Live camera"], horizontal=True, label_visibility="collapsed")
    if page == "Live camera":
        with st.container(border=True):
            live_view()
        return

    peer = st.session_state.pop("preview_peer", None)
    if peer:
        peer.close()
    st.session_state.pop("preview_answer", None)
    st.session_state.pop("preview_offer", None)
    workspace, details = st.columns([1.5, 1], gap="medium")
    current_database_version = database_version()
    if st.session_state.get("event_database_version") != current_database_version:
        st.session_state.pop("event_table", None)
        st.session_state.event_database_version = current_database_version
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

            page_count = max(1, (filtered_count + 9) // 10)
            page_key = f"event_page_{kind}_{start_date}_{end_date}"
            page = min(st.session_state.get(page_key, 1), page_count)
            events = load_events(database_version(), kind, start_date, end_date, (page - 1) * 10)
            view = (kind, start_date, end_date, page)
            if st.session_state.get("event_view") != view:
                st.session_state.event_view = view
                st.session_state.selected_event_id = int(events.iloc[0].id)
                st.session_state.pop("event_table", None)
            events["timestamp"] = pd.to_datetime(events.timestamp, format="%Y%m%d_%H%M%S", errors="coerce")
            previews = []
            for value in events.snapshot_path:
                path = media_path(value)
                try:
                    previews.append(thumbnail(path, path.stat().st_mtime_ns) if path else None)
                except (OSError, ValueError):
                    previews.append(None)
            events = events.assign(snapshot=previews)
            table = events.copy()
            table["event_type"] = [event_category(event_type, zone)
                                   for event_type, zone in zip(table.event_type, table.zone)]
            table["track_id"] = table["track_id"].map(lambda value: "Unknown" if value == 0 else value)
            table["status"] = table.suspicious.map({1: "Suspicious", 0: "Not suspicious"}).fillna("Unreviewed")
            table_style = table.style.map(
                lambda status: (
                    "color: #9a3412; font-weight: 500" if status == "Suspicious" else
                    "color: #166534; font-weight: 500" if status == "Not suspicious" else
                    "color: #57534e"
                ), subset=["status"])
            selected_rows = events.index[events.id == st.session_state.selected_event_id]
            selection_default = {"selection": {"rows": [int(selected_rows[0])]}} if len(selected_rows) else None
            selection = st.dataframe(table_style, key="event_table", on_select="rerun",
                         selection_mode="single-row", selection_default=selection_default,
                         hide_index=True, width="stretch", height=min(420, 39 * (len(table) + 1)),
                         column_order=["timestamp", "event_type", "track_id", "status"],
                         column_config={"snapshot": st.column_config.ImageColumn("Snapshot"), "id": "Event ID",
                                        "timestamp": st.column_config.DatetimeColumn("Date", format="MMM D, YYYY · h:mm a"),
                                        "event_type": "Drink or Till event", "track_id": "Person in question",
                                        "duration": st.column_config.NumberColumn("Duration", format="%.1f s"), "status": "Review status",
                                        "snapshot_path": None, "clip_path": None})
            if selection.selection.rows:
                st.session_state.selected_event_id = int(events.iloc[selection.selection.rows[0]].id)
            with st.container(horizontal=True, horizontal_alignment="center", vertical_alignment="center"):
                if st.button("←", help="Previous page", disabled=page == 1, key=f"prev_{page_key}"):
                    st.session_state[page_key] = page - 1
                    st.rerun()
                st.markdown(f"Page {page} of {page_count}", width="content")
                if st.button("→", help="Next page", disabled=page == page_count, key=f"next_{page_key}"):
                    st.session_state[page_key] = page + 1
                    st.rerun()
    event_id = st.session_state.selected_event_id
    selected_rows = events.loc[events.id == event_id]
    event = selected_rows.iloc[0] if not selected_rows.empty else read_event(DATABASE, event_id)
    if event is None:
        event_id = int(events.iloc[0].id)
        st.session_state.selected_event_id = event_id
        event = events.iloc[0]
    with details:
        with st.container(border=True):
            st.subheader("Event details")
            status = {1: "Suspicious", 0: "Not suspicious"}.get(event.suspicious, "Unreviewed")
            st.caption(f"Event #{event_id} · {status} · Zone: {str(event.zone).replace('_', ' ').title()} · Person: {event.track_id} · {event.duration:.1f} s" if pd.notna(event.duration) else f"Event #{event_id} · {status}")
            clip = media_path(event.clip_path)
            if clip:
                try:
                    st.video(playable_video(clip, clip.stat().st_mtime_ns))
                except (OSError, subprocess.CalledProcessError):
                    st.warning("This video could not be prepared for playback.")
            else:
                st.caption("Video unavailable")
            snapshot = media_path(event.snapshot_path)
            if snapshot:
                with st.expander("View snapshot"):
                    st.image(str(snapshot), caption=f"Snapshot from event #{event_id}")
            if st.button("Mark suspicious", disabled=event.suspicious == 1):
                mark_reviewed(DATABASE, event_id, True)
                load_events.clear()
                st.rerun()
            if st.button("Mark not suspicious", disabled=event.suspicious == 0):
                mark_reviewed(DATABASE, event_id, False)
                load_events.clear()
                st.rerun()


if __name__ == "__main__":
    try:
        main()
    except (sqlite3.Error, pd.errors.DatabaseError):
        st.error("Could not access the event log. Check the database and refresh to try again.")

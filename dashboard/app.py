import base64
import io
import sqlite3
import subprocess
import tempfile
from contextlib import closing
from pathlib import Path

import imageio_ffmpeg
import pandas as pd
import streamlit as st
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data/events.db"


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
    if not DATABASE.exists():
        st.info("Events will appear here once capture begins logging.")
        return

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

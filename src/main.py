from argparse import ArgumentParser
from pathlib import Path
import time

import cv2

from clip_recorder import ClipRecorder
from database import initialize_database
from detection import DEVICE, create_model
from event_logger import attach_clip, log_event
from frame_analysis import (
    PROFILE_WARMUP_FRAMES,
    FrameAnalyzer,
    draw_detections,
    format_profile_summary,
)
from hand_tracking import create_landmarker
from attention import create_face_landmarker
from live_monitor import CameraReader
from zones import ZoneFile


def main(camera_index=1, frame_callback=None, stop_event=None):
    db_directory = Path("data/events.db")
    db_directory.parent.mkdir(parents=True, exist_ok=True)
    initialize_database(db_directory)

    zone_file = ZoneFile("config/zones.json")
    camera = cv2.VideoCapture(camera_index)
    if not camera.isOpened():
        camera.release()
        raise SystemExit(f"DA CAM IS NOT ON! Camera Index: {camera_index}.")

    recorder = ClipRecorder(
        lambda event_id, frame, frames: attach_clip(event_id, frames, db_directory),
        lambda event, frame: log_event(event, frame, [], db_directory),
    )
    reader = CameraReader(camera, stop_event, frame_callback, draw_detections)
    hand_landmarker = None
    face_landmarker = None
    analyzer = None
    profile_samples = []
    warmup_frames = PROFILE_WARMUP_FRAMES
    profile_started = time.monotonic()
    try:
        reader.start()
        startup_started = time.perf_counter()
        person_model = create_model()
        hand_landmarker = create_landmarker()
        face_landmarker = create_face_landmarker()
        analyzer = FrameAnalyzer(zone_file, person_model, hand_landmarker,
                                 face_landmarker, recorder)
        reader.processing = True
        print(f"[startup] models ready in {time.perf_counter() - startup_started:.1f}s; "
              f"YOLO device={DEVICE or 'auto'}")

        while stop_event is None or not stop_event.is_set():
            frame = reader.next_frame()
            if frame is None:
                if reader.stopped.is_set():
                    if reader.error:
                        raise RuntimeError(reader.error)
                    break
                continue

            frame, timings = analyzer.process(frame, reader.frame_time)
            if warmup_frames:
                warmup_frames -= 1
            else:
                profile_samples.append(timings)

            now = time.monotonic()
            if now - profile_started >= 10:
                summary = format_profile_summary(profile_samples, DEVICE)
                if summary:
                    print(summary)
                profile_samples.clear()
                profile_started = now

            if frame_callback is not None:
                frame_callback(frame)
            else:
                cv2.imshow("Bar Surveillance", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    finally:
        summary = format_profile_summary(profile_samples, DEVICE)
        if summary:
            print(summary)
        try:
            if analyzer is not None:
                analyzer.close()
            if hand_landmarker is not None:
                hand_landmarker.close()
            if face_landmarker is not None:
                face_landmarker.close()
        finally:
            reader.close()
            try:
                recorder.close()
            finally:
                camera.release()
                if frame_callback is None:
                    cv2.destroyAllWindows()


if __name__ == "__main__":
    parser = ArgumentParser(description="Monitor calibrated zones.")
    parser.add_argument(
        "--camera",
        type=int,
        default=1,
        help="OpenCV camera index (default: 1; use 0 for Continuity Camera)",
    )
    main(parser.parse_args().camera)

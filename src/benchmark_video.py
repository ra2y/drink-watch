"""Measure full frame-analysis throughput on a recorded video."""
import argparse
from pathlib import Path
import time

import cv2

from attention import create_face_landmarker
from clip_recorder import ClipRecorder
from detection import DEVICE, create_model
from frame_analysis import PROFILE_WARMUP_FRAMES, FrameAnalyzer, format_profile_summary
from hand_tracking import create_landmarker
from zones import ZoneFile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video', type=Path, help='recorded video to process')
    args = parser.parse_args()

    capture = cv2.VideoCapture(str(args.video))
    if not capture.isOpened():
        raise SystemExit(f'Could not open video: {args.video}')

    person_model = None
    hand_landmarker = None
    face_landmarker = None
    recorder = None
    analyzer = None
    try:
        startup_started = time.perf_counter()
        person_model = create_model()
        hand_landmarker = create_landmarker()
        face_landmarker = create_face_landmarker()
        # Measure event buffering without writing benchmark artifacts.
        recorder = ClipRecorder(lambda *_: None)
        analyzer = FrameAnalyzer(ZoneFile('config/zones.json'), person_model,
                                 hand_landmarker, face_landmarker, recorder)
        startup_seconds = time.perf_counter() - startup_started

        source_fps = capture.get(cv2.CAP_PROP_FPS)
        profile_samples = []
        frame_count = 0
        first_frame_ms = None
        wall_started = time.perf_counter()
        while True:
            frame_started = time.perf_counter()
            success, frame = capture.read()
            if not success:
                break
            _, timings = analyzer.process(frame, time.monotonic())
            if frame_count == 0:
                first_frame_ms = (time.perf_counter() - frame_started) * 1000
            if frame_count >= PROFILE_WARMUP_FRAMES:
                profile_samples.append(timings)
            frame_count += 1

        wall_seconds = time.perf_counter() - wall_started
        print(f"[benchmark] video={args.video} source_fps={source_fps:.1f} frames={frame_count} "
              f"startup={startup_seconds:.1f}s first_frame={first_frame_ms or 0:.0f}ms "
              f"wall_fps={frame_count / wall_seconds if wall_seconds else 0:.2f} "
              f"warmup_excluded={min(PROFILE_WARMUP_FRAMES, frame_count)} device={DEVICE or 'auto'}")
        summary = format_profile_summary(profile_samples, DEVICE)
        if summary:
            print(summary)
    finally:
        capture.release()
        if analyzer is not None:
            analyzer.close()
        if recorder is not None:
            recorder.close()
        if hand_landmarker is not None:
            hand_landmarker.close()
        if face_landmarker is not None:
            face_landmarker.close()


if __name__ == '__main__':
    main()

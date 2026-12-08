import sys
import unittest
from pathlib import Path
from unittest.mock import Mock
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from clip_recorder import ClipRecorder


class ClipRecorderTests(unittest.TestCase):
    def test_incident_collects_ten_seconds_before_and_five_after(self):
        save = Mock()
        recorder = ClipRecorder(save)
        for i in range(51):
            recorder.add_frame(np.full((2, 2, 3), i, dtype=np.uint8), i / 5)
        recorder.record({'event_type': 'incident'}, np.zeros((2, 2, 3), dtype=np.uint8), 10)
        for i in range(51, 76):
            recorder.add_frame(np.full((2, 2, 3), i, dtype=np.uint8), i / 5)
        recorder.close()
        save.assert_called_once()
        frames = save.call_args.args[2]
        self.assertEqual([int(frames[0][1][0, 0, 0]), int(frames[-1][1][0, 0, 0])], [0, 75])
        self.assertEqual(len(frames), 76)

    def test_delayed_detection_uses_capture_time(self):
        save = Mock()
        recorder = ClipRecorder(save)
        for i in range(76):
            recorder.add_frame(np.full((2, 2, 3), i, dtype=np.uint8), i / 5)
        recorder.record({'event_type': 'incident'}, np.zeros((2, 2, 3), dtype=np.uint8), 10)
        recorder.close()
        frames = save.call_args.args[2]
        self.assertEqual((int(frames[0][1][0, 0, 0]), int(frames[-1][1][0, 0, 0])), (0, 75))

    def test_camera_stall_finishes_without_fabricated_frames(self):
        save = Mock()
        recorder = ClipRecorder(save)
        frame = np.zeros((2, 2, 3), dtype=np.uint8)
        recorder.add_frame(frame, 0)
        recorder.record({'event_type': 'incident'}, frame, 0)
        recorder.add_frame(frame, 30)
        recorder.close()
        self.assertEqual(len(save.call_args.args[2]), 1)

    def test_delayed_pre_stall_event_does_not_include_post_stall_frames(self):
        save = Mock()
        recorder = ClipRecorder(save)
        frame = np.zeros((2, 2, 3), dtype=np.uint8)
        recorder.add_frame(frame, 0)
        recorder.add_frame(frame, 2)
        recorder.record({'event_type': 'incident'}, frame, 0)
        recorder.add_frame(frame, 2.2)
        recorder.close()
        self.assertEqual(save.call_args.args[2], [])

    def test_slow_inference_preserves_capture_window(self):
        save = Mock()
        recorder = ClipRecorder(save)
        for i in range(51):
            recorder.add_frame(np.full((2, 2, 3), i, dtype=np.uint8), i / 5)
        recorder.reserve(10)
        for i in range(51, 151):
            recorder.add_frame(np.full((2, 2, 3), i, dtype=np.uint8), i / 5)
        recorder.record({'event_type': 'incident'}, np.zeros((2, 2, 3), dtype=np.uint8), 10)
        recorder.close()
        frames = save.call_args.args[2]
        self.assertEqual((int(frames[0][1][0, 0, 0]), int(frames[-1][1][0, 0, 0])), (0, 75))

    def test_stall_before_reservation_does_not_join_segments(self):
        save = Mock()
        recorder = ClipRecorder(save)
        frame = np.zeros((2, 2, 3), dtype=np.uint8)
        recorder.add_frame(frame, 0)
        recorder.add_frame(frame, 2)
        recorder.reserve(0)
        recorder.record({'event_type': 'incident'}, frame, 0)
        recorder.add_frame(frame, 2.2)
        recorder.close()
        self.assertEqual(save.call_args.args[2], [])

    def test_shutdown_saves_incomplete_clip_once(self):
        save = Mock()
        recorder = ClipRecorder(save)
        frame = np.zeros((2, 2, 3), dtype=np.uint8)
        recorder.add_frame(frame, 0)
        recorder.record({'event_type': 'incident'}, frame, 0)
        recorder.close()
        save.assert_called_once()

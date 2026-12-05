import sys
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import main
import frame_analysis


class LivePreviewTest(unittest.TestCase):
    def test_camera_reader_error_is_reported_after_stop(self):
        from unittest.mock import Mock
        reader = Mock()
        reader.stopped = threading.Event()
        reader.stopped.set()
        reader.error = 'Could not read a frame from the camera.'
        reader.next_frame.return_value = None
        analyzer = Mock()
        with patch.object(main.cv2, 'VideoCapture') as camera, \
             patch.object(main, 'initialize_database'), \
             patch.object(main, 'ClipRecorder'), \
             patch.object(main, 'CameraReader', return_value=reader), \
             patch.object(main, 'create_model'), \
             patch.object(main, 'create_landmarker'), \
             patch.object(main, 'create_face_landmarker'), \
             patch.object(main, 'FrameAnalyzer', return_value=analyzer):
            camera.return_value.isOpened.return_value = True
            with self.assertRaisesRegex(RuntimeError, 'Could not read a frame'):
                main.main(frame_callback=lambda frame: None)

    def test_preview_draws_objects_and_hands(self):
        frame = np.zeros((80, 100, 3), dtype=np.uint8)
        objects = [{"bbox": (5, 30, 60, 70), "name": "person", "confidence": 0.9, "track_id": 2, "mask": np.array([[15, 35], [40, 35], [25, 60]], dtype=np.float32)}]
        hands = object()
        with patch.object(frame_analysis, "draw_hands") as draw:
            frame_analysis.draw_detections(frame, objects, hands)
            draw.assert_called_once_with(frame, hands)
        self.assertTrue(frame[40, 25].any())
        self.assertFalse(frame[65, 55].any())

    def test_preview_colors_people_by_state(self):
        frame = np.zeros((80, 100, 3), dtype=np.uint8)
        objects = []
        for x, color in [(5, (0, 255, 0)), (35, (255, 0, 0)), (65, (0, 0, 255))]:
            objects.append({'bbox': (x, 30, x + 20, 60), 'name': 'person', 'confidence': 0.9,
                            'track_id': x, 'mask': np.array([[x, 30], [x + 20, 30], [x + 20, 60], [x, 60]], dtype=np.float32),
                            'color': color})
        with patch.object(frame_analysis, 'draw_hands'):
            frame_analysis.draw_detections(frame, objects, object())
        self.assertEqual(tuple(frame[45, 15]), (0, 89, 0))
        self.assertEqual(tuple(frame[45, 45]), (89, 0, 0))
        self.assertEqual(tuple(frame[45, 75]), (0, 0, 89))

    def test_camera_warms_up_after_first_read_fails(self):
        received = threading.Event()

        class Camera:
            reads = 0
            def isOpened(self):
                return True
            def read(self):
                self.reads += 1
                if self.reads == 1:
                    return False, None
                time.sleep(0.01)
                return True, np.zeros((2, 2, 3), dtype=np.uint8)
            def release(self):
                pass

        def create_model():
            self.assertTrue(received.wait(1), "camera did not recover from an initial failed read")
            raise RuntimeError("stop test")

        with patch.object(main.cv2, "VideoCapture", return_value=Camera()), \
             patch.object(main, "initialize_database"), \
             patch.object(main, "create_model", side_effect=create_model):
            with self.assertRaisesRegex(RuntimeError, "stop test"):
                main.main(frame_callback=lambda frame: received.set())

    def test_frames_arrive_while_detection_is_starting(self):
        received = threading.Event()
        frames = []

        class Camera:
            def isOpened(self):
                return True

            def read(self):
                time.sleep(0.01)
                return True, np.zeros((2, 2, 3), dtype=np.uint8)

            def release(self):
                pass

        def callback(frame):
            frames.append(frame)
            if len(frames) >= 3:
                received.set()

        def create_model():
            self.assertTrue(received.wait(1), "preview stopped while detection was starting")
            raise RuntimeError("stop test")

        with patch.object(main.cv2, "VideoCapture", return_value=Camera()), \
             patch.object(main, "initialize_database"), \
             patch.object(main, "create_model", side_effect=create_model):
            with self.assertRaisesRegex(RuntimeError, "stop test"):
                main.main(frame_callback=callback)


if __name__ == "__main__":
    unittest.main()

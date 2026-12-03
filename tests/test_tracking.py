import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import main


class TrackingTest(unittest.TestCase):
    def test_hand_detection_runs_during_object_detection(self):
        frame = np.zeros((10, 10, 3), dtype=np.uint8)
        camera = Mock()
        camera.isOpened.return_value = True
        camera.read.return_value = (True, frame)
        landmarker = Mock()
        hand_started = threading.Event()
        stop = threading.Event()

        def detect_hands(*args):
            hand_started.set()
            return SimpleNamespace(hand_landmarks=[])

        def detect_objects(image, model):
            self.assertTrue(hand_started.wait(2), "hand detection did not start concurrently")
            return [], image.copy()

        with patch.object(main, "initialize_database"), patch.object(main, "load_zones", return_value={}), \
             patch.object(main.cv2, "VideoCapture", return_value=camera), \
             patch.object(main, "create_model"), patch.object(main, "create_landmarker", return_value=landmarker), \
             patch.object(main, "detect_hands", side_effect=detect_hands), \
             patch.object(main, "detect_objects", side_effect=detect_objects), patch.object(main, "draw_hands"):
            main.main(frame_callback=lambda image: stop.set(), stop_event=stop)

        camera.release.assert_called_once()
        landmarker.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()

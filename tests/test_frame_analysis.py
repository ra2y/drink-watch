import math
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import frame_analysis
from detection import DEVICE, detect_objects


class FrameAnalysisTests(unittest.TestCase):
    def test_detector_returns_objects_without_rendering_a_second_image(self):
        result = SimpleNamespace(boxes=None, masks=None, plot=Mock())
        model = Mock(names={}, track=Mock(return_value=[result]))

        self.assertEqual(detect_objects(np.zeros((8, 8, 3), dtype=np.uint8), model), [])

        model.track.assert_called_once()
        self.assertEqual(model.track.call_args.kwargs['device'], DEVICE)
        result.plot.assert_not_called()

    def test_detector_calculates_mask_polygons_once_per_frame(self):
        first_mask, second_mask = object(), object()

        class Masks:
            calls = 0
            @property
            def xy(self):
                self.calls += 1
                return [first_mask, second_mask]

        class Box:
            cls = 39
            conf = 0.9
            xyxy = [SimpleNamespace(tolist=lambda: [1, 2, 3, 4])]
            id = None

        masks = Masks()
        result = SimpleNamespace(boxes=[Box(), Box()], masks=masks)
        model = SimpleNamespace(names={39: 'cup'}, track=Mock(return_value=[result]))

        objects = detect_objects(np.zeros((8, 8, 3), dtype=np.uint8), model)

        self.assertEqual(masks.calls, 1)
        self.assertIs(objects[0]['mask'], first_mask)
        self.assertIs(objects[1]['mask'], second_mask)

    def test_analyzer_returns_annotated_frame_and_complete_timings(self):
        zone_file = Mock()
        zone_file.refresh.side_effect = [{}, None]
        recorder = Mock()
        hands = SimpleNamespace(hand_landmarks=[])
        faces = SimpleNamespace(face_landmarks=[], facial_transformation_matrixes=[])
        frame = np.zeros((32, 48, 3), dtype=np.uint8)
        analyzer = frame_analysis.FrameAnalyzer(zone_file, Mock(), Mock(), Mock(), recorder)

        with patch.object(frame_analysis, 'detect_objects', return_value=[]), \
                patch.object(frame_analysis, 'detect_hands', return_value=hands), \
                patch.object(frame_analysis, 'detect_faces', return_value=faces):
            result, timings = analyzer.process(frame, time.monotonic())

        self.assertIs(result, frame)
        self.assertEqual(set(timings), {*frame_analysis.PROFILE_STAGES, 'total'})
        self.assertTrue(all(math.isfinite(value) and value >= 0 for value in timings.values()))
        recorder.reserve.assert_called_once()
        recorder.add_frame.assert_called_once_with(frame, recorder.reserve.call_args.args[0])
        recorder.release.assert_called_once()


if __name__ == '__main__':
    unittest.main()

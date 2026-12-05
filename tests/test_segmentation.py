import sys
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from frame_analysis import get_hand_owner


class SegmentationTests(unittest.TestCase):
    def test_owner_requires_unique_mask_containing_wrist(self):
        mask = np.array([[0, 0], [10, 0], [10, 10], [0, 10]], dtype=np.float32)
        people = [{'track_id': 1, 'mask': mask}, {'track_id': 2, 'mask': mask + 20}]
        self.assertEqual(get_hand_owner((5, 5), people), 1)
        self.assertIsNone(get_hand_owner((15, 15), people))
        self.assertIsNone(get_hand_owner((5, 5), people + [people[0]]))

import sys
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from identity import DrinkIdentities

class DrinkIdentityTests(unittest.TestCase):
    def test_returned_drink_is_linked_but_uncertain(self):
        tracker = DrinkIdentities()
        frame = np.full((20, 20, 3), (0, 0, 255), dtype=np.uint8)
        first = {'track_id': 4, 'class_id': 41, 'bbox': (0, 0, 20, 20)}
        tracker.update(frame, [first])
        tracker.update(frame, [])
        second = {'track_id': 9, 'class_id': 41, 'bbox': (0, 0, 20, 20)}
        tracker.update(frame, [second])
        self.assertEqual(second['track_id'], first['track_id'])
        self.assertTrue(second['identity_uncertain'])

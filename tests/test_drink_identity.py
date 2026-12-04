import sys
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from identity import DrinkIdentities

class DrinkIdentityTests(unittest.TestCase):
    def test_each_return_marks_the_new_track_once(self):
        tracker = DrinkIdentities()
        frame = np.zeros((20, 20, 3), dtype=np.uint8)
        for track in (1, 2, 3):
            drink = {'track_id': track, 'class_id': 41, 'bbox': (0, 0, 10, 10)}
            tracker.update(frame, [drink])
            self.assertTrue(drink['identity_new_track'])
            self.assertEqual(drink.get('identity_uncertain'), track != 1)
            again = {'track_id': track, 'class_id': 41, 'bbox': (0, 0, 10, 10)}
            tracker.update(frame, [again])
            self.assertFalse(again['identity_new_track'])
            tracker.update(frame, [])

    def test_returning_drink_is_not_relinked_without_annotated_evidence(self):
        tracker = DrinkIdentities()
        frame = np.zeros((20, 20, 3), dtype=np.uint8)
        first = {'track_id': 1, 'class_id': 41, 'bbox': (0, 0, 10, 10)}
        tracker.update(frame, [first])
        tracker.update(frame, [])
        returned = {'track_id': 2, 'class_id': 41, 'bbox': (0, 0, 10, 10)}
        tracker.update(frame, [returned])
        self.assertNotEqual(returned['track_id'], first['track_id'])
        self.assertTrue(returned['identity_new_track'])
        self.assertTrue(returned['identity_uncertain'])

    def test_competing_return_candidates_remain_unknown(self):
        tracker = DrinkIdentities()
        frame = np.full((20, 20, 3), (0, 0, 255), dtype=np.uint8)
        first = {'track_id': 4, 'class_id': 41, 'bbox': (0, 0, 10, 20)}
        second = {'track_id': 5, 'class_id': 41, 'bbox': (10, 0, 20, 20)}
        tracker.update(frame, [first, second])
        tracker.update(frame, [])
        returned = {'track_id': 9, 'class_id': 41, 'bbox': (0, 0, 20, 20)}
        tracker.update(frame, [returned])
        self.assertNotIn(returned['track_id'], {first['track_id'], second['track_id']})
        self.assertTrue(returned['identity_uncertain'])

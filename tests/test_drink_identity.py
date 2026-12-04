import sys
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from identity import DrinkIdentities

class DrinkIdentityTests(unittest.TestCase):
    def test_each_return_marks_the_new_track_once(self):
        tracker = DrinkIdentities(encoder=lambda frame, boxes: [np.array([1., 0.]) for _ in boxes])
        frame = np.zeros((20, 20, 3), dtype=np.uint8)
        for track in (1, 2, 3):
            drink = {'track_id': track, 'class_id': 41, 'bbox': (0, 0, 10, 10)}
            tracker.update(frame, [drink])
            self.assertTrue(drink['identity_new_track'])
            again = {'track_id': track, 'class_id': 41, 'bbox': (0, 0, 10, 10)}
            tracker.update(frame, [again])
            self.assertFalse(again['identity_new_track'])
            tracker.update(frame, [])

    def test_drinks_use_object_embeddings_not_person_encoder(self):
        from unittest.mock import patch
        class ObjectModel:
            def embed(self, crops, **kwargs):
                import torch
                return [torch.tensor([1., 0.]) for crop in crops]
        with patch('identity.create_drink_encoder', return_value=ObjectModel()):
            tracker = DrinkIdentities()
            frame = np.zeros((20, 20, 3), dtype=np.uint8)
            first = {'track_id': 1, 'class_id': 41, 'bbox': (0, 0, 10, 10)}
            tracker.update(frame, [first])
            tracker.update(frame, [])
            returned = {'track_id': 2, 'class_id': 41, 'bbox': (0, 0, 10, 10)}
            tracker.update(frame, [returned])
            self.assertEqual(returned['track_id'], first['track_id'])
            self.assertTrue(returned['identity_uncertain'])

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

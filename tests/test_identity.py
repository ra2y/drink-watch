import sys
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from identity import PersonIdentities

class IdentityTests(unittest.TestCase):
    def test_reidentification_uses_appearance_embeddings(self):
        def encoder(frame, boxes):
            return [np.array([1.0, 0.0]) for _ in boxes]
        identities = PersonIdentities(encoder=encoder)
        frame = np.zeros((20, 20, 3), dtype=np.uint8)
        first = {'track_id': 1, 'bbox': (0, 0, 10, 20)}
        identities.update(frame, [first])
        identities.update(frame, [])
        returned = {'track_id': 2, 'bbox': (0, 0, 10, 20)}
        identities.update(frame, [returned])
        self.assertEqual(returned['track_id'], first['track_id'])
        self.assertTrue(returned['identity_uncertain'])

    def test_returning_match_is_marked_uncertain(self):
        identities = PersonIdentities()
        frame = np.full((20, 20, 3), (0, 0, 255), dtype=np.uint8)
        first = {'track_id': 3, 'bbox': (0, 0, 20, 20)}
        identities.update(frame, [first])
        identities.update(frame, [])
        returned = {'track_id': 7, 'bbox': (0, 0, 20, 20)}
        identities.update(frame, [returned])
        self.assertEqual(returned['track_id'], first['track_id'])
        self.assertTrue(returned['identity_uncertain'])
        again = {'track_id': 7, 'bbox': (0, 0, 20, 20)}
        identities.update(frame, [again])
        self.assertTrue(again['identity_uncertain'])
        self.assertEqual(identities.unreviewed_uncertain([returned]), [first['track_id']])
        self.assertEqual(identities.unreviewed_uncertain([again]), [])

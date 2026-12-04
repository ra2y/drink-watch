import sys
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from observations import bartender, contacts

class ObservationsTests(unittest.TestCase):
    def test_bartender_requires_lower_body_and_contacts_use_masks(self):
        zone = np.array([[0, 50], [100, 50], [100, 100], [0, 100]], dtype=np.int32)
        person = {'mask': np.array([[20, 10], [40, 10], [40, 80], [20, 80]], dtype=np.float32)}
        self.assertTrue(bartender(person, zone))
        person['mask'][:, 1] -= 40
        self.assertFalse(bartender(person, zone))
        drink = {'track_id': 9, 'mask': np.array([[10, 10], [20, 10], [20, 20], [10, 20]], dtype=np.float32)}
        self.assertEqual(contacts([(3, [(15, 15)])], [drink]), {9: {3}})

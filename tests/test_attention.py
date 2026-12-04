import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from attention import assign_faces, attention_for_drink

class AttentionTests(unittest.TestCase):
    def test_face_is_assigned_only_when_its_nose_is_inside_one_person_mask(self):
        import numpy as np
        face = [SimpleNamespace(x=0.5, y=0.5) for _ in range(2)]
        mask = np.array([[0, 0], [99, 0], [99, 99], [0, 99]], dtype=np.int32)
        people = [{'track_id': 7, 'mask': mask}]
        detected = SimpleNamespace(face_landmarks=[face], facial_transformation_matrixes=[])

        assigned = assign_faces(detected, people, (100, 100, 3))
        self.assertEqual(assigned, {7: (face, None)})
        self.assertEqual(assign_faces(detected, people + [{'track_id': 8, 'mask': mask}], (100, 100, 3)), {})

    def test_face_toward_drink_and_away(self):
        face = [SimpleNamespace(x=0.5, y=0.4) for _ in range(468)]
        face[33] = SimpleNamespace(x=0.4, y=0.4)
        face[263] = SimpleNamespace(x=0.6, y=0.4)
        face[1] = SimpleNamespace(x=0.5, y=0.45)
        person = {'bbox': (20, 10, 80, 90)}
        self.assertIs(attention_for_drink(face, person, (50, 80), (100, 100)), True)
        face[1] = SimpleNamespace(x=0.59, y=0.45)
        self.assertIs(attention_for_drink(face, person, (0, 80), (100, 100)), False)
        self.assertIsNone(attention_for_drink(None, person, (50, 80), (100, 100)))

    def test_turned_face_is_not_reported_as_attentive(self):
        import numpy as np
        face = [SimpleNamespace(x=0.5, y=0.4) for _ in range(478)]
        face[33] = SimpleNamespace(x=0.4, y=0.4)
        face[263] = SimpleNamespace(x=0.6, y=0.4)
        face[1] = SimpleNamespace(x=0.5, y=0.45)
        pose = np.eye(4)
        pose[0, 2] = 0.8
        self.assertIsNone(attention_for_drink(face, {}, (50, 80), (100, 100), pose))

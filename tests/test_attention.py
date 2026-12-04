import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from attention import attention_for_drink

class AttentionTests(unittest.TestCase):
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

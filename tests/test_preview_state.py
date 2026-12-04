import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from preview_state import drink_overlay, person_color


class PreviewStateTests(unittest.TestCase):
    def test_colors_follow_role_and_only_confirmed_suspicion_is_red(self):
        self.assertEqual(person_color(True, True), (0, 255, 0))
        self.assertEqual(person_color(False, True), (0, 0, 255))
        self.assertEqual(person_color(False, False), (255, 0, 0))

    def test_overlay_keeps_unknown_and_active_rule_state_visible(self):
        self.assertEqual(
            drink_overlay(None, None, {'ownership_unknown'}, True, True),
            'owner unknown attention unknown ID unknown review',
        )
        self.assertEqual(
            drink_overlay(2, False, {'suspicious_contact'}, False, False),
            'owner 2 attention away suspicious',
        )

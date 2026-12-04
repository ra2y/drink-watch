import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from rule_engine import ZoneRules


class ZoneRuleTests(unittest.TestCase):
    def test_run_state_is_isolated_and_zone_change_resets_dwell(self):
        zones = {'till_zone': np.array([[0, 0], [20, 0], [20, 20], [0, 20]], dtype=np.int32)}
        first, second = ZoneRules(), ZoneRules()
        first.set_zones(zones)
        second.set_zones(zones)
        with patch('rule_engine.time.monotonic', side_effect=[0, 4, 5, 9, 10, 14]):
            self.assertIsNone(first.check(7, (5, 5)))
            self.assertIsNotNone(first.check(7, (5, 5)))
            self.assertIsNone(second.check(7, (5, 5)))
            self.assertIsNotNone(second.check(7, (5, 5)))
            first.reset()
            self.assertIsNone(first.check(7, (5, 5)))
            self.assertIsNotNone(first.check(7, (5, 5)))

    def test_two_hands_do_not_restart_one_intrusion(self):
        rules = ZoneRules()
        rules.set_zones({'till_zone': np.array([[0, 0], [10, 0], [10, 10], [0, 10]], dtype=np.int32)})
        with patch('rule_engine.time.monotonic', side_effect=[0, 4, 5]):
            self.assertIsNone(rules.check_hands(7, [(5, 5), (20, 20)]))
            self.assertIsNotNone(rules.check_hands(7, [(5, 5), (20, 20)]))
            self.assertIsNone(rules.check_hands(7, [(5, 5), (20, 20)]))

    def test_missing_hand_does_not_accumulate_unobserved_dwell(self):
        rules = ZoneRules()
        rules.set_zones({'till_zone': np.array([[0, 0], [10, 0], [10, 10], [0, 10]], dtype=np.int32)})
        with patch('rule_engine.time.monotonic', side_effect=[0, 4]):
            self.assertIsNone(rules.check(7, (5, 5)))
            rules.retain({7}, set())
            self.assertIsNone(rules.check(7, (5, 5)))

    def test_lost_hand_eventually_clears_active_alert(self):
        rules = ZoneRules()
        rules.set_zones({'till_zone': np.array([[0, 0], [10, 0], [10, 10], [0, 10]], dtype=np.int32)})
        with patch('rule_engine.time.monotonic', side_effect=[0, 4, 5, 7, 8, 12]):
            rules.check(7, (5, 5))
            self.assertIsNotNone(rules.check(7, (5, 5)))
            rules.retain({7}, set())
            rules.retain({7}, set())
            self.assertNotIn(7, rules.triggered)
            self.assertIsNone(rules.check(7, (5, 5)))
            self.assertIsNotNone(rules.check(7, (5, 5)))

    def test_missing_hand_clears_active_zone_alert(self):
        rules = ZoneRules()
        rules.set_zones({'till_zone': np.array([[0, 0], [10, 0], [10, 10], [0, 10]], dtype=np.int32)})
        with patch('rule_engine.time.monotonic', side_effect=[0, 4]):
            rules.check(7, (5, 5))
            rules.check(7, (5, 5))
        self.assertIn(7, rules.triggered)
        rules.retain(set())
        self.assertNotIn(7, rules.triggered)

    def test_moving_to_another_zone_restarts_timer(self):
        zones = {
            'till_zone': np.array([[0, 0], [10, 0], [10, 10], [0, 10]], dtype=np.int32),
            'drink_zone': np.array([[20, 0], [30, 0], [30, 10], [20, 10]], dtype=np.int32),
        }
        rules = ZoneRules()
        rules.set_zones(zones)
        with patch('rule_engine.time.monotonic', side_effect=[0, 2, 4, 5]):
            self.assertIsNone(rules.check(7, (5, 5)))
            self.assertIsNone(rules.check(7, (25, 5)))
            self.assertIsNone(rules.check(7, (25, 5)))
            self.assertEqual(rules.check(7, (25, 5))['zone'], 'drink_zone')
